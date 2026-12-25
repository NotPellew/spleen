"""Compares Spleen's small model with the big one it learned from, on folders of pictures of one kind each.
Usage: compare.py SPLEEN CACHE_DIR MODEL.spleen FOLDER...
Runs on the processor."""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "pillow", "safetensors", "torch==2.8.0"]
# ///
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from network import MEAN, SIDE, SPREAD, Teacher

spleen, cache, model, *folders = (Path(name).resolve() for name in sys.argv[1:])
teacher = Teacher(cache)


def pixels(path: Path) -> torch.Tensor:
    picture = Image.open(path).convert("RGB")
    square = Image.new("RGB", (max(picture.size),) * 2, (127, 127, 127))
    square.paste(picture, ((square.width - picture.width) // 2, (square.height - picture.height) // 2))
    values = np.asarray(square.resize((SIDE, SIDE), Image.Resampling.BICUBIC), dtype=np.float32) / 255
    return torch.from_numpy(((values - np.float32(MEAN)) / np.float32(SPREAD)).transpose(2, 0, 1))


print(f"{'':28} pictures   called screenshots: big, small   called papers: big, small")
for folder in folders:
    paths = sorted(folder.iterdir())
    lines = subprocess.run([spleen, "judge", model, *paths], check=True, stdout=subprocess.PIPE, text=True).stdout.splitlines()
    small = [json.loads(line) for line in lines]
    big = torch.cat([teacher(torch.stack([pixels(path) for path in paths[i:i + 64]]))[1] for i in range(0, len(paths), 64)])
    counts = [count for number, kind in ((1, "screenshot"), (2, "paper")) for count in (int((big[:, number] >= 0.6).sum()), sum(shares[kind] >= 0.6 for shares in small))]
    print(f"{folder.name:28} {len(paths):8}   {counts[0]:24} {counts[1]:6}   {counts[2]:19} {counts[3]:6}", flush=True)
