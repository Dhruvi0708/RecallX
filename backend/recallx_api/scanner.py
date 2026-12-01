"""Local folder discovery and file metadata collection for Phase 2."""

from __future__ import annotations

import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

SUPPORTED_TYPES = {
    ".pdf": "Document", ".doc": "Document", ".docx": "Document", ".txt": "Document",
    ".rtf": "Document", ".ppt": "Presentation", ".pptx": "Presentation",
    ".xls": "Spreadsheet", ".xlsx": "Spreadsheet", ".csv": "Spreadsheet",
    ".png": "Image", ".jpg": "Image", ".jpeg": "Image", ".webp": "Image",
    ".py": "Code", ".js": "Code", ".ts": "Code", ".jsx": "Code", ".tsx": "Code",
    ".java": "Code", ".c": "Code", ".cpp": "Code", ".html": "Code", ".css": "Code",
    ".json": "Code", ".xml": "Code", ".md": "Code",
    ".zip": "Archive",
}

SKIPPED_DIRECTORIES = {".git", "node_modules", ".venv", "__pycache__", "dist", "build"}
PREVIEW_LIMIT = 100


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
) -> dict[str, object]:
    """Walk a selected folder without opening file contents or following links."""
    root = resolve_folder(folder_path)
    folders = [root]
    files_seen = supported_count = unsupported_count = total_bytes = errors_count = 0
    file_types: dict[str, int] = {}
    previews: list[dict[str, object]] = []
    last_progress = 0

    while folders and not cancelled.is_set():
        current = folders.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            errors_count += 1
            continue

        for entry in entries:
            if cancelled.is_set():
                break
            try:
                if entry.is_dir(follow_symlinks=False):
                    if entry.name.casefold() not in SKIPPED_DIRECTORIES:
                        folders.append(Path(entry.path))
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                files_seen += 1
                extension = Path(entry.name).suffix.casefold()
                category = SUPPORTED_TYPES.get(extension)
                if category is None:
                    unsupported_count += 1
                else:
                    details = entry.stat(follow_symlinks=False)
                    supported_count += 1
                    total_bytes += details.st_size
                    file_types[category] = file_types.get(category, 0) + 1
                    previews.append({
                        "name": entry.name,
                        "relative_path": str(Path(entry.path).relative_to(root)),
                        "extension": extension.lstrip(".").upper(),
                        "category": category,
                        "size_bytes": details.st_size,
                        "modified_at": datetime.fromtimestamp(details.st_mtime, timezone.utc).isoformat(),
                    })
                    if len(previews) > PREVIEW_LIMIT:
                        previews.pop(0)
            except (OSError, ValueError):
                errors_count += 1

            if files_seen - last_progress >= 100:
                progress(files_seen)
                last_progress = files_seen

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
    }
