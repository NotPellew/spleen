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

SHA256 = "5806e77cd80f8b59890b7e101eabd078d9fb84e6937f9e85e4ecb61988df416f"
URL = f"https://openaipublic.azureedge.net/clip/models/{SHA256}/ViT-B-16.pt"
MAGIC = b"SPLEEN01"
PANEL = 16

target = Path(sys.argv[1])
source = target.with_suffix(".pt")
if not source.exists():
    partial = source.with_suffix(".part")
    urllib.request.urlretrieve(URL, partial)
    partial.rename(source)
if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
    raise SystemExit(f"{source} is not OpenAI's file")
state = {name.removeprefix("visual."): value.float().numpy() for name, value in torch.jit.load(source, map_location="cpu").state_dict().items() if name.startswith("visual.")}


def panels(matrix: np.ndarray) -> np.ndarray:
    inputs, outputs = matrix.shape
    return matrix.reshape(inputs, outputs // PANEL, PANEL).transpose(1, 0, 2)


def linear(name: str) -> list[np.ndarray]:
    return [panels(state[f"{name}.weight"].T), state[f"{name}.bias"]]


def norm(name: str) -> list[np.ndarray]:
    return [state[f"{name}.weight"], state[f"{name}.bias"]]


patches = state["conv1.weight"].reshape(768, 768).T
parts = [panels(patches), state["class_embedding"], state["positional_embedding"], *norm("ln_pre")]
for number in range(12):
    block = f"transformer.resblocks.{number}"
    parts += norm(f"{block}.ln_1")
    weights = np.split(state[f"{block}.attn.in_proj_weight"], 3)
    biases = np.split(state[f"{block}.attn.in_proj_bias"], 3)
    for weight, bias in zip(weights, biases):
        parts += [panels(weight.T), bias]
    parts += linear(f"{block}.attn.out_proj")
    parts += norm(f"{block}.ln_2") + linear(f"{block}.mlp.c_fc") + linear(f"{block}.mlp.c_proj")
parts += norm("ln_post") + [panels(state["proj"])]
values = np.concatenate([part.ravel() for part in parts])
data = MAGIC + values.astype("<f2").tobytes()
target.write_bytes(data)
print(f"{values.size} values, {len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}")
