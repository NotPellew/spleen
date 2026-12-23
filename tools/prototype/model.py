import os
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime
from PIL import Image
from tokenizers import Tokenizer

REVISION = "342fdf2f67aded64d138ff074745fb4a5d2bba5f"
BASE = f"https://huggingface.co/Xenova/clip-vit-base-patch16/resolve/{REVISION}"
CACHE = Path(os.environ["DEV_JOB_SCRATCH"]) / "model"
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
SIDE = 224


def fetched(name: str) -> str:
    target = CACHE / Path(name).name
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        urllib.request.urlretrieve(f"{BASE}/{name}", partial)
        partial.rename(target)
    return str(target)


def session(name: str) -> onnxruntime.InferenceSession:
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 4
    return onnxruntime.InferenceSession(fetched(name), options, providers=["CPUExecutionProvider"])


def unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def pixels(image: Image.Image) -> np.ndarray:
    padded = Image.new("RGB", (max(image.size),) * 2, (127, 127, 127))
    padded.paste(image, ((padded.width - image.width) // 2, (padded.height - image.height) // 2))
    values = np.asarray(padded.resize((SIDE, SIDE), Image.Resampling.BICUBIC), dtype=np.float32) / 255
    return ((values - MEAN) / STD).transpose(2, 0, 1)


def text_vectors(texts: list[str]) -> np.ndarray:
    tokenizer = Tokenizer.from_file(fetched("tokenizer.json"))
    encoder = session("onnx/text_model.onnx")
    rows = [encoder.run(["text_embeds"], {"input_ids": np.array([tokenizer.encode(text).ids], dtype=np.int64)})[0][0] for text in texts]
    return unit(np.stack(rows))


class ImageModel:
    def __init__(self):
        self._session = session("onnx/vision_model.onnx")

    def vectors(self, batch: list[np.ndarray]) -> np.ndarray:
        return unit(self._session.run(["image_embeds"], {"pixel_values": np.stack(batch)})[0])
