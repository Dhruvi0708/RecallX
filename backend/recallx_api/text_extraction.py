"""Local text extraction used to populate the private RecallX search index."""

from __future__ import annotations

import csv
import io
import functools
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

MAX_TEXT_BYTES = 40 * 1024 * 1024
MAX_EXTRACTED_CHARACTERS = 500_000
MAX_OCR_LINES = 500
MAX_IMAGE_PIXELS = 40_000_000
MAX_ARCHIVE_TEXT_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE_MEMBER_BYTES = 4 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 500
OCR_DPI = 160
TEXT_EXTENSIONS = {
    ".txt", ".md", ".rtf", ".csv", ".json", ".xml", ".html", ".css", ".py",
    ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".log", ".yaml",
    ".yml", ".toml", ".ini", ".sql", ".sh", ".bat", ".ps1", ".ipynb",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
ARCHIVE_TEXT_TYPES = {".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm", ".xhtml", ".opf", ".py", ".js", ".ts", ".css", ".rtf", ".log", ".yaml", ".yml", ".toml", ".ini", ".sql", ".sh", ".bat", ".ps1", ".ipynb"}


def _archive_text(path: Path) -> str:
    """Read bounded text members without extracting archive paths to disk."""
    parts: list[str] = []
    total = 0
    try:
        with zipfile.ZipFile(path) as archive:
            for index, member in enumerate(archive.infolist()):
                if index >= MAX_ARCHIVE_MEMBERS or member.is_dir() or member.flag_bits & 1:
                    continue
                name = member.filename.replace("\\", "/")
                extension = Path(name).suffix.casefold()
                if extension not in ARCHIVE_TEXT_TYPES or member.file_size > MAX_ARCHIVE_MEMBER_BYTES:
                    continue
                if member.file_size and (member.compress_size == 0 or member.file_size / member.compress_size > 100):
                    continue
                if total + member.file_size > MAX_ARCHIVE_TEXT_BYTES:
                    break
                raw = archive.read(member)
                if len(raw) != member.file_size:
                    continue
                value = raw.decode("utf-8-sig", errors="replace")
                if extension in {".html", ".htm", ".xhtml", ".xml", ".opf"}:
                    value = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", value, flags=re.IGNORECASE | re.DOTALL)
                    value = re.sub(r"<[^>]+>", " ", value)
                    value = re.sub(r"&(?:nbsp|#160);", " ", value, flags=re.IGNORECASE)
                parts.append(f"[{name}]\n{value}")
                total += len(raw)
                if sum(map(len, parts)) >= MAX_EXTRACTED_CHARACTERS:
                    break
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return ""
    return "\n\n".join(parts)[:MAX_EXTRACTED_CHARACTERS]


@functools.lru_cache(maxsize=1)
def _ocr_engine():
    from rapidocr import RapidOCR

    return RapidOCR()


def _ocr_image(image, width: int, height: int, page_number: int | None = None) -> tuple[str, list[dict[str, object]]]:
    result = _ocr_engine()(image)
    lines: list[dict[str, object]] = []
    texts = result.txts if result is not None and result.txts is not None else ()
    scores = result.scores if result is not None and result.scores is not None else ()
    boxes = result.boxes if result is not None and result.boxes is not None else ()
    for text, confidence, box in zip(texts, scores, boxes):
        if len(lines) >= MAX_OCR_LINES:
            break
        value = str(text).strip()
        if not value:
            continue
        points = list(box)
        left = max(0.0, min(float(point[0]) for point in points) / width)
        top = max(0.0, min(float(point[1]) for point in points) / height)
        right = min(1.0, max(float(point[0]) for point in points) / width)
        bottom = min(1.0, max(float(point[1]) for point in points) / height)
        line: dict[str, object] = {
            "text": value,
            "confidence": round(float(confidence), 4),
            "box": [round(left, 5), round(top, 5), round(max(0.0, right - left), 5), round(max(0.0, bottom - top), 5)],
        }
        if page_number is not None:
            line["page_number"] = page_number
        lines.append(line)
    return "\n".join(str(line["text"]) for line in lines), lines


def extract_content_details(path: Path) -> tuple[str, list[dict[str, object]], list[str]]:
    """Extract searchable text, OCR lines, and page text while staying local."""
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return "", [], []
    except OSError:
        return "", [], []

    extension = path.suffix.casefold()
    if extension in {".zip", ".epub"}:
        return _archive_text(path), [], []
    if extension in IMAGE_EXTENSIONS:
        import cv2

        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            return "", [], []
        height, width = image.shape[:2]
        if width * height > MAX_IMAGE_PIXELS:
            return "", [], []
        text, lines = _ocr_image(image, width, height)
        return text, lines, []

    if extension == ".pdf":
        import cv2
        import numpy as np
        import pymupdf

        with pymupdf.open(path) as document:
            texts: list[str] = []
            page_texts: list[str] = []
            ocr_lines: list[dict[str, object]] = []
            total = 0
            for page in document:
                page_text = page.get_text().strip()
                if not page_text:
                    if page.rect.width * page.rect.height * (160 / 72) ** 2 > MAX_IMAGE_PIXELS:
                        texts.append("")
                        page_texts.append("")
                        continue
                    pixmap = page.get_pixmap(dpi=OCR_DPI, alpha=False)
                    rgb = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)
                    image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
                    page_text, lines = _ocr_image(image, pixmap.width, pixmap.height, page.number + 1)
                    ocr_lines.extend(lines[: max(0, MAX_OCR_LINES - len(ocr_lines))])
                texts.append(page_text)
                page_texts.append(page_text)
                total += len(page_text)
                if total >= MAX_EXTRACTED_CHARACTERS:
                    break
            return _limit("\n".join(texts)), ocr_lines, page_texts

    return extract_text(path), [], []


def extract_content(path: Path) -> tuple[str, list[dict[str, object]]]:
    """Backward-compatible text and OCR extraction interface."""
    text, lines, _ = extract_content_details(path)
    return text, lines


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
    if extension in {".zip", ".epub"}:
        return _archive_text(path)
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
