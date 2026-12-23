"""Write CLIP ViT-B/16's image half in the layout model.blood reads. Developer tool; Spleen never runs it."""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "torch==2.8.0"]
# [tool.uv]
# extra-index-url = ["https://download.pytorch.org/whl/cpu"]
# index-strategy = "unsafe-best-match"
# ///
import hashlib
import sys
import urllib.request
from pathlib import Path

import numpy as np
import torch

URL = "https://huggingface.co/openai/clip-vit-base-patch16/resolve/57c216476eefef5ab752ec549e440a49ae4ae5f3/pytorch_model.bin"
MAGIC = b"SPLEEN01"
PANEL = 16

target = Path(sys.argv[1])
source = target.with_suffix(".bin")
if not source.exists():
    partial = source.with_suffix(".part")
    urllib.request.urlretrieve(URL, partial)
    partial.rename(source)
state = {name.removeprefix("vision_model."): value.numpy() for name, value in torch.load(source, map_location="cpu", weights_only=True).items()}


def panels(matrix: np.ndarray) -> np.ndarray:
    inputs, outputs = matrix.shape
    return matrix.reshape(inputs, outputs // PANEL, PANEL).transpose(1, 0, 2)


def linear(name: str) -> list[np.ndarray]:
    return [panels(state[f"{name}.weight"].T), state[f"{name}.bias"]]


def norm(name: str) -> list[np.ndarray]:
    return [state[f"{name}.weight"], state[f"{name}.bias"]]


patches = state["embeddings.patch_embedding.weight"].reshape(768, 768).T
parts = [panels(patches), state["embeddings.class_embedding"], state["embeddings.position_embedding.weight"], *norm("pre_layrnorm")]
for number in range(12):
    layer = f"encoder.layers.{number}"
    parts += norm(f"{layer}.layer_norm1")
    for name in ("q_proj", "k_proj", "v_proj", "out_proj"):
        parts += linear(f"{layer}.self_attn.{name}")
    parts += norm(f"{layer}.layer_norm2") + linear(f"{layer}.mlp.fc1") + linear(f"{layer}.mlp.fc2")
parts += norm("post_layernorm") + [panels(state["visual_projection.weight"].T)]
values = np.concatenate([part.ravel() for part in parts])
data = MAGIC + values.astype("<f2").tobytes()
target.write_bytes(data)
print(f"{values.size} values, {len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}")
