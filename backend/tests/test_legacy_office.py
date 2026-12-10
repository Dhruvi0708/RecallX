import hashlib
import io
import threading
import zipfile
from pathlib import Path

import pytest

from recallx_api import legacy_office
from recallx_api import main as api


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
    monkeypatch.setattr(legacy_office, "get_status", lambda: {"java": {"available": True, "path": str(java)}, "installed": True})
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

