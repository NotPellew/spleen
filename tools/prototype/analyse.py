import hashlib
import json
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pillow_heif
from PIL import Image, ImageOps

from model import ImageModel, pixels, text_vectors

SCRATCH = Path(os.environ["DEV_JOB_SCRATCH"])
ARTIFACTS = Path(os.environ["DEV_JOB_ARTIFACTS"])
COPY_BITS = 20
BURST_SECONDS = 60
BURST_SIMILARITY = 0.95
BLUR_LIMIT = 40.0
KIND_CONFIDENCE = 0.6
BATCH = 16
PROMPTS = {
    "photo": [
        "a photo of a person", "a photo of a group of people", "a selfie", "a photo of a landscape",
        "a photo of a building", "a photo of food", "a photo of an animal", "a photo of a room",
        "a photo of an object", "a photo of a car", "a photo of a street", "a photo taken at night",
    ],
    "screenshot": ["a screenshot of a phone app", "a screenshot of a chat conversation", "a screenshot of a website", "a screenshot of a computer screen"],
    "document": ["a photo of a paper document", "a scanned letter", "a photo of a receipt", "an invoice", "a photo of a form with printed text"],
    "meme": ["an internet meme with a caption", "a funny picture with text on it", "a greeting card image with text", "a cartoon"],
}

pillow_heif.register_heif_opener()


def difference_hash(grey: Image.Image) -> np.ndarray:
    small = np.asarray(grey.resize((17, 16), Image.Resampling.LANCZOS), dtype=np.int16)
    return (small[:, 1:] > small[:, :-1]).ravel()


def sharpness(grey: Image.Image) -> float:
    scaled = grey.copy()
    scaled.thumbnail((1024, 1024))
    v = np.asarray(scaled, dtype=np.float32)
    edges = v[:-2, 1:-1] + v[2:, 1:-1] + v[1:-1, :-2] + v[1:-1, 2:] - 4 * v[1:-1, 1:-1]
    tiles = [tile.var() for band in np.array_split(edges, 8) for tile in np.array_split(band, 8, axis=1)]
    return float(np.percentile(tiles, 90))


def measured(entry: dict) -> dict | None:
    data = (SCRATCH / "photos" / entry["file"]).read_bytes()
    try:
        with Image.open(SCRATCH / "photos" / entry["file"]) as opened:
            camera = bool(opened.getexif().get(271))
            size = opened.size
            opened.draft("RGB", (2048, 2048))
            image = ImageOps.exif_transpose(opened).convert("RGB")
    except (OSError, ValueError):
        return None
    image.thumbnail((2048, 2048))
    grey = image.convert("L")
    return {
        **entry, "sha": hashlib.sha256(data).hexdigest(), "area": size[0] * size[1], "camera": camera,
        "sharpness": sharpness(grey), "hash": difference_hash(grey), "pixels": pixels(image),
    }


def duplicate_groups(photos: list[dict], vectors: np.ndarray) -> list[list[int]]:
    hashes = np.stack([photo["hash"] for photo in photos]).astype(np.int32)
    epochs = np.array([photo["epoch"] for photo in photos])
    ones = hashes.sum(axis=1)
    distance = ones[:, None] + ones[None, :] - 2 * hashes @ hashes.T
    textured = np.minimum(ones, hashes.shape[1] - ones) > COPY_BITS
    copies = (distance <= COPY_BITS) & textured[:, None] & textured[None, :]
    bursts = (abs(epochs[:, None] - epochs[None, :]) <= BURST_SECONDS) & (vectors @ vectors.T >= BURST_SIMILARITY)
    shas = np.array([photo["sha"] for photo in photos])
    linked = copies | bursts | (shas[:, None] == shas[None, :])
    unseen, groups = set(range(len(photos))), []
    while unseen:
        frontier = [unseen.pop()]
        group = []
        while frontier:
            current = frontier.pop()
            group.append(current)
            near = unseen.intersection(np.flatnonzero(linked[current]).tolist())
            unseen -= near
            frontier.extend(near)
        if len(group) > 1:
            groups.append(sorted(group, key=lambda i: (photos[i]["area"], photos[i]["sharpness"]), reverse=True))
    return groups


def main() -> None:
    started = time.monotonic()
    manifest = json.loads((SCRATCH / "manifest.json").read_text())
    names = [kind for kind, prompts in PROMPTS.items() for _ in prompts]
    texts = text_vectors([prompt for prompts in PROMPTS.values() for prompt in prompts])
    images, photos, vectors, unreadable = ImageModel(), [], [], 0
    with ThreadPoolExecutor(4) as pool:
        for start in range(0, len(manifest), BATCH):
            batch = [photo for photo in pool.map(measured, manifest[start:start + BATCH]) if photo]
            unreadable += len(manifest[start:start + BATCH]) - len(batch)
            if batch:
                vectors.append(images.vectors([photo.pop("pixels") for photo in batch]))
                photos.extend(batch)
    matrix = np.concatenate(vectors)
    scores = np.exp(100 * matrix @ texts.T)
    scores /= scores.sum(axis=1, keepdims=True)
    results = {}
    for photo, row in zip(photos, scores):
        kinds = {kind: float(sum(value for value, name in zip(row, names) if name == kind)) for kind in PROMPTS}
        best = max(kinds, key=kinds.get)
        reason = None
        if photo["named_screenshot"]:
            reason = "screenshot"
        elif best != "photo" and kinds[best] >= KIND_CONFIDENCE and not (best in ("screenshot", "meme") and photo["camera"]):
            reason = best
        elif photo["sharpness"] < BLUR_LIMIT:
            reason = "blurry"
        results[photo["id"]] = {"reason": reason, "keeper": None, "kinds": kinds, "sharpness": photo["sharpness"], "camera": photo["camera"], "source": photo["source"]}
    for group in duplicate_groups(photos, matrix):
        keeper = photos[group[0]]["id"]
        for index in group[1:]:
            results[photos[index]["id"]] |= {"reason": "duplicate", "keeper": keeper}
    (ARTIFACTS / "suggestions.json").write_text(json.dumps(results))
    print(f"analysed {len(photos)}, unreadable {unreadable}, {time.monotonic() - started:.0f} s")
    print("suggested", dict(Counter(result["reason"] or "keep" for result in results.values())))


if __name__ == "__main__":
    main()
