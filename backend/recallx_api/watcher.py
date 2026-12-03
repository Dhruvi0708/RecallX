"""Local file-system monitoring for folders explicitly added to RecallX."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from recallx_api.scanner import index_file, is_excluded, resolve_folder, SKIPPED_DIRECTORIES, SUPPORTED_TYPES
from recallx_api.storage import (
    complete_indexing_event, enqueue_indexing_event, fail_indexing_event, indexing_queue_status,
    indexed_file_metadata, list_watched_folders, pending_indexing_events, record_activity_event, remove_watched_path, upsert_watched_file,
)


class _FolderHandler(FileSystemEventHandler):
    def __init__(self, service: "FolderWatcher", folder_id: str, root: Path) -> None:
        self.service = service
        self.folder_id = folder_id
        self.root = root

    def _enqueue(self, event: FileSystemEvent, kind: str, path: str) -> None:
        if not path:
            return
        try:
            relative = Path(path).relative_to(self.root).as_posix()
        except ValueError:
            return
        if any(part.casefold() in SKIPPED_DIRECTORIES for part in Path(relative).parts):
            return
        if is_excluded(self.root, Path(path)):
            return
        self.service.enqueue(self.folder_id, str(self.root), relative, kind, event.is_directory)

    def on_created(self, event: FileSystemEvent) -> None:
        self._enqueue(event, "sync_tree" if event.is_directory else "sync", event.src_path)

    def on_modified(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        self._enqueue(event, "sync", event.src_path)

    def on_deleted(self, event: FileSystemEvent) -> None:
        self._enqueue(event, "delete", event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._enqueue(event, "delete", event.src_path)
        destination = getattr(event, "dest_path", "")
        self._enqueue(event, "sync_tree" if event.is_directory else "sync", destination)


class FolderWatcher:
    """Debounced observer queue that applies file changes without rescanning whole libraries."""

    def __init__(self, debounce_seconds: float = 0.65) -> None:
        self.debounce_seconds = debounce_seconds
        self.observers: dict[str, Observer] = {}
        self.paused_folders: set[str] = set()
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self._lock = threading.RLock()
        self.processed = 0
        self.errors = 0
        self.last_error: str | None = None

    def enqueue(self, folder_id: str, root: str, relative: str, kind: str, is_directory: bool) -> None:
        del root  # The canonical folder path is loaded from the database when work is applied.
        enqueue_indexing_event(folder_id, relative, kind, is_directory)

    def start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        self.stop_event.clear()
        for folder in list_watched_folders():
            self.watch(folder["folder_id"], folder["path"])
            self._reconcile(folder["folder_id"], folder["path"])
        self.worker = threading.Thread(target=self._run, name="RecallX folder indexer", daemon=True)
        self.worker.start()

    def watch(self, folder_id: str, folder_path: str) -> None:
        with self._lock:
            self.paused_folders.discard(folder_id)
            if folder_id in self.observers:
                return
            try:
                root = resolve_folder(folder_path)
                observer = Observer()
                observer.schedule(_FolderHandler(self, folder_id, root), str(root), recursive=True)
                observer.start()
                self.observers[folder_id] = observer
            except (OSError, RuntimeError, ValueError) as error:
                self._record_error(error)

    def _reconcile(self, folder_id: str, folder_path: str) -> None:
        """Compare lightweight file metadata at launch to catch changes made while RecallX was closed."""
        try:
            root = resolve_folder(folder_path)
            indexed = indexed_file_metadata(folder_id)
            indexed_by_fold = {old_path.replace("\\", "/").casefold(): (old_path, value) for old_path, value in indexed.items()}
            current: set[str] = set()
            for directory, directory_names, file_names in os.walk(root):
                directory_names[:] = [name for name in directory_names if name.casefold() not in SKIPPED_DIRECTORIES and not is_excluded(root, Path(directory) / name)]
                for name in file_names:
                    path = Path(directory) / name
                    if is_excluded(root, path):
                        continue
                    relative = path.relative_to(root).as_posix()
                    key = relative.replace("\\", "/").casefold()
                    matched = indexed_by_fold.get(key)
                    existing_path, existing = matched if matched else (None, None)
                    if path.suffix.casefold() not in SUPPORTED_TYPES and existing is None:
                        continue
                    details = path.stat()
                    modified = datetime.fromtimestamp(details.st_mtime, timezone.utc).isoformat()
                    if existing_path and existing_path.replace("\\", "/") != relative.replace("\\", "/"):
                        self.enqueue(folder_id, str(root), existing_path, "delete", False)
                    if existing is None or int(existing["size_bytes"]) != details.st_size or str(existing["modified_at"]) != modified or existing_path.replace("\\", "/") != relative.replace("\\", "/"):
                        self.enqueue(folder_id, str(root), relative, "sync", False)
                    current.add(key)
            for relative in indexed:
                if relative.replace("\\", "/").casefold() not in current:
                    self.enqueue(folder_id, str(root), relative, "delete", False)
        except (OSError, RuntimeError, ValueError) as error:
            self._record_error(error)

    def unwatch(self, folder_id: str) -> None:
        with self._lock:
            self.paused_folders.add(folder_id)
            observer = self.observers.pop(folder_id, None)
        if observer:
            observer.stop()
            observer.join(timeout=3)

    def stop(self) -> None:
        self.stop_event.set()
        with self._lock:
            observers = list(self.observers.values())
            self.observers.clear()
        for observer in observers:
            observer.stop()
        for observer in observers:
            observer.join(timeout=3)
        if self.worker:
            self.worker.join(timeout=3)

    def status(self) -> dict[str, Any]:
        queue_status = indexing_queue_status()
        with self._lock:
            return {
                "active_folders": len(self.observers),
                "queued_events": queue_status["pending"],
                "failed_events": queue_status["failed"],
                "processed_events": self.processed,
                "errors": self.errors,
                "last_error": self.last_error,
                "debounce_ms": int(self.debounce_seconds * 1000),
            }

    def is_watching(self, folder_id: str) -> bool:
        with self._lock:
            observer = self.observers.get(folder_id)
            return bool(observer and observer.is_alive())

    def _record_error(self, error: Exception) -> None:
        with self._lock:
            self.errors += 1
            self.last_error = str(error)[:240]

    def _apply(self, event: tuple[str, str, str, str, bool]) -> None:
        folder_id, root_text, relative, kind, is_directory = event
        root = Path(root_text)
        target = root / relative
        if kind == "delete":
            existed = any(path.replace("\\", "/").casefold() == relative.casefold() for path in indexed_file_metadata(folder_id))
            remove_watched_path(folder_id, relative, recursive=is_directory)
            if existed:
                record_activity_event(folder_id, relative, "deleted")
            return
        if is_directory and kind == "sync_tree":
            if not target.is_dir():
                return
            known_paths = {path.replace("\\", "/").casefold() for path in indexed_file_metadata(folder_id)}
            for current, directory_names, file_names in os.walk(target):
                directory_names[:] = [name for name in directory_names if name.casefold() not in SKIPPED_DIRECTORIES and not is_excluded(root, Path(current) / name)]
                for name in file_names:
                    target_file = Path(current) / name
                    if is_excluded(root, target_file):
                        continue
                    item = index_file(root, target_file)
                    if item:
                        upsert_watched_file(folder_id, item)
                        relative_file = str(item["relative_path"]).replace("\\", "/").casefold()
                        record_activity_event(folder_id, relative_file, "modified" if relative_file in known_paths else "created")
            return
        existed = any(path.replace("\\", "/").casefold() == relative.casefold() for path in indexed_file_metadata(folder_id))
        item = index_file(root, target)
        if item:
            upsert_watched_file(folder_id, item)
            record_activity_event(folder_id, relative, "modified" if existed else "created")
        else:
            remove_watched_path(folder_id, relative)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            events = pending_indexing_events()
            worked = False
            for event in events:
                folder_id = str(event["folder_id"])
                with self._lock:
                    if folder_id in self.paused_folders:
                        continue
                try:
                    enqueued_at = datetime.fromisoformat(str(event["queued_at"])).timestamp()
                except ValueError:
                    enqueued_at = time.time()
                if time.time() - enqueued_at < self.debounce_seconds:
                    continue
                worked = True
                try:
                    folders = list_watched_folders()
                    folder = next((item for item in folders if item["folder_id"] == folder_id), None)
                    if folder is None:
                        complete_indexing_event(int(event["id"]), str(event["queued_at"]))
                        continue
                    self._apply((folder_id, folder["path"], str(event["relative_path"]), str(event["event_type"]), bool(event["is_directory"])))
                    complete_indexing_event(int(event["id"]), str(event["queued_at"]))
                    with self._lock:
                        self.processed += 1
                        self.last_error = None
                except Exception as error:
                    fail_indexing_event(int(event["id"]), str(event["queued_at"]), str(error))
                    self._record_error(error)
            if not worked:
                self.stop_event.wait(0.25)


watcher = FolderWatcher()
