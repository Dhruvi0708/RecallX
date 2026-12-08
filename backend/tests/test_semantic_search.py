import numpy as np
from fastapi import BackgroundTasks

from recallx_api import main as api
from recallx_api.embeddings import chunk_text
from recallx_api.storage import (
    begin_scan,
    begin_semantic_index,
    finish_scan,
    get_semantic_status,
    save_semantic_chunks,
    semantic_files_to_index,
    semantic_search,
    set_semantic_state,
    stage_files,
)


def test_chunks_overlap_without_losing_the_source_content() -> None:
    content = " ".join(f"word{index}" for index in range(400))

    chunks = chunk_text(content)

    assert len(chunks) > 1
    assert chunks[0].split()[-1] in chunks[1].split()[:30]
    assert "word0" in chunks[0]
    assert "word399" in chunks[-1]


def test_semantic_index_persists_vectors_and_retrieves_the_best_passage(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "library"
    folder.mkdir()
    folder_id, _ = begin_scan("c" * 32, folder)
    file = {
        "relative_path": "notes.md", "name": "notes.md", "extension": "MD", "category": "Code",
        "size_bytes": 64, "modified_at": "2026-01-01T00:00:00+00:00",
        "text_content": "A quiet garden with flowers and butterflies.",
    }
    stage_files("c" * 32, folder_id, [file])
    finish_scan("c" * 32, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 64,
        "errors_count": 0, "file_types": {"Code": 1},
    })

    assert get_semantic_status()["status"] == "disabled"
    assert begin_semantic_index("test-model") == 1
    pending = semantic_files_to_index("test-model")
    vector = np.asarray([1.0, 0.0, 0.0], dtype=np.float32)
    assert save_semantic_chunks(pending[0]["file_id"], "test-model", ["A quiet garden with flowers."], [vector]) == 1
    set_semantic_state("test-model", "ready", 1, 1, 1)

    matches = semantic_search("test-model", vector)

    assert len(matches) == 1
    assert matches[0]["name"] == "notes.md"
    assert matches[0]["snippet"] == "A quiet garden with flowers."
    assert matches[0]["score"] == 1.0
    assert semantic_files_to_index("test-model") == []


def test_semantic_index_job_and_search_route_use_local_passages(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    folder = tmp_path / "library"
    folder.mkdir()
    folder_id, _ = begin_scan("d" * 32, folder)
    stage_files("d" * 32, folder_id, [{
        "relative_path": "biology.txt", "name": "biology.txt", "extension": "TXT", "category": "Document",
        "size_bytes": 35, "modified_at": "2026-02-01T00:00:00+00:00", "text_content": "Plants turn sunlight into chemical energy.",
    }])
    finish_scan("d" * 32, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0, "total_bytes": 35,
        "errors_count": 0, "file_types": {"Document": 1},
    })
    monkeypatch.setattr(api, "prepare_model", lambda: object())
    monkeypatch.setattr(api, "chunk_text", lambda _: ["Plants turn sunlight into chemical energy."])
    monkeypatch.setattr(api, "embed_passages", lambda _: [np.asarray([1.0, 0.0, 0.0], dtype=np.float32)])
    monkeypatch.setattr(api, "embed_query", lambda _: np.asarray([1.0, 0.0, 0.0], dtype=np.float32))
    tasks = BackgroundTasks()

    started = api.start_semantic_index(tasks)
    task = tasks.tasks[0]
    task.func(*task.args, **task.kwargs)
    matches = api.search_semantically("How do plants get energy?", file_ids=None)

    assert api.get_semantic_index_job(started["job_id"])["status"] == "complete"
    assert get_semantic_status()["status"] == "ready"
    assert matches[0]["name"] == "biology.txt"
    assert matches[0]["score"] == 1.0


def test_hybrid_search_fuses_keyword_and_semantic_results(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    lexical = [{
        "file_id": 1, "name": "exact-match.txt", "relative_path": "exact-match.txt", "snippet": "exact keyword",
        "modified_at": "2026-01-01T00:00:00+00:00", "match_reasons": ["Exact keyword"], "feedback_rating": 0,
    }]
    semantic = [{
        "file_id": 2, "name": "related-notes.txt", "relative_path": "related-notes.txt", "snippet": "meaning match",
        "modified_at": "2026-01-02T00:00:00+00:00", "match_reasons": ["Related meaning"], "feedback_rating": 0,
    }]
    monkeypatch.setattr(api, "get_semantic_status", lambda: {"status": "ready"})
    monkeypatch.setattr(api, "search_files", lambda *_args, **_kwargs: lexical)
    monkeypatch.setattr(api, "query_semantic_index", lambda *_args, **_kwargs: semantic)
    monkeypatch.setattr(api, "embed_query", lambda _query: np.asarray([1.0, 0.0], dtype=np.float32))

    results = api.search_hybrid("How do these topics relate?")

    assert {item["name"] for item in results} == {"exact-match.txt", "related-notes.txt"}
    assert all(item["score"] > 0 for item in results)
    assert {reason for item in results for reason in item["match_reasons"]} == {"Exact keyword", "Related meaning"}
