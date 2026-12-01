"""Local API for RecallX folder discovery and metadata scanning."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from recallx_api.scanner import resolve_folder, scan_folder

app = FastAPI(title="RecallX Local API", version="0.2.0")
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
        result = scan_folder(job.folder_path, update_progress, job.cancel_event)
        with _jobs_lock:
            job.status = str(result["status"])
            job.files_seen = int(result["files_seen"])
            job.supported_count = int(result["supported_count"])
            job.unsupported_count = int(result["unsupported_count"])
            job.total_bytes = int(result["total_bytes"])
            job.errors_count = int(result["errors_count"])
            job.file_types = dict(result["file_types"])
            job.files = list(result["files"])
    except (OSError, ValueError) as error:
        with _jobs_lock:
            job.status = "error"
            job.error = str(error) or "The selected folder could not be scanned."


@app.get("/api/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Report that the local API is accepting requests."""
    return {"status": "ok", "service": "recallx-local-api"}


@app.post("/api/scans", status_code=202, tags=["scans"])
def start_scan(request: StartScanRequest, background_tasks: BackgroundTasks) -> dict[str, str]:
    """Start a recursive metadata-only scan for a user-selected folder."""
    try:
        folder = resolve_folder(request.folder_path)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    scan_id = uuid.uuid4().hex
    job = ScanJob(scan_id=scan_id, folder_name=folder.name or str(folder), folder_path=str(folder))
    with _jobs_lock:
        _jobs[scan_id] = job
    background_tasks.add_task(_run_scan, scan_id)
    return {"scan_id": scan_id, "folder_name": job.folder_name, "status": job.status}


@app.get("/api/scans/{scan_id}", tags=["scans"])
def get_scan(scan_id: str) -> dict[str, object]:
    with _jobs_lock:
        job = _jobs.get(scan_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Scan not found.")
        return _snapshot(job)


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
