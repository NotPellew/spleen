"""Scan, move and undo in a real browser, and end Spleen halfway through moves. Usage: check_review.py SPLEEN CACHE_DIR [PICTURE_DIR]"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["pillow", "playwright"]
# ///
import json
import os
import random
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
work = tempfile.TemporaryDirectory(prefix="spleen-review-", dir="/var/tmp")
base = Path(work.name)
library = base / "library"
(base / "bin").mkdir()
opener = base / "bin/xdg-open"
opener.write_text(f'#!/bin/sh\nprintf %s "$1" > {base}/link.part && mv {base}/link.part {base}/link\n')
opener.chmod(0o755)
(base / "data/spleen").mkdir(parents=True)
(base / "data/spleen/kinds-1.spleen").symlink_to(cache / "kinds-1.spleen")
environment = {**os.environ, "PATH": f"{base}/bin:{os.environ['PATH']}", "XDG_DATA_HOME": str(base / "data"), "XDG_STATE_HOME": str(base / "state")}
faults: list[str] = []


# Pictures that are still on their way when Spleen ends would count as faults.
LOADED = "[...document.images].every(image => !image.src || image.complete)"


def check(holds: bool, what: str) -> None:
    if not holds:
        faults.append(what)


def run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([spleen, *arguments, library], env=environment, capture_output=True, text=True)


def tree() -> dict[str, tuple[int, int, bytes]]:
    """What undo has to restore: every name with its file's identity, time and contents."""
    return {str(path.relative_to(library)): (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes()) for path in library.rglob("*") if path.is_file()}


def start() -> tuple[subprocess.Popen[bytes], str]:
    (base / "link").unlink(missing_ok=True)
    process = subprocess.Popen([spleen, "review", library], env=environment)
    while not (base / "link").exists():
        assert process.poll() is None, "review ended early"
        time.sleep(0.02)
    return process, (base / "link").read_text()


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
        (library / "backup" / f"{photo.stem} <b>&'\"ü 1{photo.suffix}").write_bytes(photo.read_bytes())
(library / "backup/a third version.jpg").write_bytes(photos[0].read_bytes())
for number, photo in enumerate(photos[30:42]):
    (library / "phone").mkdir(exist_ok=True)
    Image.open(photo).convert("RGB").resize((540, 1200)).save(library / f"phone/Screenshot_{number}.png")
check(run("review").returncode == 1, "review of an unscanned folder should fail")
print(run("scan").stdout)
before = tree()
count = len(json.loads(run("list", "--json").stdout))

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 900})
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
    until(page, LOADED)
    process.send_signal(signal.SIGINT)
    check(process.wait(10) == 0, "Ctrl-C did not end the program well")

    # Ended at random moments, without a chance to clean up.
    # A longer batch makes that likely, so the scan's memory gets a line for each of many small files.
    memory, = (base / "state/spleen").glob("*/seen-2.jsonl")
    line = next(entry for entry in map(json.loads, memory.read_text().splitlines()) if "Screenshot" in entry["path"])
    (library / "many").mkdir()
    with memory.open("a") as file:
        for number in range(1500):
            name = library / f"many/Screenshot_{number}.png"
            name.write_text(f"file {number}")
            line |= {"path": str(name.relative_to(library)), "inode": name.stat().st_ino, "bytes": name.stat().st_size, "modified_ns": name.stat().st_mtime_ns}
            line["facts"]["sha"] = str(number)
            file.write(json.dumps(line, separators=(",", ":")) + "\n")
    before, count = tree(), count - 1 + 1500
    halfway = 0
    chance = random.Random(1)
    for attempt in range(40):
        process, link = start()
        shown = page.request.get(link).url
        data = page.request.get(f"{shown}data").json()
        order = json.dumps({"view": data["view"], "photos": [offer["id"] for offer in data["offers"]]})
        address, secret = shown.split("/")[2], shown.split("/")[3]
        sender = subprocess.Popen(["curl", "-s", "-o", "/dev/null", "-d", "@-", f"http://{address}/{secret}/move"], stdin=subprocess.PIPE, text=True)
        sender.stdin.write(order)
        sender.stdin.close()
        while not (library / "Clutter").exists() and sender.poll() is None:
            time.sleep(0.001)
        time.sleep(chance.uniform(0, 0.25))
        process.send_signal(signal.SIGKILL)
        process.wait()
        sender.wait()
        found = tree()
        check({entry[0] for entry in found.values()} == {entry[0] for entry in before.values()}, f"attempt {attempt}: a file is missing")
        moved = sum(name.startswith("Clutter/") for name in found)
        halfway += 0 < moved < count or len(found) > len(before)
        process, _ = start()
        process.send_signal(signal.SIGTERM)
        process.wait(10)
        recovered = sum(name.startswith("Clutter/") for name in tree())
        check(recovered in (0, count) and len(tree()) == len(before), f"attempt {attempt}: left half done")
        if recovered:
            run("undo")
        check(tree() == before, f"attempt {attempt}: undo did not restore the folder")
    print(f"ended 40 times while moving, {halfway} of them halfway through a batch")
    check(halfway > 0, "never ended halfway, so this proved nothing")
    browser.close()

print("\n".join(faults + complaints) or "ok")
sys.exit(bool(faults or complaints))
