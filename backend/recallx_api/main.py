"""Local API for RecallX folder discovery, indexing, and keyword search."""

from __future__ import annotations

import threading
import uuid
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from recallx_api.scanner import resolve_folder, scan_folder
from recallx_api.embeddings import MODEL_NAME, _engine, chunk_text, embed_passages, embed_query
from recallx_api.storage import (
    begin_scan, begin_semantic_index, end_scan, finish_scan, get_indexed_file_path, get_saved_scan,
    get_semantic_status, list_folders, save_semantic_chunks, search_files, semantic_files_to_index,
    semantic_search as query_semantic_index, set_semantic_state, stage_files,
)

app = FastAPI(title="RecallX Local API", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class StartScanRequest(BaseModel):
    folder_path: str = Field(min_length=1, max_length=4096)


@dataclass
class ScanJob:
    scan_id: str
    folder_id: str
    folder_name: str
    folder_path: str
    cancel_event: threading.Event = field(default_factory=threading.Event)
    status: str = "queued"
    files_seen: int = 0
    supported_count: int = 0
    unsupported_count: int = 0
    total_bytes: int = 0
    errors_count: int = 0
    file_types: dict[str, int] = field(default_factory=dict)
    files: list[dict[str, object]] = field(default_factory=list)
    error: str | None = None


_jobs: dict[str, ScanJob] = {}
_jobs_lock = threading.Lock()
_TERMINAL_STATES = {"complete", "cancelled", "error"}
_semantic_jobs: dict[str, dict[str, object]] = {}
_semantic_jobs_lock = threading.Lock()


def _snapshot(job: ScanJob) -> dict[str, object]:
    return {
        "scan_id": job.scan_id,
        "folder_name": job.folder_name,
        "status": job.status,
        "files_seen": job.files_seen,
        "supported_count": job.supported_count,
        "unsupported_count": job.unsupported_count,
        "total_bytes": job.total_bytes,
        "errors_count": job.errors_count,
        "file_types": dict(job.file_types),
        "files": list(job.files),
        "error": job.error,
    }


def _run_scan(scan_id: str) -> None:
    with _jobs_lock:
        job = _jobs[scan_id]
        job.status = "scanning"

    def update_progress(files_seen: int) -> None:
        with _jobs_lock:
            current = _jobs.get(scan_id)
            if current:
                current.files_seen = files_seen

    try:
        def store_batch(batch: list[dict[str, object]]) -> None:
            stage_files(scan_id, job.folder_id, batch)

        result = scan_folder(job.folder_path, update_progress, job.cancel_event, store_batch)
        if result["status"] == "complete":
            finish_scan(scan_id, job.folder_id, result)
        else:
            end_scan(scan_id, "cancelled", result)
        with _jobs_lock:
            job.status = str(result["status"])
            job.files_seen = int(result["files_seen"])
            job.supported_count = int(result["supported_count"])
            job.unsupported_count = int(result["unsupported_count"])
            job.total_bytes = int(result["total_bytes"])
            job.errors_count = int(result["errors_count"])
            job.file_types = dict(result["file_types"])
            job.files = list(result["files"])
    except Exception:
        try:
            end_scan(scan_id, "error")
        except sqlite3.Error:
            pass
        with _jobs_lock:
            job.status = "error"
            job.error = "The folder could not be indexed. Check file access and available disk space, then try again."


def _run_semantic_index(job_id: str) -> None:
    with _semantic_jobs_lock:
        job = _semantic_jobs[job_id]
        job["status"] = "indexing"
    try:
        total = begin_semantic_index(MODEL_NAME)
        state = get_semantic_status()
        indexed_files = int(state["indexed_files"])
        passage_count = int(state["passage_count"])
        _engine()  # Downloads the optional model once; all document processing stays local.
        last_file_id = 0
        while True:
            batch = semantic_files_to_index(MODEL_NAME, last_file_id)
            if not batch:
                break
            for item in batch:
                file_id = int(item["file_id"])
                passages = chunk_text(str(item["text_content"]))
                vectors = embed_passages(passages)
                passage_count += save_semantic_chunks(file_id, MODEL_NAME, passages, vectors)
                indexed_files += 1
                last_file_id = file_id
                set_semantic_state(MODEL_NAME, "indexing", indexed_files, total, passage_count)
                with _semantic_jobs_lock:
                    job.update(indexed_files=indexed_files, passage_count=passage_count, total_files=total)
        set_semantic_state(MODEL_NAME, "ready", indexed_files, total, passage_count)
        with _semantic_jobs_lock:
            job.update(status="complete", indexed_files=indexed_files, passage_count=passage_count, total_files=total)
    except Exception:
        status = get_semantic_status()
        message = "Semantic indexing failed. For first use, connect to the internet so RecallX can download its local model, then retry."
        set_semantic_state(
            MODEL_NAME, "failed", int(status["indexed_files"]), int(status["total_files"]),
            int(status["passage_count"]), message,
        )
        with _semantic_jobs_lock:
            job.update(status="failed", error=message)


@app.get("/api/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Report that the local API is accepting requests."""
    return {"status": "ok", "service": "recallx-local-api"}


@app.post("/api/scans", status_code=202, tags=["scans"])
def start_scan(request: StartScanRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Start a local metadata and text scan for a user-selected folder."""
    with _semantic_jobs_lock:
        if any(job["status"] in {"queued", "indexing"} for job in _semantic_jobs.values()):
            raise HTTPException(status_code=409, detail="Wait for meaning indexing to finish before scanning another folder.")
    try:
        folder = resolve_folder(request.folder_path)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    scan_id = uuid.uuid4().hex
    try:
        folder_id, folder_name = begin_scan(scan_id, folder)
    except (OSError, ValueError, sqlite3.Error) as error:
        raise HTTPException(status_code=500, detail="The local index could not be opened.") from error
    job = ScanJob(scan_id=scan_id, folder_id=folder_id, folder_name=folder_name, folder_path=str(folder))
    with _jobs_lock:
        _jobs[scan_id] = job
    background_tasks.add_task(_run_scan, scan_id)
    return {"scan_id": scan_id, "folder_id": folder_id, "folder_name": job.folder_name, "status": job.status}


@app.get("/api/scans/{scan_id}", tags=["scans"])
def get_scan(scan_id: str) -> dict[str, object]:
    with _jobs_lock:
        job = _jobs.get(scan_id)
        if job is not None:
            return _snapshot(job)
    saved = get_saved_scan(scan_id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Scan not found.")
    return saved


@app.delete("/api/scans/{scan_id}", tags=["scans"])
def cancel_scan(scan_id: str) -> dict[str, object]:
    with _jobs_lock:
        job = _jobs.get(scan_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Scan not found.")
        if job.status not in _TERMINAL_STATES:
            job.cancel_event.set()
            job.status = "cancelling"
        return _snapshot(job)


@app.get("/api/folders", tags=["library"])
def get_folders() -> list[dict[str, object]]:
    """Return local folder summaries and their latest completed scan."""
    return list_folders()


@app.get("/api/search", tags=["search"])
def search_library(q: str, folder_id: str | None = None, category: str | None = None, sort: str = "relevance") -> list[dict[str, object]]:
    """Search indexed names, paths, and extracted text using SQLite FTS5."""
    if not q.strip() or len(q) > 300:
        raise HTTPException(status_code=422, detail="Enter a search up to 300 characters long.")
    try:
        return search_files(q, folder_id, category=category, sort=sort)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="The search query could not be parsed.") from error


@app.get("/api/semantic/status", tags=["semantic search"])
def semantic_status() -> dict[str, object]:
    return get_semantic_status()


@app.post("/api/semantic/index", status_code=202, tags=["semantic search"])
def start_semantic_index(background_tasks: BackgroundTasks) -> dict[str, str]:
    with _jobs_lock:
        if any(job.status in {"queued", "scanning", "cancelling"} for job in _jobs.values()):
            raise HTTPException(status_code=409, detail="Wait for the active folder scan to finish before building meaning search.")
    status = get_semantic_status()
    if int(status["total_files"]) == 0:
        raise HTTPException(status_code=422, detail="Add and scan a folder with searchable text before building semantic search.")
    with _semantic_jobs_lock:
        active = next((job for job in _semantic_jobs.values() if job["status"] in {"queued", "indexing"}), None)
        if active:
            return {"job_id": str(active["job_id"])}
        job_id = uuid.uuid4().hex
        _semantic_jobs[job_id] = {
            "job_id": job_id, "status": "queued", "indexed_files": int(status["indexed_files"]),
            "total_files": int(status["total_files"]), "passage_count": int(status["passage_count"]), "error": None,
        }
    background_tasks.add_task(_run_semantic_index, job_id)
    return {"job_id": job_id}


@app.get("/api/semantic/index/{job_id}", tags=["semantic search"])
def get_semantic_index_job(job_id: str) -> dict[str, object]:
    with _semantic_jobs_lock:
        job = _semantic_jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Semantic indexing job not found.")
        return dict(job)


@app.get("/api/semantic/search", tags=["semantic search"])
def search_semantically(q: str, folder_id: str | None = None, category: str | None = None, sort: str = "relevance") -> list[dict[str, object]]:
    if not q.strip() or len(q) > 300:
        raise HTTPException(status_code=422, detail="Enter a search up to 300 characters long.")
    status = get_semantic_status()
    if status["status"] != "ready":
        raise HTTPException(status_code=409, detail="Build or refresh your local meaning index before using semantic search.")
    try:
        vector = embed_query(q)
        results = query_semantic_index(MODEL_NAME, vector, folder_id, category)
        if sort == "recent":
            results.sort(key=lambda item: str(item["modified_at"]), reverse=True)
        elif sort == "name":
            results.sort(key=lambda item: str(item["name"]).casefold())
        elif sort != "relevance":
            raise ValueError("Unsupported sort order")
        return results
    except ValueError as error:
        raise HTTPException(status_code=400, detail="The semantic search request could not be processed.") from error


@app.get("/api/hybrid/search", tags=["search"])
def search_hybrid(q: str, folder_id: str | None = None, category: str | None = None, sort: str = "relevance") -> list[dict[str, object]]:
    """Fuse local full-text and meaning results with weighted reciprocal rank fusion."""
    if not q.strip() or len(q) > 300:
        raise HTTPException(status_code=422, detail="Enter a search up to 300 characters long.")
    if get_semantic_status()["status"] != "ready":
        raise HTTPException(status_code=409, detail="Build or refresh your local meaning index before using hybrid search.")
    if sort not in {"relevance", "recent", "name"}:
        raise HTTPException(status_code=400, detail="The search order is not supported.")
    try:
        lexical = search_files(q, folder_id, category=category, sort="relevance", limit=100)
        semantic = query_semantic_index(MODEL_NAME, embed_query(q), folder_id, category, limit=100)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="The hybrid search request could not be processed.") from error

    # Reciprocal rank fusion combines unlike keyword and cosine scores without
    # pretending they share a numeric scale. A small semantic weight preference
    # improves natural-language queries while exact text remains strongly ranked.
    k = 60
    weighted = (("keyword", lexical, 0.45), ("meaning", semantic, 0.55))
    merged: dict[int, dict[str, object]] = {}
    for source, rows, weight in weighted:
        for rank, row in enumerate(rows, 1):
            file_id = int(row["file_id"])
            item = merged.get(file_id)
            if item is None:
                item = {**row, "score": 0.0, "match_type": source}
                merged[file_id] = item
            else:
                item["match_type"] = "both"
                # Prefer lexical excerpts when both retrievers locate the file.
                if source == "keyword":
                    item["snippet"] = row["snippet"]
            item["score"] = float(item["score"]) + weight / (k + rank)
    max_score = (0.45 + 0.55) / (k + 1)
    results = list(merged.values())
    for item in results:
        item["score"] = round(float(item["score"]) / max_score, 5)
    if sort == "recent":
        results.sort(key=lambda item: (str(item["modified_at"]), float(item["score"])), reverse=True)
    elif sort == "name":
        results.sort(key=lambda item: (str(item["name"]).casefold(), -float(item["score"])))
    else:
        results.sort(key=lambda item: float(item["score"]), reverse=True)
    return results[:100]


@app.get("/api/files/{file_id}/preview", tags=["library"])
def preview_indexed_image(file_id: int) -> FileResponse:
    """Preview a supported image only while its path stays inside its indexed folder."""
    try:
        indexed = get_indexed_file_path(file_id)
        if indexed is None:
            raise HTTPException(status_code=404, detail="That image is no longer in the local index.")
        path, extension = indexed
        if extension not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise HTTPException(status_code=415, detail="Preview is available for indexed images only.")
        if path.stat().st_size > 16 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="This image is too large to preview in RecallX.")
        media_type = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}[extension]
        return FileResponse(path, media_type=media_type)
    except (OSError, ValueError, RuntimeError) as error:
        raise HTTPException(status_code=404, detail="The indexed image could not be opened.") from error
