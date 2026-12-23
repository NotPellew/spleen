"""Embed photos with ONNX Runtime, or compare Spleen's vectors with that result. Developer tool."""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "onnxruntime", "pillow"]
# ///
import sys
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime
from PIL import Image

URL = "https://huggingface.co/Xenova/clip-vit-base-patch16/resolve/342fdf2f67aded64d138ff074745fb4a5d2bba5f/onnx/vision_model.onnx"
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
SIDE, WIDTH = 224, 512


def pixels(path: Path) -> np.ndarray:
    image = Image.open(path).convert("RGB")
    square = Image.new("RGB", (max(image.size),) * 2, (127, 127, 127))
    square.paste(image, ((square.width - image.width) // 2, (square.height - image.height) // 2))
    values = np.asarray(square.resize((SIDE, SIDE), Image.Resampling.BICUBIC), dtype=np.float32) / 255
    return ((values - MEAN) / STD).transpose(2, 0, 1)


def embed(cache: Path, images: Path) -> None:
    model = cache / "vision_model.onnx"
    if not model.exists():
        partial = model.with_suffix(".part")
        urllib.request.urlretrieve(URL, partial)
        partial.rename(model)
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 4
    session = onnxruntime.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    paths = sorted(images.iterdir())
    vectors = np.concatenate([session.run(["image_embeds"], {"pixel_values": pixels(path)[None]})[0] for path in paths])
    (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype("<f4").tofile(cache / "reference.f32")
    print(f"reference written for {len(paths)} photos")


def compare(cache: Path, produced: Path) -> None:
    expected = np.fromfile(cache / "reference.f32", "<f4").reshape(-1, WIDTH)
    actual = np.fromfile(produced, "<f4").reshape(-1, WIDTH)
    if expected.shape != actual.shape:
        raise SystemExit(f"expected {expected.shape}, got {actual.shape}")
    similarity = (expected * actual).sum(axis=1)
    print(f"{len(similarity)} photos, similarity min {similarity.min():.6f}, mean {similarity.mean():.6f}")
    if not similarity.min() >= 0.999:
        raise SystemExit("below 0.999")


command, cache = sys.argv[1], Path(sys.argv[2])
{"embed": embed, "compare": compare}[command](cache, Path(sys.argv[3]))
