"""Pack the downloads for a release. Usage: package.py LINUX_PROGRAM WINDOWS_PROGRAM APK MODEL OUTPUT_FOLDER"""
import hashlib
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
linux, windows, app, model, output = map(Path, sys.argv[1:])
output.mkdir(parents=True)
shared = [(model, "kinds-1.spleen"), (repo / "LICENSE", "LICENSE.txt"), (repo / "docs/NOTICES.txt", "NOTICES.txt")]


def plain(entry: tarfile.TarInfo) -> tarfile.TarInfo:
    """Without the name and the numbers of whoever packs it."""
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = ""
    entry.mode = 0o755 if entry.name == "spleen/spleen" else 0o644
    return entry


with tarfile.open(output / "spleen-linux.tar.gz", "w:gz") as pack:
    for path, name in [(linux, "spleen"), *shared]:
        pack.add(path, f"spleen/{name}", filter=plain)
with zipfile.ZipFile(output / "spleen-windows.zip", "w", zipfile.ZIP_DEFLATED) as pack:
    for path, name in [(windows, "spleen.exe"), *shared]:
        pack.write(path, f"spleen/{name}")
shutil.copyfile(app, output / "spleen-android.apk")
shutil.copyfile(model, output / "kinds-1.spleen")
files = sorted(output.iterdir())
(output / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files))
