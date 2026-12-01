"""Versioned, local SQLite storage for the RecallX file library and search index."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

_MIGRATION_LOCK = threading.Lock()
_READY_PATHS: set[str] = set()
_WORD = re.compile(r"[\w]+", re.UNICODE)


def database_path() -> Path:
    """Return the per-user database path; tests may isolate it with an env override."""
    override = os.environ.get("RECALLX_DATABASE_PATH")
    if override:
        return Path(override).expanduser().resolve()
    root = os.environ.get("LOCALAPPDATA")
    base = Path(root) if root else Path.home() / ".local" / "share"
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
        connection.execute(
            "UPDATE scan_runs SET status='interrupted', completed_at=? WHERE status IN ('queued', 'scanning')",
            (_utc_now(),),
        )
        connection.execute("DELETE FROM scan_staging WHERE scan_id IN (SELECT scan_id FROM scan_runs WHERE status='interrupted')")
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
        )
        for item in files
    ]
    with _connect() as connection:
        connection.executemany(
            "INSERT OR REPLACE INTO scan_staging "
            "(scan_id, folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, ocr_lines_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )


def finish_scan(scan_id: str, folder_id: str, result: dict[str, object]) -> None:
    now = _utc_now()
    with _connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM files WHERE folder_id=?", (folder_id,))
        connection.execute(
            "INSERT INTO files(folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, indexed_at, ocr_lines_json) "
            "SELECT folder_id, relative_path, name, extension, category, size_bytes, modified_at, text_content, ?, ocr_lines_json "
            "FROM scan_staging WHERE scan_id=?",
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


def _file_row(row: sqlite3.Row) -> dict[str, object]:
    return {
        "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
        "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
    }


def list_folders() -> list[dict[str, object]]:
    with _connect() as connection:
        folders = connection.execute(
            "SELECT f.id, f.name, f.last_scanned_at, s.scan_id, s.status, s.files_seen, s.supported_count, "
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
                "scan": {
                    "scan_id": folder["scan_id"], "folder_name": folder["name"], "status": "complete",
                    "files_seen": folder["files_seen"], "supported_count": folder["supported_count"],
                    "unsupported_count": folder["unsupported_count"], "total_bytes": folder["total_bytes"],
                    "errors_count": folder["errors_count"], "file_types": json.loads(folder["file_types_json"]),
                    "files": [_file_row(row) for row in files], "error": None,
                },
            })
    return output


def _fts_expression(query: str) -> str:
    cleaned = query.strip()
    if len(cleaned) >= 2 and cleaned.startswith('"') and cleaned.endswith('"'):
        phrase = " ".join(_WORD.findall(cleaned[1:-1]))
        return f'"{phrase}"' if phrase else ""
    terms = _WORD.findall(cleaned)
    escaped_terms = [term.replace('"', "") for term in terms]
    return " AND ".join(f'"{term}"*' for term in escaped_terms)


def search_files(query: str, folder_id: str | None = None, limit: int = 100, category: str | None = None, sort: str = "relevance") -> list[dict[str, object]]:
    expression = _fts_expression(query)
    if not expression:
        return []
    params: list[object] = [expression]
    folder_clause = ""
    if folder_id:
        folder_clause = "AND f.folder_id=?"
        params.append(folder_id)
    if category:
        if category not in {"Document", "Code", "Spreadsheet", "Image", "Archive"}:
            raise ValueError("Unsupported file category")
        folder_clause += " AND f.category=?"
        params.append(category)
    order_clause = {
        "relevance": "rank, f.modified_at DESC",
        "recent": "f.modified_at DESC, rank",
        "name": "f.name COLLATE NOCASE ASC, rank",
    }.get(sort)
    if order_clause is None:
        raise ValueError("Unsupported sort order")
    params.append(max(1, min(limit, 100)))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT f.id, f.folder_id, folders.name AS folder_name, f.name, f.relative_path, f.extension, "
            "f.category, f.size_bytes, f.modified_at, f.ocr_lines_json, "
            "snippet(files_fts, 2, '', '', ' … ', 18) AS snippet, bm25(files_fts, 4.0, 2.0, 1.0) AS rank "
            "FROM files_fts JOIN files f ON f.id=files_fts.rowid JOIN folders ON folders.id=f.folder_id "
            f"WHERE files_fts MATCH ? {folder_clause} ORDER BY {order_clause} LIMIT ?",
            params,
        ).fetchall()
    return [
        {
            "file_id": row["id"], "folder_id": row["folder_id"], "folder_name": row["folder_name"],
            "name": row["name"], "relative_path": row["relative_path"], "extension": row["extension"],
            "category": row["category"], "size_bytes": row["size_bytes"], "modified_at": row["modified_at"],
            "snippet": row["snippet"] or row["relative_path"],
            "ocr_lines": json.loads(row["ocr_lines_json"]),
        }
        for row in rows
    ]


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
    target = (root / row["relative_path"]).resolve(strict=True)
    target.relative_to(root)
    return target, str(row["extension"]).casefold()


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
