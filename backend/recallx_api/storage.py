"""Versioned, local SQLite storage for the RecallX file library and search index."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
import sys
import threading
import time
import uuid
import copy
from collections import OrderedDict
from difflib import SequenceMatcher
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

_MIGRATION_LOCK = threading.Lock()
_READY_PATHS: set[str] = set()
_WORD = re.compile(r"[\w]+", re.UNICODE)
_SEARCH_CACHE: OrderedDict[tuple[object, ...], tuple[float, list[dict[str, object]]]] = OrderedDict()
_SEARCH_CACHE_LOCK = threading.RLock()
_SEARCH_CACHE_TTL = 3.0


def invalidate_search_cache() -> None:
    """Drop cached results after any committed change to indexed file data."""
    with _SEARCH_CACHE_LOCK:
        _SEARCH_CACHE.clear()


def database_path() -> Path:
    """Return the per-user database path; tests may isolate it with an env override."""
    override = os.environ.get("RECALLX_DATABASE_PATH")
    if override:
        return Path(override).expanduser().resolve()
    data_directory = os.environ.get("RECALLX_DATA_DIR")
    if data_directory:
        return Path(data_directory).expanduser().resolve() / "recallx.sqlite3"
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "RecallX" / "recallx.sqlite3"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _migrate(connection: sqlite3.Connection, path_key: str) -> None:
    with _MIGRATION_LOCK:
        if path_key in _READY_PATHS:
            return
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
        current = connection.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]
        if current < 1:
            connection.executescript("""
                CREATE TABLE folders (
                    id TEXT PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_scanned_at TEXT
                );
                CREATE TABLE scan_runs (
                    scan_id TEXT PRIMARY KEY,
                    folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    files_seen INTEGER NOT NULL DEFAULT 0,
                    supported_count INTEGER NOT NULL DEFAULT 0,
                    unsupported_count INTEGER NOT NULL DEFAULT 0,
                    total_bytes INTEGER NOT NULL DEFAULT 0,
                    errors_count INTEGER NOT NULL DEFAULT 0,
                    file_types_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX scan_runs_folder_started ON scan_runs(folder_id, started_at DESC);
                CREATE TABLE files (
                    id INTEGER PRIMARY KEY,
                    folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    name TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    category TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    modified_at TEXT NOT NULL,
                    text_content TEXT NOT NULL DEFAULT '',
                    indexed_at TEXT NOT NULL,
                    UNIQUE(folder_id, relative_path)
                );
                CREATE INDEX files_folder ON files(folder_id);
                CREATE INDEX files_extension ON files(extension);
                CREATE INDEX files_modified ON files(modified_at);
                CREATE TABLE scan_staging (
                    scan_id TEXT NOT NULL REFERENCES scan_runs(scan_id) ON DELETE CASCADE,
                    folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    name TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    category TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    modified_at TEXT NOT NULL,
                    text_content TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY(scan_id, relative_path)
                ) WITHOUT ROWID;
                CREATE VIRTUAL TABLE files_fts USING fts5(
                    name, relative_path, text_content,
                    content='files', content_rowid='id',
                    tokenize='unicode61 remove_diacritics 2'
                );
                CREATE TRIGGER files_ai AFTER INSERT ON files BEGIN
                    INSERT INTO files_fts(rowid, name, relative_path, text_content)
                    VALUES (new.id, new.name, new.relative_path, new.text_content);
                END;
                CREATE TRIGGER files_ad AFTER DELETE ON files BEGIN
                    INSERT INTO files_fts(files_fts, rowid, name, relative_path, text_content)
                    VALUES ('delete', old.id, old.name, old.relative_path, old.text_content);
                END;
                CREATE TRIGGER files_au AFTER UPDATE ON files BEGIN
                    INSERT INTO files_fts(files_fts, rowid, name, relative_path, text_content)
                    VALUES ('delete', old.id, old.name, old.relative_path, old.text_content);
                    INSERT INTO files_fts(rowid, name, relative_path, text_content)
                    VALUES (new.id, new.name, new.relative_path, new.text_content);
                END;
                INSERT INTO schema_migrations(version, applied_at) VALUES (1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 2:
            connection.executescript("""
                ALTER TABLE files ADD COLUMN ocr_lines_json TEXT NOT NULL DEFAULT '[]';
                ALTER TABLE scan_staging ADD COLUMN ocr_lines_json TEXT NOT NULL DEFAULT '[]';
                INSERT INTO schema_migrations(version, applied_at) VALUES (2, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 3:
            connection.executescript("""
                CREATE TABLE semantic_chunks (
                    id INTEGER PRIMARY KEY,
                    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
                    model_name TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    passage TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    embedding BLOB NOT NULL,
                    UNIQUE(file_id, model_name, chunk_index)
                );
                CREATE INDEX semantic_chunks_model_file ON semantic_chunks(model_name, file_id);
                CREATE TABLE semantic_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    model_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    indexed_files INTEGER NOT NULL DEFAULT 0,
                    total_files INTEGER NOT NULL DEFAULT 0,
                    passage_count INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO semantic_state(id, model_name, status, updated_at)
                VALUES (1, 'BAAI/bge-small-en-v1.5', 'disabled', strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
                INSERT INTO schema_migrations(version, applied_at) VALUES (3, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 4:
            connection.executescript("""
                CREATE TABLE smart_collections (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    query TEXT NOT NULL,
                    folder_id TEXT REFERENCES folders(id) ON DELETE CASCADE,
                    category TEXT,
                    sort TEXT NOT NULL DEFAULT 'relevance',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX smart_collections_created ON smart_collections(created_at DESC);
                INSERT INTO schema_migrations(version, applied_at) VALUES (4, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 5:
            connection.executescript("""
                ALTER TABLE files ADD COLUMN image_hash TEXT;
                ALTER TABLE scan_staging ADD COLUMN image_hash TEXT;
                CREATE INDEX files_image_hash ON files(image_hash) WHERE image_hash IS NOT NULL;
                INSERT INTO schema_migrations(version, applied_at) VALUES (5, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 6:
            connection.executescript("""
                ALTER TABLE folders ADD COLUMN watch_enabled INTEGER NOT NULL DEFAULT 1;
                INSERT INTO schema_migrations(version, applied_at) VALUES (6, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 7:
            connection.executescript("""
                CREATE TABLE indexing_queue (
                    id INTEGER PRIMARY KEY,
                    folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    is_directory INTEGER NOT NULL DEFAULT 0,
                    queued_at TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    UNIQUE(folder_id, relative_path)
                );
                CREATE INDEX indexing_queue_ready ON indexing_queue(attempts, queued_at);
                INSERT INTO schema_migrations(version, applied_at) VALUES (7, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 8:
            connection.executescript("""
                ALTER TABLE files ADD COLUMN page_texts_json TEXT NOT NULL DEFAULT '[]';
                ALTER TABLE scan_staging ADD COLUMN page_texts_json TEXT NOT NULL DEFAULT '[]';
                CREATE TABLE search_history (
                    id INTEGER PRIMARY KEY,
                    query TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    searched_at TEXT NOT NULL
                );
                CREATE INDEX search_history_recent ON search_history(searched_at DESC);
                INSERT INTO schema_migrations(version, applied_at) VALUES (8, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 9:
            connection.executescript("""
                ALTER TABLE smart_collections ADD COLUMN filters_json TEXT NOT NULL DEFAULT '{}';
                INSERT INTO schema_migrations(version, applied_at) VALUES (9, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 10:
            connection.executescript("""
                CREATE TABLE search_feedback (
                    query TEXT NOT NULL COLLATE NOCASE,
                    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
                    rating INTEGER NOT NULL CHECK (rating IN (-1, 1)),
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(query, file_id)
                ) WITHOUT ROWID;
                INSERT INTO schema_migrations(version, applied_at) VALUES (10, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 11:
            connection.executescript("""
                ALTER TABLE files ADD COLUMN content_hash TEXT;
                ALTER TABLE scan_staging ADD COLUMN content_hash TEXT;
                CREATE INDEX files_content_hash ON files(content_hash) WHERE content_hash IS NOT NULL;
                CREATE TABLE activity_events (
                    id INTEGER PRIMARY KEY,
                    folder_id TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    observed_at TEXT NOT NULL
                );
                CREATE INDEX activity_events_observed ON activity_events(observed_at DESC);
                INSERT INTO schema_migrations(version, applied_at) VALUES (11, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 12:
            connection.executescript("""
                CREATE TABLE file_annotations (
                    file_id INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    note TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );
                INSERT INTO schema_migrations(version, applied_at) VALUES (12, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 13:
            connection.executescript("""
                CREATE INDEX files_category_size ON files(category, size_bytes DESC);
                CREATE INDEX files_folder_modified ON files(folder_id, modified_at DESC);
                CREATE INDEX activity_events_folder_observed ON activity_events(folder_id, observed_at DESC);
                INSERT INTO schema_migrations(version, applied_at) VALUES (13, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 14:
            connection.executescript("""
                CREATE TABLE user_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                INSERT INTO user_settings(key,value) VALUES ('activity_tracking','true'),('activity_retention_days','90');
                INSERT INTO schema_migrations(version, applied_at) VALUES (14, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 15:
            connection.executescript("""
                CREATE TABLE extraction_cache (
                    content_hash TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    text_content TEXT NOT NULL DEFAULT '',
                    ocr_lines_json TEXT NOT NULL DEFAULT '[]',
                    page_texts_json TEXT NOT NULL DEFAULT '[]',
                    cached_at TEXT NOT NULL,
                    PRIMARY KEY(content_hash, extension)
                ) WITHOUT ROWID;
                INSERT INTO user_settings(key,value) VALUES ('offline_mode','false'),('processing_mode','balanced');
                INSERT INTO schema_migrations(version, applied_at) VALUES (15, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 16:
            connection.executescript("""
                CREATE TABLE plugins (
                    id TEXT PRIMARY KEY,
                    manifest_json TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    installed_at TEXT NOT NULL
                );
                INSERT INTO schema_migrations(version, applied_at) VALUES (16, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 17:
            connection.executescript("""
                ALTER TABLE files ADD COLUMN dominant_color TEXT;
                ALTER TABLE scan_staging ADD COLUMN dominant_color TEXT;
                CREATE INDEX files_dominant_color ON files(dominant_color) WHERE dominant_color IS NOT NULL;
                INSERT INTO schema_migrations(version, applied_at) VALUES (17, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 18:
            connection.executescript("""
                CREATE TABLE visual_embeddings (
                    file_id INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
                    model_name TEXT NOT NULL,
                    source_hash TEXT NOT NULL,
                    dimensions INTEGER NOT NULL,
                    embedding BLOB NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX visual_embeddings_model ON visual_embeddings(model_name, file_id);
                CREATE TABLE media_transcripts (
                    file_id INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
                    source_hash TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    language TEXT,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    transcript_text TEXT NOT NULL,
                    segments_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );
                CREATE TRIGGER files_model_artifacts_invalidated AFTER UPDATE OF content_hash ON files
                WHEN old.content_hash IS NOT new.content_hash BEGIN
                    DELETE FROM visual_embeddings WHERE file_id=new.id;
                    DELETE FROM media_transcripts WHERE file_id=new.id;
                END;
                INSERT INTO schema_migrations(version, applied_at) VALUES (18, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 19:
            connection.executescript("""
                CREATE TABLE local_model_preferences (
                    id INTEGER PRIMARY KEY CHECK (id=1),
                    visual_search_enabled INTEGER NOT NULL DEFAULT 0,
                    transcription_enabled INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO local_model_preferences(id, updated_at) VALUES (1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
                INSERT INTO schema_migrations(version, applied_at) VALUES (19, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 20:
            connection.executescript("""
                ALTER TABLE media_transcripts ADD COLUMN base_text TEXT NOT NULL DEFAULT '';
                INSERT INTO schema_migrations(version, applied_at) VALUES (20, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 21:
            connection.executescript("""
                ALTER TABLE activity_events ADD COLUMN related_path TEXT;
                INSERT INTO schema_migrations(version, applied_at) VALUES (21, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 22:
            connection.executescript("""
                CREATE TABLE managed_imports (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('bookmarks','email')),
                    source_name TEXT NOT NULL, source_hash TEXT NOT NULL, root_path TEXT NOT NULL,
                    folder_id TEXT, scan_id TEXT, record_count INTEGER NOT NULL, created_at TEXT NOT NULL,
                    UNIQUE(kind, source_hash)
                );
                CREATE TABLE managed_import_items (
                    import_id TEXT NOT NULL REFERENCES managed_imports(id) ON DELETE CASCADE,
                    record_hash TEXT NOT NULL, PRIMARY KEY(import_id, record_hash)
                );
                CREATE UNIQUE INDEX managed_import_item_unique ON managed_import_items(record_hash);
                INSERT INTO schema_migrations(version, applied_at) VALUES (22, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 23:
            connection.executescript("""
                CREATE TABLE video_frame_index (
                    file_id INTEGER PRIMARY KEY REFERENCES files(id) ON DELETE CASCADE,
                    model_name TEXT NOT NULL, source_hash TEXT NOT NULL,
                    sampling_interval INTEGER NOT NULL, frame_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE video_frame_embeddings (
                    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
                    timestamp_seconds REAL NOT NULL, model_name TEXT NOT NULL, source_hash TEXT NOT NULL,
                    dimensions INTEGER NOT NULL, embedding BLOB NOT NULL, updated_at TEXT NOT NULL,
                    PRIMARY KEY(file_id, timestamp_seconds)
                ) WITHOUT ROWID;
                CREATE INDEX video_frame_embeddings_model ON video_frame_embeddings(model_name, file_id);
                CREATE TRIGGER files_video_artifacts_invalidated AFTER UPDATE OF content_hash ON files
                WHEN old.content_hash IS NOT new.content_hash BEGIN
                    DELETE FROM video_frame_embeddings WHERE file_id=new.id;
                    DELETE FROM video_frame_index WHERE file_id=new.id;
                END;
                INSERT INTO schema_migrations(version, applied_at) VALUES (23, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 24:
            connection.executescript("""
                CREATE TABLE curated_projects (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, pinned INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE curated_project_members (
                    project_id TEXT NOT NULL REFERENCES curated_projects(id) ON DELETE CASCADE,
                    file_id INTEGER NOT NULL, content_hash TEXT, folder_id TEXT, relative_path TEXT NOT NULL,
                    name TEXT NOT NULL, included INTEGER NOT NULL CHECK(included IN (0,1)),
                    PRIMARY KEY(project_id,file_id,included)
                );
                CREATE INDEX curated_project_members_hash ON curated_project_members(content_hash);
                INSERT INTO schema_migrations(version, applied_at) VALUES (24, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 25:
            connection.executescript("""
                ALTER TABLE activity_events ADD COLUMN content_hash TEXT;
                CREATE INDEX activity_events_content_hash ON activity_events(content_hash, observed_at DESC) WHERE content_hash IS NOT NULL;
                INSERT INTO schema_migrations(version, applied_at) VALUES (25, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 26:
            connection.executescript("""
                ALTER TABLE indexing_queue ADD COLUMN destination_folder_id TEXT;
                ALTER TABLE indexing_queue ADD COLUMN destination_relative_path TEXT;
                INSERT INTO schema_migrations(version, applied_at) VALUES (26, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
            """)
        if current < 27:
            connection.execute("INSERT OR IGNORE INTO user_settings(key,value) VALUES ('legacy_office_enabled','false')")
            connection.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (27, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))")
        connection.execute(
            "UPDATE scan_runs SET status='interrupted', completed_at=? WHERE status IN ('queued', 'scanning')",
            (_utc_now(),),
        )
        connection.execute("DELETE FROM scan_staging WHERE scan_id IN (SELECT scan_id FROM scan_runs WHERE status='interrupted')")
        if current >= 2:
            connection.execute("UPDATE semantic_state SET status='needs_refresh' WHERE status='indexing'")
        connection.commit()
        _READY_PATHS.add(path_key)


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path_key = str(path)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    connection.execute("PRAGMA journal_mode = WAL")
    try:
        _migrate(connection, path_key)
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def begin_scan(scan_id: str, folder_path: Path) -> tuple[str, str]:
    folder_id = uuid.uuid4().hex
    name = folder_path.name or str(folder_path)
    now = _utc_now()
    with _connect() as connection:
        connection.execute(
            "INSERT INTO folders(id, path, name, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(path) DO UPDATE SET name=excluded.name",
            (folder_id, str(folder_path), name, now),
        )
        row = connection.execute("SELECT id, name FROM folders WHERE path=?", (str(folder_path),)).fetchone()
        folder_id = str(row["id"])
        name = str(row["name"])
        connection.execute(
            "INSERT INTO scan_runs(scan_id, folder_id, status, started_at) VALUES (?, ?, 'scanning', ?)",
            (scan_id, folder_id, now),
        )
    return folder_id, name


def stage_files(scan_id: str, folder_id: str, files: list[dict[str, object]]) -> None:
    if not files:
        return
    rows = [
        (
            scan_id, folder_id, str(item["relative_path"]), str(item["name"]), str(item["extension"]),
            str(item["category"]), int(item["size_bytes"]), str(item["modified_at"]), str(item.get("text_content", "")),
            json.dumps(item.get("ocr_lines", []), ensure_ascii=False, separators=(",", ":")),
            item.get("image_hash"),
            item.get("dominant_color"),
            json.dumps(item.get("page_texts", []), ensure_ascii=False, separators=(",", ":")),
            item.get("content_hash"),
        )
        for item in files if not item.get("_reuse_existing")
    ]
    with _connect() as connection:
        if rows:
            connection.executemany(
            "INSERT OR REPLACE INTO scan_staging "
            "(scan_id, folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        for item in files:
            if not item.get("_reuse_existing"):
                continue
            connection.execute(
                "INSERT OR REPLACE INTO scan_staging "
                "(scan_id, folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash) "
                "SELECT ?, ?, ?, ?, ?, ?, ?, ?, text_content, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash "
                "FROM files WHERE folder_id=? AND relative_path=? AND size_bytes=? AND modified_at=? AND extension=? AND category=? AND content_hash=?",
                (
                    scan_id, folder_id, str(item["relative_path"]), str(item["name"]), str(item["extension"]),
                    str(item["category"]), int(item["size_bytes"]), str(item["modified_at"]),
                    folder_id, str(item["relative_path"]), int(item["size_bytes"]), str(item["modified_at"]),
                    str(item["extension"]), str(item["category"]), str(item["content_hash"]),
                ),
            )


def _prune_extraction_cache(connection: sqlite3.Connection) -> None:
    connection.execute("DELETE FROM extraction_cache WHERE NOT EXISTS (SELECT 1 FROM files WHERE files.content_hash=extraction_cache.content_hash)")


def finish_scan(scan_id: str, folder_id: str, result: dict[str, object]) -> None:
    now = _utc_now()
    with _connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        preserved: list[int] = []
        preserve_paths = [
            (str(item.get("path", "")).replace("\\", "/").strip("/"), bool(item.get("directory")))
            for item in result.get("preserve_paths", []) if isinstance(item, dict)
        ]
        if preserve_paths:
            for row in connection.execute("SELECT id, relative_path FROM files WHERE folder_id=?", (folder_id,)).fetchall():
                relative = str(row["relative_path"]).replace("\\", "/").strip("/")
                if any(relative == path or (directory and (path in {"", "."} or relative.startswith(path + "/"))) for path, directory in preserve_paths):
                    preserved.append(int(row["id"]))
        if preserved:
            placeholders = ",".join("?" for _ in preserved)
            connection.execute(f"DELETE FROM files WHERE folder_id=? AND id NOT IN ({placeholders})", (folder_id, *preserved))
        else:
            connection.execute("DELETE FROM files WHERE folder_id=?", (folder_id,))
        connection.execute(
            "INSERT INTO files(folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, indexed_at, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash) "
            "SELECT folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, ?, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash "
            "FROM scan_staging WHERE scan_id=? AND 1 "
            "ON CONFLICT(folder_id, relative_path) DO UPDATE SET name=excluded.name, extension=excluded.extension, category=excluded.category, "
            "size_bytes=excluded.size_bytes, modified_at=excluded.modified_at, text_content=excluded.text_content, indexed_at=excluded.indexed_at, "
            "ocr_lines_json=excluded.ocr_lines_json, image_hash=excluded.image_hash, dominant_color=excluded.dominant_color, "
            "page_texts_json=excluded.page_texts_json, content_hash=excluded.content_hash",
            (now, scan_id),
        )
        connection.execute(
            "UPDATE folders SET last_scanned_at=? WHERE id=?",
            (now, folder_id),
        )
        connection.execute(
            "UPDATE scan_runs SET status='complete', completed_at=?, files_seen=?, supported_count=?, "
            "unsupported_count=?, total_bytes=?, errors_count=?, file_types_json=? WHERE scan_id=?",
            (
                now, int(result["files_seen"]), int(result["supported_count"]), int(result["unsupported_count"]),
                int(result["total_bytes"]), int(result["errors_count"]),
                json.dumps(result["file_types"], separators=(",", ":")), scan_id,
            ),
        )
        connection.execute("DELETE FROM scan_staging WHERE scan_id=?", (scan_id,))
        connection.execute(
            "UPDATE semantic_state SET status=CASE WHEN status IN ('ready', 'needs_refresh') THEN 'needs_refresh' ELSE status END, "
            "updated_at=? WHERE id=1",
            (now,),
        )
        _prune_extraction_cache(connection)
    invalidate_search_cache()


def end_scan(scan_id: str, status: str, result: dict[str, object] | None = None, error: str | None = None) -> None:
    now = _utc_now()
    values = result or {}
    with _connect() as connection:
        connection.execute(
            "UPDATE scan_runs SET status=?, completed_at=?, files_seen=?, supported_count=?, unsupported_count=?, "
            "total_bytes=?, errors_count=?, file_types_json=? WHERE scan_id=?",
            (
                status, now, int(values.get("files_seen", 0)), int(values.get("supported_count", 0)),
                int(values.get("unsupported_count", 0)), int(values.get("total_bytes", 0)),
                int(values.get("errors_count", 0)), json.dumps(values.get("file_types", {}), separators=(",", ":")), scan_id,
            ),
        )
        connection.execute("DELETE FROM scan_staging WHERE scan_id=?", (scan_id,))
        _prune_extraction_cache(connection)


def _file_row(row: sqlite3.Row) -> dict[str, object]:
    return {
        "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
        "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
    }


def list_folders() -> list[dict[str, object]]:
    with _connect() as connection:
        folders = connection.execute(
            "SELECT f.id, f.name, f.last_scanned_at, f.watch_enabled, s.scan_id, s.status, s.files_seen, s.supported_count, "
            "s.unsupported_count, s.total_bytes, s.errors_count, s.file_types_json "
            "FROM folders f LEFT JOIN scan_runs s ON s.scan_id=(SELECT scan_id FROM scan_runs WHERE folder_id=f.id ORDER BY started_at DESC LIMIT 1) "
            "ORDER BY COALESCE(f.last_scanned_at, f.created_at) DESC"
        ).fetchall()
        output: list[dict[str, object]] = []
        for folder in folders:
            if folder["scan_id"] is None or folder["status"] != "complete":
                continue
            files = connection.execute(
                "SELECT name, relative_path, extension, category, size_bytes, modified_at FROM files WHERE folder_id=? ORDER BY relative_path LIMIT 100",
                (folder["id"],),
            ).fetchall()
            output.append({
                "folder_id": folder["id"], "name": folder["name"], "last_scanned_at": folder["last_scanned_at"],
                "watch_enabled": bool(folder["watch_enabled"]),
                "scan": {
                    "scan_id": folder["scan_id"], "folder_name": folder["name"], "status": "complete",
                    "files_seen": folder["files_seen"], "supported_count": folder["supported_count"],
                    "unsupported_count": folder["unsupported_count"], "total_bytes": folder["total_bytes"],
                    "errors_count": folder["errors_count"], "file_types": json.loads(folder["file_types_json"]),
                    "files": [_file_row(row) for row in files], "error": None,
                },
            })
    return output


def list_watched_folders() -> list[dict[str, str]]:
    """Return only folders the user explicitly added and left enabled for watching."""
    with _connect() as connection:
        rows = connection.execute("SELECT id, path FROM folders WHERE watch_enabled=1 AND last_scanned_at IS NOT NULL").fetchall()
    return [{"folder_id": str(row["id"]), "path": str(row["path"])} for row in rows]


def indexed_file_metadata(folder_id: str) -> dict[str, dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute("SELECT relative_path, size_bytes, modified_at, extension, category, content_hash FROM files WHERE folder_id=?", (folder_id,)).fetchall()
    return {
        str(row["relative_path"]): {
            "size_bytes": int(row["size_bytes"]), "modified_at": str(row["modified_at"]),
            "extension": str(row["extension"]), "category": str(row["category"]), "content_hash": row["content_hash"],
        }
        for row in rows
    }


def upsert_watched_file(folder_id: str, item: dict[str, object]) -> None:
    """Incrementally replace one file row while preserving FTS and semantic cascade behavior."""
    now = _utc_now()
    with _connect() as connection:
        connection.execute(
            "DELETE FROM semantic_chunks WHERE file_id=(SELECT id FROM files WHERE folder_id=? AND relative_path=?)",
            (folder_id, str(item["relative_path"])),
        )
        connection.execute(
            "INSERT INTO files(folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, indexed_at, ocr_lines_json, image_hash, dominant_color, page_texts_json, content_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(folder_id, relative_path) DO UPDATE SET name=excluded.name, extension=excluded.extension, "
            "category=excluded.category, size_bytes=excluded.size_bytes, modified_at=excluded.modified_at, "
            "text_content=excluded.text_content, indexed_at=excluded.indexed_at, ocr_lines_json=excluded.ocr_lines_json, image_hash=excluded.image_hash, dominant_color=excluded.dominant_color, page_texts_json=excluded.page_texts_json, content_hash=excluded.content_hash",
            (
                folder_id, str(item["relative_path"]), str(item["name"]), str(item["extension"]),
                str(item["category"]), int(item["size_bytes"]), str(item["modified_at"]),
                str(item.get("text_content", "")), now,
                json.dumps(item.get("ocr_lines", []), ensure_ascii=False, separators=(",", ":")), item.get("image_hash"), item.get("dominant_color"),
                json.dumps(item.get("page_texts", []), ensure_ascii=False, separators=(",", ":")),
                item.get("content_hash"),
            ),
        )
        connection.execute(
            "UPDATE semantic_state SET status=CASE WHEN status IN ('ready', 'needs_refresh') THEN 'needs_refresh' ELSE status END, updated_at=? WHERE id=1",
            (now,),
        )
    invalidate_search_cache()


def move_indexed_file(source_folder_id: str, source_path: str, destination_folder_id: str,
                      item: dict[str, object], expected_hash: str) -> bool:
    """Update an observed move in place only when content proves the file identity."""
    now = _utc_now()
    destination_path = str(item["relative_path"])
    with _connect() as connection:
        source = connection.execute(
            "SELECT id,content_hash FROM files WHERE folder_id=? AND replace(relative_path,char(92),'/')=?",
            (source_folder_id, source_path.replace("\\", "/")),
        ).fetchone()
        if source is None or not expected_hash or str(source["content_hash"] or "") != expected_hash or str(item.get("content_hash") or "") != expected_hash:
            return False
        collision = connection.execute(
            "SELECT id FROM files WHERE folder_id=? AND replace(relative_path,char(92),'/')=?",
            (destination_folder_id, destination_path.replace("\\", "/")),
        ).fetchone()
        if collision is not None and int(collision["id"]) != int(source["id"]):
            return False
        connection.execute(
            "UPDATE files SET folder_id=?,relative_path=?,name=?,extension=?,category=?,size_bytes=?,modified_at=?,text_content=?,indexed_at=?,ocr_lines_json=?,image_hash=?,dominant_color=?,page_texts_json=?,content_hash=? WHERE id=?",
            (destination_folder_id, destination_path, str(item["name"]), str(item["extension"]), str(item["category"]),
             int(item["size_bytes"]), str(item["modified_at"]), str(item.get("text_content", "")), now,
             json.dumps(item.get("ocr_lines", []), ensure_ascii=False, separators=(",", ":")), item.get("image_hash"),
             item.get("dominant_color"), json.dumps(item.get("page_texts", []), ensure_ascii=False, separators=(",", ":")),
             expected_hash, int(source["id"])),
        )
        connection.execute(
            "UPDATE curated_project_members SET folder_id=?,relative_path=?,name=? WHERE file_id=?",
            (destination_folder_id, destination_path, str(item["name"]), int(source["id"])),
        )
        connection.execute(
            "UPDATE semantic_state SET status=CASE WHEN status IN ('ready','needs_refresh') THEN 'needs_refresh' ELSE status END,updated_at=? WHERE id=1",
            (now,),
        )
    invalidate_search_cache()
    return True


def clear_indexing_events_under(folder_id: str, relative_path: str) -> None:
    """Discard stale child notifications after a directory reconciliation supersedes them."""
    normalized = relative_path.replace("\\", "/").rstrip("/")
    with _connect() as connection:
        connection.execute(
            "DELETE FROM indexing_queue WHERE folder_id=? AND (replace(relative_path,char(92),'/')=? OR substr(replace(relative_path,char(92),'/'),1,length(?)+1)=? || '/')",
            (folder_id, normalized, normalized, normalized),
        )


def remove_watched_path(folder_id: str, relative_path: str, recursive: bool = False) -> None:
    """Remove a deleted or moved path and its semantic chunks from the index."""
    normalized = relative_path.replace("\\", "/").rstrip("/")
    with _connect() as connection:
        if recursive:
            connection.execute(
                "DELETE FROM files WHERE folder_id=? AND (replace(relative_path, char(92), '/')=? OR substr(replace(relative_path, char(92), '/'), 1, length(?) + 1)=? || '/')",
                (folder_id, normalized, normalized, normalized),
            )
        else:
            connection.execute("DELETE FROM files WHERE folder_id=? AND replace(relative_path, char(92), '/')=?", (folder_id, normalized))
        now = _utc_now()
        connection.execute(
            "UPDATE semantic_state SET status=CASE WHEN status IN ('ready', 'needs_refresh') THEN 'needs_refresh' ELSE status END, updated_at=? WHERE id=1",
            (now,),
        )
    invalidate_search_cache()


def enqueue_indexing_event(folder_id: str, relative_path: str, event_type: str, is_directory: bool,
                          destination_folder_id: str | None = None, destination_relative_path: str | None = None) -> None:
    """Persist and coalesce watcher events so pending work survives an app restart."""
    with _connect() as connection:
        connection.execute(
            "INSERT INTO indexing_queue(folder_id, relative_path, event_type, is_directory, queued_at, destination_folder_id, destination_relative_path) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(folder_id, relative_path) DO UPDATE SET event_type=excluded.event_type, is_directory=excluded.is_directory, queued_at=excluded.queued_at, attempts=0, last_error=NULL, destination_folder_id=excluded.destination_folder_id, destination_relative_path=excluded.destination_relative_path",
            (folder_id, relative_path, event_type, int(is_directory), _utc_now(), destination_folder_id, destination_relative_path),
        )


def pending_indexing_events(limit: int = 200) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, folder_id, relative_path, event_type, is_directory, queued_at, attempts, destination_folder_id, destination_relative_path FROM indexing_queue "
            "WHERE attempts<5 AND (attempts=0 OR datetime(queued_at, '+' || (attempts * 2) || ' seconds') <= datetime('now')) "
            "ORDER BY queued_at LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def complete_indexing_event(event_id: int, queued_at: str) -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM indexing_queue WHERE id=? AND queued_at=?", (event_id, queued_at))


def fail_indexing_event(event_id: int, queued_at: str, message: str) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE indexing_queue SET attempts=attempts+1, last_error=? WHERE id=? AND queued_at=?",
            (message[:240], event_id, queued_at),
        )


def indexing_queue_status() -> dict[str, int]:
    with _connect() as connection:
        row = connection.execute(
            "SELECT COALESCE(SUM(CASE WHEN attempts<5 THEN 1 ELSE 0 END), 0) AS pending, COALESCE(SUM(CASE WHEN attempts>=5 THEN 1 ELSE 0 END), 0) AS failed FROM indexing_queue"
        ).fetchone()
    return {"pending": int(row["pending"]), "failed": int(row["failed"])}


def _fts_expression(query: str) -> str:
    # Assemble only escaped, quoted user terms; raw text never enters MATCH.
    lexemes = re.findall(r'"[^"]*(?:"|$)|[\w]+|[()]', query, re.UNICODE)
    tokens: list[tuple[str, str]] = []
    for lexeme in lexemes:
        if lexeme.startswith('"'):
            phrase = " ".join(_WORD.findall(lexeme[1:-1] if lexeme.endswith('"') else lexeme[1:]))
            if phrase:
                tokens.append(("operand", f'"{phrase}"'))
        elif lexeme in {"(", ")"}:
            tokens.append((lexeme, lexeme))
        elif lexeme.upper() in {"AND", "OR", "NOT"}:
            tokens.append(("operator", lexeme.upper()))
        else:
            tokens.append(("operand", f'"{lexeme}"*'))

    if not tokens:
        return ""
    # Adjacent terms preserve the current all-words behavior.
    expanded: list[tuple[str, str]] = []
    for token in tokens:
        if expanded and expanded[-1][0] in {"operand", ")"} and token[0] in {"operand", "("}:
            expanded.append(("operator", "AND"))
        expanded.append(token)

    position = 0

    def primary() -> str:
        nonlocal position
        if position >= len(expanded):
            raise ValueError("Expected a search term")
        kind, value = expanded[position]
        if kind == "operand":
            position += 1
            return value
        if kind == "(":
            position += 1
            nested = parse_or()
            if position >= len(expanded) or expanded[position][0] != ")":
                raise ValueError("Unclosed search group")
            position += 1
            return f"({nested})"
        raise ValueError("Expected a search term")

    def parse_and() -> str:
        nonlocal position
        expression = primary()
        while position < len(expanded) and expanded[position] in {("operator", "AND"), ("operator", "NOT")}:
            operator = expanded[position][1]
            position += 1
            expression += f" {operator} {primary()}"
        return expression

    def parse_or() -> str:
        nonlocal position
        expression = parse_and()
        while position < len(expanded) and expanded[position] == ("operator", "OR"):
            position += 1
            expression += f" OR {parse_and()}"
        return expression

    expression = parse_or()
    if position != len(expanded):
        raise ValueError("Unexpected search operator")
    return expression


def _fuzzy_fts_expression(connection: sqlite3.Connection, query: str) -> tuple[str, str] | None:
    """Suggest close indexed words for a plain query after exact search misses."""
    if '"' in query or re.search(r"\b(?:AND|OR|NOT)\b|[()]", query, re.IGNORECASE):
        return None
    terms = _WORD.findall(query)
    if not terms or any(term.upper() in {"AND", "OR", "NOT"} for term in terms):
        return None
    connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS files_fts_vocab USING fts5vocab(files_fts, 'row')")
    alternatives: list[str] = []
    suggestions: list[str] = []
    for term in terms:
        if len(term) < 4:
            alternatives.append(f'"{term}"*')
            suggestions.append(term)
            continue
        candidates = connection.execute(
            "SELECT term FROM files_fts_vocab WHERE length(term) BETWEEN ? AND ? "
            "AND (substr(term, 1, 1)=? OR instr(term, ?) > 0) ORDER BY term LIMIT 4000",
            (max(2, len(term) - 1), len(term) + 1, term[0].casefold(), term[1:3].casefold()),
        ).fetchall()
        ranked = sorted(
            ((SequenceMatcher(None, term.casefold(), str(row["term"]).casefold()).ratio(), str(row["term"])) for row in candidates),
            reverse=True,
        )
        close = [candidate for score, candidate in ranked if score >= 0.78 and candidate.casefold() != term.casefold()][:3]
        if close:
            best = ranked[0][1] if ranked and ranked[0][0] >= 0.78 else term
            suggestions.append(best)
            choices = [term, *close]
            alternatives.append("(" + " OR ".join(f'"{choice}"*' for choice in choices) + ")")
        else:
            suggestions.append(term)
            alternatives.append(f'"{term}"*')
    if not any(suggestion.casefold() != term.casefold() for term, suggestion in zip(terms, suggestions)):
        return None
    return " AND ".join(alternatives), " ".join(suggestions)


_RELAXED_SEARCH_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "because", "can", "could", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "if", "in", "is", "it", "me", "my", "of",
    "on", "or", "our", "please", "that", "the", "their", "them", "there", "this", "to", "was", "were",
    "what", "when", "where", "which", "who", "why", "with", "would", "you", "your",
}


def _relaxed_fts_terms(query: str) -> list[str]:
    """Return safe, meaningful terms for an AND-miss fallback on plain prose."""
    if '"' in query or re.search(r"\b(?:AND|OR|NOT)\b|[()]", query, re.IGNORECASE):
        return []
    terms = [term.casefold() for term in _WORD.findall(query)
             if term.casefold() not in _RELAXED_SEARCH_STOPWORDS and len(term) >= 3]
    return list(dict.fromkeys(terms))


def _document_term_coverage(terms: list[str], name: str, relative_path: str, text: str) -> int:
    document_terms = set(_WORD.findall(f"{name} {relative_path} {text}".casefold()))
    return sum(any(token == term or token.startswith(term) for token in document_terms) for term in terms)


def _add_metadata_filters(
    clause: str,
    params: list[object],
    modified_after: str | None,
    modified_before: str | None,
    min_size: int | None,
    max_size: int | None,
    extension: str | None,
    file_ids: list[int] | None,
) -> str:
    if modified_after:
        date.fromisoformat(modified_after)
        clause += " AND f.modified_at>=?"
        params.append(modified_after)
    if modified_before:
        exclusive_before = date.fromisoformat(modified_before).toordinal() + 1
        clause += " AND f.modified_at<?"
        params.append(date.fromordinal(exclusive_before).isoformat())
    if min_size is not None:
        clause += " AND f.size_bytes>=?"
        params.append(max(0, min_size))
    if max_size is not None:
        clause += " AND f.size_bytes<=?"
        params.append(max(0, max_size))
    if min_size is not None and max_size is not None and min_size > max_size:
        raise ValueError("Minimum size cannot be greater than maximum size")
    if extension:
        normalized = extension.strip().lstrip(".").upper()
        if not re.fullmatch(r"[A-Z0-9]{1,12}", normalized):
            raise ValueError("Unsupported file extension")
        clause += " AND upper(f.extension)=?"
        params.append(normalized)
    if file_ids is not None:
        if len(file_ids) > 2000:
            raise ValueError("Search can be limited to at most 2,000 files")
        valid_ids = sorted({int(file_id) for file_id in file_ids if int(file_id) > 0})
        if not valid_ids:
            clause += " AND 0"
        else:
            clause += f" AND f.id IN ({','.join('?' for _ in valid_ids)})"
            params.extend(valid_ids)
    return clause


def _match_reasons(query: str, name: str, path: str, text: str, fuzzy: bool = False, meaning: bool = False) -> list[str]:
    if meaning:
        return ["A passage is related to your query by meaning"]
    terms = [term.casefold() for term in _WORD.findall(query) if term.upper() not in {"AND", "OR", "NOT"}]
    if not terms:
        return ["Matched your search"]
    name_words = {term.casefold() for term in _WORD.findall(name)}
    path_words = {term.casefold() for term in _WORD.findall(path)}
    body_words = {term.casefold() for term in _WORD.findall(text)}
    reasons = []
    if any(any(word.startswith(term) for word in name_words) for term in terms):
        reasons.append("Matched in the file name")
    if any(any(word.startswith(term) for word in path_words) for term in terms):
        reasons.append("Matched in the folder path")
    if any(any(word.startswith(term) for word in body_words) for term in terms):
        reasons.append("Matched in extracted text")
    if fuzzy:
        reasons.insert(0, "Found using a close spelling")
    return reasons or ["Matched your search"]


def _search_files_uncached(
    query: str,
    folder_id: str | None = None,
    limit: int = 100,
    category: str | None = None,
    sort: str = "relevance",
    modified_after: str | None = None,
    modified_before: str | None = None,
    min_size: int | None = None,
    max_size: int | None = None,
    extension: str | None = None,
    file_ids: list[int] | None = None,
    dominant_color: str | None = None,
    allow_relaxed_fallback: bool = True,
) -> list[dict[str, object]]:
    expression = _fts_expression(query)
    metadata_only = not expression
    if metadata_only and not any((folder_id, category, modified_after, modified_before, min_size is not None, max_size is not None, extension, file_ids is not None, dominant_color)):
        return []
    params: list[object] = [] if metadata_only else [expression]
    folder_clause = ""
    if folder_id:
        folder_clause = "AND f.folder_id=?"
        params.append(folder_id)
    if category:
        if category not in {"Document", "Code", "Spreadsheet", "Image", "Archive", "Presentation"}:
            raise ValueError("Unsupported file category")
        if category == "Presentation":
            folder_clause += " AND lower(f.extension) IN ('ppt', 'pptx')"
        else:
            folder_clause += " AND f.category=?"
            params.append(category)
    if dominant_color:
        allowed_colors = {"red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "black", "white", "gray"}
        normalized_color = dominant_color.casefold()
        if normalized_color not in allowed_colors:
            raise ValueError("Unsupported remembered color")
        folder_clause += " AND f.dominant_color=?"
        params.append(normalized_color)
    folder_clause = _add_metadata_filters(folder_clause, params, modified_after, modified_before, min_size, max_size, extension, file_ids)
    order_clause = {
        "relevance": "rank, f.modified_at DESC",
        "recent": "f.modified_at DESC, rank",
        "name": "f.name COLLATE NOCASE ASC, rank",
    }.get(sort)
    if order_clause is None:
        raise ValueError("Unsupported sort order")
    params.append(max(1, min(limit, 100)))
    fuzzy = False
    relaxed = False
    suggestion = ""
    with _connect() as connection:
        if metadata_only:
            metadata_order = {
                "relevance": "f.modified_at DESC, f.name COLLATE NOCASE",
                "recent": "f.modified_at DESC, f.name COLLATE NOCASE",
                "name": "f.name COLLATE NOCASE ASC",
            }[sort]
            select = (
                "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
                "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, f.text_content, f.page_texts_json, "
                "'' AS snippet, 0.0 AS rank FROM files f JOIN folders ON folders.id=f.folder_id "
                f"WHERE 1=1 {folder_clause} ORDER BY {metadata_order} LIMIT ?"
            )
        else:
            select = (
                "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
                "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, f.text_content, f.page_texts_json, "
                "snippet(files_fts, 2, '[[', ']]', ' … ', 18) AS snippet, bm25(files_fts, 4.0, 2.0, 1.0) AS rank "
                "FROM files_fts JOIN files f ON f.id=files_fts.rowid JOIN folders ON folders.id=f.folder_id "
                f"WHERE files_fts MATCH ? {folder_clause} ORDER BY {order_clause} LIMIT ?"
            )
        rows = connection.execute(select, params).fetchall()
        if not rows and not metadata_only:
            fuzzy_query = _fuzzy_fts_expression(connection, query)
            if fuzzy_query:
                fuzzy_expression, suggestion = fuzzy_query
                fuzzy_params = [fuzzy_expression, *params[1:]]
                rows = connection.execute(select, fuzzy_params).fetchall()
                fuzzy = bool(rows)
            if allow_relaxed_fallback and not rows and not fuzzy:
                relaxed_terms = _relaxed_fts_terms(query)
                if len(relaxed_terms) >= 3:
                    relaxed_expression = " OR ".join(f'"{term}"*' for term in relaxed_terms)
                    relaxed_rows = connection.execute(select, [relaxed_expression, *params[1:]]).fetchall()
                    scored_rows = []
                    for row in relaxed_rows:
                        coverage = _document_term_coverage(relaxed_terms, str(row["name"]), str(row["relative_path"]), str(row["text_content"]))
                        if coverage >= 2:
                            scored_rows.append((coverage, row))
                    scored_rows.sort(key=lambda item: (-item[0], float(item[1]["rank"])))
                    rows = [row for _, row in scored_rows]
                    relaxed = bool(rows)
    with _connect() as connection:
        feedback_rows = connection.execute("SELECT file_id, rating FROM search_feedback WHERE query=?", (query.strip()[:300],)).fetchall()
    feedback = {int(item["file_id"]): int(item["rating"]) for item in feedback_rows}
    results = [
        {
            "file_id": row["id"], "folder_id": row["folder_id"], "folder_name": row["folder_name"],
            "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
            "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
            "snippet": row["snippet"] or row["relative_path"],
            "ocr_lines": json.loads(row["ocr_lines_json"]),
            "fuzzy_match": fuzzy,
            "query_suggestion": suggestion if fuzzy else None,
            "feedback_rating": feedback.get(int(row["id"]), 0),
            "match_reasons": ["Matched your filters"] if metadata_only else _match_reasons(query, str(row["name"]), str(row["relative_path"]), str(row["text_content"]), fuzzy=fuzzy),
            "relaxed_match": relaxed,
            "source_references": _source_references(
                query, str(row["text_content"]), json.loads(row["page_texts_json"] or "[]"),
                "Slide" if str(row["extension"]).upper() == "PPTX" else "Sheet" if str(row["extension"]).upper() == "XLSX" else "Frame" if str(row["extension"]).upper() in {"MP4", "WEBM", "MOV", "MKV", "AVI"} else "Audio" if str(row["extension"]).upper() in {"MP3", "WAV", "M4A", "OGG", "FLAC"} else "Page",
            ),
        }
        for row in rows
    ]
    if relaxed:
        for item in results:
            item["match_reasons"] = ["Matched related search terms", *[reason for reason in item["match_reasons"] if reason != "Matched your search"]]
    # Use only a small, query-specific ordering nudge so feedback improves recall without overriding relevance.
    results.sort(key=lambda item: int(item["feedback_rating"]), reverse=True)
    return results


def search_files(
    query: str,
    folder_id: str | None = None,
    limit: int = 100,
    category: str | None = None,
    sort: str = "relevance",
    modified_after: str | None = None,
    modified_before: str | None = None,
    min_size: int | None = None,
    max_size: int | None = None,
    extension: str | None = None,
    file_ids: list[int] | None = None,
    dominant_color: str | None = None,
) -> list[dict[str, object]]:
    """Search with a tiny process-local cache for repeated UI filter changes."""
    key = (str(database_path()), query, folder_id, limit, category, sort, modified_after, modified_before, min_size, max_size,
           extension.casefold() if extension else None, tuple(sorted(file_ids or ())), dominant_color)
    now = time.monotonic()
    with _SEARCH_CACHE_LOCK:
        entry = _SEARCH_CACHE.get(key)
        if entry and now - entry[0] < _SEARCH_CACHE_TTL:
            _SEARCH_CACHE.move_to_end(key)
            return copy.deepcopy(entry[1])
        if entry:
            _SEARCH_CACHE.pop(key, None)
    results = _search_files_uncached(query, folder_id, limit, category, sort, modified_after, modified_before,
                                     min_size, max_size, extension, file_ids, dominant_color)
    with _SEARCH_CACHE_LOCK:
        _SEARCH_CACHE[key] = (now, copy.deepcopy(results))
        _SEARCH_CACHE.move_to_end(key)
        while len(_SEARCH_CACHE) > 128:
            _SEARCH_CACHE.popitem(last=False)
    return results


def _source_references(query: str, text: str, page_texts: list[str], section_label: str = "Page") -> list[str]:
    terms = [term.casefold() for term in _WORD.findall(query) if term.upper() not in {"AND", "OR", "NOT"}]
    if not terms:
        return []
    matches: list[tuple[int, str]] = []
    if page_texts:
        for page_number, page_text in enumerate(page_texts, 1):
            paragraphs = [part.strip() for part in re.split(r"\n\s*\n", page_text) if part.strip()]
            for paragraph_number, paragraph in enumerate(paragraphs, 1):
                paragraph_terms = {term.casefold() for term in _WORD.findall(paragraph)}
                score = sum(1 for term in terms if term in paragraph_terms)
                if score:
                    suffix = f" · paragraph {paragraph_number}" if len(paragraphs) > 1 else ""
                    frame_stamp = re.match(r"\[Frame at ([0-9:]+)\]", page_text) if section_label == "Frame" else None
                    location = f"Frame at {frame_stamp.group(1)}" if frame_stamp else f"{section_label} {page_number}"
                    matches.append((score, f"{location}{suffix}"))
    else:
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
        for paragraph_number, paragraph in enumerate(paragraphs, 1):
            if section_label == "Audio":
                for line in paragraph.splitlines():
                    stamp = re.match(r"\[(\d{1,3}:\d{2}(?::\d{2})?)\]\s*(.*)", line)
                    if stamp:
                        line_terms = {term.casefold() for term in _WORD.findall(stamp.group(2))}
                        score = sum(1 for term in terms if term in line_terms)
                        if score:
                            matches.append((score, f"Audio at {stamp.group(1)}"))
                continue
            paragraph_terms = {term.casefold() for term in _WORD.findall(paragraph)}
            score = sum(1 for term in terms if term in paragraph_terms)
            if score:
                matches.append((score, f"Paragraph {paragraph_number}"))
    matches.sort(key=lambda item: (-item[0], item[1]))
    return list(dict.fromkeys(label for _, label in matches[:3]))


def search_suggestions(prefix: str, limit: int = 8) -> list[str]:
    token = _WORD.findall(prefix)
    if not token or len(token[-1]) < 2:
        return []
    value = token[-1].casefold()
    with _connect() as connection:
        connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS files_fts_vocab USING fts5vocab(files_fts, 'row')")
        rows = connection.execute(
            "SELECT term, cnt FROM files_fts_vocab WHERE term LIKE ? ORDER BY cnt DESC, term LIMIT ?",
            (value + "%", max(1, min(limit, 12))),
        ).fetchall()
    return [str(row["term"]) for row in rows]


def record_search_history(query: str) -> None:
    cleaned = query.strip()[:300]
    if not cleaned:
        return
    with _connect() as connection:
        connection.execute(
            "INSERT INTO search_history(query, searched_at) VALUES (?, ?) "
            "ON CONFLICT(query) DO UPDATE SET searched_at=excluded.searched_at",
            (cleaned, _utc_now()),
        )
        connection.execute("DELETE FROM search_history WHERE id NOT IN (SELECT id FROM search_history ORDER BY searched_at DESC LIMIT 50)")


def list_search_history(limit: int = 20) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, query, searched_at FROM search_history ORDER BY searched_at DESC LIMIT ?",
            (max(1, min(limit, 50)),),
        ).fetchall()
    return [{"id": int(row["id"]), "query": str(row["query"]), "searched_at": str(row["searched_at"])} for row in rows]


def delete_search_history_item(history_id: int) -> bool:
    with _connect() as connection:
        cursor = connection.execute("DELETE FROM search_history WHERE id=?", (history_id,))
    return cursor.rowcount > 0


def clear_search_history() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM search_history")


def set_search_feedback(query: str, file_id: int, rating: int) -> None:
    cleaned = query.strip()[:300]
    if not cleaned or rating not in {-1, 1}:
        raise ValueError("Choose helpful or not helpful feedback for a search result.")
    with _connect() as connection:
        exists = connection.execute("SELECT 1 FROM files WHERE id=?", (file_id,)).fetchone()
        if exists is None:
            raise ValueError("That file is no longer in the local index.")
        connection.execute(
            "INSERT INTO search_feedback(query, file_id, rating, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(query, file_id) DO UPDATE SET rating=excluded.rating, updated_at=excluded.updated_at",
            (cleaned, file_id, rating, _utc_now()),
        )
    invalidate_search_cache()


def get_search_feedback(query: str, file_id: int) -> int:
    with _connect() as connection:
        row = connection.execute("SELECT rating FROM search_feedback WHERE query=? AND file_id=?", (query.strip()[:300], file_id)).fetchone()
    return int(row["rating"]) if row else 0


def timeline_files(period: str = "all", folder_id: str | None = None, category: str | None = None, limit: int = 100, offset: int = 0) -> list[dict[str, object]]:
    """Return recently modified indexed files for the local knowledge timeline."""
    from datetime import timedelta

    if period not in {"week", "month", "all"}:
        raise ValueError("Unsupported timeline period")
    conditions: list[str] = []
    params: list[object] = []
    if period != "all":
        days = 7 if period == "week" else 30
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        conditions.append("f.modified_at >= ?")
        params.append(cutoff)
    if folder_id:
        conditions.append("f.folder_id=?")
        params.append(folder_id)
    if category:
        if category not in {"Document", "Code", "Spreadsheet", "Image", "Archive", "Presentation"}:
            raise ValueError("Unsupported file category")
        if category == "Presentation":
            conditions.append("lower(f.extension) IN ('ppt', 'pptx')")
        else:
            conditions.append("f.category=?")
            params.append(category)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    params.extend((max(1, min(limit, 100)), max(0, offset)))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
            "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json FROM files f "
            "JOIN folders ON folders.id=f.folder_id" + where + " ORDER BY f.modified_at DESC, f.name COLLATE NOCASE LIMIT ? OFFSET ?",
            params,
        ).fetchall()
    return [{
        "file_id": row["id"], "folder_id": row["folder_id"], "folder_name": row["folder_name"],
        "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
        "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
        "snippet": row["relative_path"], "ocr_lines": json.loads(row["ocr_lines_json"]),
    } for row in rows]


def explore_files(limit: int = 800) -> list[dict[str, object]]:
    """Load bounded local metadata for screenshot intelligence, project grouping, and graph views."""
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, f.folder_id, d.name AS folder_name, f.name, f.relative_path, f.extension, f.category, "
            "f.size_bytes, f.modified_at, f.text_content, f.ocr_lines_json, f.image_hash, f.content_hash "
            "FROM files f JOIN folders d ON d.id=f.folder_id ORDER BY f.modified_at DESC LIMIT ?",
            (max(1, min(limit, 2000)),),
        ).fetchall()
    return [{
        "file_id": int(row["id"]), "folder_id": str(row["folder_id"]), "folder_name": str(row["folder_name"]),
        "name": str(row["name"]), "relative_path": str(row["relative_path"]), "extension": str(row["extension"]),
        "category": str(row["category"]), "size_bytes": int(row["size_bytes"]), "modified_at": str(row["modified_at"]),
        "text": str(row["text_content"] or "")[:8000], "ocr_lines": json.loads(row["ocr_lines_json"] or "[]"),
        "image_hash": row["image_hash"], "content_hash": row["content_hash"],
    } for row in rows]


def record_activity_event(folder_id: str, relative_path: str, event_type: str, content_hash: str | None = None) -> None:
    if event_type not in {"created", "modified", "deleted"}:
        return
    with _connect() as connection:
        settings = {row["key"]: row["value"] for row in connection.execute("SELECT key,value FROM user_settings WHERE key IN ('activity_tracking','activity_retention_days')")}
        if settings.get("activity_tracking", "true") != "true":
            return
        retention_days = max(1, min(3650, int(settings.get("activity_retention_days", "90"))))
        normalized_path = relative_path.replace("\\", "/")
        now = _utc_now()
        recent_move = connection.execute(
            "SELECT 1 FROM activity_events WHERE folder_id=? AND relative_path=? AND event_type='moved' AND observed_at>=? LIMIT 1",
            (folder_id, normalized_path, (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()),
        ).fetchone()
        if recent_move and event_type in {"created", "modified"}:
            return
        paired = False
        if content_hash and event_type in {"created", "deleted"}:
            # Only infer a cross-root move when the exact content hash is unique in the
            # current index. Identical copies are deliberately left as create/delete.
            current = connection.execute("SELECT id,folder_id,relative_path FROM files WHERE content_hash=?", (content_hash,)).fetchall()
            if len(current) == 1:
                destination = current[0]
                if event_type == "deleted" and str(destination["folder_id"]) != folder_id:
                    previous = connection.execute(
                        "SELECT id FROM activity_events WHERE content_hash=? AND event_type='created' AND folder_id<>? AND observed_at>=? ORDER BY observed_at DESC LIMIT 1",
                        (content_hash, folder_id, (datetime.now(timezone.utc) - timedelta(seconds=45)).isoformat()),
                    ).fetchone()
                    if previous:
                        connection.execute(
                            "UPDATE activity_events SET folder_id=?,relative_path=?,event_type='moved',related_path=?,observed_at=? WHERE id=?",
                            (str(destination["folder_id"]), str(destination["relative_path"]), normalized_path, now, int(previous["id"])),
                        )
                    else:
                        connection.execute(
                            "INSERT INTO activity_events(folder_id,relative_path,event_type,observed_at,related_path,content_hash) VALUES (?,?, 'moved',?,?,?)",
                            (str(destination["folder_id"]), str(destination["relative_path"]), now, normalized_path, content_hash),
                        )
                    paired = True
                elif event_type == "created":
                    previous = connection.execute(
                        "SELECT id,folder_id,relative_path FROM activity_events WHERE content_hash=? AND event_type='deleted' AND observed_at>=? ORDER BY observed_at DESC LIMIT 1",
                        (content_hash, (datetime.now(timezone.utc) - timedelta(seconds=45)).isoformat()),
                    ).fetchone()
                    if previous and str(previous["folder_id"]) != folder_id:
                        connection.execute(
                            "UPDATE activity_events SET folder_id=?,relative_path=?,event_type='moved',related_path=?,observed_at=? WHERE id=?",
                            (folder_id, normalized_path, str(previous["relative_path"]), now, int(previous["id"])),
                        )
                        paired = True
        if not paired:
            connection.execute(
                "INSERT INTO activity_events(folder_id, relative_path, event_type, observed_at, content_hash) VALUES (?, ?, ?, ?, ?)",
                (folder_id, normalized_path, event_type, now, content_hash),
            )
        connection.execute(
            "DELETE FROM activity_events WHERE observed_at<? OR id NOT IN (SELECT id FROM activity_events ORDER BY observed_at DESC LIMIT 20000)",
            ((datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat(),),
        )


def record_activity_move(folder_id: str, source_path: str, destination_path: str) -> None:
    """Record an observed in-folder file move with its source and destination paths."""
    with _connect() as connection:
        settings = {row["key"]: row["value"] for row in connection.execute("SELECT key,value FROM user_settings WHERE key IN ('activity_tracking','activity_retention_days')")}
        if settings.get("activity_tracking", "true") != "true":
            return
        retention_days = max(1, min(3650, int(settings.get("activity_retention_days", "90"))))
        source = source_path.replace("\\", "/")
        destination = destination_path.replace("\\", "/")
        recently_recorded = connection.execute(
            "SELECT 1 FROM activity_events WHERE folder_id=? AND relative_path=? AND related_path=? AND event_type='moved' AND observed_at>=? LIMIT 1",
            (folder_id, destination, source, (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()),
        ).fetchone()
        if recently_recorded:
            return
        connection.execute(
            "INSERT INTO activity_events(folder_id, relative_path, event_type, observed_at, related_path) VALUES (?, ?, 'moved', ?, ?)",
            (folder_id, destination, _utc_now(), source),
        )
        connection.execute(
            "DELETE FROM activity_events WHERE observed_at<? OR id NOT IN (SELECT id FROM activity_events ORDER BY observed_at DESC LIMIT 20000)",
            ((datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat(),),
        )


def get_activity_preferences() -> dict[str, object]:
    with _connect() as connection:
        values = {row["key"]: row["value"] for row in connection.execute("SELECT key,value FROM user_settings WHERE key IN ('activity_tracking','activity_retention_days')")}
    return {"enabled": values.get("activity_tracking", "true") == "true", "retention_days": int(values.get("activity_retention_days", "90"))}


def set_activity_preferences(enabled: bool, retention_days: int) -> dict[str, object]:
    if retention_days not in {7, 30, 90, 365, 3650}:
        raise ValueError("Choose an activity retention period from the available options.")
    with _connect() as connection:
        connection.executemany("INSERT INTO user_settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", [
            ("activity_tracking", "true" if enabled else "false"), ("activity_retention_days", str(retention_days)),
        ])
        if not enabled:
            connection.execute("DELETE FROM activity_events")
        else:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
            connection.execute("DELETE FROM activity_events WHERE observed_at<?", (cutoff,))
    return {"enabled": enabled, "retention_days": retention_days}


def get_runtime_preferences() -> dict[str, object]:
    with _connect() as connection:
        values = {row["key"]: row["value"] for row in connection.execute(
            "SELECT key,value FROM user_settings WHERE key IN ('offline_mode','processing_mode')"
        )}
    return {"offline_mode": values.get("offline_mode", "false") == "true",
            "processing_mode": values.get("processing_mode", "balanced")}


def set_runtime_preferences(offline_mode: bool, processing_mode: str) -> dict[str, object]:
    if processing_mode not in {"balanced", "quiet"}:
        raise ValueError("Choose balanced or quiet processing mode.")
    with _connect() as connection:
        connection.executemany(
            "INSERT INTO user_settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            [("offline_mode", "true" if offline_mode else "false"), ("processing_mode", processing_mode)],
        )
    return {"offline_mode": offline_mode, "processing_mode": processing_mode}


def get_legacy_office_preference() -> bool:
    with _connect() as connection:
        row = connection.execute("SELECT value FROM user_settings WHERE key='legacy_office_enabled'").fetchone()
    return bool(row and row["value"] == "true")


def set_legacy_office_preference(enabled: bool) -> bool:
    with _connect() as connection:
        connection.execute(
            "INSERT INTO user_settings(key,value) VALUES ('legacy_office_enabled',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            ("true" if enabled else "false",),
        )
        if not enabled:
            connection.execute("UPDATE files SET text_content='' WHERE extension IN ('DOC','PPT','XLS')")
            connection.execute("UPDATE scan_staging SET text_content='' WHERE extension IN ('DOC','PPT','XLS')")
            connection.execute("DELETE FROM semantic_chunks WHERE file_id IN (SELECT id FROM files WHERE extension IN ('DOC','PPT','XLS'))")
            connection.execute("DELETE FROM extraction_cache WHERE extension IN ('.doc','.ppt','.xls','doc','ppt','xls')")
    invalidate_search_cache()
    return enabled


def get_cached_extraction(content_hash: str, extension: str) -> tuple[str, list[dict[str, object]], list[str]] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT text_content,ocr_lines_json,page_texts_json FROM extraction_cache WHERE content_hash=? AND extension=?",
            (content_hash, extension.casefold()),
        ).fetchone()
    if row is None:
        return None
    return str(row["text_content"]), json.loads(row["ocr_lines_json"]), json.loads(row["page_texts_json"])


def save_cached_extraction(content_hash: str, extension: str, details: tuple[str, list[dict[str, object]], list[str]]) -> None:
    if extension.casefold() in {".doc", ".ppt", ".xls", "doc", "ppt", "xls"} and not get_legacy_office_preference():
        return
    text, ocr_lines, page_texts = details
    with _connect() as connection:
        connection.execute(
            "INSERT INTO extraction_cache(content_hash,extension,text_content,ocr_lines_json,page_texts_json,cached_at) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(content_hash,extension) DO UPDATE SET text_content=excluded.text_content,ocr_lines_json=excluded.ocr_lines_json,page_texts_json=excluded.page_texts_json,cached_at=excluded.cached_at",
            (content_hash, extension.casefold(), text, json.dumps(ocr_lines, ensure_ascii=False), json.dumps(page_texts, ensure_ascii=False), _utc_now()),
        )


def validate_plugin_manifest(manifest: object) -> dict[str, object]:
    """Accept only declarative, read-only local-search actions; no executable code or URLs."""
    if not isinstance(manifest, dict) or set(manifest) != {"schema_version", "id", "name", "version", "description", "permissions", "actions"}:
        raise ValueError("Plugin manifest has unsupported or missing fields.")
    plugin_id = manifest["id"]
    if not isinstance(plugin_id, str) or not re.fullmatch(r"[a-z][a-z0-9]*(?:\.[a-z0-9-]+){1,5}", plugin_id):
        raise ValueError("Plugin id must use a reverse-domain name, such as org.example.research.")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValueError("This plugin manifest version is not supported.")
    for field, maximum in (("name", 60), ("version", 32), ("description", 240)):
        value = manifest[field]
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError(f"Plugin {field} is missing or too long.")
    if manifest["permissions"] != ["search:read"]:
        raise ValueError("Plugins may request only the read-only search:read permission.")
    actions = manifest["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= 12:
        raise ValueError("A plugin must provide between 1 and 12 search actions.")
    normalized_actions = []
    action_ids: set[str] = set()
    allowed_categories = {"Document", "Code", "Spreadsheet", "Image", "Archive"}
    for action in actions:
        if not isinstance(action, dict) or set(action) != {"id", "label", "query", "filters"}:
            raise ValueError("Plugin actions may contain only id, label, query, and filters.")
        action_id, label, query, filters = (action[key] for key in ("id", "label", "query", "filters"))
        if not isinstance(action_id, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", action_id) or action_id in action_ids:
            raise ValueError("Plugin action ids must be unique and use lowercase letters, numbers, and hyphens.")
        if not isinstance(label, str) or not label.strip() or len(label) > 60:
            raise ValueError("Plugin action labels must be 1 to 60 characters.")
        if not isinstance(query, str) or not query.strip() or len(query) > 300:
            raise ValueError("Plugin search phrases must be 1 to 300 characters.")
        if not isinstance(filters, dict) or set(filters) - {"category", "extension"}:
            raise ValueError("Plugin filters may include only category and extension.")
        category = filters.get("category")
        extension = filters.get("extension")
        if category is not None and (not isinstance(category, str) or category not in allowed_categories):
            raise ValueError("Plugin search category is unsupported.")
        if extension is not None and (not isinstance(extension, str) or not re.fullmatch(r"[A-Za-z0-9]{1,12}", extension)):
            raise ValueError("Plugin file extension filter is invalid.")
        action_ids.add(action_id)
        normalized_actions.append({"id": action_id, "label": label.strip(), "query": query.strip(), "filters": {key: value for key, value in filters.items() if value is not None}})
    return {"schema_version": 1, "id": plugin_id, "name": manifest["name"].strip(), "version": manifest["version"].strip(),
            "description": manifest["description"].strip(), "permissions": ["search:read"], "actions": normalized_actions}


def list_plugins() -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute("SELECT manifest_json,enabled,installed_at FROM plugins ORDER BY installed_at").fetchall()
    return [{**json.loads(row["manifest_json"]), "enabled": bool(row["enabled"]), "installed_at": row["installed_at"]} for row in rows]


def install_plugin(manifest: object) -> dict[str, object]:
    normalized = validate_plugin_manifest(manifest)
    with _connect() as connection:
        exists = connection.execute("SELECT 1 FROM plugins WHERE id=?", (normalized["id"],)).fetchone()
        count = int(connection.execute("SELECT COUNT(*) FROM plugins").fetchone()[0])
        if not exists and count >= 100:
            raise ValueError("Remove an installed plugin before adding another one; the local limit is 100.")
        connection.execute("INSERT INTO plugins(id,manifest_json,enabled,installed_at) VALUES (?,?,1,?) ON CONFLICT(id) DO UPDATE SET manifest_json=excluded.manifest_json,enabled=1",
                           (normalized["id"], json.dumps(normalized, ensure_ascii=False), _utc_now()))
    return {**normalized, "enabled": True}


def remove_plugin(plugin_id: str) -> bool:
    with _connect() as connection:
        cursor = connection.execute("DELETE FROM plugins WHERE id=?", (plugin_id,))
    return cursor.rowcount > 0


def run_plugin_search(plugin_id: str, action_id: str) -> list[dict[str, object]]:
    plugin = next((item for item in list_plugins() if item["id"] == plugin_id and item["enabled"]), None)
    if plugin is None:
        raise ValueError("That local search plugin is not installed or enabled.")
    action = next((item for item in plugin["actions"] if item["id"] == action_id), None)
    if action is None:
        raise ValueError("That plugin search action does not exist.")
    filters = action["filters"]
    return search_files(str(action["query"]), category=filters.get("category"), extension=filters.get("extension"))


def activity_timeline(limit: int = 250) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT e.id, e.folder_id, d.name AS folder_name, e.relative_path, e.event_type, e.observed_at, e.related_path, f.id AS file_id "
            "FROM activity_events e JOIN folders d ON d.id=e.folder_id "
            "LEFT JOIN files f ON f.folder_id=e.folder_id AND f.relative_path=e.relative_path "
            "ORDER BY e.observed_at DESC LIMIT ?",
            (max(1, min(limit, 1000)),),
        ).fetchall()
    return [{"id": int(row["id"]), "file_id": int(row["file_id"]) if row["file_id"] is not None else None, "folder_id": str(row["folder_id"]), "folder_name": str(row["folder_name"]),
             "relative_path": str(row["relative_path"]), "event_type": str(row["event_type"]),
             "related_path": str(row["related_path"]) if row["related_path"] is not None else None,
             "observed_at": str(row["observed_at"])} for row in rows]


def exact_duplicate_groups() -> list[dict[str, object]]:
    with _connect() as connection:
        hashes = connection.execute(
            "SELECT content_hash, COUNT(*) AS copies FROM files WHERE content_hash IS NOT NULL GROUP BY content_hash HAVING COUNT(*)>1 ORDER BY copies DESC LIMIT 100"
        ).fetchall()
        result = []
        for item in hashes:
            rows = connection.execute(
                "SELECT f.id AS file_id, f.folder_id, d.name AS folder_name, f.name, f.relative_path, f.extension, "
                "f.category, f.size_bytes, f.modified_at FROM files f JOIN folders d ON d.id=f.folder_id WHERE f.content_hash=? "
                "ORDER BY f.modified_at DESC LIMIT 20", (item["content_hash"],),
            ).fetchall()
            result.append({"content_hash": str(item["content_hash"]), "copies": int(item["copies"]), "files": [dict(row) for row in rows]})
    return result


def get_file_annotations() -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT a.file_id, a.pinned, a.tags_json, a.note, f.name, f.relative_path, f.extension, f.category, "
            "f.size_bytes, f.modified_at, f.folder_id, d.name AS folder_name "
            "FROM file_annotations a JOIN files f ON f.id=a.file_id JOIN folders d ON d.id=f.folder_id "
            "WHERE a.pinned=1 OR a.note<>'' OR a.tags_json<>'[]' ORDER BY a.pinned DESC, a.updated_at DESC"
        ).fetchall()
    return [{"file_id": int(row["file_id"]), "pinned": bool(row["pinned"]), "tags": json.loads(row["tags_json"]),
             "note": str(row["note"]), "name": str(row["name"]), "relative_path": str(row["relative_path"]),
             "extension": str(row["extension"]), "category": str(row["category"]), "size_bytes": int(row["size_bytes"]),
             "modified_at": str(row["modified_at"]), "folder_id": str(row["folder_id"]), "folder_name": str(row["folder_name"])} for row in rows]


def update_file_annotation(file_id: int, pinned: bool, tags: list[str], note: str) -> dict[str, object]:
    cleaned_tags = list(dict.fromkeys(tag.strip()[:24] for tag in tags if tag.strip()))[:12]
    cleaned_note = note.strip()[:1000]
    with _connect() as connection:
        if not connection.execute("SELECT 1 FROM files WHERE id=?", (file_id,)).fetchone():
            raise ValueError("That file is no longer in the local index.")
        connection.execute(
            "INSERT INTO file_annotations(file_id, pinned, tags_json, note, updated_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(file_id) DO UPDATE SET pinned=excluded.pinned, tags_json=excluded.tags_json, note=excluded.note, updated_at=excluded.updated_at",
            (file_id, int(pinned), json.dumps(cleaned_tags, ensure_ascii=False), cleaned_note, _utc_now()),
        )
    return {"file_id": file_id, "pinned": pinned, "tags": cleaned_tags, "note": cleaned_note}


def list_smart_collections() -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT c.id, c.name, c.query, c.folder_id, f.name AS folder_name, c.category, c.sort, c.filters_json, c.created_at "
            "FROM smart_collections c LEFT JOIN folders f ON f.id=c.folder_id ORDER BY c.created_at DESC"
        ).fetchall()
    return [{"id": row["id"], "name": row["name"], "query": row["query"], "folder_id": row["folder_id"],
             "folder_name": row["folder_name"], "category": row["category"], "sort": row["sort"],
             "filters": json.loads(row["filters_json"] or "{}"), "created_at": row["created_at"]}
            for row in rows]


def create_smart_collection(name: str, query: str, folder_id: str | None, category: str | None, sort: str, filters: dict[str, object] | None = None) -> dict[str, object]:
    collection_id = uuid.uuid4().hex
    created_at = _utc_now()
    saved_filters: dict[str, object] = {}
    for key in ("modifiedAfter", "modifiedBefore"):
        value = (filters or {}).get(key)
        if isinstance(value, str):
            saved_filters[key] = date.fromisoformat(value).isoformat()
    for key in ("minSizeBytes", "maxSizeBytes"):
        value = (filters or {}).get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            saved_filters[key] = value
    extension = (filters or {}).get("extension")
    if isinstance(extension, str) and re.fullmatch(r"[A-Za-z0-9]{1,12}", extension.lstrip(".")):
        saved_filters["extension"] = extension.lstrip(".").upper()
    dominant_color = (filters or {}).get("dominantColor")
    if isinstance(dominant_color, str):
        if dominant_color.casefold() not in {"red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "black", "white", "gray"}:
            raise ValueError("Unsupported remembered color")
        saved_filters["dominantColor"] = dominant_color.casefold()
    with _connect() as connection:
        connection.execute(
            "INSERT INTO smart_collections(id, name, query, folder_id, category, sort, created_at, filters_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (collection_id, name, query, folder_id, category, sort, created_at, json.dumps(saved_filters, separators=(",", ":"))),
        )
        folder = connection.execute("SELECT name FROM folders WHERE id=?", (folder_id,)).fetchone() if folder_id else None
    return {"id": collection_id, "name": name, "query": query, "folder_id": folder_id,
            "folder_name": folder["name"] if folder else None, "category": category, "sort": sort,
            "filters": saved_filters, "created_at": created_at}


def delete_smart_collection(collection_id: str) -> bool:
    with _connect() as connection:
        cursor = connection.execute("DELETE FROM smart_collections WHERE id=?", (collection_id,))
    return cursor.rowcount > 0


def get_image_hash(file_id: int) -> str | None:
    with _connect() as connection:
        row = connection.execute("SELECT image_hash FROM files WHERE id=? AND category='Image'", (file_id,)).fetchone()
    return str(row["image_hash"]) if row and row["image_hash"] else None


def set_image_hash(file_id: int, image_hash: str) -> None:
    with _connect() as connection:
        connection.execute("UPDATE files SET image_hash=? WHERE id=? AND category='Image'", (image_hash, file_id))


def list_visual_candidates(exclude_file_id: int, folder_id: str | None = None) -> list[dict[str, object]]:
    query = (
        "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
        "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, f.image_hash "
        "FROM files f JOIN folders ON folders.id=f.folder_id "
        "WHERE f.category='Image' AND f.id<>?"
    )
    params: list[object] = [exclude_file_id]
    if folder_id:
        query += " AND f.folder_id=?"
        params.append(folder_id)
    query += " ORDER BY f.modified_at DESC, f.name COLLATE NOCASE"
    with _connect() as connection:
        rows = connection.execute(query, params).fetchall()
    return [{"file_id": row["id"], "folder_id": row["folder_id"], "folder_name": row["folder_name"],
             "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
             "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
             "ocr_lines": json.loads(row["ocr_lines_json"]), "image_hash": row["image_hash"]} for row in rows]


def _resolve_indexed_regular_file(root: Path, relative_path: str) -> Path:
    """Reject links/reparse points in the indexed path before resolving it."""
    current = root
    for part in Path(relative_path).parts:
        current = current / part
        info = current.lstat()
        attributes = int(getattr(info, "st_file_attributes", 0))
        if stat.S_ISLNK(info.st_mode) or attributes & 0x400:  # FILE_ATTRIBUTE_REPARSE_POINT
            raise ValueError("The indexed file path now contains a symbolic link or reparse point.")
    resolved_root = root.resolve(strict=True)
    target = current.resolve(strict=True)
    target.relative_to(resolved_root)
    if not target.is_file():
        raise OSError("The indexed file is no longer a regular file.")
    return target


def get_indexed_file_path(file_id: int) -> tuple[Path, str] | None:
    """Resolve a file preview only when it remains inside its indexed folder."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT folders.path AS folder_path, files.relative_path, files.extension "
            "FROM files JOIN folders ON folders.id=files.folder_id WHERE files.id=?",
            (file_id,),
        ).fetchone()
    if row is None:
        return None
    root = Path(row["folder_path"]).resolve(strict=True)
    target = _resolve_indexed_regular_file(root, str(row["relative_path"]))
    return target, str(row["extension"]).casefold()


def get_indexed_file_identity(file_id: int) -> dict[str, object] | None:
    """Resolve the indexed path and immutable content identity for destructive actions."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT folders.path AS folder_path, files.relative_path, files.extension, files.size_bytes, files.content_hash "
            "FROM files JOIN folders ON folders.id=files.folder_id WHERE files.id=?", (file_id,),
        ).fetchone()
    if row is None:
        return None
    root = Path(str(row["folder_path"])).resolve(strict=True)
    target = _resolve_indexed_regular_file(root, str(row["relative_path"]))
    return {"path": str(target), "extension": str(row["extension"]).casefold(),
            "size_bytes": int(row["size_bytes"]), "content_hash": str(row["content_hash"] or "")}


def remove_indexed_file(file_id: int) -> bool:
    """Remove one file's local index entry after the desktop app moves it to the OS trash."""
    with _connect() as connection:
        prior = connection.execute("SELECT folder_id,relative_path,content_hash FROM files WHERE id=?", (file_id,)).fetchone()
        if prior:
            preferences = {row["key"]: row["value"] for row in connection.execute(
                "SELECT key,value FROM user_settings WHERE key IN ('activity_tracking','activity_retention_days')")}
            if preferences.get("activity_tracking", "true") == "true":
                connection.execute(
                    "INSERT INTO activity_events(folder_id,relative_path,event_type,observed_at,content_hash) VALUES (?,?, 'deleted', ?,?)",
                    (str(prior["folder_id"]), str(prior["relative_path"]), _utc_now(), prior["content_hash"]),
                )
                retention = max(1, min(3650, int(preferences.get("activity_retention_days", "90"))))
                connection.execute("DELETE FROM activity_events WHERE observed_at<?",
                                   ((datetime.now(timezone.utc) - timedelta(days=retention)).isoformat(),))
        cursor = connection.execute("DELETE FROM files WHERE id=?", (file_id,))
        if cursor.rowcount:
            connection.execute("UPDATE semantic_state SET status=CASE WHEN status IN ('ready', 'needs_refresh') THEN 'needs_refresh' ELSE status END, updated_at=? WHERE id=1", (_utc_now(),))
            _prune_extraction_cache(connection)
    if cursor.rowcount:
        invalidate_search_cache()
    return cursor.rowcount > 0


def privacy_report(limit: int = 100, offset: int = 0) -> dict[str, object]:
    """Describe exactly what is stored in the local index without returning extracted text."""
    path = database_path()
    with _connect() as connection:
        folders = connection.execute(
            "SELECT d.id AS folder_id, d.name, d.path, d.last_scanned_at, COUNT(f.id) AS file_count, "
            "COALESCE(SUM(f.size_bytes),0) AS size_bytes, COALESCE(SUM(length(f.text_content)),0) AS text_characters "
            "FROM folders d LEFT JOIN files f ON f.folder_id=d.id GROUP BY d.id ORDER BY d.name COLLATE NOCASE"
        ).fetchall()
        totals = connection.execute(
            "SELECT COUNT(*) AS file_count, COALESCE(SUM(size_bytes),0) AS size_bytes, "
            "COALESCE(SUM(length(text_content)),0) AS text_characters FROM files"
        ).fetchone()
        category_rows = connection.execute(
            "SELECT category, COUNT(*) AS file_count, COALESCE(SUM(size_bytes),0) AS size_bytes "
            "FROM files GROUP BY category ORDER BY size_bytes DESC, category COLLATE NOCASE"
        ).fetchall()
        rows = connection.execute(
            "SELECT f.id AS file_id, d.name AS folder_name, f.name, f.relative_path, f.extension, f.category, "
            "f.size_bytes, f.modified_at, length(f.text_content) AS text_characters FROM files f "
            "JOIN folders d ON d.id=f.folder_id ORDER BY d.name COLLATE NOCASE, f.relative_path COLLATE NOCASE LIMIT ? OFFSET ?",
            (max(1, min(limit, 250)), max(0, offset)),
        ).fetchall()
        activity_count = int(connection.execute("SELECT COUNT(*) FROM activity_events").fetchone()[0])
        history_count = int(connection.execute("SELECT COUNT(*) FROM search_history").fetchone()[0])
    database_bytes = 0
    for database_part in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
        try:
            database_bytes += database_part.stat().st_size
        except OSError:
            continue
    activity_preferences = get_activity_preferences()
    return {
        "database_path": str(path), "database_bytes": database_bytes, "file_count": int(totals["file_count"]),
        "indexed_file_bytes": int(totals["size_bytes"]), "text_characters": int(totals["text_characters"]),
        "activity_events": activity_count, "saved_searches": history_count,
        "activity_tracking": activity_preferences["enabled"], "activity_retention_days": activity_preferences["retention_days"],
        "category_breakdown": [dict(row) for row in category_rows],
        "folders": [dict(row) for row in folders],
        "files": [dict(row) for row in rows], "offset": max(0, offset), "limit": max(1, min(limit, 250)),
    }


def delete_indexed_folder(folder_id: str) -> bool:
    with _connect() as connection:
        cursor = connection.execute("DELETE FROM folders WHERE id=?", (folder_id,))
        if cursor.rowcount:
            connection.execute("UPDATE semantic_state SET status=CASE WHEN status IN ('ready','needs_refresh') THEN 'needs_refresh' ELSE status END, updated_at=? WHERE id=1", (_utc_now(),))
            _prune_extraction_cache(connection)
    if cursor.rowcount:
        invalidate_search_cache()
    return cursor.rowcount > 0


def list_managed_imports() -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id,kind,source_name,source_hash,root_path,folder_id,scan_id,record_count,created_at FROM managed_imports ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def managed_import_by_hash(kind: str, source_hash: str) -> dict[str, object] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM managed_imports WHERE kind=? AND source_hash=?", (kind, source_hash)).fetchone()
    return dict(row) if row else None


def managed_import_item_hashes(hashes: list[str]) -> set[str]:
    if not hashes:
        return set()
    with _connect() as connection:
        found: set[str] = set()
        for offset in range(0, len(hashes), 400):
            batch = hashes[offset:offset + 400]
            marks = ",".join("?" for _ in batch)
            found.update(str(row[0]) for row in connection.execute(f"SELECT record_hash FROM managed_import_items WHERE record_hash IN ({marks})", batch))
    return found


def create_managed_import(item: dict[str, object], record_hashes: list[str]) -> bool:
    with _connect() as connection:
        try:
            connection.execute(
                "INSERT INTO managed_imports(id,kind,source_name,source_hash,root_path,folder_id,scan_id,record_count,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (item["id"], item["kind"], item["source_name"], item["source_hash"], item["root_path"], item.get("folder_id"), item.get("scan_id"), item["record_count"], _utc_now()),
            )
            connection.executemany("INSERT INTO managed_import_items(import_id,record_hash) VALUES (?,?)", [(item["id"], value) for value in record_hashes])
        except sqlite3.IntegrityError:
            return False
    return True


def managed_import(import_id: str) -> dict[str, object] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM managed_imports WHERE id=?", (import_id,)).fetchone()
    return dict(row) if row else None


def delete_managed_import(import_id: str) -> dict[str, object] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM managed_imports WHERE id=?", (import_id,)).fetchone()
        if row is None:
            return None
        connection.execute("DELETE FROM managed_imports WHERE id=?", (import_id,))
    return dict(row)


def save_curated_projects(projects: list[dict[str, object]]) -> list[dict[str, object]]:
    if len(projects) > 200:
        raise ValueError("A maximum of 200 curated projects can be saved.")
    now = _utc_now()
    valid_ids: set[str] = set()
    with _connect() as connection:
        for project in projects:
            project_id = str(project.get("id", ""))
            name = str(project.get("name", "")).strip()[:80]
            if not re.fullmatch(r"[\w.:-]{1,120}", project_id, re.UNICODE) or not name:
                raise ValueError("Each saved project needs a valid id and a nonempty name.")
            raw_members, raw_excluded = project.get("members", []), project.get("excluded", [])
            if not isinstance(raw_members, list) or not isinstance(raw_excluded, list):
                raise ValueError("Workspace member and exclusion lists must be arrays of file ids.")
            members = list(dict.fromkeys(item for item in raw_members if type(item) is int and item > 0))[:2000]
            excluded = [item for item in dict.fromkeys(item for item in raw_excluded if type(item) is int and item > 0) if item not in members][:2000]
            valid_ids.add(project_id)
            connection.execute(
                "INSERT INTO curated_projects(id,name,pinned,created_at,updated_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name,pinned=excluded.pinned,updated_at=excluded.updated_at",
                (project_id, name, int(bool(project.get("pinned"))), now, now),
            )
            old_members = connection.execute("SELECT * FROM curated_project_members WHERE project_id=?", (project_id,)).fetchall()
            connection.execute("DELETE FROM curated_project_members WHERE project_id=?", (project_id,))
            all_rows: list[tuple[str, int]] = [(project_id, member) for member in members] + [(project_id, member) for member in excluded]
            for batch_start in range(0, len(all_rows), 400):
                batch = all_rows[batch_start:batch_start + 400]
                ids = [row[1] for row in batch]
                if not ids: continue
                marks = ",".join("?" for _ in ids)
                found = {int(row["id"]): row for row in connection.execute(
                    f"SELECT id,content_hash,folder_id,relative_path,name FROM files WHERE id IN ({marks})", ids)}
                values = []
                for _pid, file_id in batch:
                    source = found.get(file_id)
                    is_included = int(file_id in members)
                    values.append((project_id, file_id, str(source["content_hash"]) if source and source["content_hash"] else None,
                                   str(source["folder_id"]) if source else None, str(source["relative_path"]) if source else "",
                                   str(source["name"]) if source else f"Missing file {file_id}", is_included))
                connection.executemany(
                    "INSERT OR REPLACE INTO curated_project_members(project_id,file_id,content_hash,folder_id,relative_path,name,included) VALUES (?,?,?,?,?,?,?)", values)
            requested_ids = set(members) | set(excluded)
            for previous in old_members:
                if int(previous["file_id"]) in requested_ids:
                    continue
                resolved_by_hash = False
                if previous["content_hash"]:
                    hash_count = connection.execute("SELECT COUNT(*) FROM files WHERE content_hash=?", (previous["content_hash"],)).fetchone()[0]
                    resolved_by_hash = hash_count == 1
                else:
                    path_match = connection.execute(
                        "SELECT 1 FROM files WHERE folder_id IS ? AND lower(replace(relative_path,char(92),'/'))=lower(replace(?,char(92),'/')) LIMIT 1",
                        (previous["folder_id"], previous["relative_path"]),
                    ).fetchone()
                    resolved_by_hash = path_match is not None
                if not resolved_by_hash:
                    connection.execute(
                        "INSERT INTO curated_project_members(project_id,file_id,content_hash,folder_id,relative_path,name,included) VALUES (?,?,?,?,?,?,?)",
                        (project_id, previous["file_id"], previous["content_hash"], previous["folder_id"], previous["relative_path"], previous["name"], previous["included"]),
                    )
        if valid_ids:
            marks = ",".join("?" for _ in valid_ids)
            connection.execute(f"DELETE FROM curated_projects WHERE id NOT IN ({marks})", tuple(valid_ids))
        else:
            connection.execute("DELETE FROM curated_projects")
    return get_curated_projects()


def get_curated_projects() -> list[dict[str, object]]:
    with _connect() as connection:
        projects = connection.execute("SELECT id,name,pinned,created_at,updated_at FROM curated_projects ORDER BY pinned DESC,updated_at DESC").fetchall()
        members = connection.execute("SELECT * FROM curated_project_members ORDER BY project_id,file_id").fetchall()
        files = connection.execute("SELECT id,content_hash,folder_id,relative_path,name FROM files").fetchall()
    by_id = {int(row["id"]): row for row in files}
    by_hash: dict[str, list[sqlite3.Row]] = {}
    by_path: dict[tuple[str | None, str], sqlite3.Row] = {}
    for row in files:
        if row["content_hash"]: by_hash.setdefault(str(row["content_hash"]), []).append(row)
        by_path[(str(row["folder_id"]) if row["folder_id"] else None, str(row["relative_path"]).replace("\\", "/").casefold())] = row
    by_project: dict[str, list[sqlite3.Row]] = {}
    for row in members: by_project.setdefault(str(row["project_id"]), []).append(row)
    output = []
    for project in projects:
        included: list[int] = []
        excluded: list[int] = []
        missing: list[str] = []
        for member in by_project.get(str(project["id"]), []):
            current = by_id.get(int(member["file_id"]))
            if current is not None:
                if member["content_hash"] and str(current["content_hash"] or "") != str(member["content_hash"]):
                    current = None
                elif not member["content_hash"] and (str(current["folder_id"] or "") != str(member["folder_id"] or "") or
                        str(current["relative_path"]).replace("\\", "/").casefold() != str(member["relative_path"]).replace("\\", "/").casefold()):
                    current = None
            if current is None and member["content_hash"]:
                candidates = by_hash.get(str(member["content_hash"]), [])
                current = candidates[0] if len(candidates) == 1 else None
            if current is None and not member["content_hash"]:
                current = by_path.get((str(member["folder_id"]) if member["folder_id"] else None, str(member["relative_path"]).replace("\\", "/").casefold()))
            if current is None:
                missing.append(str(member["name"]))
            elif int(member["included"]): included.append(int(current["id"]))
            else: excluded.append(int(current["id"]))
        output.append({"id": str(project["id"]), "name": str(project["name"]), "pinned": bool(project["pinned"]),
                       "members": list(dict.fromkeys(included)), "excluded": list(dict.fromkeys(excluded)),
                       "missing_members": missing, "created_at": str(project["created_at"]), "updated_at": str(project["updated_at"])})
    return output


def reset_local_index() -> None:
    """Clear all indexed files, folders, activity, collections, annotations, and search feedback."""
    with _connect() as connection:
        connection.execute("DELETE FROM smart_collections")
        connection.execute("DELETE FROM folders")
        connection.execute("DELETE FROM search_history")
        connection.execute("DELETE FROM search_feedback")
        connection.execute("DELETE FROM extraction_cache")
        connection.execute("DELETE FROM activity_events")
        connection.execute("UPDATE semantic_state SET status='disabled', indexed_files=0, total_files=0, passage_count=0, error=NULL, updated_at=? WHERE id=1", (_utc_now(),))
    invalidate_search_cache()


def clear_activity_history() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM activity_events")


def backup_database(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.resolve() == database_path().resolve():
        raise ValueError("Choose a backup location outside the RecallX database folder.")
    with _connect() as source:
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
        finally:
            target.close()


def restore_database(source_path: Path) -> None:
    source_path = source_path.resolve(strict=True)
    if source_path == database_path().resolve():
        raise ValueError("Choose a RecallX backup file, not the active database.")
    source = sqlite3.connect(f"{source_path.as_uri()}?mode=ro", uri=True)
    try:
        check = source.execute("PRAGMA quick_check").fetchone()
        if not check or check[0] != "ok":
            raise ValueError("The selected backup did not pass SQLite integrity checks.")
        tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"schema_migrations", "files", "folders"}.issubset(tables):
            raise ValueError("The selected file is not a RecallX database backup.")
        target_path = database_path()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target = sqlite3.connect(target_path)
        try:
            source.backup(target)
        finally:
            target.close()
    except sqlite3.DatabaseError as error:
        raise ValueError("The selected backup could not be read.") from error
    finally:
        source.close()
    with _MIGRATION_LOCK:
        _READY_PATHS.discard(str(database_path()))
    invalidate_search_cache()


def get_indexed_file_text(file_id: int, limit: int = 200_000) -> str | None:
    """Return a bounded copy of extracted text for an explicitly requested local file."""
    with _connect() as connection:
        row = connection.execute("SELECT text_content FROM files WHERE id=?", (file_id,)).fetchone()
    return str(row["text_content"])[:limit] if row is not None else None


def get_indexed_file_preview(file_id: int, limit: int = 300_000) -> dict[str, object] | None:
    """Return bounded extracted text and page structure for the in-app document viewer."""
    with _connect() as connection:
        row = connection.execute(
            "SELECT text_content, page_texts_json, ocr_lines_json FROM files WHERE id=?",
            (file_id,),
        ).fetchone()
    if row is None:
        return None
    text = str(row["text_content"] or "")[:limit]
    pages = json.loads(row["page_texts_json"] or "[]")
    if not isinstance(pages, list):
        pages = []
    return {
        "text": text,
        "pages": [str(page) for page in pages[:500]],
        "ocr_lines": json.loads(row["ocr_lines_json"] or "[]"),
        "truncated": len(str(row["text_content"] or "")) > limit,
    }


def set_semantic_state(
    model_name: str,
    status: str,
    indexed_files: int = 0,
    total_files: int = 0,
    passage_count: int = 0,
    error: str | None = None,
) -> None:
    with _connect() as connection:
        connection.execute(
            "INSERT INTO semantic_state(id, model_name, status, indexed_files, total_files, passage_count, error, updated_at) "
            "VALUES (1, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
            "model_name=excluded.model_name, status=excluded.status, indexed_files=excluded.indexed_files, "
            "total_files=excluded.total_files, passage_count=excluded.passage_count, error=excluded.error, updated_at=excluded.updated_at",
            (model_name, status, indexed_files, total_files, passage_count, error, _utc_now()),
        )


def clear_semantic_index() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM semantic_chunks")
        connection.execute("UPDATE semantic_state SET status='disabled', indexed_files=0, total_files=0, passage_count=0, error=NULL, updated_at=? WHERE id=1", (_utc_now(),))


def get_local_model_preferences() -> dict[str, bool]:
    with _connect() as connection:
        row = connection.execute("SELECT visual_search_enabled, transcription_enabled FROM local_model_preferences WHERE id=1").fetchone()
    return {"visual_search_enabled": bool(row[0]), "transcription_enabled": bool(row[1])}


def set_local_model_preference(name: str, enabled: bool) -> None:
    columns = {"visual_search_enabled", "transcription_enabled"}
    if name not in columns:
        raise ValueError("Unsupported local model preference")
    with _connect() as connection:
        connection.execute(f"UPDATE local_model_preferences SET {name}=?, updated_at=? WHERE id=1", (int(enabled), _utc_now()))


def clear_visual_embeddings() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM visual_embeddings")
        connection.execute("DELETE FROM video_frame_embeddings")
        connection.execute("DELETE FROM video_frame_index")
    set_local_model_preference("visual_search_enabled", False)


def get_video_frame_interval() -> int:
    with _connect() as connection:
        row = connection.execute("SELECT value FROM user_settings WHERE key='video_frame_interval_seconds'").fetchone()
    try: value = int(row[0]) if row else 10
    except (TypeError, ValueError): value = 10
    return value if value in {5, 10, 15, 20, 30, 60, 120} else 10


def set_video_frame_interval(seconds: int) -> int:
    if seconds not in {5, 10, 15, 20, 30, 60, 120}:
        raise ValueError("Choose a supported video sampling interval.")
    with _connect() as connection:
        connection.execute("INSERT INTO user_settings(key,value) VALUES ('video_frame_interval_seconds',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(seconds),))
    return seconds


def get_answer_model_preference(default: str) -> str:
    with _connect() as connection:
        row = connection.execute("SELECT value FROM user_settings WHERE key='ollama_answer_model'").fetchone()
    return str(row["value"]) if row else default


def set_answer_model_preference(model_name: str) -> None:
    with _connect() as connection:
        connection.execute("INSERT INTO user_settings(key,value) VALUES ('ollama_answer_model',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                           (model_name,))


def video_files_to_index(model_name: str, sampling_interval: int, after_file_id: int = 0, limit: int = 4) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id,f.folder_id,d.name AS folder_name,d.path AS folder_path,f.relative_path,f.name,f.extension,f.size_bytes,f.modified_at,f.content_hash "
            "FROM files f JOIN folders d ON d.id=f.folder_id LEFT JOIN video_frame_index v ON v.file_id=f.id "
            "WHERE f.extension IN ('MP4','WEBM','MOV','MKV','AVI') AND f.content_hash IS NOT NULL AND f.id>? "
            "AND (v.file_id IS NULL OR v.source_hash<>f.content_hash OR v.model_name<>? OR v.sampling_interval<>?) ORDER BY f.id LIMIT ?",
            (after_file_id, model_name, sampling_interval, max(1, min(limit, 8))),
        ).fetchall()
    return [{"file_id": int(row["id"]), "folder_id": str(row["folder_id"]), "folder_name": str(row["folder_name"]),
             "folder_path": str(row["folder_path"]), "relative_path": str(row["relative_path"]), "name": str(row["name"]),
             "extension": str(row["extension"]), "size_bytes": int(row["size_bytes"]), "modified_at": str(row["modified_at"]),
             "path": str(Path(row["folder_path"]) / str(row["relative_path"])), "source_hash": str(row["content_hash"])} for row in rows]


def video_index_totals(model_name: str, sampling_interval: int) -> dict[str, int]:
    with _connect() as connection:
        total = int(connection.execute("SELECT COUNT(*) FROM files WHERE extension IN ('MP4','WEBM','MOV','MKV','AVI') AND content_hash IS NOT NULL").fetchone()[0])
        indexed = int(connection.execute(
            "SELECT COUNT(*) FROM video_frame_index v JOIN files f ON f.id=v.file_id WHERE v.model_name=? AND v.sampling_interval=? AND v.source_hash=f.content_hash AND v.status='complete'",
            (model_name, sampling_interval),
        ).fetchone()[0])
    return {"indexed_files": indexed, "total_files": total, "pending_files": max(0, total - indexed)}


def save_video_frame_index(file_id: int, source_hash: str, model_name: str, sampling_interval: int, frames: list[tuple[float, object]]) -> bool:
    import numpy as np
    encoded = []
    for seconds, vector in frames:
        values = np.asarray(vector, dtype="<f4").reshape(-1)
        if values.size != 512 or not np.isfinite(values).all():
            raise ValueError("The visual encoder returned an invalid video-frame embedding.")
        norm = float(np.linalg.norm(values))
        if norm <= 1e-12:
            continue
        values /= norm
        encoded.append((max(0.0, float(seconds)), values.tobytes()))
    with _connect() as connection:
        current = connection.execute("SELECT content_hash,extension FROM files WHERE id=?", (file_id,)).fetchone()
        if current is None or current["content_hash"] != source_hash or str(current["extension"]).upper() not in {"MP4","WEBM","MOV","MKV","AVI"}:
            return False
        connection.execute("DELETE FROM video_frame_embeddings WHERE file_id=?", (file_id,))
        connection.execute("DELETE FROM video_frame_index WHERE file_id=?", (file_id,))
        connection.executemany(
            "INSERT INTO video_frame_embeddings(file_id,timestamp_seconds,model_name,source_hash,dimensions,embedding,updated_at) VALUES (?,?,?,?,512,?,?)",
            [(file_id, seconds, model_name, source_hash, vector, _utc_now()) for seconds, vector in encoded],
        )
        connection.execute("INSERT INTO video_frame_index(file_id,model_name,source_hash,sampling_interval,frame_count,status,updated_at) VALUES (?,?,?,?,?,'complete',?)",
                           (file_id, model_name, source_hash, sampling_interval, len(encoded), _utc_now()))
    return True


def video_frame_embedding_search(model_name: str, query_vector: object, **filters: object) -> list[dict[str, object]]:
    import numpy as np
    query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
    if query.size != 512 or not np.isfinite(query).all():
        raise ValueError("The visual query encoder returned an invalid embedding.")
    params: list[object] = [model_name]
    conditions = ["v.model_name=?", "v.source_hash=f.content_hash"]
    for field, value, op in (("f.folder_id", filters.get("folder_id"), "="), ("f.modified_at", filters.get("modified_after"), ">="),
                              ("f.modified_at", filters.get("modified_before"), "<="), ("f.size_bytes", filters.get("min_size"), ">="),
                              ("f.size_bytes", filters.get("max_size"), "<="), ("f.extension", filters.get("extension"), "=")):
        if value is not None:
            conditions.append(f"{field}{op}?"); params.append(str(value).upper() if field == "f.extension" else value)
    if filters.get("file_ids"):
        ids = list(filters["file_ids"])
        if len(ids) > 100: ids = ids[:100]
        conditions.append("f.id IN (" + ",".join("?" for _ in ids) + ")"); params.extend(ids)
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id,f.folder_id,d.name AS folder_name,f.name,f.relative_path,f.extension,f.size_bytes,f.modified_at,f.text_content,v.timestamp_seconds,v.dimensions,v.embedding "
            "FROM video_frame_embeddings v JOIN files f ON f.id=v.file_id JOIN folders d ON d.id=f.folder_id WHERE " + " AND ".join(conditions), params,
        ).fetchall()
    query /= max(1e-12, float(np.linalg.norm(query)))
    best: dict[int, dict[str, object]] = {}
    for row in rows:
        vector = np.frombuffer(row["embedding"], dtype="<f4")
        if len(vector) != int(row["dimensions"]): continue
        score = float(np.dot(query, vector) / max(1e-12, float(np.linalg.norm(vector))))
        file_id = int(row["id"])
        if file_id not in best or score > float(best[file_id]["score"]):
            seconds = max(0, int(float(row["timestamp_seconds"])))
            stamp = f"{seconds // 60:02d}:{seconds % 60:02d}"
            best[file_id] = {"file_id": file_id, "folder_id": row["folder_id"], "folder_name": row["folder_name"],
                "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
                "category": "Document", "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
                "snippet": f"Visual match at {stamp}", "score": round(score, 5), "match_type": "visual",
                "match_reasons": ["Video frame matches your visual search"], "source_references": [f"Frame at {stamp}"]}
    return sorted(best.values(), key=lambda item: float(item["score"]), reverse=True)[:100]


def clear_media_transcripts() -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE files SET text_content=(SELECT base_text FROM media_transcripts WHERE file_id=files.id) "
            "WHERE id IN (SELECT file_id FROM media_transcripts)"
        )
        connection.execute("DELETE FROM media_transcripts")
    invalidate_search_cache()
    set_local_model_preference("transcription_enabled", False)


def visual_files_to_index(model_name: str, after_file_id: int = 0, limit: int = 16) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, folders.path AS folder_path, f.relative_path, f.content_hash "
            "FROM files f JOIN folders ON folders.id=f.folder_id "
            "LEFT JOIN visual_embeddings v ON v.file_id=f.id AND v.model_name=? "
            "WHERE f.category='Image' AND f.content_hash IS NOT NULL AND f.id>? "
            "AND (v.file_id IS NULL OR v.source_hash<>f.content_hash) ORDER BY f.id LIMIT ?",
            (model_name, after_file_id, max(1, min(limit, 64))),
        ).fetchall()
    return [{
        "file_id": int(row["id"]), "path": str(Path(row["folder_path"]) / str(row["relative_path"])),
        "source_hash": str(row["content_hash"]),
    } for row in rows]


def visual_index_totals(model_name: str) -> dict[str, int]:
    with _connect() as connection:
        total = int(connection.execute("SELECT COUNT(*) FROM files WHERE category='Image' AND content_hash IS NOT NULL").fetchone()[0])
        indexed = int(connection.execute(
            "SELECT COUNT(*) FROM visual_embeddings v JOIN files f ON f.id=v.file_id "
            "WHERE v.model_name=? AND v.source_hash=f.content_hash", (model_name,),
        ).fetchone()[0])
    return {"indexed_files": indexed, "total_files": total, "pending_files": max(0, total - indexed)}


def transcription_files_to_index(model_name: str, after_file_id: int = 0, limit: int = 8) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, folders.path AS folder_path, f.relative_path, f.content_hash "
            "FROM files f JOIN folders ON folders.id=f.folder_id "
            "LEFT JOIN media_transcripts t ON t.file_id=f.id "
            "WHERE f.extension IN ('MP3','WAV','M4A','OGG','FLAC','MP4','WEBM','MOV','MKV','AVI') "
            "AND f.content_hash IS NOT NULL AND f.id>? "
            "AND (t.file_id IS NULL OR t.source_hash<>f.content_hash OR t.model_name<>?) "
            "ORDER BY f.id LIMIT ?",
            (after_file_id, model_name, max(1, min(limit, 16))),
        ).fetchall()
    return [{
        "file_id": int(row["id"]), "path": str(Path(row["folder_path"]) / str(row["relative_path"])),
        "source_hash": str(row["content_hash"]),
    } for row in rows]


def transcription_index_totals(model_name: str) -> dict[str, int]:
    with _connect() as connection:
        total = int(connection.execute(
            "SELECT COUNT(*) FROM files WHERE extension IN ('MP3','WAV','M4A','OGG','FLAC','MP4','WEBM','MOV','MKV','AVI') AND content_hash IS NOT NULL"
        ).fetchone()[0])
        indexed = int(connection.execute(
            "SELECT COUNT(*) FROM media_transcripts t JOIN files f ON f.id=t.file_id "
            "WHERE t.model_name=? AND t.source_hash=f.content_hash", (model_name,),
        ).fetchone()[0])
    return {"indexed_files": indexed, "total_files": total, "pending_files": max(0, total - indexed)}


def media_transcript(file_id: int) -> dict[str, object] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT t.source_hash, f.content_hash, t.model_name, t.language, t.duration_seconds, "
            "t.transcript_text, t.segments_json FROM media_transcripts t JOIN files f ON f.id=t.file_id WHERE t.file_id=?",
            (file_id,),
        ).fetchone()
    if row is None or row["source_hash"] != row["content_hash"]:
        return None
    return {
        "model_name": row["model_name"], "language": row["language"], "duration_seconds": row["duration_seconds"],
        "text": row["transcript_text"], "segments": json.loads(row["segments_json"] or "[]"),
    }


def save_visual_embedding(file_id: int, model_name: str, source_hash: str, vector: object) -> None:
    import numpy as np

    values = np.asarray(vector, dtype="<f4").reshape(-1)
    if values.size != 512 or not np.isfinite(values).all():
        raise ValueError("The visual encoder returned an invalid embedding.")
    norm = float(np.linalg.norm(values))
    if norm <= 1e-12:
        raise ValueError("The visual encoder returned a zero embedding.")
    values = values / norm
    with _connect() as connection:
        current = connection.execute("SELECT content_hash, category FROM files WHERE id=?", (file_id,)).fetchone()
        if current is None or current["category"] != "Image" or current["content_hash"] != source_hash:
            return
        connection.execute(
            "INSERT INTO visual_embeddings(file_id, model_name, source_hash, dimensions, embedding, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(file_id) DO UPDATE SET model_name=excluded.model_name, "
            "source_hash=excluded.source_hash, dimensions=excluded.dimensions, embedding=excluded.embedding, updated_at=excluded.updated_at",
            (file_id, model_name, source_hash, int(values.size), values.tobytes(), _utc_now()),
        )


def visual_embedding_search(
    model_name: str, query_vector: object, folder_id: str | None = None, limit: int = 100,
    dominant_color: str | None = None, modified_after: str | None = None,
    modified_before: str | None = None, min_size: int | None = None,
    max_size: int | None = None, extension: str | None = None,
    file_ids: list[int] | None = None,
) -> list[dict[str, object]]:
    import numpy as np

    query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
    if query.size != 512 or not np.isfinite(query).all():
        raise ValueError("The visual query encoder returned an invalid embedding.")
    conditions = ["v.model_name=?", "v.source_hash=f.content_hash", "f.category='Image'"]
    params: list[object] = [model_name]
    if folder_id:
        conditions.append("f.folder_id=?")
        params.append(folder_id)
    if dominant_color:
        if dominant_color not in {"red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "black", "white", "gray"}:
            raise ValueError("Unsupported remembered color")
        conditions.append("f.dominant_color=?")
        params.append(dominant_color)
    metadata_clause = _add_metadata_filters("", params, modified_after, modified_before, min_size, max_size, extension, file_ids)
    if metadata_clause:
        conditions.extend(metadata_clause.removeprefix(" AND ").split(" AND "))
    best: list[dict[str, object]] = []
    query_norm = float(np.linalg.norm(query)) or 1.0
    with _connect() as connection:
        cursor = connection.execute(
            "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
            "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, f.text_content, f.dominant_color, "
            "v.dimensions, v.embedding FROM visual_embeddings v JOIN files f ON f.id=v.file_id "
            "JOIN folders ON folders.id=f.folder_id WHERE " + " AND ".join(conditions), params,
        )
        while rows := cursor.fetchmany(512):
            candidates = []
            vectors = []
            for row in rows:
                vector = np.frombuffer(row["embedding"], dtype="<f4")
                if len(vector) == int(row["dimensions"]) == query.size:
                    candidates.append(row)
                    vectors.append(vector)
            if not vectors:
                continue
            matrix = np.stack(vectors)
            norms = np.linalg.norm(matrix, axis=1)
            scores = matrix @ query / (np.maximum(norms, 1e-12) * query_norm)
            for row, score in zip(candidates, scores):
                best.append({
                    "file_id": int(row["id"]), "folder_id": row["folder_id"], "folder_name": row["folder_name"],
                    "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
                    "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
                    "ocr_lines": json.loads(row["ocr_lines_json"]), "snippet": str(row["text_content"] or "")[:320],
                    "score": round(float(score), 5), "match_type": "visual",
                    "match_reasons": ["Similar image content", *(["OCR text also matches"] if str(row["text_content"]).strip() else [])],
                    "dominant_color": row["dominant_color"], "source_references": [],
                })
    return sorted(best, key=lambda item: float(item["score"]), reverse=True)[:max(1, min(limit, 100))]


def save_media_transcript(
    file_id: int, source_hash: str, model_name: str, language: str | None,
    duration_seconds: float, transcript_text: str, segments: list[dict[str, object]],
) -> bool:
    with _connect() as connection:
        row = connection.execute("SELECT content_hash, text_content, category FROM files WHERE id=?", (file_id,)).fetchone()
        if row is None or row["content_hash"] != source_hash or row["category"] != "Document":
            return False
        transcript = connection.execute("SELECT base_text FROM media_transcripts WHERE file_id=?", (file_id,)).fetchone()
        base_text = str(transcript["base_text"]) if transcript is not None else str(row["text_content"])
        timestamped_text = "\n".join(
            f"[{int(max(0, float(segment.get('start', 0)))) // 60:02d}:{int(max(0, float(segment.get('start', 0)))) % 60:02d}] {str(segment.get('text', '')).strip()}"
            for segment in segments if str(segment.get("text", "")).strip()
        ) or transcript_text
        connection.execute(
            "INSERT INTO media_transcripts(file_id, source_hash, model_name, language, duration_seconds, transcript_text, segments_json, updated_at, base_text) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(file_id) DO UPDATE SET source_hash=excluded.source_hash, "
            "model_name=excluded.model_name, language=excluded.language, duration_seconds=excluded.duration_seconds, "
            "transcript_text=excluded.transcript_text, segments_json=excluded.segments_json, updated_at=excluded.updated_at, base_text=excluded.base_text",
            (file_id, source_hash, model_name, language, max(0.0, float(duration_seconds)), transcript_text,
             json.dumps(segments, ensure_ascii=False, separators=(",", ":")), _utc_now(), base_text),
        )
        connection.execute(
            "UPDATE files SET text_content=? WHERE id=?",
            (f"{base_text.rstrip()}\n\n[Audio transcript]\n{timestamped_text}".strip(), file_id),
        )
    invalidate_search_cache()
    return True


def get_semantic_status() -> dict[str, object]:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM semantic_state WHERE id=1").fetchone()
        totals = connection.execute("SELECT COUNT(*) FROM files WHERE length(trim(text_content)) > 0").fetchone()[0]
        counts = connection.execute(
            "SELECT COUNT(DISTINCT file_id), COUNT(*) FROM semantic_chunks WHERE model_name=?",
            (row["model_name"],),
        ).fetchone()
    status = row["status"]
    indexed = int(counts[0])
    if status == "ready" and indexed < totals:
        status = "needs_refresh"
    return {
        "model_name": row["model_name"], "status": status, "indexed_files": indexed,
        "total_files": int(totals), "passage_count": int(counts[1]), "error": row["error"],
    }


def begin_semantic_index(model_name: str) -> int:
    with _connect() as connection:
        state = connection.execute("SELECT model_name FROM semantic_state WHERE id=1").fetchone()
        if state and state["model_name"] != model_name:
            connection.execute("DELETE FROM semantic_chunks")
        total = int(connection.execute("SELECT COUNT(*) FROM files WHERE length(trim(text_content)) > 0").fetchone()[0])
        connection.execute(
            "UPDATE semantic_state SET model_name=?, status='indexing', indexed_files=0, total_files=?, error=NULL, updated_at=? WHERE id=1",
            (model_name, total, _utc_now()),
        )
    return total


def semantic_files_to_index(model_name: str, after_file_id: int = 0, limit: int = 16) -> list[dict[str, object]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, f.text_content FROM files f WHERE length(trim(f.text_content)) > 0 "
            "AND NOT EXISTS (SELECT 1 FROM semantic_chunks c WHERE c.file_id=f.id AND c.model_name=?) "
            "AND f.id>? ORDER BY f.id LIMIT ?",
            (model_name, after_file_id, max(1, min(limit, 64))),
        ).fetchall()
    return [{"file_id": int(row["id"]), "text_content": row["text_content"]} for row in rows]


def save_semantic_chunks(file_id: int, model_name: str, passages: list[str], vectors: list[object]) -> int:
    rows = []
    for index, (passage, vector) in enumerate(zip(passages, vectors)):
        payload = vector.astype("<f4", copy=False).tobytes()
        dimensions = len(vector)
        rows.append((file_id, model_name, index, passage, dimensions, payload))
    with _connect() as connection:
        connection.execute("DELETE FROM semantic_chunks WHERE file_id=? AND model_name=?", (file_id, model_name))
        connection.executemany(
            "INSERT INTO semantic_chunks(file_id, model_name, chunk_index, passage, dimensions, embedding) VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows)


def semantic_search(
    model_name: str,
    query_vector: object,
    folder_id: str | None = None,
    category: str | None = None,
    limit: int = 50,
    modified_after: str | None = None,
    modified_before: str | None = None,
    min_size: int | None = None,
    max_size: int | None = None,
    extension: str | None = None,
    file_ids: list[int] | None = None,
    dominant_color: str | None = None,
) -> list[dict[str, object]]:
    import numpy as np

    conditions = ["c.model_name=?"]
    params: list[object] = [model_name]
    if folder_id:
        conditions.append("f.folder_id=?")
        params.append(folder_id)
    if category:
        if category not in {"Document", "Code", "Spreadsheet", "Image", "Archive", "Presentation"}:
            raise ValueError("Unsupported file category")
        if category == "Presentation":
            conditions.append("lower(f.extension) IN ('ppt', 'pptx')")
        else:
            conditions.append("f.category=?")
            params.append(category)
    if dominant_color:
        allowed_colors = {"red", "orange", "yellow", "green", "teal", "blue", "purple", "pink", "black", "white", "gray"}
        normalized_color = dominant_color.casefold()
        if normalized_color not in allowed_colors:
            raise ValueError("Unsupported remembered color")
        conditions.append("f.dominant_color=?")
        params.append(normalized_color)
    metadata_params: list[object] = []
    metadata_clause = _add_metadata_filters("", metadata_params, modified_after, modified_before, min_size, max_size, extension, file_ids)
    if metadata_clause:
        conditions.extend(metadata_clause.removeprefix(" AND ").split(" AND "))
        params.extend(metadata_params)
    query = np.asarray(query_vector, dtype=np.float32)
    query_norm = float(np.linalg.norm(query)) or 1.0
    best: dict[int, dict[str, object]] = {}
    with _connect() as connection:
        cursor = connection.execute(
            "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
                        "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, f.text_content, f.page_texts_json, c.passage, c.dimensions, c.embedding "
            "FROM semantic_chunks c JOIN files f ON f.id=c.file_id JOIN folders ON folders.id=f.folder_id WHERE "
            + " AND ".join(conditions),
            params,
        )
        while rows := cursor.fetchmany(1024):
            valid_rows: list[sqlite3.Row] = []
            vectors: list[object] = []
            for row in rows:
                vector = np.frombuffer(row["embedding"], dtype="<f4")
                if len(vector) != int(row["dimensions"]) or len(vector) != len(query):
                    continue
                valid_rows.append(row)
                vectors.append(vector)
            if not valid_rows:
                continue
            matrix = np.stack(vectors)
            norms = np.linalg.norm(matrix, axis=1)
            scores = (matrix @ query) / (np.maximum(norms, 1e-12) * query_norm)
            for row, score_value in zip(valid_rows, scores):
                score = float(score_value)
                file_id = int(row["id"])
                if file_id not in best or score > float(best[file_id]["score"]):
                    best[file_id] = {
                        "file_id": file_id, "folder_id": row["folder_id"], "folder_name": row["folder_name"],
                        "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
                        "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
                        "ocr_lines": json.loads(row["ocr_lines_json"]), "snippet": row["passage"], "score": round(score, 5),
                        "source_references": _source_references(
                            str(row["passage"]), str(row["text_content"]), json.loads(row["page_texts_json"] or "[]"),
                            "Slide" if str(row["extension"]).upper() == "PPTX" else "Sheet" if str(row["extension"]).upper() == "XLSX" else "Frame" if str(row["extension"]).upper() in {"MP4", "WEBM", "MOV", "MKV", "AVI"} else "Audio" if str(row["extension"]).upper() in {"MP3", "WAV", "M4A", "OGG", "FLAC"} else "Page",
                        ),
                        "match_reasons": _match_reasons("", str(row["name"]), str(row["relative_path"]), str(row["passage"]), meaning=True),
                    }
    return sorted(best.values(), key=lambda item: float(item["score"]), reverse=True)[: max(1, min(limit, 100))]


def get_saved_scan(scan_id: str) -> dict[str, object] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT s.*, f.name AS folder_name FROM scan_runs s JOIN folders f ON f.id=s.folder_id WHERE s.scan_id=?",
            (scan_id,),
        ).fetchone()
        if row is None:
            return None
        files = connection.execute(
            "SELECT name, relative_path, extension, category, size_bytes, modified_at FROM files WHERE folder_id=? ORDER BY relative_path LIMIT 100",
            (row["folder_id"],),
        ).fetchall() if row["status"] == "complete" else []
        return {
            "scan_id": row["scan_id"], "folder_name": row["folder_name"], "status": row["status"],
            "files_seen": row["files_seen"], "supported_count": row["supported_count"],
            "unsupported_count": row["unsupported_count"], "total_bytes": row["total_bytes"],
            "errors_count": row["errors_count"], "file_types": json.loads(row["file_types_json"]),
            "files": [_file_row(item) for item in files], "error": None,
        }
