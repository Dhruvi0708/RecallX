"""Opt-in, local-only legacy Office extraction with bounded Tika subprocesses."""

from __future__ import annotations

import ctypes
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

import httpx

from recallx_api.storage import database_path, get_legacy_office_preference

TIKA_VERSION = "4.3.0"
TIKA_ARCHIVE_URL = f"https://downloads.apache.org/tika/{TIKA_VERSION}/tika-app-{TIKA_VERSION}.zip"
TIKA_ARCHIVE_SHA512 = "f5a54606a384f9658c33227630e7daa40589cfc74d852749c726a8bfbbcf6bb6566f4cb77880c1697b7e0eed3f1d5fa510bb1ffc9249793282b8239513036a61"
TIKA_ARCHIVE_SIZE = 61_388_952
TIKA_LICENSE = "Apache-2.0"
LEGACY_OFFICE_EXTENSIONS = {".doc", ".ppt", ".xls"}
MAX_LEGACY_FILE_BYTES = 32 * 1024 * 1024
MAX_TIKA_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_TIKA_ZIP_UNPACKED_BYTES = 300 * 1024 * 1024
MAX_TIKA_ZIP_ENTRIES = 1200
TIKA_PROCESS_TIMEOUT_SECONDS = 35
TIKA_JOB_MEMORY_BYTES = 768 * 1024 * 1024
_JAVA_CHECK_LOCK = threading.Lock()
_JAVA_CHECK_CACHE: tuple[float, str | None, dict[str, object]] | None = None
_COMPONENT_LOCK = threading.RLock()
_ACTIVE_EXTRACTIONS = 0
_COMPONENT_REMOVING = False


def component_root() -> Path:
    return database_path().parent / "optional-components" / "tika" / TIKA_VERSION


def _java_candidate() -> str | None:
    explicit = os.environ.get("RECALLX_JAVA_HOME")
    executable = (Path(explicit) / "bin" / ("java.exe" if os.name == "nt" else "java")) if explicit else None
    if executable and executable.is_file():
        return str(executable)
    return shutil.which("java")


def detect_java() -> dict[str, object]:
    candidate = _java_candidate()
    global _JAVA_CHECK_CACHE
    now = time.monotonic()
    with _JAVA_CHECK_LOCK:
        if _JAVA_CHECK_CACHE and _JAVA_CHECK_CACHE[0] > now and _JAVA_CHECK_CACHE[1] == candidate:
            return dict(_JAVA_CHECK_CACHE[2])
    if not candidate:
        result = {"available": False, "version": None, "path": None, "message": "Install a supported Java 17 or newer runtime, or set RECALLX_JAVA_HOME. RecallX does not install Java."}
        with _JAVA_CHECK_LOCK: _JAVA_CHECK_CACHE = (now + 30, candidate, result)
        return dict(result)
    try:
        result = subprocess.run([candidate, "-version"], capture_output=True, timeout=10, check=False, text=True, errors="replace")
        text = result.stderr + "\n" + result.stdout
        match = re.search(r'version\s+"?(\d+)(?:\.(\d+))?', text, re.IGNORECASE)
        major = int(match.group(1)) if match else 0
        if major == 1 and match and match.group(2):
            major = int(match.group(2))
        if result.returncode or major < 17:
            detected = {"available": False, "version": text.strip()[:120], "path": candidate, "message": "Tika 4.3.0 requires Java 17 or newer. Update Java and check again."}
        else:
            detected = {"available": True, "version": text.strip().splitlines()[0][:120], "path": candidate, "message": "Compatible Java runtime found."}
    except (OSError, subprocess.SubprocessError) as error:
        detected = {"available": False, "version": None, "path": candidate, "message": f"Java could not be started: {type(error).__name__}."}
    with _JAVA_CHECK_LOCK: _JAVA_CHECK_CACHE = (now + 30, candidate, detected)
    return dict(detected)


def get_status() -> dict[str, object]:
    root = component_root()
    installed = (root / f"tika-app-{TIKA_VERSION}.jar").is_file() and (root / "lib").is_dir()
    java = detect_java()
    enabled = get_legacy_office_preference()
    return {
        "version": TIKA_VERSION, "license": TIKA_LICENSE, "installed": installed, "enabled": enabled,
        "path": str(root), "java": java, "archive_size_bytes": TIKA_ARCHIVE_SIZE,
        "archive_sha512": TIKA_ARCHIVE_SHA512,
        "message": "Experimental legacy Office extraction is enabled for future scans." if installed and java["available"] and enabled else
            "Tika is installed but legacy Office extraction is disabled. Names and metadata remain searchable." if installed and not enabled else
            "Tika is installed, but a compatible Java runtime is unavailable." if installed else
            "Tika is not installed. Legacy Office parsing is off by default; names and metadata remain searchable.",
    }


def is_ready() -> bool:
    status = get_status()
    return bool(status["installed"] and status["java"]["available"] and status["enabled"])


def set_enabled(enabled: bool) -> bool:
    """Change parser consent without racing an active Tika process."""
    with _COMPONENT_LOCK:
        if not enabled and _ACTIVE_EXTRACTIONS:
            return False
        from recallx_api.storage import set_legacy_office_preference
        return set_legacy_office_preference(enabled)


def remove_tika() -> bool:
    """Remove the optional runtime only when no extraction is using its files."""
    global _COMPONENT_REMOVING
    with _COMPONENT_LOCK:
        if _ACTIVE_EXTRACTIONS:
            return False
        _COMPONENT_REMOVING = True
        try:
            root = component_root()
            if root.exists():
                shutil.rmtree(root)
            return True
        finally:
            _COMPONENT_REMOVING = False


def _safe_extract(zip_path: Path, output: Path) -> None:
    output_resolved = output.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_TIKA_ZIP_ENTRIES:
            raise ValueError("The Tika archive contains too many files.")
        total_size = 0
        for entry in entries:
            raw_parts = entry.filename.split("/")
            if raw_parts and raw_parts[-1] == "":
                raw_parts.pop()
            relative = PurePosixPath(entry.filename)
            mode = (entry.external_attr >> 16) & 0xFFFF
            if ("\\" in entry.filename or ":" in entry.filename or relative.is_absolute()
                    or any(part in {"", ".", ".."} for part in raw_parts)
                    or mode & 0o170000 == 0o120000):
                raise ValueError("The Tika archive contains an unsafe path or link.")
            # The app needs only the standalone launcher and parser libraries. Excluding
            # optional plugins avoids installing fetchers and reduces the trusted surface.
            if raw_parts[0] not in {"tika-app-4.3.0.jar", "lib", "LICENSE", "NOTICE"}:
                continue
            total_size += entry.file_size
            if total_size > MAX_TIKA_ZIP_UNPACKED_BYTES:
                raise ValueError("The Tika archive exceeds the extraction size limit.")
            if entry.compress_size == 0 and entry.file_size:
                raise ValueError("The Tika archive contains an invalid compressed entry.")
            if entry.compress_size and entry.file_size / entry.compress_size > 200:
                raise ValueError("The Tika archive exceeds the compression-ratio limit.")
            if raw_parts[0] not in {"tika-app-4.3.0.jar", "lib", "LICENSE", "NOTICE"}:
                continue
        for entry in entries:
            parts = entry.filename.rstrip("/").split("/")
            if not parts or parts[0] not in {"tika-app-4.3.0.jar", "lib", "LICENSE", "NOTICE"}:
                continue
            target = (output / Path(*PurePosixPath(entry.filename).parts)).resolve()
            if not target.is_relative_to(output_resolved):
                raise ValueError("The Tika archive escapes its installation directory.")
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, target.open("xb") as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)


def install_tika(cancel: threading.Event, progress: Callable[[int, str], None]) -> dict[str, object]:
    if not detect_java()["available"]:
        raise RuntimeError(str(detect_java()["message"]))
    if cancel.is_set():
        return {"cancelled": True}
    root = component_root()
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="recallx-tika-", dir=root.parent) as temp_dir:
        temp = Path(temp_dir)
        archive_path = temp / "tika.zip"
        digest = hashlib.sha512()
        received = 0
        with httpx.Client(timeout=httpx.Timeout(20, read=90), follow_redirects=True, headers={"User-Agent": "RecallX optional parser installer"}) as client:
            with client.stream("GET", TIKA_ARCHIVE_URL) as response:
                response.raise_for_status()
                advertised = response.headers.get("Content-Length")
                if advertised and int(advertised) != TIKA_ARCHIVE_SIZE:
                    raise RuntimeError("Apache Tika returned an archive with an unexpected size.")
                with archive_path.open("xb") as output:
                    for chunk in response.iter_bytes(1024 * 1024):
                        if cancel.is_set():
                            return {"cancelled": True}
                        received += len(chunk)
                        if received > TIKA_ARCHIVE_SIZE:
                            raise RuntimeError("The Tika download exceeded its published size.")
                        digest.update(chunk)
                        output.write(chunk)
                        progress(received, "Downloading optional Apache Tika")
        if cancel.is_set():
            return {"cancelled": True}
        if received != TIKA_ARCHIVE_SIZE or digest.hexdigest() != TIKA_ARCHIVE_SHA512:
            raise RuntimeError("Tika archive verification failed. The downloaded file was discarded.")
        staging = temp / "unpacked"
        staging.mkdir()
        _safe_extract(archive_path, staging)
        expected_jar = staging / f"tika-app-{TIKA_VERSION}.jar"
        expected_lib = staging / "lib"
        if not expected_jar.is_file() or not expected_lib.is_dir() or not any(expected_lib.iterdir()):
            raise RuntimeError("The verified Tika package is missing its launcher or parser libraries.")
        marker = staging / ".recallx-tika.json"
        marker.write_text(f'{{"version":"{TIKA_VERSION}","sha512":"{TIKA_ARCHIVE_SHA512}","license":"{TIKA_LICENSE}"}}', encoding="utf-8")
        previous = root.parent / f"{TIKA_VERSION}.previous"
        if previous.exists():
            shutil.rmtree(previous)
        if root.exists():
            root.replace(previous)
        try:
            staging.replace(root)
        except OSError:
            if previous.exists() and not root.exists():
                previous.replace(root)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    progress(TIKA_ARCHIVE_SIZE, "Apache Tika installed")
    return {"installed": True, "path": str(root), "version": TIKA_VERSION}


class _IOCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
    )]


class _BasicJobLimit(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_ulong), ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_ulong),
        ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_ulong), ("SchedulingClass", ctypes.c_ulong),
    ]


class _ExtendedJobLimit(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicJobLimit), ("IoInfo", _IOCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _WindowsJob:
    """Apply a hard aggregate memory/CPU cap and kill child processes on job close."""
    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        self.kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        self.handle = self.kernel32.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), "Could not create the Tika resource job")
        self.kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
        self.kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        info = _ExtendedJobLimit()
        info.BasicLimitInformation.LimitFlags = 0x00000200 | 0x00002000 | 0x00000002
        info.BasicLimitInformation.PerProcessUserTimeLimit = 60 * 10_000_000
        info.JobMemoryLimit = TIKA_JOB_MEMORY_BYTES
        if not self.kernel32.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            self.close()
            raise OSError(ctypes.get_last_error(), "Could not configure the Tika resource limit")
        if not self.kernel32.AssignProcessToJobObject(self.handle, ctypes.c_void_p(int(process._handle))):
            self.close()
            raise OSError(ctypes.get_last_error(), "Could not assign Tika to the capped process job")

    def close(self) -> None:
        if getattr(self, "handle", None):
            self.kernel32.CloseHandle(self.handle)
            self.handle = None


def _terminate(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


def extract_legacy_office(path: Path, cancel: threading.Event | None = None) -> tuple[str, str | None]:
    extension = path.suffix.casefold()
    if extension not in LEGACY_OFFICE_EXTENSIONS:
        return "", "Unsupported legacy Office format."
    try:
        size = path.stat().st_size
    except OSError:
        return "", "File is inaccessible."
    if size > MAX_LEGACY_FILE_BYTES:
        return "", f"Legacy Office extraction is limited to {MAX_LEGACY_FILE_BYTES // (1024 * 1024)} MiB per file; name and metadata are still indexed."
    status = get_status()
    if not status["java"]["available"]:
        return "", str(status["java"]["message"])
    if not status["installed"]:
        return "", "Optional Apache Tika is not installed. Confirm its download in Privacy Center; name and metadata remain searchable."
    if not status.get("enabled", False):
        return "", "Experimental legacy Office extraction is disabled. Enable it in Privacy Center to parse trusted files; name and metadata remain searchable."
    global _ACTIVE_EXTRACTIONS
    with _COMPONENT_LOCK:
        if _COMPONENT_REMOVING:
            return "", "Optional Apache Tika is being removed; file name and metadata remain searchable."
        if not get_legacy_office_preference():
            return "", "Experimental legacy Office extraction is disabled. Enable it in Privacy Center to parse trusted files; name and metadata remain searchable."
        _ACTIVE_EXTRACTIONS += 1
    java = str(status["java"]["path"])
    jar = component_root() / f"tika-app-{TIKA_VERSION}.jar"
    process: subprocess.Popen[bytes] | None = None
    job: _WindowsJob | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="recallx-tika-extract-") as temp_dir:
            output_path = Path(temp_dir) / "content.txt"
            with output_path.open("xb") as output_file:
                args = [java, "-Xms32m", "-Xmx384m", "-XX:MaxMetaspaceSize=128m", "-XX:MaxDirectMemorySize=32m",
                        "-Xss1m", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true", "-jar", str(jar), "--text", str(path.resolve(strict=True))]
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                kwargs: dict[str, object] = {"stdout": output_file, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL,
                                             "creationflags": creationflags, "close_fds": True}
                if os.name != "nt":
                    import resource
                    def cap_resources() -> None:
                        resource.setrlimit(resource.RLIMIT_AS, (TIKA_JOB_MEMORY_BYTES, TIKA_JOB_MEMORY_BYTES))
                        resource.setrlimit(resource.RLIMIT_CPU, (45, 60))
                    kwargs["preexec_fn"] = cap_resources
                    kwargs["start_new_session"] = True
                process = subprocess.Popen(args, **kwargs)
                if os.name == "nt":
                    job = _WindowsJob(process)
                started = time.monotonic()
                while process.poll() is None:
                    if cancel is not None and cancel.is_set():
                        _terminate(process)
                        return "", "Extraction cancelled."
                    output_file.flush()
                    if output_path.stat().st_size > MAX_TIKA_OUTPUT_BYTES:
                        _terminate(process)
                        return "", "Tika output exceeded the extraction limit."
                    if time.monotonic() - started > TIKA_PROCESS_TIMEOUT_SECONDS:
                        _terminate(process)
                        return "", "Tika exceeded its 35-second extraction time limit."
                    time.sleep(0.1)
                output_file.flush()
                if output_path.stat().st_size > MAX_TIKA_OUTPUT_BYTES:
                    return "", "Tika output exceeded the extraction limit."
                if process.returncode != 0:
                    return "", "Tika could not read this file. It may be encrypted, malformed, or unsupported."
            raw = output_path.read_bytes()
            text = raw.decode("utf-8", errors="replace").strip()
            if not text:
                return "", "Tika found no readable text. The file may be encrypted, malformed, or empty."
            return text[:500_000], None
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        if process is not None:
            _terminate(process)
        return "", f"Legacy Office extraction failed safely ({type(error).__name__}); file name and metadata remain indexed."
    finally:
        if job is not None:
            job.close()
        with _COMPONENT_LOCK:
            _ACTIVE_EXTRACTIONS = max(0, _ACTIVE_EXTRACTIONS - 1)
