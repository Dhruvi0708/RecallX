from recallx_api import storage


def test_activity_session_presents_move_paths_as_one_event(monkeypatch):
    from recallx_api import main

    monkeypatch.setattr(main, "activity_timeline", lambda _limit: [{
        "id": 1,
        "file_id": 9,
        "folder_id": "folder-a",
        "folder_name": "Work",
        "relative_path": "new/notes.md",
        "related_path": "old/notes.md",
        "event_type": "moved",
        "observed_at": "2026-12-08T10:00:00+00:00",
    }])

    session = main.discover_activity()["sessions"][0]
    assert session["event_types"] == {"moved": 1}
    assert session["files"] == ["old/notes.md → new/notes.md"]


def test_activity_opt_out_clears_history_and_stops_new_events(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_id, _ = storage.begin_scan("activity-scan", tmp_path)
    storage.record_activity_event(folder_id, "notes/one.md", "created")
    assert len(storage.activity_timeline()) == 1

    storage.set_activity_preferences(False, 90)
    storage.record_activity_event(folder_id, "notes/two.md", "modified")

    assert storage.get_activity_preferences() == {"enabled": False, "retention_days": 90}
    assert storage.activity_timeline() == []


def test_activity_retention_discards_expired_events(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder_id, _ = storage.begin_scan("activity-scan", tmp_path)
    with storage._connect() as connection:
        connection.execute(
            "INSERT INTO activity_events(folder_id, relative_path, event_type, observed_at) VALUES (?, ?, ?, ?)",
            (folder_id, "old.md", "modified", (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()),
        )
    storage.set_activity_preferences(True, 7)
    storage.record_activity_event(folder_id, "current.md", "created")

    assert [event["relative_path"] for event in storage.activity_timeline()] == ["current.md"]
