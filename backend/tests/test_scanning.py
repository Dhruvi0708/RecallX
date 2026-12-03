from fastapi import BackgroundTasks
from PIL import Image
from types import SimpleNamespace
import numpy as np

from recallx_api.main import StartScanRequest, get_scan, start_scan
from recallx_api.scanner import scan_folder
import threading
from recallx_api import text_extraction
from recallx_api import scanner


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


def test_scan_job_returns_a_summary_and_persists_searchable_content(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    (tmp_path / "reading.pdf").write_bytes(b"pdf metadata only")
    (tmp_path / "notes.md").write_text("TCP provides reliable data transmission.", encoding="utf-8")
    tasks = BackgroundTasks()

    created = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)
    task = tasks.tasks[0]
    task.func(*task.args, **task.kwargs)
    summary = get_scan(created["scan_id"])

    assert summary["status"] == "complete"
    assert summary["supported_count"] == 2
    assert {file["name"] for file in summary["files"]} == {"reading.pdf", "notes.md"}
    assert created["folder_id"]

    from recallx_api.storage import list_folders, search_files

    results = search_files("reliable")
    assert len(results) == 1
    assert results[0]["name"] == "notes.md"
    assert "reliable" in results[0]["snippet"]
    assert list_folders()[0]["scan"]["supported_count"] == 2


def test_pdf_ocr_cache_reuses_extraction_and_is_scoped_to_content(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    document = tmp_path / "cached.pdf"
    document.write_bytes(b"stable pdf bytes")
    calls = []

    def extract(_path):
        calls.append(1)
        return "cached searchable text", [], ["cached searchable text"]

    monkeypatch.setattr(scanner, "extract_content_details", extract)
    for _ in range(2):
        result = scanner.scan_folder(str(tmp_path), lambda _: None, threading.Event())
        assert result["files"][0]["name"] == "cached.pdf"

    assert len(calls) == 1
    document.write_bytes(b"changed pdf bytes")
    scanner.scan_folder(str(tmp_path), lambda _: None, threading.Event())
    assert len(calls) == 2


def test_cancelled_scan_keeps_the_previous_committed_index(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    from recallx_api.storage import begin_scan, end_scan, finish_scan, search_files, stage_files

    folder = tmp_path / "library"
    folder.mkdir()
    first_id, _ = begin_scan("a" * 32, folder)
    first_file = {
        "relative_path": "old.md", "name": "old.md", "extension": "MD", "category": "Code",
        "size_bytes": 20, "modified_at": "2025-01-01T00:00:00+00:00", "text_content": "previous indexed phrase",
    }
    stage_files("a" * 32, first_id, [first_file])
    finish_scan("a" * 32, first_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 20,
        "errors_count": 0, "file_types": {"Code": 1},
    })

    second_id, second_name = begin_scan("b" * 32, folder)
    stage_files("b" * 32, second_id, [{**first_file, "relative_path": "new.md", "name": "new.md", "text_content": "partial uncommitted phrase"}])
    end_scan("b" * 32, "cancelled")

    assert second_name == folder.name
    assert [item["name"] for item in search_files("previous indexed")] == ["old.md"]
    assert search_files("partial uncommitted") == []


def test_scan_indexes_image_ocr_and_persists_regions(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    Image.new("RGB", (100, 50), "white").save(tmp_path / "board.png")
    output = SimpleNamespace(
        txts=("project deadline",),
        scores=(0.96,),
        boxes=np.array([[[10, 10], [60, 10], [60, 25], [10, 25]]]),
    )
    monkeypatch.setattr(text_extraction, "_ocr_engine", lambda: lambda image: output)
    tasks = BackgroundTasks()

    created = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)
    task = tasks.tasks[0]
    task.func(*task.args, **task.kwargs)

    from recallx_api.storage import search_files

    results = search_files("deadline")
    assert len(results) == 1
    assert results[0]["ocr_lines"][0]["text"] == "project deadline"
    assert results[0]["ocr_lines"][0]["confidence"] == 0.96
    assert results[0]["ocr_lines"][0]["box"] == [0.1, 0.2, 0.5, 0.3]
    assert created["folder_id"]
