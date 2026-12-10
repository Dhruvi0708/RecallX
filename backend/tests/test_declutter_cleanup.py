import hashlib
from pathlib import Path

import pytest

from recallx_api import main
from recallx_api.storage import activity_timeline, begin_scan, finish_scan, get_indexed_file_identity, remove_indexed_file, search_files, stage_files


def _indexed_doc(tmp_path, monkeypatch):
    root = tmp_path / "library"
    root.mkdir()
    source = root / "candidate.txt"
    source.write_text("candidate text for cleanup identity", encoding="utf-8")
    body = source.read_bytes()
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    scan_id = "e" * 32
    folder_id, _ = begin_scan(scan_id, root)
    stage_files(scan_id, folder_id, [{
        "relative_path": source.name, "name": source.name, "extension": "TXT", "category": "Document",
        "size_bytes": len(body), "modified_at": "2026-01-01T00:00:00+00:00", "text_content": body.decode(),
        "content_hash": hashlib.sha256(body).hexdigest(),
    }])
    finish_scan(scan_id, folder_id, {"files_seen": 1, "supported_count": 1, "unsupported_count": 0,
                                     "total_bytes": len(body), "errors_count": 0, "file_types": {"Document": 1}})
    return source, search_files("candidate text cleanup identity")[0]["file_id"], hashlib.sha256(body).hexdigest()


def test_cleanup_location_exposes_indexed_hash_and_delete_records_observed_activity(tmp_path, monkeypatch):
    source, file_id, digest = _indexed_doc(tmp_path, monkeypatch)
    location = main.indexed_file_location(file_id)
    assert Path(location["path"]) == source.resolve()
    assert location["content_hash"] == digest
    assert int(location["size_bytes"]) == source.stat().st_size

    assert remove_indexed_file(file_id)
    assert search_files("candidate text cleanup identity") == []
    events = activity_timeline()
    assert len(events) == 1
    assert events[0]["event_type"] == "deleted"
    assert events[0]["relative_path"] == source.name
    assert events[0]["file_id"] is None
    assert source.exists()  # index cleanup alone never deletes the original file


def test_indexed_file_path_rejects_symlink_retarget_after_scan(tmp_path, monkeypatch):
    source, file_id, _ = _indexed_doc(tmp_path, monkeypatch)
    destination = source.with_name("other.txt")
    source.rename(destination)
    try:
        source.symlink_to(destination)
    except OSError as error:
        pytest.skip(f"Symlink creation is not permitted in this environment: {error}")

    with pytest.raises(ValueError, match="symbolic link or reparse point"):
        get_indexed_file_identity(file_id)
