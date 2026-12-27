"""Scan, move and undo in a real browser, and end Spleen halfway through moves. Usage: check_review.py SPLEEN CACHE_DIR [PICTURE_DIR]"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["pillow", "playwright"]
# ///
import contextlib
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, sync_playwright

spleen, cache = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
pictures = Path(sys.argv[3]) if len(sys.argv) > 3 else None
windows = sys.platform == "win32"
work = tempfile.TemporaryDirectory(prefix="spleen-review-", dir=None if windows else "/var/tmp")
base = Path(work.name)
library = base / "library"
data = base / "data/spleen"
data.mkdir(parents=True)
shutil.copy(cache / "kinds-1.spleen", data)
environment = {**os.environ, "PATH": f"{base / 'bin'}{os.pathsep}{os.environ['PATH']}"}
if windows:
    sys.path.insert(0, str(Path(__file__).parent))
    import _winapi

    import on_windows

    on_windows.fake_browser(base / "bin", base / "link")
    # On Windows, the model and the memory share a folder.
    state = data
    environment |= {"LOCALAPPDATA": str(base / "data")}
else:
    (base / "bin").mkdir()
    opener = base / "bin/xdg-open"
    opener.write_text(f'#!/bin/sh\nprintf %s "$1" > {base}/link.part && mv {base}/link.part {base}/link\n')
    opener.chmod(0o755)
    state = base / "state/spleen"
    environment |= {"XDG_DATA_HOME": str(base / "data"), "XDG_STATE_HOME": str(base / "state")}
faults: list[str] = []
# Whether windows can be opened without disturbing anybody.
unseen = windows and on_windows.is_out_of_sight()


# Pictures that are still on their way when Spleen ends would count as faults.
LOADED = "[...document.images].every(image => !image.src || image.complete)"


def check(holds: bool, what: str) -> None:
    if not holds:
        faults.append(what)


def run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([spleen, *arguments, library], env=environment, capture_output=True, encoding="utf-8")


def tree(library: Path = library) -> dict[str, tuple[int, int, bytes]]:
    """What undo has to restore: every name with its file's identity, time and contents."""
    return {path.relative_to(library).as_posix(): (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes()) for path in library.rglob("*") if path.is_file()}


def start(window: bool = False) -> tuple[subprocess.Popen[bytes], str]:
    """`window` is for Windows, and gives Spleen a window that can be closed."""
    (base / "link").unlink(missing_ok=True)
    flags = (subprocess.CREATE_NEW_CONSOLE if window else subprocess.CREATE_NO_WINDOW) if windows else 0
    process = subprocess.Popen([spleen, "review", library], env=environment, cwd=base / "bin", creationflags=flags)
    return process, link_from(process)


def link_from(process: subprocess.Popen[bytes]) -> str:
    while True:
        # Windows denies access for a moment after the file got its name.
        with contextlib.suppress(FileNotFoundError, PermissionError):
            return (base / "link").read_text()
        assert process.poll() is None, "review ended early"
        time.sleep(0.02)


def interrupt(process: subprocess.Popen[bytes], how: signal.Signals) -> None:
    if windows:
        on_windows.press_ctrl_c(process)
    else:
        process.send_signal(how)


def order_all(link: str, page: Page) -> subprocess.Popen[str]:
    """Moves everything on the page without the browser, which would wait for the answer."""
    shown = page.request.get(link).url
    data = page.request.get(f"{shown}data").json()
    order = json.dumps({"view": data["view"], "photos": [offer["id"] for offer in data["offers"]]})
    address, secret = shown.split("/")[2], shown.split("/")[3]
    sender = subprocess.Popen(["curl", "-s", "-d", "@-", f"http://{address}/{secret}/move"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    sender.stdin.write(order)
    sender.stdin.close()
    return sender


def until(page: Page, holds: str) -> None:
    """Playwright's own waiting needs eval, which the page rightly forbids."""
    end = time.monotonic() + 10
    while not page.evaluate(holds):
        assert time.monotonic() < end, f"never true: {holds}; status: {page.inner_text('#status')}"
        time.sleep(0.02)


photos = sorted((cache / "images").iterdir())
for number, photo in enumerate(photos[:30]):
    name = library / f"trips/day {number % 3}" / photo.name
    name.parent.mkdir(parents=True, exist_ok=True)
    name.write_bytes(photo.read_bytes())
    if number < 10:
        (library / "backup").mkdir(exist_ok=True)
        (library / "backup" / f"{photo.stem} {'&' if windows else '<b>&'}'{'' if windows else '"'}ü 1{photo.suffix}").write_bytes(photo.read_bytes())
(library / "backup/a third version.jpg").write_bytes(photos[0].read_bytes())
for number, photo in enumerate(photos[30:42]):
    (library / "phone").mkdir(exist_ok=True)
    Image.open(photo).convert("RGB").resize((540, 1200)).save(library / f"phone/Screenshot_{number}.png")
if windows:
    on_windows.mark(library / "phone/Screenshot_1.png", on_windows.READ_ONLY)
    deep = library / "/".join(["a folder with quite a long name, as people make them"] * 5)
    deep.mkdir(parents=True)
    (deep / "a deep copy.jpg").write_bytes(photos[11].read_bytes())
    # Half of the photos are as in a OneDrive folder.
    on_windows.start_sync(library)
    for path in [*library.glob("trips/*/*"), *library.glob("phone/*"), *library.glob("backup/*")][::2]:
        on_windows.sync(path)
check(run("review").returncode == 1, "review of an unscanned folder should fail")
print(run("scan").stdout)
before = tree()
count = len(json.loads(run("list", "--json").stdout))

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome")
    page = browser.new_page(locale="en-US", viewport={"width": 1280, "height": 900})
    complaints: list[str] = []
    page.on("console", lambda message: complaints.append(f"{message.text} {message.location['url'].rpartition('/')[2]}") if message.type in ("error", "warning") else None)
    page.on("pageerror", lambda error: complaints.append(str(error)))
    page.on("request", lambda request: None if request.url.startswith("http://127.0.0.1:") else complaints.append(f"asked {request.url}"))
    process, link = start()
    page.goto(link)
    until(page, "document.querySelectorAll('.frame[aria-pressed]').length > 0")
    check(page.locator(".frame[aria-pressed=true]").count() == count, "not every suggestion is on the page")
    check(tree() == before, "opening the page changed the folder")

    # Every picture appears once it is scrolled to.
    for index in range(page.locator(".frame img").count()):
        image = page.locator(".frame img").nth(index)
        image.scroll_into_view_if_needed()
        until(page, f"document.querySelectorAll('.frame img')[{index}].naturalWidth > 0")
    page.evaluate("scrollTo(0, 0)")
    if pictures:
        page.wait_for_timeout(500)
        page.screenshot(path=pictures / "page.png")
        page.emulate_media(color_scheme="dark")
        page.set_viewport_size({"width": 390, "height": 800})
        page.locator(".pair").first.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.screenshot(path=pictures / "phone.png")
        page.emulate_media(color_scheme="light")
        page.set_viewport_size({"width": 1280, "height": 900})
    page.locator(".pair .view").first.click()
    until(page, "[...document.querySelectorAll('#large img')].filter(image => image.naturalWidth > 0).length === 2")
    if pictures:
        page.screenshot(path=pictures / "larger.png")
    page.keyboard.press("Escape")

    kept = page.locator(".frame[aria-pressed]:not(.best)").nth(2)
    kept_path = kept.get_attribute("aria-label")
    kept.click()
    page.click("#move")
    until(page, "document.querySelector('#status').textContent.startsWith('Moved')")
    after = tree()
    check(page.inner_text("#status").startswith(f"Moved {count - 1} photos."), f"unexpected status {page.inner_text('#status')}")
    check(sum(name.startswith("Clutter/") for name in after) == count - 1 and kept_path in after, "wrong photos moved")
    check(sorted(after.values()) == sorted(before.values()), "moving changed a file")
    check(page.locator(".frame[aria-pressed=false]:not(.best)").count() == 1, "the photo that stays was not remembered")
    if unseen:
        # Nothing can open there, so the page has to say where the folder is.
        page.click("#open")
        until(page, "document.querySelector('#status').textContent.startsWith('Your file manager did not open')")
        check(Path(page.inner_text("#status").partition("here: ")[2]) == library / "Clutter", f"wrong folder: {page.inner_text('#status')}")
        complaints.remove("Failed to load resource: the server responded with a status of 500 (Internal Server Error) show")
    elif not windows:
        (base / "link").unlink()
        page.click("#open")
        check(link_from(process) == str(library / "Clutter"), "the button opened another folder")
    if pictures:
        page.screenshot(path=pictures / "moved.png")
    page.click("#undo")
    until(page, "document.querySelector('#status').textContent.startsWith('Put back')")
    check(tree() == before and not (library / "Clutter").exists(), "undo did not restore the folder")
    check(page.locator(".frame[aria-pressed]:not(.best)").count() == count, "suggestions did not return after undo")

    # A best version goes along only after a click on it.
    best = page.locator(".frame.best").first
    best_path = best.get_attribute("aria-label")
    best.click()
    page.locator("section button", has_text="Let all stay").last.click()
    page.locator("section button", has_text="Move all").last.click()
    check(page.locator(".frame.best[aria-pressed=true]").count() == 0, "Move all marked a best version")
    best.click()
    if pictures:
        best.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.screenshot(path=pictures / "best.png")
    expected = page.locator(".frame[aria-pressed=true]").count()
    page.click("#move")
    until(page, "document.querySelector('#status').textContent.startsWith('Moved')")
    check(page.inner_text("#status").startswith(f"Moved {expected} photos.") and f"Clutter/Copies/{best_path}" in tree() and best_path not in tree(), "the chosen best version did not move")
    page.click("#undo")
    until(page, "document.querySelector('#status').textContent.startsWith('Put back')")
    check(tree() == before, "undo did not restore a best version")
    page.reload()
    until(page, "document.querySelectorAll('.frame[aria-pressed]').length > 0")
    check(page.locator(".frame[aria-pressed=false]:not(.best)").get_attribute("aria-label") == kept_path, "the photo that stays was forgotten")
    page.locator("section button", has_text="Let all stay").last.click()
    page.locator("section button", has_text="Move all").last.click()
    check(page.locator(".frame[aria-pressed=false]:not(.best)").count() == 1, "the buttons for a whole section do not work")

    # The same after a restart, with undo on the command line.
    page.click("#move")
    until(page, "document.querySelector('#status').textContent.startsWith('Moved')")
    until(page, LOADED)
    page.click("#finish")
    until(page, "document.body.textContent.includes('You can close this tab')")
    check(process.wait(10) == 0, "Finish did not end the program well")
    check([entry["path"] for entry in json.loads(run("list", "--json", "--dropped").stdout)] == [kept_path], "the photo that stays is still suggested")
    run("scan")
    check(run("undo").returncode == 0 and tree() == before, "spleen undo did not restore the folder")
    check(len(json.loads(run("list", "--json").stdout)) == count - 1, "a scan before the undo made Spleen forget the photos in Clutter")
    check(run("undo").returncode == 1, "a second undo should have nothing to do")

    process, link = start()
    page.goto(link)
    until(page, "document.querySelectorAll('.frame[aria-pressed]').length > 0")
    check(page.locator(".frame[aria-pressed]:not(.best)").count() == count - 1 and page.inner_text("#hidden").startswith("1 photo not shown"), "the page does not say what was dropped before")
    if pictures:
        page.screenshot(path=pictures / "dropped.png")

    # The same page for a German browser, as narrow as a page gets. A move made in English is undone in German.
    german = browser.new_context(locale="de-DE", viewport={"width": 320, "height": 700}).new_page()
    german.goto(page.url)
    until(german, "document.querySelectorAll('.frame[aria-pressed]').length > 0")
    check(german.inner_text("#move") == f"{count - 1} Fotos nach Clutter verschieben" and german.inner_text("#hidden").startswith("1 Foto nicht"), "the page is not German")
    page.click("#move")
    until(page, "document.querySelector('#status').textContent.startsWith('Moved')")
    german.reload()
    until(german, "!document.querySelector('#undo').hidden")
    cut = "[...document.querySelectorAll('button')].filter(one => one.scrollWidth > one.clientWidth || one.getBoundingClientRect().right > innerWidth).map(one => one.textContent)"
    check(german.evaluate(cut) == [] and german.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"buttons are cut off: {german.evaluate(cut)}")
    if pictures:
        german.screenshot(path=pictures / "german.png")
    german.click("#undo")
    until(german, f"document.querySelector('#status').textContent === '{count - 1} Fotos zurückgelegt.'")
    check(tree() == before, "the undo in German did not restore the folder")
    if pictures:
        german.screenshot(path=pictures / "german undone.png")
    until(german, LOADED)
    german.context.close()

    until(page, LOADED)
    interrupt(process, signal.SIGINT)
    check(process.wait(10) == 0, "Ctrl-C did not end the program well")

    if windows:
        # A photo that another program has open stays, and doesn't keep the others from moving.
        process, link = start()
        with (library / "phone/Screenshot_0.png").open("rb"):
            sender = order_all(link, page)
            answer = json.loads(sender.stdout.read())
            check(answer == {"moved": count - 2, "left": [{"path": "phone/Screenshot_0.png", "why": "Refused"}], "unsure": []}, f"wrong answer about an open photo: {answer}")
        interrupt(process, signal.SIGINT)
        process.wait(10)
        check(run("undo").returncode == 0 and tree() == before, "undo did not restore the folder after an open photo")

        # Nothing leaves a folder that cannot be flushed, because this user may not add anything to it or another
        # program keeps it for itself.
        for protected in (on_windows.nothing_added, on_windows.held):
            process, link = start()
            with protected(library / "phone"):
                answer = json.loads(order_all(link, page).stdout.read())
            stay = {name for name in before if name.startswith("phone/")} - {kept_path}
            check({left["path"]: left["why"] for left in answer["left"]} == dict.fromkeys(stay, "Refused") and answer["moved"] == count - 1 - len(stay), f"wrong answer about a protected folder: {answer}, not offered: {kept_path}")
            check(stay | {kept_path} <= tree().keys(), "a photo left a protected folder")
            interrupt(process, signal.SIGINT)
            process.wait(10)
            check(run("undo").returncode == 0 and tree() == before, "undo did not restore the folder after a protected one")

        # Clutter that leads somewhere else is refused.
        (base / "elsewhere").mkdir()
        _winapi.CreateJunction(str(base / "elsewhere"), str(library / "Clutter"))
        process, link = start()
        answer = json.loads(order_all(link, page).stdout.read())
        check(answer["moved"] == 0 and len(answer["left"]) == count - 1, f"moved into a linked folder: {answer}")
        interrupt(process, signal.SIGINT)
        process.wait(10)
        (library / "Clutter").rmdir()
        check(tree() == before and not any((base / "elsewhere").iterdir()), "a linked Clutter folder changed something")

    # Ended at random moments, without a chance to clean up.
    # A longer batch makes that likely, so the scan's memory gets a line for each of many small files.
    memory, = state.glob("*/seen-2.jsonl")
    line = next(entry for entry in map(json.loads, memory.read_text("utf-8").splitlines()) if "Screenshot" in entry["path"])
    (library / "many").mkdir()
    with memory.open("a", encoding="utf-8", newline="\n") as file:
        for number in range(1500):
            name = library / f"many/Screenshot_{number}.png"
            name.write_text(f"file {number}")
            line |= {"path": name.relative_to(library).as_posix(), "inode": name.stat().st_ino, "bytes": name.stat().st_size, "modified_ns": name.stat().st_mtime_ns}
            line["facts"]["sha"] = str(number)
            file.write(json.dumps(line, separators=(",", ":")) + "\n")
    before, count = tree(), count - 1 + 1500
    halfway = closed = 0
    chance = random.Random(1)
    for attempt in range(40):
        # Every fourth time on Windows, somebody closes the window. Then Spleen may still finish the move.
        closes = unseen and attempt % 4 == 0
        process, link = start(closes)
        sender = order_all(link, page)
        while not (library / "Clutter").exists() and sender.poll() is None:
            time.sleep(0.001)
        time.sleep(chance.uniform(0, 0.25))
        if closes:
            on_windows.close_window(process)
            closed += 1
        else:
            process.kill()
        process.wait()
        sender.wait()
        found = tree()
        check({entry[0] for entry in found.values()} == {entry[0] for entry in before.values()}, f"attempt {attempt}: a file is missing")
        moved = sum(name.startswith("Clutter/") for name in found)
        halfway += 0 < moved < count
        check(len(found) == len(before), f"attempt {attempt}: a file has two names")
        # Every other time, the undo comes without a start in between.
        if attempt % 2:
            process, _ = start()
            interrupt(process, signal.SIGTERM)
            process.wait(10)
            check(tree() == found, f"attempt {attempt}: a restart moved something")
        if moved:
            check(run("undo").returncode == 0, f"attempt {attempt}: undo left something")
        check(tree() == before, f"attempt {attempt}: undo did not restore the folder")
    print(f"ended 40 times while moving, {closed} of them by closing the window, {halfway} halfway through a batch")
    check(halfway > 0, "never ended halfway, so this proved nothing")

    if windows:
        # A photo that went online-only after the scan is not read for the page. Marked by hand, it could be.
        process, link = start()
        shown = page.request.get(link).url
        data = page.request.get(f"{shown}data").json()
        picture = f"{shown}photo/{data['view']}/{data['offers'][0]['id']}"
        check(page.request.get(picture).status == 200, "the page does not show a photo")
        on_windows.mark(library / data["offers"][0]["path"], on_windows.OFFLINE)
        check(page.request.get(picture).status == 404, "the page read a photo that is marked as online-only")
        interrupt(process, signal.SIGINT)
        process.wait(10)
        on_windows.mark(library / data["offers"][0]["path"], on_windows.NORMAL)
        on_windows.mark(library / "phone/Screenshot_1.png", on_windows.NORMAL)

    # What Clutter is for: people delete what is in it, first some of it and later all.
    def move_all() -> None:
        process, link = start()
        order_all(link, page).stdout.read()
        interrupt(process, signal.SIGINT)
        process.wait(10)

    before = tree()
    move_all()
    moved = tree()
    deleted = {name: file for name, file in moved.items() if name.startswith("Clutter/Copies/")}
    rest = len(before.keys() - moved.keys()) - len(deleted)
    shutil.rmtree(library / "Clutter/Copies")
    check(run("scan").returncode == 0, "cannot scan after the copies were deleted")
    process, link = start()
    page.goto(link)
    until(page, f"document.querySelector('#undo').textContent === 'Undo: put {rest:,} photos back'")
    page.click("#undo")
    until(page, "document.querySelector('#status').textContent.startsWith('Put back')")
    check(page.inner_text("#status").startswith(f"Put back {rest:,} photos. No longer in Clutter: {len(deleted)} photos."), f"unexpected status {page.inner_text('#status')}")
    check(sorted(tree().values()) == sorted(file for name, file in before.items() if file not in deleted.values()), "undo did not bring back what was left")
    until(page, LOADED)
    interrupt(process, signal.SIGINT)
    process.wait(10)
    move_all()
    shutil.rmtree(library / "Clutter")
    undone = run("undo")
    check(undone.returncode == 0 and f"{rest} files are not in Clutter any more" in undone.stdout, f"unexpected answer to an undo without Clutter: {undone.stdout}")
    check(run("undo").returncode == 1 and run("scan").returncode == 0, "cannot go on after Clutter was deleted")

    if unseen:
        # A double-click, with everything beside the program and nothing set up. The dialog is Windows' own.
        program, chosen, empty = base / "Spleen für alle", base / "Fotos von Jörg & Änne", base / "leer"
        for folder in (program, chosen / deep.relative_to(library), empty):
            folder.mkdir(parents=True)
        shutil.copy(spleen, program / "spleen.exe")
        for number, photo in enumerate(photos[:4]):
            shutil.copy(photo, chosen / f"{number}{photo.suffix}")
            shutil.copy(photo, chosen / deep.relative_to(library) / f"{number} kopiert{photo.suffix}")
        whole = tree(chosen)

        def double_click() -> subprocess.Popen[bytes]:
            (base / "link").unlink(missing_ok=True)
            return subprocess.Popen([program / "spleen.exe"], env={**environment, "LOCALAPPDATA": str(base / "fresh")}, cwd=base / "bin", creationflags=subprocess.CREATE_NEW_CONSOLE)

        german = on_windows.speaks_german()
        first = double_click()
        on_windows.wait_for_text(first, "um Spleen zu beenden." if german else "close this window to end Spleen.")
        shutil.copy(cache / "kinds-1.spleen", program)
        for folder, answer in ((None, "Du hast keinen Ordner gewählt." if german else "No folder was chosen."), (empty, "In diesem Ordner ist alles aufgeräumt." if german else "There is nothing to tidy in this folder.")):
            on_windows.press_enter(first)
            on_windows.choose_folder(first, folder)
            on_windows.wait_for_text(first, answer)
        on_windows.press_enter(first)
        on_windows.choose_folder(first, chosen)
        page.goto(link_from(first))
        # A second one for the same folder meanwhile has its own page, and no photo moves twice.
        second = double_click()
        on_windows.choose_folder(second, chosen)
        other = browser.new_page(locale="en-US")
        other.goto(link_from(second))
        for shown in (page, other):
            until(shown, "document.querySelectorAll('.frame[aria-pressed=true]').length === 4")
        page.click("#move")
        until(page, "document.querySelector('#status').textContent.startsWith('Moved 4')")
        tidied = tree(chosen)
        other.click("#move")
        until(other, "document.querySelector('#status').textContent !== ''")
        print(f"the second page says: {other.inner_text('#status')}")
        check(tree(chosen) == tidied, "two pages for one folder moved a photo twice")
        page.click("#undo")
        until(page, "document.querySelector('#status').textContent.startsWith('Put back 4')")
        until(page, LOADED)
        page.click("#finish")
        check(first.wait(10) == 0, "Finish did not close the window")
        on_windows.close_window(second)
        second.wait(10)
        check(tree(chosen) == whole, "a double-click did not leave the folder as it was after undo")
    browser.close()

if windows:
    on_windows.stop_sync(library)
print("\n".join(faults + complaints) or "ok")
sys.exit(bool(faults or complaints))
