from recallx_api import storage
import pytest


def _index(folder_id: str, relative_path: str, content_hash: str, name: str) -> int:
    storage.upsert_watched_file(folder_id, {
        "relative_path": relative_path, "name": name, "extension": ".txt", "category": "Document",
        "size_bytes": 12, "modified_at": "2026-12-09T10:00:00+00:00", "text_content": "curated file",
        "content_hash": content_hash,
    })
    with storage._connect() as connection:
        row = connection.execute("SELECT id FROM files WHERE folder_id=? AND relative_path=?", (folder_id, relative_path)).fetchone()
    return int(row["id"])


def test_saved_projects_persist_edits_and_reconnect_after_file_move(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_a, _ = storage.begin_scan("scan-a", tmp_path / "a")
    folder_b, _ = storage.begin_scan("scan-b", tmp_path / "b")
    old_id = _index(folder_a, "draft.md", "sha256-document", "draft.md")

    saved = storage.save_curated_projects([{
        "id": "manual:research", "name": "Research archive", "pinned": True,
        "members": [old_id], "excluded": [],
    }])
    assert saved[0]["name"] == "Research archive"
    assert saved[0]["pinned"] is True
    assert saved[0]["members"] == [old_id]

    storage.remove_watched_path(folder_a, "draft.md")
    new_id = _index(folder_b, "archive/draft.md", "sha256-document", "draft.md")
    reloaded = storage.get_curated_projects()[0]
    assert reloaded["members"] == [new_id]
    assert reloaded["missing_members"] == []

    edited = storage.save_curated_projects([{
        "id": "manual:research", "name": "Renamed research", "pinned": False,
        "members": [], "excluded": [new_id],
    }])[0]
    assert edited["name"] == "Renamed research"
    assert edited["pinned"] is False
    assert edited["excluded"] == [new_id]
    storage.remove_watched_path(folder_b, "archive/draft.md")
    preserved = storage.save_curated_projects([{
        "id": "manual:research", "name": "Renamed research", "pinned": True,
        "members": [], "excluded": [],
    }])[0]
    assert preserved["missing_members"] == ["draft.md"]
    assert storage.save_curated_projects([]) == []


def test_same_path_with_changed_content_does_not_steal_saved_identity(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_id, _ = storage.begin_scan("scan-a", tmp_path / "a")
    file_id = _index(folder_id, "notes.md", "old-content-hash", "notes.md")
    storage.save_curated_projects([{"id": "manual:notes", "name": "Notes", "members": [file_id]}])
    storage.remove_watched_path(folder_id, "notes.md")
    _index(folder_id, "notes.md", "new-content-hash", "notes.md")

    saved = storage.get_curated_projects()[0]
    assert saved["members"] == []
    assert saved["missing_members"] == ["notes.md"]


def test_cross_folder_move_pairs_hash_evidence_without_duplicate_create_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_a, _ = storage.begin_scan("scan-a", tmp_path / "a")
    folder_b, _ = storage.begin_scan("scan-b", tmp_path / "b")
    _index(folder_a, "old/report.txt", "unique-report-hash", "report.txt")

    storage.remove_watched_path(folder_a, "old/report.txt")
    storage.record_activity_event(folder_a, "old/report.txt", "deleted", "unique-report-hash")
    _index(folder_b, "new/report.txt", "unique-report-hash", "report.txt")
    storage.record_activity_event(folder_b, "new/report.txt", "created", "unique-report-hash")

    events = storage.activity_timeline()
    assert len(events) == 1
    assert events[0]["event_type"] == "moved"
    assert events[0]["related_path"] == "old/report.txt"
    assert events[0]["relative_path"] == "new/report.txt"


def test_cross_folder_move_pairs_create_first_event_order(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_a, _ = storage.begin_scan("scan-a", tmp_path / "a")
    folder_b, _ = storage.begin_scan("scan-b", tmp_path / "b")
    _index(folder_a, "old/report.txt", "unique-report-hash", "report.txt")
    _index(folder_b, "new/report.txt", "unique-report-hash", "report.txt")
    storage.record_activity_event(folder_b, "new/report.txt", "created", "unique-report-hash")
    storage.remove_watched_path(folder_a, "old/report.txt")
    storage.record_activity_event(folder_a, "old/report.txt", "deleted", "unique-report-hash")

    events = storage.activity_timeline()
    assert len(events) == 1
    assert events[0]["event_type"] == "moved"
    assert events[0]["related_path"] == "old/report.txt"
    assert events[0]["relative_path"] == "new/report.txt"


def test_identical_duplicate_content_is_not_guessed_as_cross_folder_move(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_a, _ = storage.begin_scan("scan-a", tmp_path / "a")
    folder_b, _ = storage.begin_scan("scan-b", tmp_path / "b")
    _index(folder_a, "copy.txt", "same-content-hash", "copy.txt")
    _index(folder_b, "existing-copy.txt", "same-content-hash", "existing-copy.txt")

    storage.record_activity_event(folder_b, "new-copy.txt", "created", "same-content-hash")
    events = storage.activity_timeline()
    assert len(events) == 1
    assert events[0]["event_type"] == "created"


def test_curated_project_api_validates_and_persists_payload(tmp_path, monkeypatch):
    from fastapi import HTTPException
    from recallx_api import main

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    result = main.replace_curated_projects(main.CuratedProjectsRequest(projects=[{
        "id": "topic:abc123", "name": "API workspace", "members": [], "excluded": [], "pinned": True,
    }]))
    assert result[0]["name"] == "API workspace"
    with pytest.raises(HTTPException) as error:
        main.replace_curated_projects(main.CuratedProjectsRequest(projects=[{
            "id": "invalid/id", "name": "Bad id", "members": [], "excluded": [],
        }]))
    assert error.value.status_code == 400
