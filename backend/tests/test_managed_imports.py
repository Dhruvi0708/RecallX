from email.message import EmailMessage
from pathlib import Path

import pytest

from recallx_api.managed_imports import materialize_records, parse_source
from recallx_api import storage
from recallx_api import main
from fastapi import BackgroundTasks


def test_bookmark_import_preview_and_materialization_preserve_folder_metadata(tmp_path):
    source = tmp_path / "bookmarks.html"
    source.write_text('<!DOCTYPE NETSCAPE-Bookmark-file-1><DL><DT><H3 ADD_DATE="1700">Research</H3><DL><DT><A HREF="https://example.test/a?x=1" ADD_DATE="1701">RecallX Notes</A></DL></DL>', encoding="utf-8")

    preview = parse_source(str(source), "bookmarks")
    assert preview["record_count"] == 1
    record = preview["records"][0]
    assert record["folder"] == "Research"
    assert record["added_at"] == "1701"
    assert record["url"].startswith("https://")

    target = tmp_path / "managed" / "collection"
    assert materialize_records(target, preview["records"]) == 1
    generated = next(target.rglob("*.md"))
    assert "Research" in str(generated)
    assert "RecallX Notes" in generated.read_text(encoding="utf-8")
    assert "https://example.test/a?x=1" in generated.read_text(encoding="utf-8")


def test_email_import_deduplicates_message_ids_and_never_materializes_active_files(tmp_path):
    source = tmp_path / "sample.eml"
    message = EmailMessage()
    message["Subject"] = "Release notes"
    message["From"] = "Vijay <v@example.test>"
    message["Message-ID"] = "<unique@example.test>"
    message.set_content("RecallX search import phrase")
    message.add_attachment(b"searchable attachment phrase", maintype="text", subtype="plain", filename="notes.txt")
    message.add_attachment(b"do not execute", maintype="application", subtype="octet-stream", filename="payload.exe")
    source.write_bytes(message.as_bytes())

    preview = parse_source(str(source), "email")
    assert preview["record_count"] == 1
    record = preview["records"][0]
    assert record["subject"] == "Release notes"
    assert "searchable attachment phrase" in record["content"]
    assert "do not execute" not in record["content"]
    assert record["attachment_names"] == ["notes.txt"]

    root = tmp_path / "email-records"
    materialize_records(root, preview["records"])
    body = next(root.rglob("*.md")).read_text(encoding="utf-8")
    assert "searchable attachment phrase" in body
    assert "payload.exe" not in body


def test_managed_import_item_hashes_are_persisted_and_removed_atomically(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    item = {"id": "a" * 32, "kind": "bookmarks", "source_name": "marks.html", "source_hash": "b" * 64,
            "root_path": str(tmp_path / "managed"), "folder_id": "c" * 32, "scan_id": "d" * 32, "record_count": 1}
    assert storage.create_managed_import(item, ["e" * 64])
    assert not storage.create_managed_import({**item, "id": "f" * 32}, ["e" * 64])
    assert storage.managed_import_item_hashes(["e" * 64, "f" * 64]) == {"e" * 64}
    assert storage.delete_managed_import(item["id"])["source_name"] == "marks.html"
    assert storage.managed_import_item_hashes(["e" * 64]) == set()


def test_bookmark_import_api_indexes_searches_deduplicates_and_removes_collection(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    monkeypatch.setattr(main.watcher, "watch", lambda *_args: None)
    monkeypatch.setattr(main.watcher, "unwatch", lambda *_args: None)
    monkeypatch.setattr(main, "_queue_enabled_model_refresh", lambda: None)
    monkeypatch.setattr(main, "_jobs", {})
    source = tmp_path / "bookmarks.html"
    source.write_text('<DL><DT><H3>Personal research</H3><DL><DT><A HREF="https://example.test/recallx">Quartz memory keeper</A></DL></DL>', encoding="utf-8")

    preview = main.preview_managed_import(main.ImportPreviewRequest(kind="bookmarks", path=str(source)))
    tasks = BackgroundTasks()
    result = main.confirm_managed_import(main.ImportConfirmRequest(preview_id=preview["preview_id"]), tasks)
    tasks.tasks[0].func(*tasks.tasks[0].args, **tasks.tasks[0].kwargs)
    assert main.get_managed_imports()[0]["status"] == "complete"
    assert storage.search_files("Quartz memory keeper")[0]["name"].endswith(".md")

    duplicate = main.preview_managed_import(main.ImportPreviewRequest(kind="bookmarks", path=str(source)))
    duplicate_result = main.confirm_managed_import(main.ImportConfirmRequest(preview_id=duplicate["preview_id"]), BackgroundTasks())
    assert duplicate_result["duplicate"] is True
    assert duplicate["duplicate_source"] is True

    main.remove_managed_import_route(result["import"]["id"])
    assert storage.search_files("Quartz memory keeper") == []
    assert main.get_managed_imports() == []


def test_email_import_indexes_subject_sender_and_safe_attachment_text(tmp_path, monkeypatch):
    monkeypatch.setenv("RECALLX_DATABASE_PATH", str(tmp_path / "recallx.sqlite3"))
    monkeypatch.setattr(main.watcher, "watch", lambda *_args: None)
    monkeypatch.setattr(main.watcher, "unwatch", lambda *_args: None)
    monkeypatch.setattr(main, "_queue_enabled_model_refresh", lambda: None)
    monkeypatch.setattr(main, "_jobs", {})
    source = tmp_path / "one.eml"
    message = EmailMessage()
    message["Subject"] = "Quasar integration review"
    message["From"] = "Rhea <rhea@example.test>"
    message["Message-ID"] = "<review-1@example.test>"
    message.set_content("Please review the attached archive notes.")
    message.add_attachment(b"zircon evidence phrase", maintype="text", subtype="plain", filename="evidence.txt")
    source.write_bytes(message.as_bytes())

    preview = main.preview_managed_import(main.ImportPreviewRequest(kind="email", path=str(source)))
    assert preview["records"][0]["subject"] == "Quasar integration review"
    tasks = BackgroundTasks()
    result = main.confirm_managed_import(main.ImportConfirmRequest(preview_id=preview["preview_id"]), tasks)
    tasks.tasks[0].func(*tasks.tasks[0].args, **tasks.tasks[0].kwargs)
    assert storage.search_files("Quasar integration review")
    assert storage.search_files("zircon evidence phrase")
    main.remove_managed_import_route(result["import"]["id"])
    assert storage.search_files("zircon evidence phrase") == []
