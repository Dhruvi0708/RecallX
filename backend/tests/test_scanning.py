from fastapi import BackgroundTasks

from recallx_api.main import StartScanRequest, get_scan, start_scan
from recallx_api.scanner import scan_folder
import threading


def test_folder_scan_collects_metadata_for_supported_files(tmp_path) -> None:
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "week-1.md").write_text("private file content", encoding="utf-8")
    (tmp_path / "diagram.png").write_bytes(b"image bytes")
    (tmp_path / "installer.exe").write_bytes(b"ignored")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "bundle.js").write_text("ignored folder", encoding="utf-8")

    result = scan_folder(str(tmp_path), lambda _: None, threading.Event())

    assert result["status"] == "complete"
    assert result["files_seen"] == 3
    assert result["supported_count"] == 2
    assert result["unsupported_count"] == 1
    assert result["file_types"] == {"Code": 1, "Image": 1}
    assert {file["relative_path"] for file in result["files"]} == {"notes\\week-1.md", "diagram.png"}
    assert all("private file content" not in str(file) for file in result["files"])


def test_scan_job_returns_a_summary(tmp_path) -> None:
    (tmp_path / "reading.pdf").write_bytes(b"pdf metadata only")
    tasks = BackgroundTasks()

    created = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)
    task = tasks.tasks[0]
    task.func(*task.args, **task.kwargs)
    summary = get_scan(created["scan_id"])

    assert summary["status"] == "complete"
    assert summary["supported_count"] == 1
    assert summary["files"][0]["name"] == "reading.pdf"
