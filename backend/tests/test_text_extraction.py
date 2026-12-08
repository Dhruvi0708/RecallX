import zipfile
import mailbox
from email.message import EmailMessage
from types import SimpleNamespace

import numpy as np
import pymupdf
from PIL import Image

from recallx_api import text_extraction
from recallx_api.text_extraction import extract_content, extract_text


def test_extracts_searchable_pdf_text(tmp_path) -> None:
    path = tmp_path / "lecture.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Reliable communication uses acknowledgements.")
    document.save(path)
    document.close()

    assert "Reliable communication" in extract_text(path)


def test_extracts_shared_string_values_from_xlsx(tmp_path) -> None:
    path = tmp_path / "notes.xlsx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Deadlock prevention strategies</t></si></sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>',
        )

    assert "Deadlock prevention strategies" in extract_text(path)


def test_pptx_sections_follow_declared_slide_relationship_order(tmp_path) -> None:
    path = tmp_path / "ordered.pptx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "ppt/presentation.xml",
            '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId id="2" r:id="rId2"/><p:sldId id="1" r:id="rId1"/></p:sldIdLst></p:presentation>',
        )
        archive.writestr(
            "ppt/_rels/presentation.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="slides/slide1.xml"/><Relationship Id="rId2" Target="slides/slide2.xml"/></Relationships>',
        )
        archive.writestr("ppt/slides/slide1.xml", '<sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>Second declared</a:t></sld>')
        archive.writestr("ppt/slides/slide2.xml", '<sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>First declared</a:t></sld>')

    text = extract_text(path)

    assert text.index("First declared") < text.index("Second declared")


def test_reads_epub_and_zip_text_without_extracting_archive_paths(tmp_path) -> None:
    for extension in ("zip", "epub"):
        path = tmp_path / f"book.{extension}"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("OEBPS/chapter1.xhtml", "<html><body>Remembered chapter passage</body></html>")
            archive.writestr("../../outside.txt", "Archive member remains in memory")

        text = extract_text(path)

        assert "Remembered chapter passage" in text
        assert "Archive member remains in memory" not in text
        assert not (tmp_path.parent / "outside.txt").exists()


def test_skips_high_compression_ratio_archive_member(tmp_path) -> None:
    path = tmp_path / "compressed.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("notes.txt", "a" * (1024 * 1024))

    assert extract_text(path) == ""


def test_skips_archive_members_with_traversal_names(tmp_path) -> None:
    path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("../notes.txt", "must not be indexed")
        archive.writestr("safe/notes.txt", "safe searchable note")

    text, _, _ = text_extraction.extract_content_details(path)

    assert "must not be indexed" not in text
    assert "safe searchable note" in text


def test_rejects_xml_entity_expansion_in_office_documents(tmp_path) -> None:
    path = tmp_path / "hostile.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<!DOCTYPE x [<!ENTITY boom "expanded">]><document><p>&boom;</p></document>',
        )

    assert extract_text(path) == ""


def test_mbox_reads_messages_incrementally_and_with_a_message_limit(tmp_path) -> None:
    path = tmp_path / "mail.mbox"
    archive = mailbox.mbox(path)
    try:
        for index in range(510):
            message = EmailMessage()
            message["Subject"] = f"Message {index}"
            message["From"] = "sender@example.test"
            message.set_content(f"unique phrase {index}")
            archive.add(message)
    finally:
        archive.close()

    text, _, _ = text_extraction.extract_content_details(path)

    assert "unique phrase 0" in text
    assert "unique phrase 499" in text
    assert "unique phrase 509" not in text


def test_email_indexes_bounded_plain_text_attachments_but_skips_active_and_archive_files(tmp_path) -> None:
    path = tmp_path / "message.eml"
    message = EmailMessage()
    message["Subject"] = "Project update"
    message["From"] = "sender@example.test"
    message["Date"] = "Tue, 01 Dec 2026 12:00:00 +0000"
    message.set_content("Message body searchable words")
    message.add_attachment(b"attachment-only searchable phrase", maintype="text", subtype="plain", filename="notes.txt")
    message.add_attachment(b"must never be executed", maintype="application", subtype="x-msdownload", filename="danger.exe")
    message.add_attachment(b"nested secret phrase", maintype="application", subtype="zip", filename="archive.zip")
    path.write_bytes(message.as_bytes())

    text, _, _ = text_extraction.extract_content_details(path)

    assert "Subject: Project update" in text
    assert "From: sender@example.test" in text
    assert "Message body searchable words" in text
    assert "attachment-only searchable phrase" in text
    assert "danger.exe" not in text
    assert "must never be executed" not in text
    assert "nested secret phrase" not in text


def test_email_skips_text_attachments_over_per_file_limit(tmp_path) -> None:
    path = tmp_path / "large-attachment.eml"
    message = EmailMessage()
    message.set_content("Small body")
    message.add_attachment(b"x" * (text_extraction.MAX_EMAIL_ATTACHMENT_BYTES + 1), maintype="text", subtype="plain", filename="large.txt")
    path.write_bytes(message.as_bytes())

    text, _, _ = text_extraction.extract_content_details(path)

    assert "Small body" in text
    assert "Text attachment: large.txt" not in text


def test_bookmark_export_preserves_folders_and_available_metadata(tmp_path) -> None:
    path = tmp_path / "bookmarks.html"
    path.write_text('''<!DOCTYPE NETSCAPE-Bookmark-file-1><DL><p><DT><H3>Research</H3><DL><p><DT><A HREF="https://example.test/paper" ADD_DATE="123">Paper notes</A></DL></DL>''', encoding="utf-8")

    text = extract_text(path)

    assert "Research / Paper notes" in text
    assert "https://example.test/paper" in text
    assert "add date: 123" in text


def test_ocr_extracts_image_text_and_normalized_boxes(tmp_path, monkeypatch) -> None:
    path = tmp_path / "screenshot.png"
    Image.new("RGB", (100, 50), "white").save(path)
    output = SimpleNamespace(
        txts=("invoice number",),
        scores=(0.93,),
        boxes=np.array([[[10, 10], [50, 10], [50, 30], [10, 30]]]),
    )
    monkeypatch.setattr(text_extraction, "_ocr_engine", lambda: lambda image: output)

    text, lines = extract_content(path)

    assert text == "invoice number"
    assert lines == [{"text": "invoice number", "confidence": 0.93, "box": [0.1, 0.2, 0.4, 0.4]}]


def test_ocr_indexes_scanned_pdf_pages(tmp_path, monkeypatch) -> None:
    path = tmp_path / "scan.pdf"
    document = pymupdf.open()
    document.new_page(width=320, height=240)
    document.save(path)
    document.close()
    output = SimpleNamespace(
        txts=("semester schedule",),
        scores=(0.88,),
        boxes=np.array([[[20, 25], [120, 25], [120, 45], [20, 45]]]),
    )
    monkeypatch.setattr(text_extraction, "_ocr_engine", lambda: lambda image: output)

    text, lines = extract_content(path)

    assert text == "semester schedule"
    assert lines[0]["page_number"] == 1
    assert lines[0]["confidence"] == 0.88
