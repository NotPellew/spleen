"""Teaches Spleen's small model to sort pictures like CLIP ViT-B/16, but without mistakes on pictures whose kind is known.
Usage: train.py CACHE_DIR OUTPUT.spleen [EPOCHS]. Takes about 25 minutes and 15 GB on a GeForce RTX 5070 Ti.

First run pictures.py with the same CACHE_DIR.
"""
# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy", "safetensors", "torch==2.8.0", "torchvision==0.23.0"]
# ///
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import Tensor, nn
from torchvision.io import ImageReadMode, decode_jpeg

from network import GREY, KINDS, MEAN, SIDE, SPREAD, Teacher, export, fresh_student

cache, output, epochs = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 16
BATCH, RATE = 256, 5e-4
# Shares of the largest collections that are used, so that all pictures fit into the card's memory.
USED = {"rico": 0.25, "ricotest": 0.2, "web": 0.6, "textvqa": 0.5, "photos": 0.8, "pages": 0.85, "screen": 0.5, "meme": 0.25, "sheet": 0.4, "scan": 0.4, "drawing": 0.7}
torch.manual_seed(0)
chance = np.random.default_rng(0)

index = np.load(cache / "pictures.npz")
kinds, groups, starts = index["kinds"], index["groups"], index["starts"]
packed = torch.from_numpy(np.fromfile(cache / "pictures.bin", np.uint8))
held_back = np.isin(groups, ("ricotest", "cordtest")) | (chance.random(len(kinds)) < 0.04)
used = chance.random(len(kinds)) < np.array([USED.get(group, 1) for group in groups])
sizes = torch.from_numpy(np.maximum(1, np.round(index["sizes"] * SIDE / index["sizes"].max(1, keepdims=True)))).long().cuda()
kind_of = torch.from_numpy(kinds).long().cuda()
pixels = torch.empty((int(sizes[torch.from_numpy(used).cuda()].prod(1).sum()), 3), dtype=torch.uint8, device="cuda")
places = torch.zeros(len(kinds), dtype=torch.long)
filled = 0
for some in np.array_split(np.flatnonzero(used), used.sum() // 128 + 1):
    for number, picture in zip(some, decode_jpeg([packed[starts[i]:starts[i + 1]] for i in some], ImageReadMode.RGB, device="cuda")):
        small = F.interpolate(picture[None].float(), tuple(sizes[number].tolist()), mode="bicubic", antialias=True)[0]
        flat = small.round().clamp(0, 255).byte().permute(1, 2, 0).reshape(-1, 3)
        pixels[filled:filled + len(flat)], places[number] = flat, filled
        filled += len(flat)
places = places.cuda()
lessons, exam = np.flatnonzero(used & ~held_back), np.flatnonzero(used & held_back)
mean, spread = (torch.tensor(values, device="cuda")[None, :, None, None] for values in (MEAN, SPREAD))


def views(numbers: np.ndarray, varied: bool) -> tuple[Tensor, Tensor, Tensor, Tensor]:
    """The same view of each picture twice: centred on grey for the teacher, and in the top left corner for the student,
    with the size it has there."""
    which = torch.from_numpy(numbers).cuda()
    size, count = sizes[which], len(numbers)
    grid = torch.arange(SIDE, device="cuda")[None]
    row, column = (torch.minimum(grid, size[:, i:i + 1] - 1) for i in (0, 1))
    whole = pixels[places[which][:, None, None] + row[:, :, None] * size[:, 1:, None] + column[:, None, :]].permute(0, 3, 1, 2).float() / 255

    def between(low: float, high: float, *shape: int) -> Tensor:
        return torch.empty(count, *shape, device="cuda").uniform_(low, high)

    part, corner, mirrored = torch.ones(count, 2, device="cuda"), torch.zeros(count, 2, device="cuda"), torch.zeros(count, 1, device="cuda", dtype=torch.bool)
    if varied:
        area, aspect = between(0.5, 1), between(-0.2, 0.2).exp()
        cut = torch.stack([(area * aspect).sqrt(), (area / aspect).sqrt()], 1).clamp(max=1)
        part = torch.where(between(0, 1, 1) < 0.5, part, cut)
        corner, mirrored = between(0, 1, 2) * (1 - part), between(0, 1, 1) < 0.5
    shape = part * size
    shape = shape / shape.amax(1, keepdim=True)

    def placed(extent: Tensor, start: Tensor) -> Tensor:
        """The view with `extent` of the square, from `start` on."""
        spot = (grid + 0.5) / SIDE
        down, across = ((spot - start[:, i:i + 1]) / extent[:, i:i + 1] for i in (0, 1))
        inside = ((down >= 0) & (down < 1))[:, None, :, None] & ((across >= 0) & (across < 1))[:, None, None, :]
        across = torch.where(mirrored, 1 - across, across)
        down, across = ((corner[:, i:i + 1] + along * part[:, i:i + 1]) * size[:, i:i + 1] / SIDE * 2 - 1 for i, along in enumerate((down, across)))
        at = torch.stack([across[:, None, :].expand(-1, SIDE, -1), down[:, :, None].expand(-1, -1, SIDE)], -1)
        return torch.where(inside, F.grid_sample(whole, at, "bicubic", "border", align_corners=False).clamp(0, 1), GREY)

    extent = (shape * SIDE).round().clamp(min=1)
    centred, cornered = placed(shape, (1 - shape) / 2), placed(extent / SIDE, torch.zeros_like(shape))
    if varied:
        light = between(0.75, 1.25, 1, 1, 1) * torch.where(between(0, 1, 1, 1, 1) < 0.5, between(0.88, 1.12, 3, 1, 1), 1.0)
        colourless = between(0, 1, 1, 1, 1) < 0.1
        centred, cornered = (torch.where(colourless, (view * light).clamp(0, 1).mean(1, keepdim=True), (view * light).clamp(0, 1)) for view in (centred, cornered))
    return (centred - mean) / spread, (cornered - mean) / spread, extent, kind_of[which]


def lesson(shares: Tensor, kind: Tensor) -> Tensor:
    """What the student should answer: the teacher's shares, but mostly the truth where the teacher misses it."""
    truth = F.one_hot(kind.clamp(min=0), len(KINDS)).float()
    is_wrong = (kind >= 0) & ((shares * truth).sum(1) < 0.9)
    return torch.where(is_wrong[:, None], 0.2 * shares + 0.8 * (0.97 * truth + 0.01), shares)


def report(student: nn.Module) -> None:
    """How many held-back pictures of each collection the teacher and the student call screenshots and papers."""
    answers: list[tuple[Tensor, Tensor]] = []
    with torch.no_grad(), torch.autocast("cuda", torch.bfloat16):
        for some in np.array_split(exam, len(exam) // 256 + 1):
            centred, cornered, extent, _ = views(some, varied=False)
            answers.append((teacher(centred)[1], student.kinds(student(cornered, extent)).float().softmax(-1)))
    for group in np.unique(groups[exam]):
        calls = [torch.cat([answer[who] for answer in answers])[torch.from_numpy(groups[exam] == group).cuda()] >= 0.6 for who in (0, 1)]
        print(f"  {group[:40]:40} {len(calls[0]):5}  " + ", ".join(f"{KINDS[k]}: {calls[0][:, k].float().mean():6.1%} teacher, {calls[1][:, k].float().mean():6.1%} student" for k in (1, 2)))


teacher, student = Teacher(cache).cuda(), fresh_student(cache).cuda()
average = {name: value.clone() for name, value in student.state_dict().items()}
matrices, others = [p for p in student.parameters() if p.ndim > 1], [p for p in student.parameters() if p.ndim < 2]
optimizer = torch.optim.AdamW([{"params": matrices, "weight_decay": 0.05}, {"params": others, "weight_decay": 0}], RATE, (0.9, 0.98), fused=True)
steps, began, order = int(epochs * len(lessons) / BATCH), time.time(), np.empty(0, int)
print(f"{len(lessons)} pictures to learn from, {len(exam)} held back, {steps} steps", flush=True)
for step in range(steps):
    if len(order) < BATCH:
        order = chance.permutation(lessons)
    batch, order = order[:BATCH], order[BATCH:]
    for group in optimizer.param_groups:
        group["lr"] = RATE * min(1, (step + 1) / 500) * (0.5 + 0.5 * math.cos(math.pi * step / steps))
    centred, cornered, extent, kind = views(batch, varied=True)
    with torch.no_grad():
        vector, shares = teacher(centred)
    with torch.autocast("cuda", torch.bfloat16):
        seen = student(cornered, extent)
    seen = seen.float()
    unlike = 1 - (F.normalize(student.like_clip(seen), dim=-1) * vector).sum(-1).mean()
    wrong = F.cross_entropy(student.kinds(seen), lesson(shares, kind))
    optimizer.zero_grad()
    (wrong + 2 * unlike).backward()
    nn.utils.clip_grad_norm_(student.parameters(), 1)
    optimizer.step()
    with torch.no_grad():
        for name, value in student.state_dict().items():
            average[name].lerp_(value, 1 - min(0.9995, step / (step + 20)))
    if step % 250 == 0:
        print(f"step {step}: wrong {wrong:.3f}, unlike {unlike:.3f}, {time.time() - began:.0f} s", flush=True)
student.load_state_dict(average)
report(student)
export(student, output)
