"""Spleen's image model once more, in plain numpy, to check Blood's results against."""
from pathlib import Path

import numpy as np
from PIL import Image

MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
SPREAD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
KINDS = ("photo", "screenshot", "paper", "meme")
SIDE, PATCH, GRID, WIDTH, WIDE, HEADS, LAYERS = 224, 16, 14, 256, 1024, 4, 10


def shrunk(image: Image.Image) -> Image.Image:
    """What both the model and the print are made from: a long side of 224 pixels."""
    long = max(image.size)
    return image.resize(tuple(max(1, (2 * n * SIDE + long) // (2 * long)) for n in image.size), Image.Resampling.BICUBIC)


class Reference:
    def __init__(self, path: Path):
        data = path.read_bytes()
        if not data.startswith(b"SPLEEN02"):
            raise SystemExit(f"{path} is not a Spleen model")
        self._values, self._at = np.frombuffer(data, "<f2", offset=8).astype(np.float32), 0
        self.patch, self.first_token, self.position, self.first = self._linear(768, WIDTH), self._take(WIDTH), self._take(GRID**2 + 1, WIDTH), self._norm()
        self.layers = [
            {"before_attention": self._norm(), **{name: self._linear(WIDTH, WIDTH) for name in ("query", "key", "value", "merge")},
             "before_mlp": self._norm(), "widen": self._linear(WIDTH, WIDE), "narrow": self._linear(WIDE, WIDTH)}
            for _ in range(LAYERS)
        ]
        self.last, self.kinds = self._norm(), (self._take(len(KINDS), WIDTH), self._take(len(KINDS)))
        assert self._at == self._values.size

    def _take(self, *shape: int) -> np.ndarray:
        size = int(np.prod(shape))
        self._at += size
        return self._values[self._at - size:self._at].reshape(shape)

    def _linear(self, inputs: int, outputs: int) -> tuple[np.ndarray, np.ndarray]:
        return self._take(inputs, outputs), self._take(outputs)

    def _norm(self) -> tuple[np.ndarray, np.ndarray]:
        return self._take(WIDTH), self._take(WIDTH)

    def shares(self, small: Image.Image) -> dict[str, float]:
        """How well a picture from `shrunk` fits each kind."""
        def apply(x: np.ndarray, layer: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
            return x @ layer[0] + layer[1]

        def normed(x: np.ndarray, norm: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
            x = x - x.mean(-1, keepdims=True)
            return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-5) * norm[0] + norm[1]

        def softmax(x: np.ndarray) -> np.ndarray:
            x = np.exp(x - x.max(-1, keepdims=True))
            return x / x.sum(-1, keepdims=True)

        across, down = (-(-n // PATCH) for n in small.size)
        padded = Image.new("RGB", (across * PATCH, down * PATCH), (127, 127, 127))
        padded.paste(small)
        pixels = (np.asarray(padded, dtype=np.float32) / 255 - MEAN) / SPREAD
        patches = pixels.reshape(down, PATCH, across, PATCH, 3).transpose(0, 2, 4, 1, 3).reshape(down * across, -1)
        places = [1 + row * GRID + column for row in range(down) for column in range(across)]
        x = np.concatenate([self.first_token[None], apply(patches, self.patch)]) + self.position[[0, *places]]
        x = normed(x, self.first)
        for layer in self.layers:
            inner = normed(x, layer["before_attention"])
            query, key, value = (apply(inner, layer[name]).reshape(len(x), HEADS, -1).transpose(1, 0, 2) for name in ("query", "key", "value"))
            weights = softmax(query @ key.transpose(0, 2, 1) / np.sqrt(query.shape[-1]))
            x = x + apply((weights @ value).transpose(1, 0, 2).reshape(len(x), -1), layer["merge"])
            wide = apply(normed(x, layer["before_mlp"]), layer["widen"])
            x = x + apply(wide / (1 + np.exp(-1.702 * wide)), layer["narrow"])
        return dict(zip(KINDS, softmax(self.kinds[0] @ normed(x[0], self.last) + self.kinds[1]).tolist()))
