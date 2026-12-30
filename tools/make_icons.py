# /// script
# dependencies = ["pillow"]
# ///
"""Turn docs/icon.svg and docs/icon-one-colour.svg into the icons of the Android app and of spleen.exe (tools/windows_icon.py puts it in). Usage: uv run --script tools/make_icons.py

Needs Google Chrome. Run it after changing one of the two drawings, and commit what it writes.
"""
import io
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

repo = Path(__file__).resolve().parent.parent
chrome = shutil.which("google-chrome") or shutil.which("chromium") or "chrome"


def draw(svg: str, size: int) -> Image.Image:
    """The drawing on a transparent background, drawn larger and scaled down."""
    with tempfile.TemporaryDirectory(prefix="spleen-icon-", dir="/var/tmp") as folder:
        page, shot = Path(folder) / "page.html", Path(folder) / "shot.png"
        page.write_text(f"<style>body{{margin:0}}svg{{display:block;width:1536px;height:1536px}}</style>{svg}")
        # A window's lower edge can stay blank, so it is taller than the drawing.
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000", f"--user-data-dir={folder}/profile",
                        "--window-size=1536,1700", f"--screenshot={shot}", page.as_uri()], check=True, capture_output=True)
        return Image.open(shot).convert("RGBA").crop((0, 0, 1536, 1536)).resize((size, size), Image.Resampling.LANCZOS)


def for_android(svg: str) -> str:
    """Android shows the middle 72 of 108 parts and moves the rest into view, so the drawing gets a margin."""
    return svg.replace('viewBox="0 0 800 800"', 'viewBox="-200 -200 1200 1200"')


drawing = (repo / "docs/icon.svg").read_text()
one_colour = (repo / "docs/icon-one-colour.svg").read_text()
spleen_only, found = re.subn(r'<rect [^>]*fill="url\(#bg\)"\s*/>', "", drawing)
assert found == 1, "docs/icon.svg needs one background"

folder = repo / "android/res/mipmap-xxxhdpi"
folder.mkdir(exist_ok=True)
draw(for_android(spleen_only), 432).save(folder / "spleen.webp", quality=92, method=6)
draw(for_android(one_colour), 432).save(folder / "one_colour.webp", lossless=True, method=6)

# Windows shows an icon as it is, so this one brings its own round corners.
large = draw(drawing, 1024)
corners = Image.new("L", large.size)
ImageDraw.Draw(corners).rounded_rectangle((0, 0, 1023, 1023), 225, fill=255)
large.putalpha(corners)
images = []
for size in (16, 20, 24, 32, 40, 48, 64, 256):
    png = io.BytesIO()
    large.resize((size, size), Image.Resampling.LANCZOS).save(png, "PNG", optimize=True)
    images.append((size, png.getvalue()))

count = len(images)
places, offset = [], 6 + 16 * count
for _, png in images:
    places.append(offset)
    offset += len(png)
heads = [struct.pack("<BBBBHHI", size % 256, size % 256, 0, 0, 1, 32, len(png)) for size, png in images]
(repo / "docs/icon.ico").write_bytes(
    struct.pack("<HHH", 0, 1, count) + b"".join(head + struct.pack("<I", place) for head, place in zip(heads, places)) + b"".join(png for _, png in images))
print({size: len(png) for size, png in images})
