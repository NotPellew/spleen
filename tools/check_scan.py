"""Scan a made-up library with Spleen and compare it with the Python prototype. Usage: check_scan.py SPLEEN CACHE_DIR"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "onnxruntime", "pillow", "pillow-heif", "tokenizers<1"]
# ///
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

spleen, cache = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
work = tempfile.TemporaryDirectory(prefix="spleen-scan-", dir="/var/tmp")
base = Path(work.name)
os.environ["DEV_JOB_SCRATCH"], os.environ["DEV_JOB_ARTIFACTS"] = str(cache), str(base)
sys.path.insert(0, str(Path(__file__).parent / "prototype"))
from analyse import PROMPTS, difference_hash  # noqa: E402
from model import ImageModel, pixels, text_vectors  # noqa: E402

library = base / "library"
expected: dict[str, tuple[str, str | None]] = {}
font = ImageFont.load_default(40)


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
save(scene(31).convert("L"), "formats/grey.jpg")
half = scene(32).convert("RGBA")
half.putalpha(Image.linear_gradient("L").resize(half.size))
save(half, "formats/transparent.png")
save(scene(33).quantize(64), "formats/palette.png", camera=True)
save(scene(34).convert("CMYK"), "formats/cmyk.jpg", camera=True)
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
(library / "linked.jpg").symlink_to(library / "camera/a.jpg")
(library / "loop").symlink_to(library)
(library / "later.HEIC").write_bytes(b"x")
(library / "notes.txt").write_text("not a photo")
broken = {"broken/text.jpg": b"not an image", "broken/empty.png": b"", "broken/cut.png": (library / "formats/palette.png").read_bytes()[:900]}
for name, data in broken.items():
    (library / name).parent.mkdir(exist_ok=True)
    (library / name).write_bytes(data)
for photo in sorted((cache / "images").iterdir())[:30]:
    (library / "public").mkdir(exist_ok=True)
    (library / "public" / photo.name).write_bytes(photo.read_bytes())

data = base / "data/spleen"
data.mkdir(parents=True)
(data / "clip-vit-b16.spleen").symlink_to(cache / "clip-vit-b16.spleen")
environment = {**os.environ, "XDG_DATA_HOME": str(base / "data"), "XDG_STATE_HOME": str(base / "state")}


def run(*arguments: str) -> str:
    return subprocess.run([spleen, *arguments, library], env=environment, check=True, capture_output=True, text=True).stdout


def tree() -> dict[str, tuple[int, bytes]]:
    return {str(path): (path.lstat().st_mtime_ns, path.read_bytes()) for path in library.rglob("*") if path.is_file() and "loop" not in path.parts}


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
if "\n1 skipped: HEIC" not in report:
    faults.append("HEIC not reported")
memory, = (base / "state/spleen").glob("*/seen-1.jsonl")
seen = {entry["path"]: entry for entry in map(json.loads, memory.read_text().splitlines())}
unexpected = {name for name in seen if name.startswith(("Clutter", ".hidden", "loop", "linked"))}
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

images, names = ImageModel(), [kind for kind, prompts in PROMPTS.items() for _ in prompts]
texts = text_vectors([prompt for prompts in PROMPTS.values() for prompt in prompts])
worst_bits, worst_share = (0, ""), (0.0, "")
for name, entry in seen.items():
    if entry["facts"] is None:
        continue
    raw = (library / name).read_bytes()
    with Image.open(library / name) as opened:
        camera, size = bool(opened.getexif().get(271)), opened.size
        opened.draft("RGB", (2048, 2048))
        image = ImageOps.exif_transpose(opened).convert("RGB")
    image.thumbnail((2048, 2048))
    facts, mask = entry["facts"], (1 << 64) - 1
    bits = difference_hash(image.convert("L"))
    number = sum(1 << i for i, bit in enumerate(bits) if bit)
    distance = sum(((number >> 64 * i & mask) ^ facts["print"][part]).bit_count() for i, part in enumerate("abcd"))
    scores = np.exp(100 * images.vectors([pixels(image)])[0] @ texts.T)
    shares = {kind: float(sum(v for v, n in zip(scores, names) if n == kind) / scores.sum()) for kind in PROMPTS}
    gap = max(abs(shares[mine] - facts["shares"][theirs]) for mine, theirs in {"photo": "photo", "screenshot": "screenshot", "document": "paper", "meme": "meme"}.items())
    worst_bits, worst_share = max(worst_bits, (distance, name)), max(worst_share, (gap, name))
    if (hashlib.sha256(raw).hexdigest(), camera, size[0] * size[1]) != (facts["sha"], facts["camera"], facts["area"]):
        faults.append(f"{name}: wrong basic facts")
print(f"compared {len(seen) - len(broken)} photos; largest difference in print {worst_bits}, in share {worst_share}")
if worst_bits[0] > 12 or worst_share[0] > 0.05:
    faults.append("too far from the prototype")
print("\n".join(faults) or "ok")
sys.exit(bool(faults))
