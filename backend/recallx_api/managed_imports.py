"""Bounded parsers and inert Markdown materialization for explicit imports."""
from __future__ import annotations

from email import policy
from email.parser import BytesParser
import hashlib
import html
from html.parser import HTMLParser
import json
import mailbox
from pathlib import Path
import re
from typing import Any

from recallx_api.text_extraction import _BookmarkParser, email_message_record

MAX_SOURCE_BYTES = 40 * 1024 * 1024
MAX_RECORDS = 5000
MAX_EMAIL_MESSAGES = 500
MAX_PREVIEW = 50
MAX_IMPORTED_TEXT = 4_000_000


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="replace")).hexdigest()


def _safe_name(value: str) -> str:
    value = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", value).strip(" .")
    return (value or "Imported record")[:48]


def _bookmark_records(raw: bytes) -> list[dict[str, Any]]:
    parser = _BookmarkParser()
    parser.feed(raw.decode("utf-8-sig", errors="replace")[:MAX_SOURCE_BYTES])
    return [{"kind": "bookmark", **{key: str(value)[:limit] for key, value, limit in (
                ("title", item.get("title", ""), 2048), ("url", item.get("url", ""), 4096),
                ("folder", item.get("folder", ""), 1024), ("added_at", item.get("added_at", ""), 64),
                ("modified_at", item.get("modified_at", ""), 64))},
             "record_hash": _digest(json.dumps([item.get("url", "").strip(), item.get("title", "").strip(), item.get("folder", "").strip()], ensure_ascii=False))}
            for item in parser.records[:MAX_RECORDS] if item.get("url")]


def _message_records(path: Path) -> list[dict[str, Any]]:
    store = mailbox.mbox(path) if path.suffix.casefold() == ".mbox" else None
    messages = store if store is not None else [BytesParser(policy=policy.default).parsebytes(path.read_bytes())]
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        total_chars = 0
        for message in messages:
            if len(records) >= MAX_EMAIL_MESSAGES or total_chars >= MAX_IMPORTED_TEXT:
                break
            item = email_message_record(message)
            item["subject"] = str(item["subject"])[:2048]
            item["sender"] = str(item["sender"])[:2048]
            item["date"] = str(item["date"])[:256]
            item["content"] = str(item["content"])[:12000]
            total_chars += len(str(item["content"]))
            message_id = str(message.get("message-id", "")).strip().casefold()
            identity = _digest(message_id or json.dumps([item["subject"], item["sender"], item["date"], item["content"]], ensure_ascii=False))
            if identity in seen:
                continue
            seen.add(identity)
            records.append({"kind": "email", **item, "record_hash": identity})
    finally:
        if store is not None:
            store.close()
    return records


def parse_source(path_value: str, kind: str) -> dict[str, Any]:
    path = Path(path_value).expanduser().resolve(strict=True)
    allowed = {"bookmarks": {".html", ".htm"}, "email": {".eml", ".mbox"}}
    if kind not in allowed or path.suffix.casefold() not in allowed[kind]:
        raise ValueError("Choose a supported bookmark export, EML message, or MBOX mailbox.")
    if not path.is_file():
        raise ValueError("The selected import source is not a file.")
    size = path.stat().st_size
    if size > MAX_SOURCE_BYTES:
        raise ValueError("Import sources must be 40 MB or smaller.")
    raw = path.read_bytes()
    records = _bookmark_records(raw) if kind == "bookmarks" else _message_records(path)
    return {"kind": kind, "source_name": path.name, "source_path": str(path),
            "source_hash": hashlib.sha256(raw).hexdigest(), "source_size": size,
            "records": records, "record_count": len(records)}


def render_record(record: dict[str, Any]) -> str:
    """Create searchable plain text only; never render imported HTML or execute attachments."""
    if record["kind"] == "bookmark":
        fields = [("Title", record.get("title")), ("URL", record.get("url")),
                  ("Folder", record.get("folder")), ("Added", record.get("added_at")),
                  ("Modified", record.get("modified_at"))]
    else:
        fields = [("Subject", record.get("subject")), ("From", record.get("sender")),
                  ("Date", record.get("date")), ("Content", record.get("content")),
                  ("Safe text attachments", ", ".join(record.get("attachment_names", [])))]
    return "\n".join(f"{key}: {html.escape(str(value), quote=False)}" for key, value in fields if value)


def materialize_records(root: Path, records: list[dict[str, Any]]) -> int:
    root.mkdir(parents=True, exist_ok=True)
    count = 0
    for index, record in enumerate(records[:MAX_RECORDS], 1):
        hierarchy = [_safe_name(part) for part in str(record.get("folder", "Imported")).split("/") if part.strip() and part.strip() not in {".", ".."}] if record["kind"] == "bookmark" else ["Messages"]
        target_dir = root.joinpath(*hierarchy)
        target_dir.mkdir(parents=True, exist_ok=True)
        heading = record.get("title") or record.get("subject") or f"Record {index}"
        # Keep the generated path short on Windows; the full human title stays searchable in the body.
        target = target_dir / f"{index:05d}-{str(record['record_hash'])[:20]}.md"
        target.write_text(f"# {html.escape(str(heading), quote=False)}\n\n{render_record(record)}\n", encoding="utf-8")
        count += 1
    return count
