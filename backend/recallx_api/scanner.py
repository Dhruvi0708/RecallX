"""Local folder discovery, metadata collection, and private text indexing."""

from __future__ import annotations

import os
import threading
import fnmatch
import functools
import hashlib
import inspect
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from recallx_api.text_extraction import extract_content_details
from recallx_api import legacy_office
from recallx_api.visual_search import dominant_color, perceptual_hash
from recallx_api.storage import get_cached_extraction, save_cached_extraction

SUPPORTED_TYPES = {
    ".pdf": "Document", ".doc": "Document", ".docx": "Document", ".txt": "Document",
    ".rtf": "Document", ".ppt": "Presentation", ".pptx": "Presentation",
    ".epub": "Document",
    ".xls": "Spreadsheet", ".xlsx": "Spreadsheet", ".csv": "Spreadsheet",
    ".png": "Image", ".jpg": "Image", ".jpeg": "Image", ".webp": "Image",
    ".py": "Code", ".js": "Code", ".ts": "Code", ".jsx": "Code", ".tsx": "Code",
    ".java": "Code", ".c": "Code", ".cpp": "Code", ".html": "Code", ".css": "Code",
    ".json": "Code", ".xml": "Code", ".md": "Code",
    ".log": "Code", ".yaml": "Code", ".yml": "Code", ".toml": "Code", ".ini": "Code",
    ".sql": "Code", ".sh": "Code", ".bat": "Code", ".ps1": "Code", ".ipynb": "Code",
    ".zip": "Archive",
    ".eml": "Document", ".mbox": "Document",
    ".mp3": "Document", ".wav": "Document", ".m4a": "Document", ".ogg": "Document", ".flac": "Document",
    ".mp4": "Document", ".webm": "Document", ".mov": "Document", ".mkv": "Document", ".avi": "Document",
}

SKIPPED_DIRECTORIES = {".git", "node_modules", ".venv", "__pycache__", "dist", "build"}
PREVIEW_LIMIT = 100


@functools.lru_cache(maxsize=128)
def _ignore_patterns(ignore_file: str, modified_ns: int | None) -> tuple[str, ...]:
    del modified_ns
    try:
        return tuple(
            line.strip().replace("\\", "/").rstrip("/")
            for line in Path(ignore_file).read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
    except OSError:
        return ()


def is_excluded(root: Path, path: Path) -> bool:
    """Honor optional, gitignore-style patterns in a selected folder's .recallxignore."""
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        return True
    if relative == ".recallxignore":
        return True
    ignore_file = root / ".recallxignore"
    try:
        modified_ns = ignore_file.stat().st_mtime_ns
    except OSError:
        modified_ns = None
    patterns = _ignore_patterns(str(ignore_file), modified_ns)
    candidates = [relative]
    parent = Path(relative).parent
    while parent.as_posix() not in {".", ""}:
        candidates.append(parent.as_posix())
        parent = parent.parent
    return any(
        fnmatch.fnmatchcase(candidate, pattern) or ("/" not in pattern and fnmatch.fnmatchcase(Path(candidate).name, pattern))
        for pattern in patterns for candidate in candidates
    )


def _content_hash(path: Path, size: int) -> str | None:
    """Hash ordinary sized files so exact duplicates can be found without rereading large archives/media."""
    if size > 64 * 1024 * 1024:
        return None
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def resolve_folder(folder_path: str) -> Path:
    """Resolve and validate a user-selected directory before scanning it."""
    try:
        folder = Path(folder_path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise ValueError("That folder could not be opened. Choose a folder that still exists.") from error
    if not folder.is_dir():
        raise ValueError("Choose a folder to scan, not an individual file.")
    return folder


def scan_folder(
    folder_path: str,
    progress: Callable[[int], None],
    cancelled: threading.Event,
    on_file_batch: Callable[[list[dict[str, object]]], None] | None = None,
    existing_files: dict[str, dict[str, object]] | None = None,
) -> dict[str, object]:
    """Walk a selected folder, extracting supported text without following links."""
    root = resolve_folder(folder_path)
    folders = [root]
    files_seen = supported_count = unsupported_count = total_bytes = errors_count = 0
    file_types: dict[str, int] = {}
    previews: list[dict[str, object]] = []
    batch: list[dict[str, object]] = []
    preserve_paths: list[dict[str, object]] = []
    last_progress = 0

    while folders and not cancelled.is_set():
        current = folders.pop()
        try:
            entries = os.scandir(current)
        except OSError:
            errors_count += 1
            relative = current.relative_to(root).as_posix()
            preserve_paths.append({"path": relative, "directory": True})
            continue

        for entry in entries:
            if cancelled.is_set():
                break
            relative_path = Path(entry.path).relative_to(root).as_posix()
            try:
                if entry.is_dir(follow_symlinks=False):
                    if getattr(entry, "is_junction", lambda: False)():
                        continue
                    if entry.name.casefold() not in SKIPPED_DIRECTORIES and not is_excluded(root, Path(entry.path)):
                        folders.append(Path(entry.path))
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                files_seen += 1
                extension = Path(entry.name).suffix.casefold()
                if is_excluded(root, Path(entry.path)):
                    continue
                category = SUPPORTED_TYPES.get(extension)
                if category is None:
                    unsupported_count += 1
                else:
                    details = entry.stat(follow_symlinks=False)
                    supported_count += 1
                    total_bytes += details.st_size
                    file_types[category] = file_types.get(category, 0) + 1
                    metadata: dict[str, object] = {
                        "name": entry.name,
                        "relative_path": str(Path(entry.path).relative_to(root)),
                        "extension": extension.lstrip(".").upper(),
                        "category": category,
                        "size_bytes": details.st_size,
                        "modified_at": datetime.fromtimestamp(details.st_mtime, timezone.utc).isoformat(),
                        "content_hash": _content_hash(Path(entry.path), details.st_size),
                    }

                    def changed_during_read() -> bool:
                        # DirEntry.stat may return the cached pre-read stat, so
                        # explicitly query the path again after extraction/hash.
                        current = os.stat(entry.path, follow_symlinks=False)
                        return (details.st_size, details.st_mtime_ns) != (current.st_size, current.st_mtime_ns)

                    old = (existing_files or {}).get(relative_path.replace("\\", "/").casefold())
                    if old and metadata["content_hash"] and metadata["content_hash"] == old.get("content_hash") and all(
                        metadata[key] == old.get(key) for key in ("size_bytes", "modified_at", "extension", "category")
                    ):
                        if changed_during_read():
                            errors_count += 1
                            preserve_paths.append({"path": metadata["relative_path"], "directory": False})
                            continue
                        metadata["_reuse_existing"] = True
                        batch.append(metadata)
                        previews.append({key: value for key, value in metadata.items() if key not in {"text_content", "ocr_lines", "image_hash", "page_texts", "content_hash", "_reuse_existing"}})
                        if len(previews) > PREVIEW_LIMIT:
                            previews.pop(0)
                        if len(batch) >= 100:
                            if on_file_batch:
                                on_file_batch(batch)
                            batch = []
                        continue
                    try:
                        cacheable = (extension in {".pdf", ".png", ".jpg", ".jpeg", ".webp"} or
                                     extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and legacy_office.is_ready()) and metadata["content_hash"]
                        cached = get_cached_extraction(str(metadata["content_hash"]), extension) if cacheable else None
                        if cached is not None:
                            text_content, ocr_lines, page_texts = cached
                        else:
                            extraction_parameters = inspect.signature(extract_content_details).parameters.values()
                            accepts_cancel = any(parameter.name == "cancel" or parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in extraction_parameters)
                            if accepts_cancel:
                                text_content, ocr_lines, page_texts = extract_content_details(Path(entry.path), cancel=cancelled)
                            else:
                                text_content, ocr_lines, page_texts = extract_content_details(Path(entry.path))
                            if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and not legacy_office.is_ready():
                                text_content, ocr_lines, page_texts = "", [], []
                            if cacheable and (extension not in legacy_office.LEGACY_OFFICE_EXTENSIONS or bool(text_content)):
                                save_cached_extraction(str(metadata["content_hash"]), extension, (text_content, ocr_lines, page_texts))
                        if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and not legacy_office.is_ready():
                            text_content, ocr_lines, page_texts = "", [], []
                        if changed_during_read():
                            errors_count += 1
                            preserve_paths.append({"path": metadata["relative_path"], "directory": False})
                            continue
                        extraction_error = False
                    except Exception:
                        text_content, ocr_lines, page_texts, extraction_error = "", [], [], True
                    metadata["text_content"] = text_content
                    metadata["ocr_lines"] = ocr_lines
                    metadata["page_texts"] = page_texts
                    if category == "Image":
                        try:
                            metadata["image_hash"] = perceptual_hash(Path(entry.path))
                            metadata["dominant_color"] = dominant_color(Path(entry.path))
                        except Exception:
                            metadata["image_hash"] = None
                            metadata["dominant_color"] = None
                    if extraction_error:
                        errors_count += 1
                        preserve_paths.append({"path": metadata["relative_path"], "directory": False})
                        previews.append({key: value for key, value in metadata.items() if key not in {"text_content", "ocr_lines", "image_hash", "page_texts", "content_hash"}})
                        if len(previews) > PREVIEW_LIMIT:
                            previews.pop(0)
                        continue
                    batch.append(metadata)
                    previews.append({key: value for key, value in metadata.items() if key not in {"text_content", "ocr_lines", "image_hash", "page_texts", "content_hash", "_reuse_existing"}})
                    if len(previews) > PREVIEW_LIMIT:
                        previews.pop(0)
                    if len(batch) >= 100:
                        if on_file_batch:
                            on_file_batch(batch)
                        batch = []
            except (OSError, ValueError):
                errors_count += 1
                if Path(relative_path).suffix.casefold() in SUPPORTED_TYPES:
                    preserve_paths.append({"path": relative_path, "directory": False})

            if files_seen - last_progress >= 100:
                progress(files_seen)
                last_progress = files_seen

    if on_file_batch and batch:
        on_file_batch(batch)
    progress(files_seen)
    return {
        "status": "cancelled" if cancelled.is_set() else "complete",
        "files_seen": files_seen,
        "supported_count": supported_count,
        "unsupported_count": unsupported_count,
        "total_bytes": total_bytes,
        "errors_count": errors_count,
        "file_types": file_types,
        "files": previews,
        "preserve_paths": preserve_paths,
    }


def index_file(root: Path, path: Path) -> dict[str, object] | None:
    """Extract one supported file for incremental watcher updates."""
    try:
        resolved_root = root.resolve(strict=True)
        resolved_path = path.resolve(strict=True)
    except FileNotFoundError:
        return None
    if not resolved_path.is_relative_to(resolved_root) or not resolved_path.is_file():
        return None
    if is_excluded(resolved_root, resolved_path):
        return None
    if any(part.casefold() in SKIPPED_DIRECTORIES for part in resolved_path.relative_to(resolved_root).parts[:-1]):
        return None
    extension = resolved_path.suffix.casefold()
    category = SUPPORTED_TYPES.get(extension)
    if category is None:
        return None
    before = resolved_path.stat()
    content_hash = _content_hash(resolved_path, before.st_size)
    if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and legacy_office.is_ready() and content_hash:
        cached = get_cached_extraction(content_hash, extension)
    else:
        cached = None
    if cached is None:
        extraction_parameters = inspect.signature(extract_content_details).parameters.values()
        accepts_cancel = any(parameter.name == "cancel" or parameter.kind == inspect.Parameter.VAR_KEYWORD for parameter in extraction_parameters)
        if accepts_cancel:
            text_content, ocr_lines, page_texts = extract_content_details(resolved_path, cancel=None)
        else:
            text_content, ocr_lines, page_texts = extract_content_details(resolved_path)
        if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and not legacy_office.is_ready():
            text_content, ocr_lines, page_texts = "", [], []
        if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and legacy_office.is_ready() and text_content and content_hash:
            save_cached_extraction(content_hash, extension, (text_content, ocr_lines, page_texts))
    else:
        text_content, ocr_lines, page_texts = cached
    if extension in legacy_office.LEGACY_OFFICE_EXTENSIONS and not legacy_office.is_ready():
        text_content, ocr_lines, page_texts = "", [], []
    after = resolved_path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise OSError("File changed while it was being indexed; the watcher will retry.")
    item: dict[str, object] = {
        "name": resolved_path.name,
        "relative_path": str(resolved_path.relative_to(resolved_root)),
        "extension": extension.lstrip(".").upper(),
        "category": category,
        "size_bytes": after.st_size,
        "modified_at": datetime.fromtimestamp(after.st_mtime, timezone.utc).isoformat(),
        "content_hash": content_hash,
        "text_content": text_content,
        "ocr_lines": ocr_lines,
        "page_texts": page_texts,
    }
    if category == "Image":
        item["image_hash"] = perceptual_hash(resolved_path)
        item["dominant_color"] = dominant_color(resolved_path)
    return item
