"""Collects about 135,000 pictures of known kinds for train.py. Usage: pictures.py CACHE_DIR
Downloads about 18 GB and keeps 3 GB. All are freely licensed, see COLLECTIONS and OPEN_IMAGES.
"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["huggingface-hub", "numpy", "pillow", "pyarrow"]
# ///
import io
import os
import random
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pyarrow.parquet as parquet
from huggingface_hub import snapshot_download
from PIL import Image, ImageOps

import made_up

LONG_SIDE = 256
PHOTO, SCREENSHOT, PAPER, MEME, UNKNOWN = 0, 1, 2, 3, -1
# Open Images V4, validation part: photos from Flickr, each listed there under CC BY 2.0. This list names the authors:
# https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv
OPEN_IMAGES = "https://open-images-dataset.s3.amazonaws.com/tar/validation.tar.gz"
PHOTOS = 16_000
# Collections on Hugging Face: the files, their kind, a short name for the report. By their own pages, all are under
# CC BY 4.0, Apache 2.0, MIT or CDLA-Permissive 1.0. Only this copy of TextVQA doesn't say; facebook/textvqa says CC BY 4.0.
COLLECTIONS = [
    ("rootsautomation/RICO-Screen2Words", "data/train-*", SCREENSHOT, "rico"),
    ("rootsautomation/RICO-Screen2Words", "data/test-*", SCREENSHOT, "ricotest"),
    ("HuggingFaceM4/WebSight", "data/train-00000-of-00071-*", SCREENSHOT, "web"),
    ("ronantakizawa/webui", "data/train-0000[0-4]-*", SCREENSHOT, "web"),
    ("Zexanima/website_screenshots_image_dataset", "data/*", SCREENSHOT, "web"),
    ("lmoroney/uiscreenshots", "data/train-*", SCREENSHOT, "web"),
    ("naver-clova-ix/cord-v2", "data/[tv][ra]*", PAPER, "cord"),
    ("naver-clova-ix/cord-v2", "data/test-*", PAPER, "cordtest"),
    ("docling-project/DocLayNet-v1.2", "data/validation-0000[0-3]-*", PAPER, "pages"),
    ("creative-graphic-design/PubLayNet", "data/test-0000[01]-*", PAPER, "pages"),
    ("lmms-lab/textvqa", "data/validation-*", UNKNOWN, "textvqa"),
    ("Francisco-Cruz/InvoicesReceiptsPT", "*", PAPER, "invoices"),
    ("Voxel51/scanned_receipts", "*", PAPER, "receipts"),
    ("HumynLabs/Korean_Receipts_Dataset", "*", PAPER, "receipts"),
    ("Divya52/indian-gst-invoices", "*", PAPER, "invoices"),
    ("NoTeS-Bank/ICDAR_2025_Handwritten_Notes_Understanding_Challenge", "*", PAPER, "notes"),
]
MADE = {
    "screen": (14_000, SCREENSHOT),
    "desktop": (9_000, SCREENSHOT),
    "home": (4_000, SCREENSHOT),
    "story": (3_000, SCREENSHOT),
    "meme": (7_000, MEME),
    "sheet": (9_000, PAPER),
    "scan": (6_000, PAPER),
    "drawing": (3_000, PHOTO),
}
Found = tuple[bytes, tuple[int, int], int, str]


def small(picture: Image.Image) -> tuple[bytes, tuple[int, int]]:
    upright = ImageOps.exif_transpose(picture).convert("RGB")
    scale = LONG_SIDE / max(upright.size)
    shrunk = upright.resize(tuple(max(1, round(n * scale)) for n in upright.size), Image.Resampling.BICUBIC, reducing_gap=3)
    out = io.BytesIO()
    shrunk.save(out, "JPEG", quality=93, subsampling=0)
    return out.getvalue(), (shrunk.height, shrunk.width)


def readable(files: Iterable[Path | io.BytesIO]) -> Iterator[Image.Image]:
    for file in files:
        try:
            picture = Image.open(file)
            picture.load()
        except (OSError, Image.DecompressionBombError) as error:
            print("left out:", error, flush=True)
            continue
        yield picture


def pictures(source: tuple) -> Iterator[Image.Image]:
    match source:
        case "made", name, seed:
            r = random.Random(seed)
            yield from (made_up.KINDS[name](r) for _ in range(100))
        case "zip", archive, names:
            with zipfile.ZipFile(archive) as opened:
                yield from readable(io.BytesIO(opened.read(name)) for name in names)
        case "rows", file, group:
            rows = parquet.ParquetFile(file).read_row_group(group, columns=["image"]).column(0)
            yield from readable(io.BytesIO(row.as_py()["bytes"]) for row in rows)
        case "files", files:
            yield from readable(files)


def collect(job: tuple[tuple, int, str]) -> list[Found]:
    source, kind, name = job
    r = random.Random(str(source))
    return [(*small(made_up.scanned(r, picture) if name == "pages" else picture), kind, name) for picture in pictures(source)]


def in_parts(everything: list, size: int) -> list[list]:
    return [everything[i:i + size] for i in range(0, len(everything), size)]


def main() -> None:
    cache = Path(sys.argv[1])
    with tempfile.TemporaryDirectory(prefix="spleen-pictures-", dir="/var/tmp") as folder:
        photos = Path(folder) / "photos.zip"
        names: list[str] = []
        with urllib.request.urlopen(OPEN_IMAGES) as answer, tarfile.open(fileobj=answer, mode="r|gz") as archive, zipfile.ZipFile(photos, "w") as kept:
            for member in archive:
                if member.name.endswith(".jpg"):
                    names.append(Path(member.name).name)
                    kept.writestr(names[-1], archive.extractfile(member).read())
                if len(names) == PHOTOS:
                    break
        jobs: list[tuple[tuple, int, str]] = [(("zip", photos, part), PHOTO, "photos") for part in in_parts(names, 250)]
        for number, (repository, pattern, kind, name) in enumerate(COLLECTIONS):
            files = Path(snapshot_download(repository, repo_type="dataset", allow_patterns=pattern, local_dir=Path(folder) / str(number)))
            tables = sorted(files.rglob("*.parquet"))
            jobs += [(("rows", table, group), kind, name) for table in tables for group in range(parquet.ParquetFile(table).num_row_groups)]
            loose = sorted(file for file in files.rglob("*") if file.suffix.lower() in (".jpg", ".jpeg", ".png"))
            jobs += [(("files", part), kind, name) for part in in_parts(loose, 100)]
        jobs += [(("made", name, f"{name} {i}"), kind, name) for name, (count, kind) in MADE.items() for i in range(count // 100)]
        random.Random(0).shuffle(jobs)
        found: list[tuple[tuple[int, int], int, str]] = []
        starts = [0]
        with open(cache / "pictures.bin", "wb") as packed, Pool(os.cpu_count() // 2, made_up.use_photos, (photos,), maxtasksperchild=40) as workers:
            for part in workers.imap_unordered(collect, jobs):
                for data, size, kind, name in part:
                    packed.write(data)
                    starts.append(starts[-1] + len(data))
                    found.append((size, kind, name))
    sizes, kinds, groups = zip(*found)
    np.savez(cache / "pictures.npz", sizes=np.array(sizes), kinds=np.array(kinds), groups=np.array(groups), starts=np.array(starts))
    print(len(found), "pictures", dict(Counter(groups)))


if __name__ == "__main__":
    main()
