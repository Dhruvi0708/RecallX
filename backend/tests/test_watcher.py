from pathlib import Path

import pytest
from watchdog.events import FileModifiedEvent, FileMovedEvent

from recallx_api import watcher as watcher_module
from recallx_api.storage import activity_timeline, begin_scan, finish_scan, pending_indexing_events, search_files, stage_files
from recallx_api.watcher import FolderWatcher, _FolderHandler


def _seed_file(root: Path, monkeypatch, relative: str, text: str) -> str:
    database = root.parent / "recallx.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(database))
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    scan_id = "a" * 32
    folder_id, _ = begin_scan(scan_id, root)
    stage_files(scan_id, folder_id, [{
        "relative_path": relative, "name": path.name, "extension": path.suffix.lstrip(".").upper(),
        "category": "Document", "size_bytes": path.stat().st_size,
        "modified_at": "2026-01-01T00:00:00+00:00", "text_content": text,
    }])
    finish_scan(scan_id, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0,
        "total_bytes": path.stat().st_size, "errors_count": 0, "file_types": {"Document": 1},
    })
    return folder_id


def test_watcher_create_modify_move_and_delete_converge_to_disk(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "before.txt", "alpha initial searchable phrase")
    watcher = FolderWatcher()

    created = root / "created.txt"
    created.write_text("newly created watcher content", encoding="utf-8")
    watcher._apply((folder_id, str(root), "created.txt", "sync", False))
    assert search_files("created watcher")[0]["name"] == "created.txt"

    created.write_text("updated watcher replacement", encoding="utf-8")
    watcher._apply((folder_id, str(root), "created.txt", "sync", False))
    assert search_files("newly created") == []
    assert search_files("updated replacement")[0]["name"] == "created.txt"

    moved = root / "moved.txt"
    created.rename(moved)
    watcher._apply((folder_id, str(root), "created.txt", "delete", False))
    watcher._apply((folder_id, str(root), "moved.txt", "sync", False))
    assert search_files("updated replacement")[0]["name"] == "moved.txt"

    moved.unlink()
    watcher._apply((folder_id, str(root), "moved.txt", "delete", False))
    assert search_files("updated replacement") == []


def test_file_move_is_a_single_observed_activity_with_both_paths(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "before.txt", "alpha move searchable phrase")
    before = root / "before.txt"
    after = root / "after.txt"
    before.rename(after)
    watcher = FolderWatcher()
    handler = _FolderHandler(watcher, folder_id, root)

    handler.on_moved(FileMovedEvent(str(before), str(after)))
    queued = pending_indexing_events()
    assert [event["event_type"] for event in queued] == ["move_delete", "move_sync"]
    watcher._apply((folder_id, str(root), "before.txt", "move_delete", False))
    watcher._apply((folder_id, str(root), "after.txt", "move_sync", False))

    assert search_files("move searchable")[0]["name"] == "after.txt"
    events = activity_timeline()
    moves = [event for event in events if event["event_type"] == "moved"]
    assert len(moves) == 1
    assert moves[0]["related_path"] == "before.txt"
    assert moves[0]["relative_path"] == "after.txt"
    assert not any(event["event_type"] in {"created", "deleted"} for event in events)


def test_locked_or_failing_incremental_extraction_keeps_previous_index(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "notes.txt", "previous stable indexed text")
    (root / "notes.txt").write_text("replacement cannot currently be read", encoding="utf-8")

    def fail_read(_root, _path):
        raise PermissionError("do not expose this local path")

    monkeypatch.setattr(watcher_module, "index_file", fail_read)
    watcher = FolderWatcher()
    with pytest.raises(PermissionError):
        watcher._apply((folder_id, str(root), "notes.txt", "sync", False))

    assert search_files("previous stable")
    assert search_files("replacement currently read") == []


def test_ignore_file_change_resyncs_and_removes_or_restores_members(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "private/secret.txt", "private searchable memory")
    (root / "public.txt").write_text("public searchable memory", encoding="utf-8")
    watcher = FolderWatcher()
    handler = _FolderHandler(watcher, folder_id, root)
    ignore_file = root / ".recallxignore"

    ignore_file.write_text("private/\n", encoding="utf-8")
    handler.on_modified(FileModifiedEvent(str(ignore_file)))
    event = pending_indexing_events()[0]
    assert event["relative_path"] == "."
    assert event["event_type"] == "sync_tree"
    watcher._apply((folder_id, str(root), ".", "sync_tree", True))
    assert search_files("private searchable") == []
    assert search_files("public searchable")[0]["name"] == "public.txt"

    ignore_file.write_text("", encoding="utf-8")
    handler.on_modified(FileModifiedEvent(str(ignore_file)))
    watcher._apply((folder_id, str(root), ".", "sync_tree", True))
    assert search_files("private searchable")[0]["name"] == "secret.txt"


def test_reconcile_does_not_delete_indexed_files_under_unreadable_directories(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "restricted/known.txt", "do not remove unreadable index")
    watcher = FolderWatcher()

    def fake_walk(path, onerror):
        onerror(PermissionError(13, "inaccessible", str(root / "restricted")))
        yield str(root), [], []

    monkeypatch.setattr(watcher_module.os, "walk", fake_walk)
    watcher._reconcile(folder_id, str(root))

    assert search_files("unreadable index")[0]["name"] == "known.txt"
    assert not [item for item in pending_indexing_events() if item["event_type"] == "delete"]


def test_directory_resync_does_not_delete_files_in_unreadable_subfolders(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "restricted/known.txt", "resync protects unreadable file")
    watcher = FolderWatcher()

    def fake_walk(path, onerror):
        onerror(PermissionError(13, "inaccessible", str(root / "restricted")))
        yield str(root), [], []

    monkeypatch.setattr(watcher_module.os, "walk", fake_walk)
    watcher._apply((folder_id, str(root), ".", "sync_tree", True))

    assert search_files("resync protects unreadable")[0]["name"] == "known.txt"


def test_folder_recovery_runs_outside_startup_call_and_stops_cleanly(tmp_path, monkeypatch) -> None:
    root = tmp_path / "library"
    root.mkdir()
    folder_id = _seed_file(root, monkeypatch, "known.txt", "background recovery")
    watcher = FolderWatcher()
    resumed = []
    monkeypatch.setattr(watcher_module, "list_watched_folders", lambda: [{"folder_id": folder_id, "path": str(root)}])
    monkeypatch.setattr(watcher_module, "pending_indexing_events", lambda: [])
    monkeypatch.setattr(watcher, "watch", lambda current_id, path: resumed.append((current_id, path)))

    watcher.start()
    assert watcher.bootstrap_worker is not None
    watcher.bootstrap_worker.join(timeout=2)
    watcher.stop()

    assert resumed == [(folder_id, str(root))]
    assert watcher.worker is not None and not watcher.worker.is_alive()


def test_network_folders_are_retried_by_periodic_reconciliation(monkeypatch) -> None:
    watcher = FolderWatcher()
    resumed = []
    monkeypatch.setattr(watcher_module, "list_watched_folders", lambda: [
        {"folder_id": "remote", "path": r"\\server\share\RecallX"},
        {"folder_id": "local", "path": "C:/RecallX"},
    ])
    monkeypatch.setattr(watcher, "watch", lambda folder_id, path: resumed.append((folder_id, path)))

    watcher._reconcile_network_and_removable_folders()

    assert resumed == [("remote", r"\\server\share\RecallX")]
