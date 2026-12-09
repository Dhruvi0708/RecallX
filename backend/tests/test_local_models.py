from pathlib import Path

import numpy as np

from recallx_api import main, storage, transcription, visual_search


def _index(tmp_path: Path, text: str = "base extracted text", category: str = "Document", extension: str = "MP3") -> tuple[int, str]:
    folder = tmp_path / "library"
    folder.mkdir(exist_ok=True)
    scan_id = "m" * 32
    folder_id, _ = storage.begin_scan(scan_id, folder)
    storage.stage_files(scan_id, folder_id, [{
        "relative_path": f"recording.{extension.lower()}", "name": f"recording.{extension.lower()}", "extension": extension,
        "category": category, "size_bytes": 42, "modified_at": "2026-01-01T00:00:00+00:00",
        "text_content": text, "content_hash": "source-hash-a",
    }])
    storage.finish_scan(scan_id, folder_id, {
        "files_seen": 1, "supported_count": 1, "unsupported_count": 0,
        "total_bytes": 42, "errors_count": 0, "file_types": {category: 1},
    })
    file_id = int(storage.privacy_report()["files"][0]["file_id"])
    return file_id, "source-hash-a"


def test_transcript_is_searchable_and_removal_restores_extracted_text(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)

    assert storage.save_media_transcript(file_id, source_hash, "local-model", "en", 8.0, "distinctive spoken phrase", [{"start": 0.0, "end": 2.0, "text": "distinctive spoken phrase"}])
    result = storage.search_files("distinctive spoken")[0]
    snippet = result["snippet"].replace("[[", "").replace("]]", "")
    assert "distinctive spoken phrase" in snippet
    assert "Audio at 00:00" in result["source_references"]
    assert storage.media_transcript(file_id)["segments"][0]["start"] == 0.0

    storage.clear_media_transcripts()

    assert storage.search_files("distinctive spoken") == []
    assert storage.search_files("base extracted")
    assert storage.media_transcript(file_id) is None


def test_transcript_api_exposes_seekable_segments_and_returns_404_when_stale(tmp_path, monkeypatch):
    from fastapi import HTTPException
    import pytest

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)
    segments = [{"start": 12.5, "end": 14.0, "text": "spoken phrase"}]
    storage.save_media_transcript(file_id, source_hash, "local-model", "en", 20.0, "spoken phrase", segments)

    assert main.get_media_transcript(file_id)["segments"] == segments
    storage.clear_media_transcripts()
    with pytest.raises(HTTPException) as missing:
        main.get_media_transcript(file_id)
    assert missing.value.status_code == 404


def test_source_hash_change_invalidates_media_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path)
    storage.save_media_transcript(file_id, source_hash, "local-model", "en", 3.0, "old transcript", [])
    with storage._connect() as connection:
        connection.execute("UPDATE files SET content_hash=?, text_content=? WHERE id=?", ("source-hash-b", "fresh re-extracted text", file_id))

    assert storage.media_transcript(file_id) is None
    assert storage.get_indexed_file_text(file_id) == "fresh re-extracted text"


def test_video_frame_embeddings_are_versioned_searchable_and_invalidated(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path, category="Document", extension="MP4")
    assert storage.set_video_frame_interval(15) == 15
    assert storage.get_video_frame_interval() == 15
    model = visual_search.CLIP_INDEX_MODEL
    assert storage.video_index_totals(model, 15) == {"indexed_files": 0, "total_files": 1, "pending_files": 1}

    vector = np.zeros(512, dtype=np.float32)
    vector[11] = 1
    assert storage.save_video_frame_index(file_id, source_hash, model, 15, [(35.8, vector), (61.0, vector)])
    results = storage.video_frame_embedding_search(model, vector)
    assert len(results) == 1
    assert results[0]["source_references"] == ["Frame at 00:35"]
    assert "Visual match at 00:35" in results[0]["snippet"]
    assert storage.video_index_totals(model, 15) == {"indexed_files": 1, "total_files": 1, "pending_files": 0}

    storage.set_local_model_preference("visual_search_enabled", True)
    monkeypatch.setattr(main, "visual_models_available", lambda: True)
    monkeypatch.setattr(main, "prepare_clip_models", lambda **_kwargs: None)
    monkeypatch.setattr(main, "clip_text_embedding", lambda _query: vector)
    api_results = main.search_library(q="person walking", extension="MP4", file_ids=[])
    assert api_results[0]["source_references"] == ["Frame at 00:35"]
    assert api_results[0]["match_type"] == "visual"

    with storage._connect() as connection:
        connection.execute("UPDATE files SET content_hash=? WHERE id=?", ("source-hash-b", file_id))
    assert storage.video_frame_embedding_search(model, vector) == []
    assert storage.video_index_totals("clip-v1", 15)["pending_files"] == 1


def test_video_frame_query_uses_same_local_clip_embedding_without_real_weights(monkeypatch):
    monkeypatch.setattr(main, "get_local_model_preferences", lambda: {"visual_search_enabled": True})
    monkeypatch.setattr(main, "visual_models_available", lambda: True)
    monkeypatch.setattr(main, "prepare_clip_models", lambda **_kwargs: None)
    monkeypatch.setattr(main, "clip_text_embedding", lambda _query: np.ones(512, dtype=np.float32))
    monkeypatch.setattr(main, "visual_embedding_search", lambda *_args, **_kwargs: [])
    expected = [{"file_id": 42, "score": 0.9, "source_references": ["Frame at 00:15"]}]
    monkeypatch.setattr(main, "video_frame_embedding_search", lambda *_args, **kwargs: expected if kwargs.get("extension") == "MP4" else [])

    assert main._visual_query_results("a person walking", extension="MP4") == expected
    assert main._visual_query_results("blue screenshot", category="Image") == []


def test_video_frame_sampling_is_bounded_and_cancellable(tmp_path, monkeypatch):
    import sys
    import types
    class Capture:
        def __init__(self, _path): self.position = 0; self.released = False
        def isOpened(self): return True
        def get(self, key): return 1.0 if key == 5 else 30.0 if key == 7 else 0.0
        def set(self, _key, value): self.position = value / 1000
        def read(self): return True, np.zeros((16, 16, 3), dtype=np.uint8)
        def release(self): self.released = True
    fake_cv2 = types.SimpleNamespace(VideoCapture=Capture, CAP_PROP_FPS=5, CAP_PROP_FRAME_COUNT=7, CAP_PROP_POS_MSEC=0,
        resize=lambda frame, _size, interpolation=None: frame, INTER_AREA=1,
        imwrite=lambda path, _frame: Path(path).write_bytes(b"frame") > 0)
    monkeypatch.setitem(sys.modules, "cv2", fake_cv2)
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    monkeypatch.setattr(main, "clip_image_embedding", lambda _path: np.ones(512, dtype=np.float32))
    video = tmp_path / "scene.mp4"
    video.write_bytes(b"bounded fixture")
    frames, interrupted = main._embed_video_frames({"path": str(video)}, 10, __import__("threading").Event())
    assert [seconds for seconds, _vector in frames] == [0.0, 10.0, 20.0]
    assert len(frames) <= 120
    assert not interrupted

    cancelled = __import__("threading").Event()
    cancelled.set()
    partial, interrupted = main._embed_video_frames({"path": str(video)}, 10, cancelled)
    assert partial == []
    assert interrupted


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


def test_clip_encoder_embeddings_are_unit_normalized():
    class Encoder:
        def embed(self, *_args, **_kwargs):
            return iter([np.ones(512, dtype=np.float32) * 3])

        def query_embed(self, *_args, **_kwargs):
            return iter([np.ones(512, dtype=np.float32) * 4])

    visual_search._image_encoder = Encoder()
    visual_search._text_encoder = Encoder()
    assert np.isclose(np.linalg.norm(visual_search.clip_image_embedding("image.png")), 1.0)
    assert np.isclose(np.linalg.norm(visual_search.clip_text_embedding("a house")), 1.0)


def test_visual_embedding_persistence_normalizes_to_unit_vector(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    file_id, source_hash = _index(tmp_path, category="Image", extension="PNG")
    storage.save_visual_embedding(file_id, "clip@revision", source_hash, np.ones(512, dtype=np.float32) * 7)
    with storage._connect() as connection:
        row = connection.execute("SELECT embedding FROM visual_embeddings WHERE file_id=?", (file_id,)).fetchone()
    stored = np.frombuffer(row["embedding"], dtype="<f4")
    assert np.isclose(np.linalg.norm(stored), 1.0)


def test_clip_download_presence_checks_local_dir_cache_layout(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    vision = visual_search.visual_model_cache_path() / "clip-vit-b-32-vision"
    text = visual_search.visual_model_cache_path() / "clip-vit-b-32-text"
    vision.mkdir(parents=True)
    text.mkdir(parents=True)
    (vision / "model.onnx").write_bytes(b"vision")
    (vision / ".recallx-model.json").write_text(json.dumps({"model": visual_search.CLIP_IMAGE_MODEL, "revision": visual_search.CLIP_VISION_REVISION, "sha256": visual_search.CLIP_VISION_SHA256}))
    assert not visual_search.visual_models_available()
    (text / "model.onnx").write_bytes(b"text")
    (text / ".recallx-model.json").write_text(json.dumps({"model": visual_search.CLIP_TEXT_MODEL, "revision": visual_search.CLIP_TEXT_REVISION, "sha256": visual_search.CLIP_TEXT_SHA256}))
    assert visual_search.visual_models_available()


def test_interrupted_or_unverified_model_file_is_not_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    vision = visual_search.visual_model_cache_path() / "clip-vit-b-32-vision"
    text = visual_search.visual_model_cache_path() / "clip-vit-b-32-text"
    vision.mkdir(parents=True)
    text.mkdir(parents=True)
    (vision / "model.onnx").write_bytes(b"partial")
    (text / "model.onnx").write_bytes(b"partial")
    assert not visual_search.visual_models_available()

    monkeypatch.setattr(transcription, "model_cache_path", lambda: tmp_path / "transcription")
    transcription.model_cache_path().mkdir()
    (transcription.model_cache_path() / "model.bin").write_bytes(b"partial")
    assert not transcription.model_is_downloaded()
    assert not transcription._verified_model()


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
