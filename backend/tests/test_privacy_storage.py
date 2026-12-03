from pathlib import Path

import pytest

from recallx_api.storage import (
    backup_database,
    begin_scan,
    delete_indexed_folder,
    finish_scan,
    privacy_report,
    restore_database,
    search_files,
    stage_files,
)


def _index_one_file(folder: Path, scan_id: str, name: str, text: str) -> str:
    folder_id, _ = begin_scan(scan_id, folder)
    stage_files(scan_id, folder_id, [{
        "relative_path": name,
        "name": name,
        "extension": "TXT",
        "category": "Document",
        "size_bytes": len(text),
        "modified_at": "2026-01-01T00:00:00+00:00",
        "text_content": text,
    }])
    finish_scan(scan_id, folder_id, {
        "files_seen": 1,
        "supported_count": 1,
        "unsupported_count": 0,
        "total_bytes": len(text),
        "errors_count": 0,
        "file_types": {"Document": 1},
    })
    return folder_id


def test_privacy_report_lists_metadata_without_exposing_indexed_text(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    folder_id = _index_one_file(folder, "a" * 32, "private.txt", "confidential phrase")

    report = privacy_report()

    assert report["file_count"] == 1
    assert report["folders"][0]["folder_id"] == folder_id
    assert report["files"][0]["relative_path"] == "private.txt"
    assert report["files"][0]["text_characters"] == len("confidential phrase")
    assert "confidential phrase" not in repr(report)


def test_folder_removal_deletes_its_indexed_search_content(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    folder_id = _index_one_file(folder, "b" * 32, "private.txt", "confidential phrase")

    assert delete_indexed_folder(folder_id)
    assert search_files("confidential") == []
    assert privacy_report()["file_count"] == 0


def test_backup_restore_recovers_indexed_search_data(tmp_path, monkeypatch) -> None:
    database = tmp_path / "recallx.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(database))
    folder = tmp_path / "notes"
    folder.mkdir()
    _index_one_file(folder, "c" * 32, "private.txt", "restored searchable phrase")
    backup = tmp_path / "backup.sqlite3"
    backup_database(backup)

    from recallx_api.storage import reset_local_index

    reset_local_index()
    assert search_files("restored") == []
    restore_database(backup)

    assert [item["name"] for item in search_files("restored searchable")] == ["private.txt"]


def test_restore_rejects_non_recallx_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    invalid = tmp_path / "not-a-backup.sqlite3"
    invalid.write_text("not sqlite", encoding="utf-8")

    with pytest.raises((ValueError, OSError)):
        restore_database(invalid)
