"""Local file-system monitoring for folders explicitly added to RecallX."""

from __future__ import annotations

import os
import ctypes
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from recallx_api.scanner import index_file, is_excluded, resolve_folder, SKIPPED_DIRECTORIES, SUPPORTED_TYPES
from recallx_api.storage import (
    complete_indexing_event, enqueue_indexing_event, fail_indexing_event, indexing_queue_status,
    indexed_file_metadata, list_watched_folders, pending_indexing_events, record_activity_event, record_activity_move, remove_watched_path, upsert_watched_file,
    move_indexed_file, clear_indexing_events_under,
)

REMOTE_RECONCILE_INTERVAL_SECONDS = 300


def _is_network_or_removable_path(path: str) -> bool:
    """Identify paths whose filesystem notifications commonly need polling backup."""
    normalized = path.replace("/", "\\")
    if normalized.startswith("\\\\"):
        return True
    if os.name == "nt":
        drive = Path(path).drive
        if not drive:
            return False
        try:
            drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive + "\\")
            return drive_type in {2, 4}  # DRIVE_REMOVABLE or DRIVE_REMOTE
        except (AttributeError, OSError):
            return False
    try:
        return Path(path).is_mount()
    except OSError:
        return False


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
        if relative.casefold() == ".recallxignore":
            self.service.enqueue(self.folder_id, str(self.root), ".", "sync_tree", True)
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
        destination = getattr(event, "dest_path", "")
        if event.is_directory and destination:
            try:
                source_relative = Path(event.src_path).relative_to(self.root).as_posix()
            except ValueError:
                source_relative = ""
            candidates: list[tuple[int, str, Path, str]] = []
            if source_relative:
                for folder in list_watched_folders():
                    try:
                        destination_root = resolve_folder(str(folder["path"]))
                        destination_relative = Path(destination).relative_to(destination_root).as_posix()
                    except (ValueError, OSError, RuntimeError):
                        continue
                    candidates.append((len(destination_root.parts), str(folder["folder_id"]), destination_root, destination_relative))
            if candidates:
                _, destination_folder_id, destination_root, destination_relative = max(candidates, key=lambda item: item[0])
                ignored_parts = Path(source_relative).parts + Path(destination_relative).parts
                if (not any(part.casefold() in SKIPPED_DIRECTORIES for part in ignored_parts)
                        and not is_excluded(self.root, Path(event.src_path))
                        and not is_excluded(destination_root, Path(destination))):
                    self.service.enqueue(self.folder_id, str(self.root), source_relative, "move_tree", True,
                                         destination_folder_id, destination_relative)
                    return
        if not event.is_directory and destination:
            try:
                source_relative = Path(event.src_path).relative_to(self.root).as_posix()
                destination_relative = Path(destination).relative_to(self.root).as_posix()
            except ValueError:
                source_relative = destination_relative = ""
            if source_relative and destination_relative and source_relative.casefold() != ".recallxignore" and destination_relative.casefold() != ".recallxignore" and not is_excluded(self.root, Path(event.src_path)) and not is_excluded(self.root, Path(destination)):
                if not any(part.casefold() in SKIPPED_DIRECTORIES for part in Path(source_relative).parts + Path(destination_relative).parts):
                    self.service.enqueue(self.folder_id, str(self.root), source_relative, "move_delete", False)
                    self.service.enqueue(self.folder_id, str(self.root), destination_relative, "move_sync", False)
                    record_activity_move(self.folder_id, source_relative, destination_relative)
                    return
        self._enqueue(event, "delete", event.src_path)
        self._enqueue(event, "sync_tree" if event.is_directory else "sync", destination)


class FolderWatcher:
    """Debounced observer queue that applies file changes without rescanning whole libraries."""

    def __init__(self, debounce_seconds: float = 0.65) -> None:
        self.debounce_seconds = debounce_seconds
        self.observers: dict[str, Observer] = {}
        self.paused_folders: set[str] = set()
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.bootstrap_worker: threading.Thread | None = None
        self._lock = threading.RLock()
        self.processed = 0
        self.errors = 0
        self.last_error: str | None = None
        self.last_remote_reconcile = 0.0
        self.on_index_change: Callable[[], None] | None = None

    def enqueue(self, folder_id: str, root: str, relative: str, kind: str, is_directory: bool,
                destination_folder_id: str | None = None, destination_relative_path: str | None = None) -> None:
        del root  # The canonical folder path is loaded from the database when work is applied.
        enqueue_indexing_event(folder_id, relative, kind, is_directory, destination_folder_id, destination_relative_path)

    def start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        self.stop_event.clear()
        self.worker = threading.Thread(target=self._run, name="RecallX folder indexer", daemon=True)
        self.worker.start()
        self.bootstrap_worker = threading.Thread(target=self._resume_folders, name="RecallX folder recovery", daemon=True)
        self.bootstrap_worker.start()

    def _resume_folders(self) -> None:
        """Restore folder observers and reconcile outside API startup's critical path."""
        for folder in list_watched_folders():
            if self.stop_event.is_set():
                return
            self.watch(folder["folder_id"], folder["path"])

    def watch(self, folder_id: str, folder_path: str) -> None:
        should_reconcile = False
        with self._lock:
            self.paused_folders.discard(folder_id)
            current_observer = self.observers.get(folder_id)
            if current_observer:
                if current_observer.is_alive():
                    return
                self.observers.pop(folder_id, None)
            try:
                root = resolve_folder(folder_path)
                observer = Observer()
                observer.schedule(_FolderHandler(self, folder_id, root), str(root), recursive=True)
                observer.start()
                self.observers[folder_id] = observer
                should_reconcile = True
            except (OSError, RuntimeError, ValueError) as error:
                self._record_error(error)
        if should_reconcile:
            self._reconcile(folder_id, folder_path)

    def _reconcile(self, folder_id: str, folder_path: str) -> None:
        """Compare lightweight file metadata at launch to catch changes made while RecallX was closed."""
        try:
            root = resolve_folder(folder_path)
            indexed = indexed_file_metadata(folder_id)
            indexed_by_fold = {old_path.replace("\\", "/").casefold(): (old_path, value) for old_path, value in indexed.items()}
            current: set[str] = set()
            inaccessible: list[str] = []

            def on_walk_error(error: OSError) -> None:
                failed = Path(error.filename) if error.filename else root
                try:
                    inaccessible.append(failed.relative_to(root).as_posix())
                except ValueError:
                    inaccessible.append(".")
                self._record_error(error)

            for directory, directory_names, file_names in os.walk(root, onerror=on_walk_error):
                if self.stop_event.is_set():
                    return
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
                normalized = relative.replace("\\", "/").casefold()
                if any(prefix in {"", "."} or normalized == prefix.replace("\\", "/").casefold() or normalized.startswith(prefix.replace("\\", "/").casefold().rstrip("/") + "/") for prefix in inaccessible):
                    continue
                if normalized not in current:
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
        if self.bootstrap_worker and self.bootstrap_worker is not threading.current_thread():
            self.bootstrap_worker.join(timeout=3)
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
            self.last_error = f"{type(error).__name__}: local indexing could not complete; check access and available storage."[:240]

    def _reconcile_network_and_removable_folders(self) -> None:
        """Poll non-local volumes occasionally to recover missed or unavailable events."""
        for folder in list_watched_folders():
            folder_id = folder["folder_id"]
            folder_path = folder["path"]
            if not _is_network_or_removable_path(folder_path) or self.stop_event.is_set():
                continue
            with self._lock:
                observer = self.observers.get(folder_id)
                active = bool(observer and observer.is_alive())
            if active:
                self._reconcile(folder_id, folder_path)
            else:
                self.watch(folder_id, folder_path)

    def _apply(self, event: tuple[str, str, str, str, bool] | tuple[str, str, str, str, bool, str | None, str | None]) -> None:
        folder_id, root_text, relative, kind, is_directory = event[:5]
        destination_folder_id = event[5] if len(event) > 5 else None
        destination_relative_path = event[6] if len(event) > 6 else None
        root = Path(root_text)
        target = root / relative
        if kind == "move_tree" and is_directory:
            watched = {str(item["folder_id"]): Path(str(item["path"])) for item in list_watched_folders()}
            destination_folder = watched.get(str(destination_folder_id)) if destination_folder_id else None
            if destination_folder is None or not destination_relative_path:
                return
            try:
                destination_root = resolve_folder(str(destination_folder))
                destination = (destination_root / destination_relative_path).resolve(strict=True)
                if not destination.is_dir() or not destination.is_relative_to(destination_root):
                    return
            except (OSError, RuntimeError, ValueError):
                return

            # Older child notifications are superseded by this full subtree pass.
            # Clear them before walking so fresh writes arriving during the pass stay queued.
            clear_indexing_events_under(folder_id, relative)
            clear_indexing_events_under(str(destination_folder_id), str(destination_relative_path))
            prefix = relative.replace("\\", "/").strip("/").casefold()
            known = indexed_file_metadata(folder_id)
            source_rows: dict[str, tuple[str, dict[str, object]]] = {}
            for source_path, metadata in known.items():
                normalized = source_path.replace("\\", "/").casefold()
                if normalized.startswith(prefix.rstrip("/") + "/"):
                    source_rows[normalized] = (source_path, metadata)
            discovered: dict[str, Path] = {}
            inaccessible: list[str] = []

            def on_walk_error(error: OSError) -> None:
                failed = Path(error.filename) if error.filename else destination
                try:
                    inaccessible.append(failed.relative_to(destination).as_posix().replace("\\", "/").casefold())
                except ValueError:
                    inaccessible.append("")
                self._record_error(error)

            for current, directory_names, file_names in os.walk(destination, onerror=on_walk_error):
                directory_names[:] = [name for name in directory_names if name.casefold() not in SKIPPED_DIRECTORIES and not is_excluded(destination_root, Path(current) / name)]
                for name in file_names:
                    path = Path(current) / name
                    if not is_excluded(destination_root, path) and path.suffix.casefold() in SUPPORTED_TYPES:
                        discovered[path.relative_to(destination).as_posix().casefold()] = path

            matched_source: set[str] = set()
            seen_destination: set[str] = set()
            for suffix, path in discovered.items():
                destination_path = (Path(destination_relative_path) / Path(path.relative_to(destination))).as_posix()
                item = index_file(destination_root, path)
                if not item:
                    continue
                seen_destination.add(destination_path.replace("\\", "/").casefold())
                source_path = (Path(relative) / Path(suffix)).as_posix().replace("\\", "/")
                source_key = source_path.casefold()
                prior = source_rows.get(source_key)
                if prior and prior[1].get("content_hash") and move_indexed_file(
                        folder_id, prior[0], str(destination_folder_id), item, str(prior[1]["content_hash"])):
                    matched_source.add(source_key)
                    record_activity_move(str(destination_folder_id), prior[0], destination_path)
                else:
                    upsert_watched_file(str(destination_folder_id), item)
                    record_activity_event(str(destination_folder_id), destination_path, "created", str(item.get("content_hash") or "") or None)

            for source_key, (source_path, _) in source_rows.items():
                suffix = source_key[len(prefix.rstrip("/") + "/"):]
                blocked = any(not folder or folder == suffix or suffix.startswith(folder.rstrip("/") + "/") for folder in inaccessible)
                if source_key not in matched_source and not blocked:
                    remove_watched_path(folder_id, source_path)

            return
        if kind in {"delete", "move_delete"}:
            metadata = indexed_file_metadata(folder_id)
            prior = next((item for path, item in metadata.items() if path.replace("\\", "/").casefold() == relative.casefold()), None)
            remove_watched_path(folder_id, relative, recursive=is_directory)
            if prior and kind == "delete":
                record_activity_event(folder_id, relative, "deleted", str(prior.get("content_hash") or "") or None)
            return
        if is_directory and kind == "sync_tree":
            if not target.is_dir():
                return
            known = {path.replace("\\", "/").casefold(): path for path in indexed_file_metadata(folder_id)}
            seen: set[str] = set()
            inaccessible: list[str] = []

            def on_walk_error(error: OSError) -> None:
                failed = Path(error.filename) if error.filename else target
                try:
                    relative_failed = failed.relative_to(root).as_posix().replace("\\", "/").casefold()
                    inaccessible.append("" if relative_failed == "." else relative_failed)
                except ValueError:
                    inaccessible.append("")
                self._record_error(error)

            for current, directory_names, file_names in os.walk(target, onerror=on_walk_error):
                directory_names[:] = [name for name in directory_names if name.casefold() not in SKIPPED_DIRECTORIES and not is_excluded(root, Path(current) / name)]
                for name in file_names:
                    target_file = Path(current) / name
                    if is_excluded(root, target_file):
                        continue
                    item = index_file(root, target_file)
                    if item:
                        upsert_watched_file(folder_id, item)
                        relative_file = str(item["relative_path"]).replace("\\", "/").casefold()
                        seen.add(relative_file)
                        record_activity_event(folder_id, relative_file, "modified" if relative_file in known else "created", str(item.get("content_hash") or "") or None)
            target_prefix = target.relative_to(root).as_posix().replace("\\", "/").strip("/").casefold()
            if target_prefix == ".":
                target_prefix = ""
            for normalized, original in known.items():
                in_target = not target_prefix or normalized == target_prefix or normalized.startswith(target_prefix + "/")
                blocked = any(not prefix or normalized == prefix or normalized.startswith(prefix.rstrip("/") + "/") for prefix in inaccessible)
                if in_target and normalized not in seen and not blocked:
                    remove_watched_path(folder_id, original)
            return
        existed = any(path.replace("\\", "/").casefold() == relative.casefold() for path in indexed_file_metadata(folder_id))
        item = index_file(root, target)
        if item:
            upsert_watched_file(folder_id, item)
            if kind != "move_sync":
                record_activity_event(folder_id, relative, "modified" if existed else "created", str(item.get("content_hash") or "") or None)
        else:
            remove_watched_path(folder_id, relative)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            now = time.monotonic()
            if now - self.last_remote_reconcile >= REMOTE_RECONCILE_INTERVAL_SECONDS:
                self.last_remote_reconcile = now
                try:
                    self._reconcile_network_and_removable_folders()
                except Exception as error:
                    self._record_error(error)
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
                    self._apply((folder_id, folder["path"], str(event["relative_path"]), str(event["event_type"]), bool(event["is_directory"]),
                                 str(event["destination_folder_id"]) if event.get("destination_folder_id") else None,
                                 str(event["destination_relative_path"]) if event.get("destination_relative_path") else None))
                    complete_indexing_event(int(event["id"]), str(event["queued_at"]))
                    if str(event["event_type"]) in {"sync", "sync_tree", "move_sync"} and self.on_index_change:
                        self.on_index_change()
                    with self._lock:
                        self.processed += 1
                        self.last_error = None
                except Exception as error:
                    fail_indexing_event(int(event["id"]), str(event["queued_at"]), type(error).__name__)
                    self._record_error(error)
            if not worked:
                self.stop_event.wait(0.25)


watcher = FolderWatcher()
