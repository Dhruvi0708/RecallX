"""Local passage embeddings for RecallX semantic retrieval."""

from __future__ import annotations

import functools
import os
import shutil
import threading
from pathlib import Path
from typing import Iterable

import numpy as np

from recallx_api.storage import database_path

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MAX_CHUNK_CHARACTERS = 1200
CHUNK_OVERLAP_CHARACTERS = 180
MAX_CHUNKS_PER_FILE = 300
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
_MODEL_LOCK = threading.RLock()
_PROCESSING_MODE = "balanced"


def configure_runtime(offline_mode: bool | None = None, processing_mode: str | None = None) -> None:
    """Apply opt-in offline and low-CPU preferences before loading local models."""
    global _PROCESSING_MODE
    if processing_mode is not None:
        if processing_mode not in {"balanced", "quiet"}:
            raise ValueError("Choose balanced or quiet processing mode.")
        with _MODEL_LOCK:
            _PROCESSING_MODE = processing_mode
            _engine.cache_clear()
    if offline_mode is not None:
        if offline_mode:
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
        else:
            os.environ.pop("HF_HUB_OFFLINE", None)
            os.environ.pop("TRANSFORMERS_OFFLINE", None)


def model_cache_path() -> Path:
    return database_path().parent / "semantic-models"


@functools.lru_cache(maxsize=1)
def _engine():
    from fastembed import TextEmbedding

    model_cache_path().mkdir(parents=True, exist_ok=True)
    return TextEmbedding(
        model_name=MODEL_NAME,
        cache_dir=str(model_cache_path()),
        threads=1 if _PROCESSING_MODE == "quiet" else max(1, min(4, os.cpu_count() or 1)),
    )


def prepare_model():
    with _MODEL_LOCK:
        return _engine()


def clear_model_cache() -> int:
    """Remove cached embedding weights after active local inference finishes."""
    with _MODEL_LOCK:
        _engine.cache_clear()
        directory = model_cache_path()
        if not directory.exists():
            return 0
        removed_bytes = sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())
        shutil.rmtree(directory)
        return removed_bytes


def chunk_text(content: str) -> list[str]:
    text = " ".join(content.split())
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text) and len(chunks) < MAX_CHUNKS_PER_FILE:
        end = min(start + MAX_CHUNK_CHARACTERS, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + MAX_CHUNK_CHARACTERS // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - CHUNK_OVERLAP_CHARACTERS)
    return chunks


def embed_passages(passages: Iterable[str]) -> list[np.ndarray]:
    values = list(passages)
    if not values:
        return []
    with _MODEL_LOCK:
        return [np.asarray(vector, dtype=np.float32) for vector in _engine().passage_embed(values, batch_size=32)]


def embed_query(query: str) -> np.ndarray:
    with _MODEL_LOCK:
        vector = next(iter(_engine().query_embed(QUERY_INSTRUCTION + query)), None)
    if vector is None:
        raise ValueError("The semantic search model returned no query vector.")
    return np.asarray(vector, dtype=np.float32)
