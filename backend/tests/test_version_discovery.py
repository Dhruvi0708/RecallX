from recallx_api import main


def _version_file(file_id: int, name: str, text: str, content_hash: str) -> dict:
    return {
        "file_id": file_id,
        "folder_id": "docs",
        "folder_name": "Docs",
        "name": name,
        "relative_path": name,
        "extension": "txt",
        "category": "Document",
        "modified_at": "2026-12-01T12:00:00+00:00",
        "size_bytes": len(text),
        "text": text,
        "content_hash": content_hash,
        "image_hash": None,
    }


def test_version_discovery_separates_exact_hashes_from_similar_text(monkeypatch):
    words = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima mike november oscar papa"
    files = [
        _version_file(1, "exact-a.txt", words, "same-hash"),
        _version_file(2, "exact-b.txt", words, "same-hash"),
        _version_file(3, "draft.txt", words + " revised draft", "different-hash"),
    ]
    monkeypatch.setattr(main, "explore_files", lambda _limit: files)
    monkeypatch.setattr(main, "exact_duplicate_groups", lambda: [{"content_hash": "same-hash", "copies": 2, "files": [{"file_id": 1}, {"file_id": 2}]}])
    monkeypatch.setattr(main, "activity_timeline", lambda _limit: [])

    result = main.discover_versions()
    assert result["exact_duplicates"][0]["content_hash"] == "same-hash"
    assert result["near_duplicates"]
    assert {item["file_id"] for item in result["near_duplicates"][0]["files"]} == {1, 3}
    assert not any({item["file_id"] for item in pair["files"]} == {1, 2} for pair in result["near_duplicates"])
