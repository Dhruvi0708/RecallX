from recallx_api.storage import begin_scan, finish_scan, search_files, stage_files


def _index_fixture(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "library"
    folder.mkdir()
    scan_id = "b" * 32
    folder_id, _ = begin_scan(scan_id, folder)
    files = [
        {
            "relative_path": "alpha.txt", "name": "alpha.txt", "extension": "TXT", "category": "Document",
            "size_bytes": 120, "modified_at": "2026-01-10T12:00:00+00:00",
            "text_content": "alpha beta project confidential phrase",
            "page_texts": ["alpha beta project confidential phrase", "second page unrelated"],
        },
        {
            "relative_path": "gamma.pdf", "name": "gamma.pdf", "extension": "PDF", "category": "Document",
            "size_bytes": 800, "modified_at": "2026-02-10T12:00:00+00:00",
            "text_content": "alpha gamma project report",
        },
        {
            "relative_path": "screen.png", "name": "screen.png", "extension": "PNG", "category": "Image",
            "size_bytes": 300, "modified_at": "2026-03-10T12:00:00+00:00",
            "text_content": "gamma capture",
        },
        {
            "relative_path": "deck.pptx", "name": "deck.pptx", "extension": "PPTX", "category": "Document",
            "size_bytes": 1000, "modified_at": "2026-03-11T12:00:00+00:00",
            "text_content": "blue background computer networks",
        },
    ]
    stage_files(scan_id, folder_id, files)
    finish_scan(scan_id, folder_id, {
        "files_seen": 4, "supported_count": 4, "unsupported_count": 0, "total_bytes": 2220,
        "errors_count": 0, "file_types": {"Document": 3, "Image": 1},
    })
    return folder_id


def test_search_supports_phrase_boolean_and_typo_tolerance(tmp_path, monkeypatch):
    _index_fixture(tmp_path, monkeypatch)

    assert [row["name"] for row in search_files('"alpha beta project"')] == ["alpha.txt"]
    assert {row["name"] for row in search_files("alpha AND beta")} == {"alpha.txt"}
    assert {row["name"] for row in search_files("alpha OR gamma")} == {"alpha.txt", "gamma.pdf", "screen.png"}
    assert {row["name"] for row in search_files("alpha NOT gamma")} == {"alpha.txt"}
    typo = search_files("alhpa")
    assert typo and typo[0]["name"] == "alpha.txt" and typo[0]["fuzzy_match"] is True
    assert typo[0]["query_suggestion"] == "alpha"


def test_plain_prose_uses_bounded_related_term_fallback_only_after_strict_miss(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "natural-search.sqlite3"))
    folder = tmp_path / "natural-library"
    folder.mkdir()
    scan_id = "d" * 32
    folder_id, _ = begin_scan(scan_id, folder)
    files = [
        {"relative_path": "customer-call.txt", "name": "customer-call.txt", "extension": "TXT", "category": "Document",
         "size_bytes": 100, "modified_at": "2026-12-01T12:00:00+00:00",
         "text_content": "Customer considered leaving after slow onboarding with a renewal concern."},
        {"relative_path": "customer-list.txt", "name": "customer-list.txt", "extension": "TXT", "category": "Document",
         "size_bytes": 80, "modified_at": "2026-12-02T12:00:00+00:00",
         "text_content": "A customer list and account directory."},
    ]
    stage_files(scan_id, folder_id, files)
    finish_scan(scan_id, folder_id, {"files_seen": 2, "supported_count": 2, "unsupported_count": 0,
                                    "total_bytes": 180, "errors_count": 0, "file_types": {"TXT": 2}})

    relaxed = search_files("who thought this customer might leave after slow setup")
    assert [row["name"] for row in relaxed] == ["customer-call.txt"]
    assert relaxed[0]["relaxed_match"] is True
    assert relaxed[0]["match_reasons"][0] == "Matched related search terms"
    assert search_files("quasar submarine coordinates") == []
    # Explicit Boolean and exact-phrase intent stays strict and never drops terms.
    assert search_files('customer AND "submarine coordinates"') == []


def test_search_combines_metadata_scope_and_source_references(tmp_path, monkeypatch):
    folder_id = _index_fixture(tmp_path, monkeypatch)
    candidates = search_files("alpha", folder_id=folder_id, category="Document", modified_after="2026-01-01", modified_before="2026-01-31", min_size=100, max_size=200, extension="txt")

    assert len(candidates) == 1
    assert candidates[0]["name"] == "alpha.txt"
    assert "[[alpha]]" in candidates[0]["snippet"]
    assert candidates[0]["source_references"] == ["Page 1"]
    selected = search_files("alpha", file_ids=[int(candidates[0]["file_id"])])
    assert [row["name"] for row in selected] == ["alpha.txt"]
    assert search_files("alpha", file_ids=[]) == []


def test_search_rejects_inverted_size_range(tmp_path, monkeypatch):
    _index_fixture(tmp_path, monkeypatch)

    try:
        search_files("alpha", min_size=900, max_size=100)
    except ValueError as error:
        assert "Minimum size" in str(error)
    else:
        raise AssertionError("An inverted file-size range should be rejected.")


def test_presentation_scope_includes_only_ppt_and_pptx(tmp_path, monkeypatch):
    _index_fixture(tmp_path, monkeypatch)

    assert [row["name"] for row in search_files("blue background", category="Presentation")] == ["deck.pptx"]
    assert search_files("alpha", category="Presentation") == []


def test_search_cache_isolated_between_database_files(tmp_path, monkeypatch):
    first_database = tmp_path / "first.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(first_database))
    first_root = tmp_path / "first"
    first_root.mkdir()
    first_scan = "c" * 32
    first_folder, _ = begin_scan(first_scan, first_root)
    stage_files(first_scan, first_folder, [{
        "relative_path": "first.txt", "name": "first.txt", "extension": "TXT", "category": "Document",
        "size_bytes": 21, "modified_at": "2026-01-01T00:00:00+00:00", "text_content": "database cache isolation",
    }])
    finish_scan(first_scan, first_folder, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 21,
        "errors_count": 0, "file_types": {"Document": 1},
    })
    assert [row["name"] for row in search_files("database cache isolation")] == ["first.txt"]

    second_database = tmp_path / "second.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(second_database))
    assert search_files("database cache isolation") == []
