"""Scan a made-up library with Spleen and check the result, also against the same model in Python. Usage: check_scan.py SPLEEN CACHE_DIR"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "pillow", "pillow-heif"]
# ///
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pillow_heif
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = None
spleen, cache = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
windows = sys.platform == "win32"
work = tempfile.TemporaryDirectory(prefix="spleen-scan-", dir=None if windows else "/var/tmp")
base = Path(work.name)
sys.path.insert(0, str(Path(__file__).parent))
from reference import Reference, shrunk  # noqa: E402

if windows:
    import _winapi

    import on_windows

library = base / "library"
expected: dict[str, tuple[str, str | None]] = {}
font = ImageFont.load_default(40)


def difference_hash(grey: Image.Image) -> np.ndarray:
    small = np.asarray(grey.resize((17, 16), Image.Resampling.LANCZOS), dtype=np.int16)
    return (small[:, 1:] > small[:, :-1]).ravel()


def save(image: Image.Image, name: str, camera: bool = False, turn: int = 1, wanted: tuple[str, str | None] | None = None, **options) -> None:
    path = library / name
    path.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    if camera:
        exif[271] = "Test"
    if turn != 1:
        exif[274] = turn
    image.save(path, exif=exif, **options)
    if wanted:
        expected[name] = wanted


def scene(seed: int, size: tuple[int, int] = (1600, 1200)) -> Image.Image:
    chance = random.Random(seed)
    image = Image.new("RGB", size, tuple(chance.randrange(90, 220) for _ in range(3)))
    for _ in range(160):
        x, y, wide = chance.randrange(size[0]), chance.randrange(size[1]), chance.randrange(30, size[1] // 5)
        ImageDraw.Draw(image).ellipse((x, y, x + wide, y + wide), fill=tuple(chance.randrange(256) for _ in range(3)))
    return image


def page(lines: list[str], size: tuple[int, int]) -> Image.Image:
    image = Image.new("RGB", size, "white")
    for number, line in enumerate(lines):
        ImageDraw.Draw(image).text((60, 80 + 70 * number), line, fill="black", font=font)
    return image


invoice = ["INVOICE No. 1042", "Date: 3 March 2024", "Item        Qty   Price", "Paper        2    4.00", "Pens         5    7.50", "Total            11.50", "Thank you for your purchase"]
save(scene(0), "camera/a.jpg", camera=True, quality=92)
save(ImageEnhance.Brightness(scene(0)).enhance(1.1).resize((800, 600)), "WhatsApp/a small.jpg", wanted=("Copy", "camera/a.jpg"))
save(scene(1), "camera/b.JPG", camera=True)
(library / "backup").mkdir()
(library / "backup/b again.jpg").write_bytes((library / "camera/b.JPG").read_bytes())
expected["backup/b again.jpg"] = ("Copy", "camera/b.JPG")
for turn in range(1, 9):
    save(scene(10 + turn, (900, 640)), f"turned/{turn}.jpg", camera=True, turn=turn, quality=95)
    upright = ImageOps.exif_transpose(Image.open(library / f"turned/{turn}.jpg"))
    save(upright.resize((upright.width // 2, upright.height // 2)), f"turned/{turn} upright.webp", camera=True, quality=90, wanted=("Copy", f"turned/{turn}.jpg"))
save(scene(30).resize((8000, 6000)), "large/48 megapixels.jpg", camera=True, progressive=True)
# Larger than Blood's own library reads at all, or shrinks.
for number, (name, (size, options)) in enumerate({"108 megapixels.jpg": ((12000, 9000), {}), "108 in passes.jpg": ((12000, 9000), {"progressive": True}), "80 megapixels.png": ((10000, 8000), {"compress_level": 1}), "60 megapixels.webp": ((9000, 6700), {"method": 0})}.items()):
    smaller = scene(40 + number, (size[0] // 8, size[1] // 8))
    save(smaller.resize(size), f"large/{name}", camera=True, **options)
    save(smaller, f"WhatsApp/from {name}.jpg", wanted=("Copy", f"large/{name}"))
save(scene(31).convert("L"), "formats/grey.jpg")
half = scene(32).convert("RGBA")
half.putalpha(Image.linear_gradient("L").resize(half.size))
save(half, "formats/transparent.png")
save(scene(33).quantize(64), "formats/palette.png", camera=True)
save(scene(34).convert("CMYK"), "formats/cmyk.jpg", camera=True)
save(scene(35, (4032, 3024)), "iphone/IMG_1.HEIC", camera=True, quality=80)
save(scene(35, (4032, 3024)).resize((1600, 1200)), "WhatsApp/from an iPhone.jpg", wanted=("Copy", "iphone/IMG_1.HEIC"))
save(page(invoice[::-1], (1200, 1600)), "iphone/IMG_2.heic", camera=True, wanted=("Paper", None))
save(scene(36), "iphone/IMG_3.heif", camera=True)
save(scene(37), "iphone/a JPEG inside.heic", camera=True, format="JPEG")
save(page(["Settings", "Wi-Fi", "Bluetooth", "Battery 84%"], (1080, 2400)), "Screenshots/Screenshot_1.png", wanted=("Screenshot", None))
save(page(["Settings", "Wi-Fi off", "Bluetooth", "Battery 12%"], (1080, 2400)), "Bildschirmfoto 2.PNG", wanted=("Screenshot", None))
save(page(invoice, (1200, 1600)), "paper/invoice.jpg", camera=True, wanted=("Paper", None))
for name in ("formats/transparent.png", "camera/a.jpg", "turned/3 upright.webp"):
    with (library / name).open("ab") as file:
        file.write((library / "formats/palette.png").read_bytes()[5000:])
save(Image.new("RGB", (800, 600), "white"), "blank/1.jpg")
save(Image.new("RGB", (640, 480), "white"), "blank/2.jpg")
save(scene(0), "Clutter/Copies/moved before.jpg")
save(scene(0), ".hidden/a.jpg")
if windows:
    # Links to folders are the only ones that need no special rights.
    _winapi.CreateJunction(str(library / "camera"), str(library / "loop"))
    save(scene(0), "hidden.jpg")
    on_windows.mark(library / "hidden.jpg", on_windows.HIDDEN)
    # As in a OneDrive folder: two photos that are only online, and one that is on this PC too.
    (library / "synced").mkdir()
    on_windows.start_sync(library / "synced")
    for name in ("away 1.jpg", "away 2.png"):
        on_windows.leave_online(library / "synced" / name, 4_000_000)
    save(scene(0), "synced/here.jpg", camera=True, quality=92, wanted=("Copy", "camera/a.jpg"))
    on_windows.sync(library / "synced/here.jpg")
    long = "/".join(["a folder with quite a long name, as people make them"] * 5)
    save(scene(1), f"{long}/b.jpg", camera=True, wanted=("Copy", "camera/b.JPG"))
else:
    (library / "linked.jpg").symlink_to(library / "camera/a.jpg")
    (library / "loop").symlink_to(library)
(library / "later.AVIF").write_bytes(b"x")
(library / "notes.txt").write_text("not a photo")
broken = {"broken/text.jpg": b"not an image", "broken/empty.png": b"", "broken/cut.png": (library / "formats/palette.png").read_bytes()[:900], "broken/cut.heic": (library / "iphone/IMG_1.HEIC").read_bytes()[:90_000]}
for name, data in broken.items():
    (library / name).parent.mkdir(exist_ok=True)
    (library / name).write_bytes(data)
for photo in sorted((cache / "images").iterdir())[:30]:
    (library / "public").mkdir(exist_ok=True)
    (library / "public" / photo.name).write_bytes(photo.read_bytes())

data = base / "data/spleen"
data.mkdir(parents=True)
shutil.copy(cache / "kinds-1.spleen", data)
# On Windows, the model and the memory share a folder.
state = data if windows else base / "state/spleen"
environment = {**os.environ, "XDG_DATA_HOME": str(base / "data"), "XDG_STATE_HOME": str(base / "state")}
if windows:
    environment = {**os.environ, "LOCALAPPDATA": str(base / "data")}


def run(*arguments: str) -> str:
    # On Windows, the folder's name is written differently from time to time, which must not matter.
    folder = str(library).swapcase() if windows and arguments == ("list", "--json") else library
    return subprocess.run([spleen, *arguments, folder], env=environment, check=True, capture_output=True, encoding="utf-8").stdout


def is_away(path: Path) -> bool:
    return windows and bool(on_windows.attributes(path) & on_windows.ONLY_ONLINE)


def tree() -> dict[str, tuple[int, bytes]]:
    return {str(path): (path.lstat().st_mtime_ns, b"away" if is_away(path) else path.read_bytes()) for path in library.rglob("*") if "loop" not in path.parts and path.is_file()}


before = tree()
report = run("scan")
print(report)
faults = []
if tree() != before:
    faults.append("the scan changed the library")
if "0 of them new" not in run("scan"):
    faults.append("the second scan read files again")
for name in broken:
    if f"cannot read: {name}\n" not in report:
        faults.append(f"{name} not reported")
if "\n1 skipped: AVIF" not in report:
    faults.append("AVIF not reported")
if windows and "\n2 skipped: only in the cloud" not in report:
    faults.append("photos that are only online not reported")
memory, = state.glob("*/seen-3.jsonl")
seen = {entry["path"]: entry for entry in map(json.loads, memory.read_text("utf-8").splitlines())}
unexpected = {name for name in seen if name.startswith(("Clutter", ".hidden", "hidden", "loop", "linked", "synced/away"))}
if unexpected:
    faults.append(f"should not have looked at {unexpected}")
suggested = {entry["path"]: (entry["kind"], entry["copy_of"]) for entry in json.loads(run("list", "--json"))}
if {k: v for k, v in suggested.items() if not k.startswith("public")} != expected:
    faults.append(f"suggestions differ: {sorted(set(suggested.items()) ^ set(expected.items()))}")

# Dropping suggestions, and what list says about them.
def order(command: str, *photos: str) -> int:
    return subprocess.run([spleen, command, library, *photos], env=environment, capture_output=True).returncode


def listed(*flags: str) -> set[str]:
    return {entry["path"] for entry in json.loads(run("list", "--json", *flags))}


entries = {entry["path"]: entry for entry in json.loads(run("list", "--json"))}
reasons = {name: entries[name]["reason"] for name in ("backup/b again.jpg", "WhatsApp/a small.jpg", "Bildschirmfoto 2.PNG", "paper/invoice.jpg")}
if list(reasons.values()) != ["SameFile", "SamePicture", "Name", "Looks"]:
    faults.append(f"wrong reasons: {reasons}")
if not 60 <= entries["paper/invoice.jpg"]["score"] <= 100 or entries["backup/b again.jpg"]["score"] is not None:
    faults.append("wrong scores")
if order("drop", "paper/invoice.jpg", "camera/a.jpg") != 1 or listed() != set(entries):
    faults.append("dropped something although one name was wrong")
if order("drop", "paper/invoice.jpg", "backup/b again.jpg") or order("drop", "paper/invoice.jpg"):
    faults.append("could not drop")
if listed("--dropped") != {"paper/invoice.jpg", "backup/b again.jpg"} or listed() != set(entries) - listed("--dropped"):
    faults.append("list does not follow drop")
if json.loads(run("scan", "--json"))["dropped"] != 2:
    faults.append("scan does not count what was dropped")
if order("undrop", "paper/invoice.jpg", "backup/b again.jpg") or listed() != set(entries) or listed("--dropped"):
    faults.append("undrop did not restore the suggestions")
for wrong in (["drop"], ["approve"], ["scan", "--dropped"], ["list", "--yes"], ["review", "photo.jpg"], ["undo", "photo.jpg"]):
    if subprocess.run([spleen, wrong[0], library, *wrong[1:]], env=environment, capture_output=True).returncode != 2:
        faults.append(f"{wrong} should be refused as wrong usage")

# Two of a file's versions leave: the one that stayed for a copy, and one that is edited.
(library / "camera/b.JPG").rename(base / "elsewhere.jpg")
(library / "paper/invoice.jpg").write_bytes((library / "camera/a.jpg").read_bytes())
gone = {entry["path"] for entry in json.loads(run("list", "--json"))}
if gone & {"backup/b again.jpg", "paper/invoice.jpg"}:
    faults.append("still suggests a file whose better version is gone, or that changed")
if "1 of them new" not in run("scan") or json.loads(run("list", "--json")) == []:
    faults.append("did not notice the changed file")
(base / "elsewhere.jpg").rename(library / "camera/b.JPG")
(library / "paper/invoice.jpg").write_bytes(before[str(library / "paper/invoice.jpg")][1])

# A scan that is killed goes on where it stopped, also after a half-written line.
memory.unlink()
with subprocess.Popen([spleen, "scan", library], env=environment, stdout=subprocess.DEVNULL) as killed:
    while not memory.exists() or memory.read_bytes().count(b"\n") < 10:
        time.sleep(0.01)
    killed.kill()
done = memory.read_bytes().count(b'"facts":{')
with memory.open("ab") as file:
    file.write(b'{"path":"camera/a.jpg","ino')
if f" {len(seen) - len(broken) - done} of them new" not in run("scan"):
    faults.append(f"did not go on after {done} photos")
if {entry["path"]: (entry["kind"], entry["copy_of"]) for entry in json.loads(run("list", "--json"))} != suggested:
    faults.append("suggestions differ after an interrupted scan")

# Huge files don't fill the memory: what can't be a photo is not read, and pictures that are large when decoded take turns.
if not windows:
    heavy = base / "heavy"
    heavy.mkdir()
    for name in ("0.png", "0.webp"):
        Image.new("RGB", (7700, 7700), "teal").save(heavy / name)
    for number in range(1, 8):
        for kind in ("png", "webp"):
            (heavy / f"{number}.{kind}").hardlink_to(heavy / f"0.{kind}")
        with (heavy / f"{number}.jpg").open("wb") as file:
            file.truncate(2_000_000_000)
    lone = subprocess.Popen([sys.executable, "-c", "import resource, subprocess, sys; subprocess.run(sys.argv[1:], check=True); print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)", spleen, "scan", heavy], env=environment, stdout=subprocess.PIPE, text=True)
    report = lone.communicate()[0].splitlines()
    most = int(report[-1]) // 1024
    if [line for line in report if line.startswith("cannot read: ") and not line.endswith(".jpg")]:
        faults.append("could not read a large picture")
    print(f"at most {most} MB for 7 files with 2 GB and 16 pictures with 59 megapixels")
    if most > 800:
        faults.append(f"took {most} MB for huge files")
    shutil.rmtree(heavy)

model = Reference(cache / "kinds-1.spleen")
worst_bits, worst_share = (0, ""), (0.0, "")
for name, entry in seen.items():
    if entry["facts"] is None:
        continue
    raw, facts = (library / name).read_bytes(), entry["facts"]
    if hashlib.sha256(raw).hexdigest() != facts["sha"]:
        faults.append(f"{name}: wrong SHA-256")
    if suggested.get(name) == ("Screenshot", None) and entries[name]["reason"] == "Name":
        continue
    with Image.open(library / name) as opened:
        camera, size, turn = bool(opened.getexif().get(271)), opened.size, opened.getexif().get(274, 1)
        eighths = 8
        while eighths > 1 and max(size) * (eighths // 2) // 8 >= 448:
            eighths //= 2
        opened.draft(None, tuple(n * eighths // 8 for n in size))
        small = shrunk(opened.convert("RGB"))
    small.getexif()[274] = turn
    upright = ImageOps.exif_transpose(small)
    mask = (1 << 64) - 1
    number = sum(1 << i for i, bit in enumerate(difference_hash(upright.convert("L"))) if bit)
    distance = sum(((number >> 64 * i & mask) ^ facts["print"][part]).bit_count() for i, part in enumerate("abcd"))
    shares = model.shares(upright)
    gap = max(abs(share - facts["shares"][kind]) for kind, share in shares.items())
    worst_bits, worst_share = max(worst_bits, (distance, name)), max(worst_share, (gap, name))
    if (camera, size[0] * size[1]) != (facts["camera"], facts["area"]):
        faults.append(f"{name}: wrong basic facts")
print(f"compared {len(seen) - len(broken)} photos; largest difference in print {worst_bits}, in share {worst_share}")
if worst_bits[0] > 12 or worst_share[0] > 0.05:
    faults.append("too far from the reference")
if windows:
    if not all(is_away(library / "synced" / name) for name in ("away 1.jpg", "away 2.png")):
        faults.append("a photo that is only online was downloaded")
    on_windows.stop_sync(library / "synced")
    (library / "loop").rmdir()
print("\n".join(faults) or "ok")
sys.exit(bool(faults))
