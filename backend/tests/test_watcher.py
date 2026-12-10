from pathlib import Path

import pytest
from watchdog.events import DirMovedEvent, FileModifiedEvent, FileMovedEvent

from recallx_api import watcher as watcher_module
from recallx_api.storage import activity_timeline, begin_scan, finish_scan, get_curated_projects, pending_indexing_events, save_curated_projects, search_files, stage_files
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


@pytest.mark.parametrize("cross_root", [False, True])
def test_directory_move_preserves_nested_file_ids_and_project_members(tmp_path, monkeypatch, cross_root):
    source_root = tmp_path / "source-library"
    destination_root = tmp_path / "destination-library" if cross_root else source_root
    source_root.mkdir()
    if cross_root:
        destination_root.mkdir()
    source_dir = source_root / "old-project"
    (source_dir / "nested").mkdir(parents=True)
    contents = {"first.txt": "unique first identity", "nested/second.txt": "unique nested identity",
                "duplicate-a.txt": "same duplicate bytes", "duplicate-b.txt": "same duplicate bytes"}
    items = []
    for relative, text in contents.items():
        path = source_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        items.append({"relative_path": f"old-project/{relative}", "name": path.name, "extension": "TXT", "category": "Document",
                      "size_bytes": path.stat().st_size, "modified_at": "2026-01-01T00:00:00+00:00", "text_content": text,
                      "content_hash": __import__("hashlib").sha256(text.encode()).hexdigest()})
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    scan_id = "b" * 32
    source_id, _ = begin_scan(scan_id, source_root)
    stage_files(scan_id, source_id, items)
    finish_scan(scan_id, source_id, {"files_seen": 4, "supported_count": 4, "unsupported_count": 0, "total_bytes": 100,
                                     "errors_count": 0, "file_types": {"Document": 4}})
    destination_id = source_id
    if cross_root:
        dest_scan_id = "c" * 32
        destination_id, _ = begin_scan(dest_scan_id, destination_root)
        finish_scan(dest_scan_id, destination_id, {"files_seen": 0, "supported_count": 0, "unsupported_count": 0, "total_bytes": 0,
                                                     "errors_count": 0, "file_types": {}})
    old_files = search_files("identity") + search_files("duplicate bytes")
    ids_by_name = {row["name"]: row["file_id"] for row in old_files}
    save_curated_projects([{"id": "project-dir-move", "name": "Project move", "members": list(ids_by_name.values()), "excluded": []}])

    target_dir = destination_root / "renamed-project"
    source_dir.rename(target_dir)
    watcher = FolderWatcher()
    handler = _FolderHandler(watcher, source_id, source_root)
    handler.on_moved(DirMovedEvent(str(source_dir), str(target_dir)))
    event = next(item for item in pending_indexing_events() if item["event_type"] == "move_tree")
    assert event["destination_folder_id"] == destination_id
    assert event["destination_relative_path"] == "renamed-project"
    watcher._apply((source_id, str(source_root), str(event["relative_path"]), "move_tree", True,
                    str(event["destination_folder_id"]), str(event["destination_relative_path"])))

    new_files = search_files("identity") + search_files("duplicate bytes")
    assert {row["name"]: row["file_id"] for row in new_files} == ids_by_name
    assert len(get_curated_projects()[0]["members"]) == 4
    assert get_curated_projects()[0]["missing_members"] == []
    events = [row for row in activity_timeline() if row["event_type"] == "moved"]
    assert len(events) == 4
    assert len({(row["folder_id"], row["relative_path"], row["related_path"]) for row in events}) == 4


def test_directory_move_keeps_unreadable_destination_reference_and_reconciles_readable_file(tmp_path, monkeypatch):
    root = tmp_path / "library"
    root.mkdir()
    old = root / "old"
    (old / "restricted").mkdir(parents=True)
    (old / "visible.txt").write_text("visible stable content", encoding="utf-8")
    (old / "restricted" / "hidden.txt").write_text("hidden stable content", encoding="utf-8")
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    scan_id = "d" * 32
    folder_id, _ = begin_scan(scan_id, root)
    rows = []
    for relative, contents in (("old/visible.txt", "visible stable content"), ("old/restricted/hidden.txt", "hidden stable content")):
        path = root / relative
        rows.append({"relative_path": relative, "name": path.name, "extension": "TXT", "category": "Document",
                     "size_bytes": path.stat().st_size, "modified_at": "2026-01-01T00:00:00+00:00",
                     "text_content": contents, "content_hash": __import__("hashlib").sha256(contents.encode()).hexdigest()})
    stage_files(scan_id, folder_id, rows)
    finish_scan(scan_id, folder_id, {"files_seen": 2, "supported_count": 2, "unsupported_count": 0, "total_bytes": 44,
                                     "errors_count": 0, "file_types": {"Document": 2}})
    projects = save_curated_projects([{"id": "partial-move", "name": "Partial move", "members": [row["file_id"] for row in search_files("stable content")], "excluded": []}])
    ids = {row["name"]: row["file_id"] for row in search_files("stable content")}

    destination = root / "new"
    old.rename(destination)
    watcher = FolderWatcher()
    handler = _FolderHandler(watcher, folder_id, root)
    handler.on_moved(DirMovedEvent(str(old), str(destination)))
    event = next(item for item in pending_indexing_events() if item["event_type"] == "move_tree")
    real_walk = watcher_module.os.walk

    def partially_visible_walk(path, onerror=None, **kwargs):
        def fail(error):
            if onerror:
                onerror(error)
        for current, directories, files in real_walk(path, onerror=fail, **kwargs):
            if Path(current) == destination and "restricted" in directories:
                directories.remove("restricted")
                fail(PermissionError(13, "inaccessible", str(destination / "restricted")))
            yield current, directories, files

    monkeypatch.setattr(watcher_module.os, "walk", partially_visible_walk)
    watcher._apply((folder_id, str(root), str(event["relative_path"]), "move_tree", True,
                    str(event["destination_folder_id"]), str(event["destination_relative_path"])))
    visible = search_files("visible stable")
    hidden = search_files("hidden stable")
    assert visible[0]["file_id"] == ids["visible.txt"]
    assert hidden[0]["file_id"] == ids["hidden.txt"]
    project = get_curated_projects()[0]
    assert len(project["members"]) == 2
    assert project["missing_members"] == []
    assert projects[0]["id"] == project["id"]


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
