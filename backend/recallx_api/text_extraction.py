"""Local text extraction used to populate the private RecallX search index."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

MAX_TEXT_BYTES = 40 * 1024 * 1024
MAX_EXTRACTED_CHARACTERS = 500_000
TEXT_EXTENSIONS = {
    ".txt", ".md", ".rtf", ".csv", ".json", ".xml", ".html", ".css", ".py",
    ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp",
}


def _limit(text: str) -> str:
    return text[:MAX_EXTRACTED_CHARACTERS]


def extract_text(path: Path) -> str:
    """Extract searchable text without executing or modifying the source file."""
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return ""
    except OSError:
        return ""

    extension = path.suffix.casefold()
    if extension in TEXT_EXTENSIONS:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        if extension == ".csv":
            try:
                text = "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text)))
            except csv.Error:
                pass
        if extension == ".rtf":
            text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
            text = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", " ", text)
        return _limit(text)

    if extension == ".pdf":
        try:
            import pymupdf
        except ImportError:
            return ""
        with pymupdf.open(path) as document:
            parts = []
            size = 0
            for page in document:
                part = page.get_text()
                parts.append(part)
                size += len(part)
                if size >= MAX_EXTRACTED_CHARACTERS:
                    break
            return _limit("\n".join(parts))

    if extension in {".docx", ".pptx", ".xlsx"}:
        try:
            with zipfile.ZipFile(path) as archive:
                names = [name for name in archive.namelist() if name == "word/document.xml"]
                if extension == ".pptx":
                    names = sorted(name for name in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name))
                elif extension == ".xlsx":
                    names = sorted(name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name))
                    shared_strings: list[str] = []
                    if "xl/sharedStrings.xml" in archive.namelist() and archive.getinfo("xl/sharedStrings.xml").file_size <= MAX_TEXT_BYTES:
                        shared_root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                        shared_strings = [
                            "".join(node.text or "" for node in item.iter() if node.tag.endswith("}t"))
                            for item in shared_root
                        ]
                parts: list[str] = []
                size = 0
                for name in names:
                    if archive.getinfo(name).file_size > MAX_TEXT_BYTES:
                        continue
                    xml_bytes = archive.read(name)
                    root = ElementTree.fromstring(xml_bytes)
                    if extension == ".xlsx":
                        values = []
                        for cell in root.iter():
                            if not cell.tag.endswith("}c"):
                                continue
                            kind = cell.attrib.get("t")
                            value_node = next((node for node in cell if node.tag.endswith("}v")), None)
                            inline_node = next((node for node in cell if node.tag.endswith("}is")), None)
                            if kind == "s" and value_node is not None:
                                try:
                                    values.append(shared_strings[int(value_node.text or "")])
                                except (ValueError, IndexError):
                                    continue
                            elif inline_node is not None:
                                values.extend(node.text or "" for node in inline_node.iter() if node.tag.endswith("}t"))
                            elif value_node is not None and kind != "b":
                                values.append(value_node.text or "")
                        text = " ".join(values)
                    else:
                        text = " ".join(node.text or "" for node in root.iter() if node.tag.endswith("}t"))
                    parts.append(text)
                    size += len(text)
                    if size >= MAX_EXTRACTED_CHARACTERS:
                        break
                return _limit("\n".join(parts))
        except (OSError, zipfile.BadZipFile, ElementTree.ParseError, KeyError, RuntimeError):
            return ""

    return ""


def extract_text_with_errors(path: Path) -> tuple[str, bool]:
    """Return extracted text and whether the file parser failed."""
    try:
        return extract_text(path), False
    except Exception:
        return "", True
