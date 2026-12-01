import zipfile

import pymupdf

from recallx_api.text_extraction import extract_text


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
