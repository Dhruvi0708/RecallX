"""Perceptual image hashes for private, on-device visual similarity search."""

from __future__ import annotations

from pathlib import Path
import shutil
import threading
import json
import hashlib

import numpy as np

from recallx_api.storage import database_path

MAX_IMAGE_PIXELS = 40_000_000
CLIP_IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"
CLIP_TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
CLIP_DIMENSIONS = 512
CLIP_VISION_REVISION = "e0c24ed0fa57fa3e4f97f30de74c51d944036ace"
CLIP_TEXT_REVISION = "7daff83d82d00503801dee6a3cf86a330761b98d"
CLIP_INDEX_MODEL = f"{CLIP_IMAGE_MODEL}@{CLIP_VISION_REVISION}+{CLIP_TEXT_REVISION}"
CLIP_VISION_SHA256 = "c68d3d9a200ddd2a8c8a5510b576d4c94d1ae383bf8b36dd8c084f94e1fb4d63"
CLIP_TEXT_SHA256 = "4dbe762b11e36488304471e439cde89da053ad7acaddbf9e096745d142ec8d8b"
CLIP_APPROX_DOWNLOAD_BYTES = 606_000_000
_MODEL_LOCK = threading.RLock()
_image_encoder = None
_text_encoder = None


def visual_model_cache_path() -> Path:
    return database_path().parent / "visual-models"


def visual_model_cache_bytes() -> int:
    root = visual_model_cache_path()
    if not root.exists():
        return 0
    measured: set[str] = set()
    total = 0
    for item in root.rglob("*"):
        try:
            if item.is_file():
                resolved = str(item.resolve())
                if resolved not in measured:
                    measured.add(resolved)
                    total += item.stat().st_size
        except OSError:
            continue
    return total


def visual_models_available() -> bool:
    root = visual_model_cache_path()
    try:
        for kind, repo, revision, expected in (
            ("vision", CLIP_IMAGE_MODEL, CLIP_VISION_REVISION, CLIP_VISION_SHA256),
            ("text", CLIP_TEXT_MODEL, CLIP_TEXT_REVISION, CLIP_TEXT_SHA256),
        ):
            directory = root / f"clip-vit-b-32-{kind}"
            marker = json.loads((directory / ".recallx-model.json").read_text(encoding="utf-8"))
            if marker != {"model": repo, "revision": revision, "sha256": expected} or not (directory / "model.onnx").is_file():
                return False
        return True
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def _verified_model(path: Path, expected: str) -> bool:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as model_file:
            for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return False
    return digest.hexdigest() == expected


class ModelDownloadCancelled(Exception):
    pass


def download_clip_models(progress, cancel_event: threading.Event) -> None:
    """Fetch pinned model snapshots with cancellation and SHA-256 verification."""
    from huggingface_hub import snapshot_download
    from huggingface_hub.utils import tqdm as hub_tqdm

    class ProgressBar(hub_tqdm):
        def update(self, n=1):
            if cancel_event.is_set():
                raise ModelDownloadCancelled("Model download cancelled.")
            result = super().update(n)
            progress(int(n))
            return result

    specs = (
        ("vision", "Qdrant/clip-ViT-B-32-vision", CLIP_VISION_REVISION, CLIP_VISION_SHA256,
         ["config.json", "preprocessor_config.json", "model.onnx"]),
        ("text", "Qdrant/clip-ViT-B-32-text", CLIP_TEXT_REVISION, CLIP_TEXT_SHA256,
         ["config.json", "merges.txt", "model.onnx", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.json"]),
    )
    root = visual_model_cache_path()
    root.mkdir(parents=True, exist_ok=True)
    for kind, repo, revision, expected_hash, patterns in specs:
        if cancel_event.is_set():
            raise ModelDownloadCancelled("Model download cancelled.")
        destination = root / f"clip-vit-b-32-{kind}"
        (destination / ".recallx-model.json").unlink(missing_ok=True)
        snapshot_download(
            repo_id=repo, revision=revision, local_dir=str(destination), allow_patterns=patterns,
            max_workers=2, tqdm_class=ProgressBar,
        )
        if cancel_event.is_set():
            raise ModelDownloadCancelled("Model download cancelled.")
        if not _verified_model(destination / "model.onnx", expected_hash):
            (destination / "model.onnx").unlink(missing_ok=True)
            raise ValueError(f"The downloaded {kind} model failed its SHA-256 integrity check.")
        (destination / ".recallx-model.json").write_text(
            json.dumps({"model": repo, "revision": revision, "sha256": expected_hash}, separators=(",", ":")),
            encoding="utf-8",
        )
        progress(0)


def prepare_clip_models(*, allow_download: bool, threads: int = 1):
    """Load only after an explicit user action; callers control download permission."""
    global _image_encoder, _text_encoder
    from fastembed import ImageEmbedding, TextEmbedding

    with _MODEL_LOCK:
        if allow_download:
            raise ValueError("Download the pinned CLIP snapshots through the cancellable model manager first.")
        root = visual_model_cache_path()
        vision_path = root / "clip-vit-b-32-vision"
        text_path = root / "clip-vit-b-32-text"
        if not visual_models_available():
            raise FileNotFoundError("The local CLIP model files are not installed.")
        if not _verified_model(vision_path / "model.onnx", CLIP_VISION_SHA256) or not _verified_model(text_path / "model.onnx", CLIP_TEXT_SHA256):
            clear_visual_model_cache()
            raise ValueError("A local CLIP model failed its SHA-256 integrity check; remove it and download it again.")
        _image_encoder = ImageEmbedding(CLIP_IMAGE_MODEL, threads=max(1, min(2, threads)), specific_model_path=str(vision_path))
        _text_encoder = TextEmbedding(CLIP_TEXT_MODEL, threads=max(1, min(2, threads)), specific_model_path=str(text_path))
        return _image_encoder, _text_encoder


def clip_image_embedding(path: str | Path) -> np.ndarray:
    with _MODEL_LOCK:
        if _image_encoder is None:
            raise RuntimeError("The local CLIP image model is not loaded.")
        vector = next(iter(_image_encoder.embed(str(path), batch_size=1)), None)
    if vector is None:
        raise ValueError("The image encoder returned no embedding.")
    values = np.asarray(vector, dtype=np.float32).reshape(-1)
    if values.size != CLIP_DIMENSIONS or not np.isfinite(values).all():
        raise ValueError("The image encoder returned an invalid embedding.")
    norm = float(np.linalg.norm(values))
    if norm <= 1e-12:
        raise ValueError("The image encoder returned a zero embedding.")
    return values / norm


def clip_text_embedding(query: str) -> np.ndarray:
    with _MODEL_LOCK:
        if _text_encoder is None:
            raise RuntimeError("The local CLIP text model is not loaded.")
        vector = next(iter(_text_encoder.query_embed(query)), None)
    if vector is None:
        raise ValueError("The text encoder returned no embedding.")
    values = np.asarray(vector, dtype=np.float32).reshape(-1)
    if values.size != CLIP_DIMENSIONS or not np.isfinite(values).all():
        raise ValueError("The text encoder returned an invalid embedding.")
    norm = float(np.linalg.norm(values))
    if norm <= 1e-12:
        raise ValueError("The text encoder returned a zero embedding.")
    return values / norm


def clear_visual_model_cache() -> int:
    global _image_encoder, _text_encoder
    with _MODEL_LOCK:
        _image_encoder = None
        _text_encoder = None
        root = visual_model_cache_path()
        removed = visual_model_cache_bytes()
        if root.exists():
            shutil.rmtree(root)
        return removed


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


def dominant_color(path: Path) -> str | None:
    """Classify the most prominent broad color locally for remembered-color search."""
    import cv2
    import numpy as np

    try:
        encoded = np.fromfile(path, dtype=np.uint8)
        image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    except OSError:
        return None
    if image is None or image.shape[0] * image.shape[1] > MAX_IMAGE_PIXELS:
        return None
    sample = cv2.resize(image, (64, 64), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(sample, cv2.COLOR_BGR2HSV)
    hue = hsv[:, :, 0].reshape(-1)
    saturation = hsv[:, :, 1].reshape(-1)
    value = hsv[:, :, 2].reshape(-1)
    colorful = saturation >= 48
    if float(np.mean(colorful)) >= 0.08:
        bands = [
            ("red", ((hue <= 8) | (hue >= 170))), ("orange", (hue > 8) & (hue <= 20)),
            ("yellow", (hue > 20) & (hue <= 34)), ("green", (hue > 34) & (hue <= 80)),
            ("teal", (hue > 80) & (hue <= 100)), ("blue", (hue > 100) & (hue <= 130)),
            ("purple", (hue > 130) & (hue <= 153)), ("pink", (hue > 153) & (hue < 170)),
        ]
        counts = [(name, int(np.count_nonzero(mask & colorful))) for name, mask in bands]
        name, count = max(counts, key=lambda item: item[1])
        return name if count else None
    mean_value = float(np.mean(value))
    return "black" if mean_value < 55 else "white" if mean_value > 205 else "gray"


def hash_distance(left: str, right: str) -> int:
    return bin(int(left, 16) ^ int(right, 16)).count("1")
