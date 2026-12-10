import hashlib
import io
import threading
import zipfile
from pathlib import Path

import pytest

from recallx_api import legacy_office
from recallx_api import main as api
from recallx_api import storage


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in entries.items():
            archive.writestr(name, value)
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["../escape", "C:/escape", "folder\\..\\escape", "/absolute"])
def test_tika_archive_rejects_unsafe_paths(tmp_path, name):
    package = tmp_path / "package.zip"
    package.write_bytes(_zip_bytes({name: b"bad"}))
    output = tmp_path / "out"
    output.mkdir()
    with pytest.raises(ValueError, match="unsafe path"):
        legacy_office._safe_extract(package, output)
    assert list(output.iterdir()) == []


def test_tika_archive_installs_only_launcher_and_parser_libraries(tmp_path):
    package = tmp_path / "package.zip"
    package.write_bytes(_zip_bytes({
        "tika-app-4.3.0.jar": b"launcher",
        "lib/parser.jar": b"parser",
        "plugins/remote-fetcher.jar": b"excluded",
        "LICENSE": b"license",
    }))
    output = tmp_path / "out"
    output.mkdir()
    legacy_office._safe_extract(package, output)
    assert (output / "tika-app-4.3.0.jar").read_bytes() == b"launcher"
    assert (output / "lib/parser.jar").read_bytes() == b"parser"
    assert (output / "LICENSE").read_bytes() == b"license"
    assert not (output / "plugins").exists()


def test_tika_install_verifies_download_hash_and_excludes_plugins(tmp_path, monkeypatch):
    payload = _zip_bytes({"tika-app-4.3.0.jar": b"launcher", "lib/parser.jar": b"parser", "plugins/fetcher.jar": b"no"})
    digest = hashlib.sha512(payload).hexdigest()

    class Response:
        headers = {"Content-Length": str(len(payload))}
        def __enter__(self): return self
        def __exit__(self, *_): return None
        def raise_for_status(self): return None
        def iter_bytes(self, _size): yield payload

    class Client:
        def __init__(self, **_): pass
        def __enter__(self): return self
        def __exit__(self, *_): return None
        def stream(self, *_args, **_kwargs): return Response()

    root = tmp_path / "components" / "4.3.0"
    monkeypatch.setattr(legacy_office, "detect_java", lambda: {"available": True, "message": "ok"})
    monkeypatch.setattr(legacy_office, "component_root", lambda: root)
    monkeypatch.setattr(legacy_office, "TIKA_ARCHIVE_SIZE", len(payload))
    monkeypatch.setattr(legacy_office, "TIKA_ARCHIVE_SHA512", digest)
    monkeypatch.setattr(legacy_office.httpx, "Client", Client)
    progress = []
    result = legacy_office.install_tika(threading.Event(), lambda size, phase: progress.append((size, phase)))

    assert result["installed"] is True
    assert (root / "lib/parser.jar").is_file()
    assert not (root / "plugins").exists()
    assert (root / ".recallx-tika.json").is_file()
    assert progress[-1] == (len(payload), "Apache Tika installed")


def test_tika_install_discards_checksum_mismatch(tmp_path, monkeypatch):
    payload = _zip_bytes({"tika-app-4.3.0.jar": b"launcher", "lib/parser.jar": b"parser"})

    class Response:
        headers = {}
        def __enter__(self): return self
        def __exit__(self, *_): return None
        def raise_for_status(self): return None
        def iter_bytes(self, _size): yield payload

    class Client:
        def __init__(self, **_): pass
        def __enter__(self): return self
        def __exit__(self, *_): return None
        def stream(self, *_args, **_kwargs): return Response()

    root = tmp_path / "components" / "4.3.0"
    monkeypatch.setattr(legacy_office, "detect_java", lambda: {"available": True, "message": "ok"})
    monkeypatch.setattr(legacy_office, "component_root", lambda: root)
    monkeypatch.setattr(legacy_office, "TIKA_ARCHIVE_SIZE", len(payload))
    monkeypatch.setattr(legacy_office, "TIKA_ARCHIVE_SHA512", "0" * 128)
    monkeypatch.setattr(legacy_office.httpx, "Client", Client)
    with pytest.raises(RuntimeError, match="verification failed"):
        legacy_office.install_tika(threading.Event(), lambda *_: None)
    assert not root.exists()
    assert not list(root.parent.glob("recallx-tika-*"))


def test_legacy_extraction_uses_bounded_local_cli_and_capped_output(tmp_path, monkeypatch):
    source = tmp_path / "legacy.doc"
    source.write_bytes(b"local fixture")
    java = tmp_path / "java.exe"
    jar_root = tmp_path / "tika"
    jar_root.mkdir()
    (jar_root / "tika-app-4.3.0.jar").write_bytes(b"jar")
    monkeypatch.setattr(legacy_office, "component_root", lambda: jar_root)
    monkeypatch.setattr(legacy_office, "get_status", lambda: {"java": {"available": True, "path": str(java)}, "installed": True, "enabled": True})
    monkeypatch.setattr(legacy_office, "get_legacy_office_preference", lambda: True)
    monkeypatch.setattr(legacy_office, "_WindowsJob", lambda _process: None)
    observed = {}

    class Process:
        returncode = 0
        def __init__(self, args, **kwargs):
            observed["args"] = args
            observed["kwargs"] = kwargs
            kwargs["stdout"].write(b"Extracted local text")
        def poll(self): return 0
        def terminate(self): return None
        def wait(self, **_): return 0
        def kill(self): return None

    monkeypatch.setattr(legacy_office.subprocess, "Popen", Process)
    text, error = legacy_office.extract_legacy_office(source)
    assert error is None
    assert text == "Extracted local text"
    assert observed["args"][-2:] == ["--text", str(source.resolve())]
    assert observed["kwargs"]["stderr"] == legacy_office.subprocess.DEVNULL
    assert "-Xmx384m" in observed["args"]

    class Oversized(Process):
        def __init__(self, args, **kwargs):
            kwargs["stdout"].write(b"x" * (legacy_office.MAX_TIKA_OUTPUT_BYTES + 1))
    monkeypatch.setattr(legacy_office.subprocess, "Popen", Oversized)
    text, error = legacy_office.extract_legacy_office(source)
    assert text == ""
    assert "output exceeded" in error


def test_legacy_extraction_rejects_oversized_input_without_touching_original(tmp_path, monkeypatch):
    source = tmp_path / "oversized.doc"
    with source.open("wb") as output:
        output.truncate(legacy_office.MAX_LEGACY_FILE_BYTES + 1)
    before = source.stat().st_size
    text, error = legacy_office.extract_legacy_office(source)
    assert not text
    assert "limited to" in error
    assert source.exists() and source.stat().st_size == before


@pytest.mark.parametrize("mode", ["timeout", "cancel", "corrupt"])
def test_legacy_extraction_terminates_process_and_preserves_original(tmp_path, monkeypatch, mode):
    source = tmp_path / "sample.ppt"
    original = b"untrusted fixture content stays unchanged"
    source.write_bytes(original)
    java = tmp_path / "java.exe"
    parser = tmp_path / "tika"
    parser.mkdir()
    (parser / "tika-app-4.3.0.jar").write_bytes(b"jar")
    real_temp_directory = legacy_office.tempfile.TemporaryDirectory
    temporary_paths = []
    def tracked_temp_directory(*args, **kwargs):
        temporary = real_temp_directory(*args, **kwargs)
        temporary_paths.append(Path(temporary.name))
        return temporary
    monkeypatch.setattr(legacy_office.tempfile, "TemporaryDirectory", tracked_temp_directory)
    monkeypatch.setattr(legacy_office, "component_root", lambda: parser)
    monkeypatch.setattr(legacy_office, "get_status", lambda: {"java": {"available": True, "path": str(java)}, "installed": True, "enabled": True})
    monkeypatch.setattr(legacy_office, "get_legacy_office_preference", lambda: True)
    monkeypatch.setattr(legacy_office, "_WindowsJob", lambda _process: None)
    terminated = {"value": False}

    class Process:
        returncode = 1 if mode == "corrupt" else None
        def __init__(self, _args, **_kwargs): pass
        def poll(self): return 0 if terminated["value"] or mode == "corrupt" else None
        def terminate(self): terminated["value"] = True
        def wait(self, **_kwargs): terminated["value"] = True; return 0
        def kill(self): terminated["value"] = True

    monkeypatch.setattr(legacy_office.subprocess, "Popen", Process)
    if mode == "timeout":
        ticks = iter([0.0, 36.0])
        monkeypatch.setattr(legacy_office.time, "monotonic", lambda: next(ticks))
        monkeypatch.setattr(legacy_office.time, "sleep", lambda _duration: None)
        _text, error = legacy_office.extract_legacy_office(source)
        assert "time limit" in error
    elif mode == "cancel":
        cancel = threading.Event(); cancel.set()
        _text, error = legacy_office.extract_legacy_office(source, cancel)
        assert "cancelled" in error
    else:
        _text, error = legacy_office.extract_legacy_office(source)
        assert "encrypted, malformed, or unsupported" in error
    assert mode == "corrupt" or terminated["value"]
    assert source.read_bytes() == original
    assert temporary_paths and not temporary_paths[-1].exists()


def test_declutter_excludes_sensitive_files_from_cleanup_actions(monkeypatch):
    recent = "2026-12-10T00:00:00+00:00"
    safe = {"file_id": 1, "name": "archive.zip", "relative_path": "Downloads/archive.zip", "size_bytes": 120_000_000,
            "modified_at": recent, "category": "Archive", "extension": "ZIP", "folder_name": "Files", "text": "" , "content_hash": "same"}
    secret = {**safe, "file_id": 2, "name": "wallet-backup.zip", "relative_path": "Documents/wallet/wallet-backup.zip", "size_bytes": 130_000_000}
    monkeypatch.setattr(api, "explore_files", lambda _limit: [safe, secret])
    monkeypatch.setattr(api, "exact_duplicate_groups", lambda: [{"content_hash": "same", "copies": 2, "files": [safe, secret]}])
    result = api.discover_declutter()
    assert [item["file_id"] for item in result["large_files"]] == [1]
    assert result["exact_duplicates"] == []
    assert result["estimated_recoverable_bytes"] == 0
    assert [item["file_id"] for item in result["sensitive_files"]] == [2]


def test_legacy_office_is_disabled_by_default_and_disabling_purges_extracted_text(tmp_path, monkeypatch):
    database = tmp_path / "recallx.sqlite3"
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(database))
    storage._READY_PATHS.discard(str(database.resolve()))

    assert storage.get_legacy_office_preference() is False
    with storage._connect() as connection:
        connection.execute("INSERT INTO folders(id,path,name,created_at) VALUES ('folder','C:/docs','docs','now')")
        connection.execute("INSERT INTO files(folder_id,relative_path,name,extension,category,size_bytes,modified_at,text_content,indexed_at,content_hash) VALUES ('folder','report.doc','report.doc','DOC','document',12,'now','secret extracted words','now',?)", ('a' * 64,))
        connection.execute("INSERT INTO semantic_chunks(file_id,model_name,chunk_index,passage,dimensions,embedding) VALUES (1,'test-model',0,'secret semantic words',1,X'00')")
        connection.execute("INSERT INTO extraction_cache(content_hash,extension,text_content,cached_at) VALUES (?,'.doc','secret cached words','now')", ('a' * 64,))
    assert storage.set_legacy_office_preference(True) is True
    assert storage.get_legacy_office_preference() is True

    assert storage.set_legacy_office_preference(False) is False
    with storage._connect() as connection:
        file_row = connection.execute("SELECT name,text_content FROM files WHERE id=1").fetchone()
        assert file_row["name"] == "report.doc"
        assert file_row["text_content"] == ""
        assert connection.execute("SELECT COUNT(*) FROM semantic_chunks WHERE file_id=1").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM extraction_cache WHERE extension='.doc'").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM files_fts WHERE files_fts MATCH 'secret'").fetchone()[0] == 0


def test_legacy_office_extraction_refuses_to_run_when_preference_is_disabled(tmp_path, monkeypatch):
    source = tmp_path / "report.doc"
    source.write_bytes(b"fixture")
    monkeypatch.setattr(legacy_office, "get_status", lambda: {"java": {"available": True, "path": "java"}, "installed": True, "enabled": False})
    monkeypatch.setattr(legacy_office, "get_legacy_office_preference", lambda: False)
    monkeypatch.setattr(legacy_office.subprocess, "Popen", lambda *_args, **_kwargs: pytest.fail("disabled Tika must not start"))
    text, reason = legacy_office.extract_legacy_office(source)
    assert text == ""
    assert "disabled" in reason
    assert source.exists()


def test_tika_enable_route_requires_native_consent_and_installed_component(monkeypatch):
    request = api.LocalModelActionRequest(enabled=True, confirmed=False)
    with pytest.raises(api.HTTPException) as consent_required:
        api.update_legacy_office_preference(request)
    assert consent_required.value.status_code == 428

    monkeypatch.setattr(legacy_office, "get_status", lambda: {"installed": False, "java": {"available": True, "message": "ready"}})
    with pytest.raises(api.HTTPException) as not_installed:
        api.update_legacy_office_preference(api.LocalModelActionRequest(enabled=True, confirmed=True))
    assert not_installed.value.status_code == 409

