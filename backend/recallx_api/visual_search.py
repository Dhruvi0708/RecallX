"""Perceptual image hashes for private, on-device visual similarity search."""

from __future__ import annotations

from pathlib import Path

MAX_IMAGE_PIXELS = 40_000_000


def perceptual_hash(path: Path) -> str | None:
    """Return a 64-bit DCT perceptual hash, or None for unreadable/oversized images."""
    import cv2
    import numpy as np

    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape[0] * image.shape[1] > MAX_IMAGE_PIXELS:
        return None
    sample = cv2.resize(image, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    transformed = cv2.dct(sample)
    low_frequency = transformed[:8, :8].flatten()
    median = float(np.median(low_frequency[1:]))
    bits = low_frequency > median
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def hash_distance(left: str, right: str) -> int:
    return bin(int(left, 16) ^ int(right, 16)).count("1")
