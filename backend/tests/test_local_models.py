from pathlib import Path

import numpy as np

from recallx_api import storage, transcription, visual_search


def _index(tmp_path: Path, text: str = "base extracted text") -> tuple[int, str]:
    folder = tmp_path / "library"
    folder.mkdir(exist_ok=True)
    scan_id = "m" * 32
    folder_id, _ = storage.begin_scan(scan_id, folder)
    storage.stage_files(scan_id, folder_id, [{
        "relative_path": "recording.mp3", "name": "recording.mp3", "extension": "MP3",
        "category": "Document", "size_bytes": 42, "modified_at": "2026-01-01T00:00:00+00:00",
        "text_content": text, "content_hash": "source-hash-a",
    }])
    storage.finish_scan(scan_id, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0,
        "total_bytes": 42, "errors_count": 0, "file_types": {"Document": 1},
    })
    file_id = int(storage.privacy_report()["files"][0]["file_id"])
    return file_id, "source-hash-a"


def test_transcript_is_searchable_and_removal_restores_extracted_text(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)

    assert storage.save_media_transcript(file_id, source_hash, "local-model", "en", 8.0, "distinctive spoken phrase", [{"start": 0.0, "end": 2.0, "text": "distinctive spoken phrase"}])
    snippet = storage.search_files("distinctive spoken")[0]["snippet"].replace("[[", "").replace("]]", "")
    assert "distinctive spoken phrase" in snippet
    assert storage.media_transcript(file_id)["segments"][0]["start"] == 0.0

    storage.clear_media_transcripts()

    assert storage.search_files("distinctive spoken") == []
    assert storage.search_files("base extracted")
    assert storage.media_transcript(file_id) is None


def test_source_hash_change_invalidates_media_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)
    storage.save_media_transcript(file_id, source_hash, "local-model", "en", 3.0, "old transcript", [])
    with storage._connect() as connection:
        connection.execute("UPDATE files SET content_hash=?, text_content=? WHERE id=?", ("source-hash-b", "fresh re-extracted text", file_id))

    assert storage.media_transcript(file_id) is None
    assert storage.get_indexed_file_text(file_id) == "fresh re-extracted text"


def test_visual_search_rejects_wrong_embedding_dimensions(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)
    with __import__("pytest").raises(ValueError, match="invalid embedding"):
        storage.save_visual_embedding(file_id, "clip", source_hash, np.ones(4, dtype=np.float32))


def test_transcription_collects_timestamped_segments_and_stops(monkeypatch):
    class FakeModel:
        def transcribe(self, *_args, **_kwargs):
            return iter([type("Segment", (), {"start": 1.0, "end": 2.5, "text": " hello "})()]), type("Info", (), {"language": "en", "duration": 5.0})()

    monkeypatch.setattr(transcription, "prepare_model", lambda **_kwargs: FakeModel())
    result = transcription.transcribe_file(Path("fixture.wav"), __import__("threading").Event())
    assert result["text"] == "hello"
    assert result["segments"] == [{"start": 1.0, "end": 2.5, "text": "hello"}]
    assert result["language"] == "en"

    cancelled = __import__("threading").Event()
    cancelled.set()
    assert transcription.transcribe_file(Path("fixture.wav"), cancelled)["cancelled"]


def test_clip_model_load_never_permits_implicit_download():
    import pytest

    with pytest.raises(ValueError, match="cancellable model manager"):
        visual_search.prepare_clip_models(allow_download=True)


def test_clip_download_presence_checks_local_dir_cache_layout(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    vision = visual_search.visual_model_cache_path() / "clip-vit-b-32-vision"
    text = visual_search.visual_model_cache_path() / "clip-vit-b-32-text"
    vision.mkdir(parents=True)
    text.mkdir(parents=True)
    (vision / "model.onnx").write_bytes(b"vision")
    assert not visual_search.visual_models_available()
    (text / "model.onnx").write_bytes(b"text")
    assert visual_search.visual_models_available()


def test_optional_model_download_requires_explicit_confirmation(tmp_path, monkeypatch):
    import pytest
    from fastapi import BackgroundTasks, HTTPException
    from recallx_api import main

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    monkeypatch.setattr(visual_search, "visual_models_available", lambda: False)
    with pytest.raises(HTTPException) as visual_error:
        main.start_visual_index(main.LocalModelActionRequest(), BackgroundTasks())
    assert visual_error.value.status_code == 428

    monkeypatch.setattr(main.importlib.util, "find_spec", lambda _name: object())
    monkeypatch.setattr(transcription, "model_is_downloaded", lambda: False)
    with pytest.raises(HTTPException) as transcription_error:
        main.start_transcription_index(main.LocalModelActionRequest(), BackgroundTasks())
    assert transcription_error.value.status_code == 428
