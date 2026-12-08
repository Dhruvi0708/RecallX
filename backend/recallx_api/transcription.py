"""Optional, on-device CPU transcription using pinned CTranslate2 Whisper weights."""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Callable

from recallx_api.storage import database_path

MODEL_NAME = "Systran/faster-whisper-tiny"
MODEL_REVISION = "d90ca5fe260221311c53c58e660288d3deb8d356"
MODEL_BIN_SHA256 = "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1"
MODEL_DOWNLOAD_BYTES = 78_200_000
MODEL_STORAGE_BYTES = 80_000_000
MAX_TRANSCRIPT_CHARACTERS = 1_000_000
MAX_TRANSCRIPT_SEGMENTS = 20_000
_MODEL_LOCK = threading.RLock()
_model = None


def model_cache_path() -> Path:
    return database_path().parent / "transcription-models" / "faster-whisper-tiny"


def model_is_downloaded() -> bool:
    root = model_cache_path()
    try:
        marker = json.loads((root / ".recallx-model.json").read_text(encoding="utf-8"))
        return marker == {"model": MODEL_NAME, "revision": MODEL_REVISION, "sha256": MODEL_BIN_SHA256} and (root / "model.bin").is_file()
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def _verified_model() -> bool:
    digest = hashlib.sha256()
    try:
        with (model_cache_path() / "model.bin").open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return False
    return digest.hexdigest() == MODEL_BIN_SHA256


def model_cache_bytes() -> int:
    root = model_cache_path()
    if not root.exists():
        return 0
    total = 0
    for item in root.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


class ModelDownloadCancelled(Exception):
    pass


def download_model(progress: Callable[[int], None], cancel_event: threading.Event) -> None:
    from huggingface_hub import snapshot_download
    from huggingface_hub.utils import tqdm as hub_tqdm

    class ProgressBar(hub_tqdm):
        def update(self, n=1):
            if cancel_event.is_set():
                raise ModelDownloadCancelled("Transcription model download cancelled.")
            result = super().update(n)
            progress(int(n))
            return result

    target = model_cache_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    (target / ".recallx-model.json").unlink(missing_ok=True)
    snapshot_download(
        repo_id=MODEL_NAME, revision=MODEL_REVISION, local_dir=str(target),
        allow_patterns=["config.json", "model.bin", "tokenizer.json", "vocabulary.txt"],
        max_workers=2, tqdm_class=ProgressBar,
    )
    if cancel_event.is_set():
        raise ModelDownloadCancelled("Transcription model download cancelled.")
    if cancel_event.is_set():
        raise ModelDownloadCancelled("Transcription model download cancelled.")
    if not _verified_model():
        (target / "model.bin").unlink(missing_ok=True)
        raise ValueError("The downloaded transcription model failed its SHA-256 integrity check.")
    (target / ".recallx-model.json").write_text(
        json.dumps({"model": MODEL_NAME, "revision": MODEL_REVISION, "sha256": MODEL_BIN_SHA256}, separators=(",", ":")),
        encoding="utf-8",
    )


def prepare_model(*, cpu_threads: int = 2):
    global _model
    with _MODEL_LOCK:
        if not model_is_downloaded() or not _verified_model():
            (model_cache_path() / "model.bin").unlink(missing_ok=True)
            (model_cache_path() / ".recallx-model.json").unlink(missing_ok=True)
            raise FileNotFoundError("The local transcription model has not been downloaded.")
        if _model is None:
            from faster_whisper import WhisperModel

            _model = WhisperModel(str(model_cache_path()), device="cpu", compute_type="int8", cpu_threads=max(1, min(cpu_threads, 4)), num_workers=1)
        return _model


def transcribe_file(path: Path, cancel_event: threading.Event, *, cpu_threads: int = 2) -> dict[str, object]:
    if cancel_event.is_set():
        return {"cancelled": True, "text": "", "segments": [], "language": None, "duration_seconds": 0.0}
    engine = prepare_model(cpu_threads=cpu_threads)
    segments, info = engine.transcribe(
        str(path), beam_size=1, vad_filter=True, condition_on_previous_text=False,
        word_timestamps=False,
    )
    collected: list[dict[str, object]] = []
    text_parts: list[str] = []
    characters = 0
    for segment in segments:
        if cancel_event.is_set():
            return {"cancelled": True, "text": "", "segments": [], "language": info.language, "duration_seconds": float(info.duration or 0)}
        content = str(segment.text).strip()
        if not content:
            continue
        remaining = MAX_TRANSCRIPT_CHARACTERS - characters
        if remaining <= 0 or len(collected) >= MAX_TRANSCRIPT_SEGMENTS:
            break
        content = content[:remaining]
        text_parts.append(content)
        characters += len(content)
        collected.append({"start": max(0.0, float(segment.start)), "end": max(float(segment.start), float(segment.end)), "text": content})
    return {
        "cancelled": cancel_event.is_set(), "text": " ".join(text_parts), "segments": collected,
        "language": str(info.language) if info.language else None, "duration_seconds": max(0.0, float(info.duration or 0)),
    }


def clear_model_cache() -> int:
    global _model
    import shutil

    with _MODEL_LOCK:
        _model = None
        root = model_cache_path()
        removed = model_cache_bytes()
        if root.exists():
            shutil.rmtree(root)
        return removed
