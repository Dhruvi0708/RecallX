from pathlib import Path

from fastapi import BackgroundTasks
from fastapi import HTTPException
from PIL import Image
from types import SimpleNamespace
import numpy as np
import pytest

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


def test_rescan_keeps_previously_indexed_files_in_inaccessible_subfolders(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    from recallx_api.storage import begin_scan, finish_scan, search_files, stage_files

    library = tmp_path / "library"
    private = library / "restricted"
    private.mkdir(parents=True)
    (private / "known.md").write_text("existing protected knowledge", encoding="utf-8")
    folder_id, _ = begin_scan("f" * 32, library)
    original = {
        "relative_path": "restricted/known.md", "name": "known.md", "extension": "MD", "category": "Code",
        "size_bytes": 28, "modified_at": "2026-01-01T00:00:00+00:00", "text_content": "existing protected knowledge",
    }
    stage_files("f" * 32, folder_id, [original])
    finish_scan("f" * 32, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 28,
        "errors_count": 0, "file_types": {"Code": 1},
    })
    (library / "new.md").write_text("new accessible knowledge", encoding="utf-8")

    real_scandir = scanner.os.scandir

    def blocked_scandir(path):
        if Path(path) == private:
            raise PermissionError("synthetic inaccessible subdirectory")
        return real_scandir(path)

    monkeypatch.setattr(scanner.os, "scandir", blocked_scandir)
    second_id = "g" * 32
    begin_scan(second_id, library)
    result = scanner.scan_folder(str(library), lambda _: None, threading.Event(), lambda batch: stage_files(second_id, folder_id, batch))
    finish_scan(second_id, folder_id, result)

    assert result["errors_count"] == 1
    assert {item["name"] for item in search_files("knowledge")} == {"known.md", "new.md"}


def test_repeated_full_scan_does_not_duplicate_index_rows(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    (tmp_path / "one.md").write_text("same file content", encoding="utf-8")
    for _ in range(2):
        tasks = BackgroundTasks()
        created = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)
        task = tasks.tasks[0]
        task.func(*task.args, **task.kwargs)

    from recallx_api.storage import privacy_report

    assert privacy_report()["file_count"] == 1


def test_unchanged_rescan_reuses_extraction_from_committed_row(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    document = tmp_path / "stable.md"
    document.write_text("previously extracted stable content", encoding="utf-8")
    tasks = BackgroundTasks()
    first = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)
    tasks.tasks[0].func(*tasks.tasks[0].args, **tasks.tasks[0].kwargs)

    def fail_if_reextracted(_path):
        raise AssertionError("unchanged file should reuse its committed extraction")

    monkeypatch.setattr(scanner, "extract_content_details", fail_if_reextracted)
    task_collection = BackgroundTasks()
    second = start_scan(StartScanRequest(folder_path=str(tmp_path)), task_collection)
    task_collection.tasks[0].func(*task_collection.tasks[0].args, **task_collection.tasks[0].kwargs)

    from recallx_api.storage import search_files

    assert first["folder_id"] == second["folder_id"]
    assert search_files("previously extracted stable")[0]["name"] == "stable.md"


def test_file_changed_mid_scan_keeps_previous_committed_content(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    from recallx_api.storage import begin_scan, finish_scan, search_files, stage_files

    document = tmp_path / "changing.md"
    document.write_text("disk baseline text", encoding="utf-8")
    first_id = "j" * 32
    folder_id, _ = begin_scan(first_id, tmp_path)
    stage_files(first_id, folder_id, [{
        "relative_path": "changing.md", "name": "changing.md", "extension": "MD", "category": "Code",
        "size_bytes": 18, "modified_at": "2026-01-01T00:00:00+00:00", "text_content": "last committed text",
    }])
    finish_scan(first_id, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 18,
        "errors_count": 0, "file_types": {"Code": 1},
    })

    def mutate_during_extract(path):
        path.write_text("new data arriving during this scan", encoding="utf-8")
        return "transient extraction", [], []

    monkeypatch.setattr(scanner, "extract_content_details", mutate_during_extract)
    next_id = "k" * 32
    begin_scan(next_id, tmp_path)
    result = scanner.scan_folder(str(tmp_path), lambda _: None, threading.Event(), lambda batch: stage_files(next_id, folder_id, batch))
    finish_scan(next_id, folder_id, result)

    assert result["errors_count"] == 1
    assert search_files("last committed text")[0]["name"] == "changing.md"
    assert search_files("transient extraction") == []


def test_api_rejects_concurrent_scans_that_could_overwrite_each_other(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    (tmp_path / "one.txt").write_text("one stable scan", encoding="utf-8")
    first_tasks = BackgroundTasks()
    started = start_scan(StartScanRequest(folder_path=str(tmp_path)), first_tasks)

    with pytest.raises(HTTPException) as error:
        start_scan(StartScanRequest(folder_path=str(tmp_path)), BackgroundTasks())
    assert error.value.status_code == 409

    task = first_tasks.tasks[0]
    task.func(*task.args, **task.kwargs)
    assert get_scan(started["scan_id"])["status"] == "complete"


def test_scan_extraction_failure_reaches_terminal_error_state(tmp_path, monkeypatch) -> None:
    from recallx_api import main as api

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    monkeypatch.setattr(api, "scan_folder", lambda *_args, **_kwargs: (_ for _ in ()).throw(PermissionError("private path")))
    tasks = BackgroundTasks()
    started = start_scan(StartScanRequest(folder_path=str(tmp_path)), tasks)

    task = tasks.tasks[0]
    task.func(*task.args, **task.kwargs)
    result = get_scan(started["scan_id"])

    assert result["status"] == "error"
    assert "private path" not in str(result)
