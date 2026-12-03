import zipfile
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


def test_reads_epub_and_zip_text_without_extracting_archive_paths(tmp_path) -> None:
    for extension in ("zip", "epub"):
        path = tmp_path / f"book.{extension}"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("OEBPS/chapter1.xhtml", "<html><body>Remembered chapter passage</body></html>")
            archive.writestr("../../outside.txt", "Archive member remains in memory")

        text = extract_text(path)

        assert "Remembered chapter passage" in text
        assert "Archive member remains in memory" in text
        assert not (tmp_path.parent / "outside.txt").exists()


def test_skips_high_compression_ratio_archive_member(tmp_path) -> None:
    path = tmp_path / "compressed.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("notes.txt", "a" * (1024 * 1024))

    assert extract_text(path) == ""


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
