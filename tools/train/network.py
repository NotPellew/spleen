"""The big model that teaches, OpenAI's CLIP ViT-B/16, and the small one that Spleen ships."""
import base64
import hashlib
import re
import urllib.request
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from safetensors.torch import load_file
from torch import Tensor, nn

KINDS = ("Photo", "Screenshot", "Paper", "Meme")
SIDE, PATCH = 224, 16
GREY = 127 / 255
MEAN = (0.48145466, 0.4578275, 0.40821073)
SPREAD = (0.26862954, 0.26130258, 0.27577711)
TEACHER = "5806e77cd80f8b59890b7e101eabd078d9fb84e6937f9e85e4ecb61988df416f"
STUDENT = "https://huggingface.co/wkcn/TinyCLIP-ViT-8M-16-Text-3M-YFCC15M/resolve/main/model.safetensors"


class Layer(nn.Module):
    def __init__(self, width: int):
        super().__init__()
        self.before_attention, self.before_mlp = nn.LayerNorm(width), nn.LayerNorm(width)
        self.query, self.key, self.value, self.merge = (nn.Linear(width, width) for _ in range(4))
        self.widen, self.narrow = nn.Linear(width, 4 * width), nn.Linear(4 * width, width)

    def forward(self, x: Tensor, mask: Tensor | None) -> Tensor:
        inner = self.before_attention(x)
        query, key, value = (part(inner).unflatten(-1, (-1, 64)).transpose(1, 2) for part in (self.query, self.key, self.value))
        x = x + self.merge(F.scaled_dot_product_attention(query, key, value, attn_mask=mask).transpose(1, 2).flatten(2))
        wide = self.widen(self.before_mlp(x))
        return x + self.narrow(wide * torch.sigmoid(1.702 * wide))


class Network(nn.Module):
    def __init__(self, width: int, layers: int):
        super().__init__()
        self.patch = nn.Linear(3 * PATCH**2, width)
        self.token, self.position = nn.Parameter(torch.zeros(width)), nn.Parameter(torch.zeros((SIDE // PATCH) ** 2 + 1, width))
        self.first, self.last = nn.LayerNorm(width), nn.LayerNorm(width)
        self.layers = nn.ModuleList(Layer(width) for _ in range(layers))

    def forward(self, pictures: Tensor, sizes: Tensor | None = None) -> Tensor:
        """`sizes` says how much of each square is picture, from the top left. Patches beyond that are left out."""
        patches = pictures.unfold(2, PATCH, PATCH).unfold(3, PATCH, PATCH).permute(0, 2, 3, 1, 4, 5).flatten(3).flatten(1, 2)
        mask = None
        if sizes is not None:
            starts = torch.arange(0, SIDE, PATCH, device=sizes.device)
            used = (starts[None, :, None] < sizes[:, :1, None]) & (starts[None, None, :] < sizes[:, 1:, None])
            mask = F.pad(used.flatten(1), (1, 0), value=True)[:, None, None, :]
        x = self.first(torch.cat([self.token.expand(len(patches), 1, -1), self.patch(patches)], 1) + self.position)
        for layer in self.layers:
            x = layer(x, mask)
        return self.last(x[:, 0])


class Student(Network):
    def __init__(self):
        super().__init__(256, 10)
        self.kinds = nn.Linear(256, len(KINDS))
        self.like_clip = nn.Linear(256, 512)  # only used in training


def fetched(url: str, target: Path) -> Path:
    if not target.exists():
        part = target.with_suffix(".part")
        urllib.request.urlretrieve(url, part)
        part.rename(target)
    return target


class Teacher(nn.Module):
    """CLIP's vector for a picture, and its shares by comparison with short descriptions."""

    def __init__(self, cache: Path):
        super().__init__()
        file = fetched(f"https://openaipublic.azureedge.net/clip/models/{TEACHER}/ViT-B-16.pt", cache / "clip-vit-b16.pt")
        if hashlib.sha256(file.read_bytes()).hexdigest() != TEACHER:
            raise SystemExit(f"{file} is not OpenAI's file")
        old = {name.removeprefix("visual."): value.float() for name, value in torch.jit.load(file, map_location="cpu").state_dict().items() if name.startswith("visual.")}
        new = {"token": old["class_embedding"], "position": old["positional_embedding"], "patch.weight": old["conv1.weight"].flatten(1), "patch.bias": torch.zeros(768)}
        names = {"attn.out_proj": "merge", "ln_1": "before_attention", "ln_2": "before_mlp", "mlp.c_fc": "widen", "mlp.c_proj": "narrow"}
        for kind in ("weight", "bias"):
            new[f"first.{kind}"], new[f"last.{kind}"] = old[f"ln_pre.{kind}"], old[f"ln_post.{kind}"]
            for number in range(12):
                block = f"transformer.resblocks.{number}"
                for name, part in zip(("query", "key", "value"), old[f"{block}.attn.in_proj_{kind}"].chunk(3)):
                    new[f"layers.{number}.{name}.{kind}"] = part
                for theirs, ours in names.items():
                    new[f"layers.{number}.{ours}.{kind}"] = old[f"{block}.{theirs}.{kind}"]
        self.network = Network(768, 12)
        self.network.load_state_dict(new)
        rows = re.findall(r"^(\w+) (\S+)$", (Path(__file__).parent / "descriptions.txt").read_text(), re.M)
        self.register_buffer("projection", old["proj"])
        self.register_buffer("vectors", torch.from_numpy(np.stack([np.frombuffer(base64.b64decode(half), "<f2") for _, half in rows]).astype(np.float32)))
        self.register_buffer("kinds", torch.tensor([KINDS.index(kind) for kind, _ in rows]))
        self.eval().requires_grad_(False)

    def forward(self, pictures: Tensor) -> tuple[Tensor, Tensor]:
        with torch.autocast("cuda", torch.float16, enabled=pictures.is_cuda, cache_enabled=False):
            vector = self.network(pictures)
        vector = F.normalize(vector.float() @ self.projection, dim=-1)
        scores = (100 * vector @ self.vectors.T).softmax(-1)
        return vector, scores.new_zeros(len(scores), len(KINDS)).index_add_(1, self.kinds, scores)


def fresh_student(cache: Path) -> Student:
    """A student that starts from TinyCLIP (MIT licence), which already knows a lot about pictures."""
    old = {name.removeprefix("vision_model."): value for name, value in load_file(fetched(STUDENT, cache / "tinyclip-8m.safetensors")).items()}
    student = Student()
    new = student.state_dict()
    new |= {"token": old["embeddings.class_embedding"].flatten(), "position": old["embeddings.position_embedding.weight"]}
    new |= {"patch.weight": old["embeddings.patch_embedding.weight"].flatten(1), "patch.bias": torch.zeros(256)}
    new |= {"like_clip.weight": old["visual_projection.weight"], "like_clip.bias": torch.zeros(512)}
    new |= {"kinds.weight": new["kinds.weight"] * 0.1, "kinds.bias": torch.zeros(len(KINDS))}
    names = {"self_attn.q_proj": "query", "self_attn.k_proj": "key", "self_attn.v_proj": "value", "self_attn.out_proj": "merge",
             "layer_norm1": "before_attention", "layer_norm2": "before_mlp", "mlp.fc1": "widen", "mlp.fc2": "narrow"}
    for kind in ("weight", "bias"):
        new[f"first.{kind}"], new[f"last.{kind}"] = old[f"pre_layrnorm.{kind}"], old[f"post_layernorm.{kind}"]
        for number in range(10):
            for theirs, ours in names.items():
                new[f"layers.{number}.{ours}.{kind}"] = old[f"encoder.layers.{number}.{theirs}.{kind}"]
    student.load_state_dict(new)
    return student


def export(student: Student, target: Path) -> None:
    """Writes the layout that vision.blood reads: 16-bit numbers, matrices with one row per input."""
    def linear(layer: nn.Linear) -> list[Tensor]:
        return [layer.weight.T, layer.bias]

    def norm(layer: nn.LayerNorm) -> list[Tensor]:
        return [layer.weight, layer.bias]

    parts = [*linear(student.patch), student.token, student.position, *norm(student.first)]
    for layer in student.layers:
        parts += norm(layer.before_attention)
        for matrix in (layer.query, layer.key, layer.value, layer.merge):
            parts += linear(matrix)
        parts += norm(layer.before_mlp) + linear(layer.widen) + linear(layer.narrow)
    parts += [*norm(student.last), student.kinds.weight, student.kinds.bias]
    values = torch.cat([part.detach().float().cpu().flatten() for part in parts]).numpy().astype("<f2")
    target.write_bytes(b"SPLEEN02" + values.tobytes())
    print(f"{target}: {values.size} values, sha256 {hashlib.sha256(target.read_bytes()).hexdigest()}")
