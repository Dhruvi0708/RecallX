"""Local passage embeddings for RecallX semantic retrieval."""

from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Iterable

import numpy as np

from recallx_api.storage import database_path

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MAX_CHUNK_CHARACTERS = 1200
CHUNK_OVERLAP_CHARACTERS = 180
MAX_CHUNKS_PER_FILE = 300
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


def model_cache_path() -> Path:
    return database_path().parent / "semantic-models"


@functools.lru_cache(maxsize=1)
def _engine():
    from fastembed import TextEmbedding

    model_cache_path().mkdir(parents=True, exist_ok=True)
    return TextEmbedding(
        model_name=MODEL_NAME,
        cache_dir=str(model_cache_path()),
        threads=max(1, min(4, os.cpu_count() or 1)),
    )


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
    return [np.asarray(vector, dtype=np.float32) for vector in _engine().passage_embed(values, batch_size=32)]


def embed_query(query: str) -> np.ndarray:
    vector = next(iter(_engine().query_embed(QUERY_INSTRUCTION + query)), None)
    if vector is None:
        raise ValueError("The semantic search model returned no query vector.")
    return np.asarray(vector, dtype=np.float32)
