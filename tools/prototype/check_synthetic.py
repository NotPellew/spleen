import json
import os
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SCRATCH, ARTIFACTS = Path(os.environ["DEV_JOB_SCRATCH"]), Path(os.environ["DEV_JOB_ARTIFACTS"])
PHOTOS = SCRATCH / "photos"
PHOTOS.mkdir(mode=0o700, exist_ok=True)
FONT = ImageFont.truetype("/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf", 40)
manifest, expected = [], {}


def scene(seed: int) -> Image.Image:
    chance = random.Random(seed)
    image = Image.new("RGB", (1600, 1200), tuple(chance.randrange(90, 220) for _ in range(3)))
    draw = ImageDraw.Draw(image)
    for _ in range(160):
        x, y, size = chance.randrange(1600), chance.randrange(1200), chance.randrange(30, 260)
        draw.ellipse((x, y, x + size, y + size), fill=tuple(chance.randrange(256) for _ in range(3)))
    return image


def add(image: Image.Image, epoch: int, reason: str | None, suffix: str = ".jpg", named: bool = False, camera: bool = True) -> None:
    identifier = f"{len(manifest) + 1:04d}"
    exif = Image.Exif()
    if camera:
        exif[271] = "Test"
    image.save(PHOTOS / f"{identifier}{suffix}", exif=exif)
    manifest.append({"id": identifier, "file": f"{identifier}{suffix}", "fileid": len(manifest), "epoch": epoch, "source": "run", "named_screenshot": named})
    expected[identifier] = reason


def page(lines: list[str], size: tuple[int, int]) -> Image.Image:
    image = Image.new("RGB", size, "white")
    for number, line in enumerate(lines):
        ImageDraw.Draw(image).text((60, 80 + 70 * number), line, fill="black", font=FONT)
    return image


for number in range(6):
    add(scene(number), number * 100_000, None)
add(ImageEnhance.Brightness(scene(0)).enhance(1.1).resize((800, 600)), 900_000_000, "duplicate")
add(scene(1), 800_000_000, "duplicate")
add(scene(7).filter(ImageFilter.GaussianBlur(14)), 700_000_000, "blurry")
add(page(["Settings", "Wi-Fi", "Bluetooth", "Battery 84%"], (1080, 2400)), 600_000_000, "screenshot", ".png", named=True, camera=False)
add(page(["INVOICE No. 1042", "Date: 3 March 2024", "Item        Qty   Price", "Paper        2    4.00", "Pens         5    7.50", "Total            11.50", "Thank you for your purchase"], (1200, 1600)), 500_000_000, "document")
(PHOTOS / "0012.jpg").write_bytes(b"not an image")
manifest.append({"id": "0012", "file": "0012.jpg", "fileid": 12, "epoch": 0, "source": "run", "named_screenshot": False})
(SCRATCH / "manifest.json").write_text(json.dumps(manifest))
subprocess.run([sys.executable, str(Path(__file__).parent / "analyse.py")], check=True)
found = json.loads((ARTIFACTS / "suggestions.json").read_text())
wrong = {identifier: (reason, found[identifier]["reason"], round(found[identifier]["sharpness"], 1), found[identifier]["kinds"]) for identifier, reason in expected.items() if found[identifier]["reason"] != reason}
print("wrong", wrong)
sys.exit(bool(wrong) or "0012" in found)
