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
from recallx_api.storage import begin_scan, end_scan, finish_scan, get_indexed_file_path, get_saved_scan, list_folders, search_files, stage_files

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


@app.get("/api/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Report that the local API is accepting requests."""
    return {"status": "ok", "service": "recallx-local-api"}


@app.post("/api/scans", status_code=202, tags=["scans"])
def start_scan(request: StartScanRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Start a local metadata and text scan for a user-selected folder."""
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
