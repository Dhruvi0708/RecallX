from pathlib import Path

import pytest

from recallx_api.storage import (
    backup_database,
    begin_scan,
    delete_indexed_folder,
    finish_scan,
    get_runtime_preferences,
    install_plugin,
    list_plugins,
    privacy_report,
    restore_database,
    remove_plugin,
    run_plugin_search,
    search_files,
    set_search_feedback,
    set_runtime_preferences,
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
    assert report["category_breakdown"] == [{"category": "Document", "file_count": 1, "size_bytes": len("confidential phrase")}]
    assert "confidential phrase" not in repr(report)


def test_folder_removal_deletes_its_indexed_search_content(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    folder_id = _index_one_file(folder, "b" * 32, "private.txt", "confidential phrase")

    assert delete_indexed_folder(folder_id)
    assert search_files("confidential") == []
    assert privacy_report()["file_count"] == 0


def test_search_cache_is_invalidated_after_folder_removal(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    folder_id = _index_one_file(folder, "cache" * 6, "private.txt", "distinctive cache invalidation phrase")

    assert [item["name"] for item in search_files("distinctive cache invalidation")] == ["private.txt"]
    assert delete_indexed_folder(folder_id)
    assert search_files("distinctive cache invalidation") == []


def test_search_feedback_updates_cached_result_immediately(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    _index_one_file(folder, "rank" * 8, "useful.txt", "ranking feedback distinctive terms")

    result = search_files("ranking feedback distinctive")
    assert result[0]["feedback_rating"] == 0
    set_search_feedback("ranking feedback distinctive", int(result[0]["file_id"]), 1)
    assert search_files("ranking feedback distinctive")[0]["feedback_rating"] == 1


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


def test_runtime_preferences_are_persisted_and_validated(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))

    assert get_runtime_preferences() == {"offline_mode": False, "processing_mode": "balanced"}
    assert set_runtime_preferences(True, "quiet") == {"offline_mode": True, "processing_mode": "quiet"}
    assert get_runtime_preferences() == {"offline_mode": True, "processing_mode": "quiet"}
    with pytest.raises(ValueError):
        set_runtime_preferences(False, "turbo")


def test_interrupted_scan_recovery_discards_uncommitted_data(tmp_path, monkeypatch) -> None:
    database = tmp_path / "recallx.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(database))
    folder = tmp_path / "notes"
    folder.mkdir()
    scan_id = "d" * 32
    folder_id, _ = begin_scan(scan_id, folder)
    stage_files(scan_id, folder_id, [{
        "relative_path": "partial.txt", "name": "partial.txt", "extension": "TXT", "category": "Document",
        "size_bytes": 15, "modified_at": "2026-01-01T00:00:00+00:00", "text_content": "crash only content",
    }])

    from recallx_api import storage

    storage._READY_PATHS.discard(str(database.resolve()))
    recovered = storage.get_saved_scan(scan_id)

    assert recovered is not None
    assert recovered["status"] == "interrupted"
    assert search_files("crash only content") == []


def test_failed_scan_commit_rolls_back_to_previous_complete_index(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "notes"
    folder.mkdir()
    _index_one_file(folder, "h" * 32, "old.txt", "old committed search content")
    scan_id = "i" * 32
    folder_id, _ = begin_scan(scan_id, folder)
    stage_files(scan_id, folder_id, [{
        "relative_path": "new.txt", "name": "new.txt", "extension": "TXT", "category": "Document",
        "size_bytes": 20, "modified_at": "2026-04-01T00:00:00+00:00", "text_content": "new staged search content",
    }])

    from recallx_api import storage

    def fail_before_commit(_connection):
        raise RuntimeError("simulated transaction failure")

    monkeypatch.setattr(storage, "_prune_extraction_cache", fail_before_commit)
    with pytest.raises(RuntimeError, match="simulated transaction failure"):
        finish_scan(scan_id, folder_id, {
            "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 20,
            "errors_count": 0, "file_types": {"Document": 1},
        })

    assert [row["name"] for row in search_files("old committed")] == ["old.txt"]
    assert search_files("new staged") == []


def test_declarative_plugin_can_run_local_search_and_rejects_code(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "research"
    folder.mkdir()
    _index_one_file(folder, "e" * 32, "paper.txt", "research literature findings")
    manifest = {
        "schema_version": 1,
        "id": "org.example.research",
        "name": "Research shortcuts",
        "version": "1.0.0",
        "description": "Read-only local research searches.",
        "permissions": ["search:read"],
        "actions": [{"id": "papers", "label": "Find papers", "query": "research literature", "filters": {"category": "Document"}}],
    }

    assert install_plugin(manifest)["enabled"] is True
    assert [plugin["id"] for plugin in list_plugins()] == ["org.example.research"]
    assert [result["name"] for result in run_plugin_search("org.example.research", "papers")] == ["paper.txt"]
    with pytest.raises(ValueError):
        install_plugin({**manifest, "entry_point": "plugin.py"})
    assert remove_plugin("org.example.research") is True
