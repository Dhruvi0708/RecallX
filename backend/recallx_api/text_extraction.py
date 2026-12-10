"""Local text extraction used to populate the private RecallX search index."""

from __future__ import annotations

import csv
import mailbox
import io
import functools
import html
import posixpath
import re
import threading
import zipfile
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

MAX_TEXT_BYTES = 40 * 1024 * 1024
MAX_EXTRACTED_CHARACTERS = 500_000
MAX_OCR_LINES = 500
MAX_IMAGE_PIXELS = 40_000_000
MAX_ARCHIVE_TEXT_BYTES = 20 * 1024 * 1024
MAX_ARCHIVE_MEMBER_BYTES = 4 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 500
MAX_ARCHIVE_TOTAL_UNPACKED_BYTES = 64 * 1024 * 1024
MAX_EMAIL_ATTACHMENT_BYTES = 1 * 1024 * 1024
MAX_EMAIL_ATTACHMENT_TOTAL_BYTES = 4 * 1024 * 1024
SAFE_TEXT_ATTACHMENT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm", ".log", ".yaml", ".yml", ".ini", ".toml"}
OCR_DPI = 160
TEXT_EXTENSIONS = {
    ".txt", ".md", ".rtf", ".csv", ".json", ".xml", ".html", ".css", ".py", ".eml", ".mbox",
    ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".log", ".yaml",
    ".yml", ".toml", ".ini", ".sql", ".sh", ".bat", ".ps1", ".ipynb",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".avi"}
MAX_VIDEO_BYTES = 2 * 1024 * 1024 * 1024
ARCHIVE_TEXT_TYPES = {".txt", ".md", ".csv", ".json", ".xml", ".html", ".htm", ".xhtml", ".opf", ".py", ".js", ".ts", ".css", ".rtf", ".log", ".yaml", ".yml", ".toml", ".ini", ".sql", ".sh", ".bat", ".ps1", ".ipynb"}


def _parse_safe_xml(raw: bytes):
    if re.search(br"<!\s*(DOCTYPE|ENTITY)\b", raw, flags=re.IGNORECASE):
        raise ValueError("DTD and entity declarations are not supported")
    return ElementTree.fromstring(raw)


def _office_related_parts(archive: zipfile.ZipFile, owner: str, relationship_file: str, item_tag: str, allowed_prefix: str) -> list[str]:
    """Resolve Office relationship order without trusting package paths."""
    try:
        owner_info = archive.getinfo(owner)
        rel_info = archive.getinfo(relationship_file)
        if max(owner_info.file_size, rel_info.file_size) > MAX_TEXT_BYTES:
            return []
        owner_root = _parse_safe_xml(archive.read(owner))
        rel_root = _parse_safe_xml(archive.read(relationship_file))
        relationships = {
            item.attrib.get("Id", ""): item.attrib.get("Target", "")
            for item in rel_root
            if item.attrib.get("Id") and item.attrib.get("Target") and item.attrib.get("TargetMode") != "External"
        }
        ordered: list[str] = []
        relationship_id = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        for item in owner_root.iter():
            if not item.tag.endswith(f"}}{item_tag}"):
                continue
            target = relationships.get(item.attrib.get(relationship_id, ""))
            if not target:
                continue
            package_path = posixpath.normpath(target.lstrip("/")) if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(owner), target))
            if package_path.startswith(allowed_prefix) and package_path not in ordered:
                ordered.append(package_path)
        return ordered
    except (KeyError, OSError, ValueError, zipfile.BadZipFile, ElementTree.ParseError, RuntimeError):
        return []


def _archive_text(path: Path) -> str:
    """Read bounded text members without extracting archive paths to disk."""
    parts: list[str] = []
    total = 0
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if len(members) > MAX_ARCHIVE_MEMBERS:
                members = members[:MAX_ARCHIVE_MEMBERS]
            for member in members:
                if member.is_dir() or member.flag_bits & 1:
                    continue
                name = member.filename.replace("\\", "/")
                if name.startswith("/") or any(part in {"", ".", ".."} for part in name.split("/")):
                    continue
                extension = Path(name).suffix.casefold()
                if extension not in ARCHIVE_TEXT_TYPES or member.file_size > MAX_ARCHIVE_MEMBER_BYTES:
                    continue
                if member.file_size and (member.compress_size == 0 or member.file_size / member.compress_size > 100):
                    continue
                if total + member.file_size > MAX_ARCHIVE_TEXT_BYTES:
                    break
                with archive.open(member) as source:
                    raw = source.read(MAX_ARCHIVE_MEMBER_BYTES + 1)
                if len(raw) > MAX_ARCHIVE_MEMBER_BYTES:
                    continue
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


class _BookmarkParser(HTMLParser):
    """Extract readable labels and destinations from exported bookmark HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self._href = ""
        self._attributes: dict[str, str] = {}
        self._label: list[str] = []
        self._folder_stack: list[str] = []
        self._pending_folder: str | None = None
        self._heading: list[str] = []
        self._in_heading = False
        self._dl_depth = 0
        self.records: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.casefold()
        values = {key.casefold(): value or "" for key, value in attrs}
        if lowered == "h3":
            self._heading = []
            self._in_heading = True
        elif lowered == "dl":
            self._dl_depth += 1
            if self._pending_folder:
                self._folder_stack.append(self._pending_folder)
                self._pending_folder = None
        elif lowered == "a":
            self._href = values.get("href", "")
            self._attributes = {key: values[key] for key in ("add_date", "last_modified", "icon") if values.get(key)}
            self._label = []

    def handle_data(self, data: str) -> None:
        if self._in_heading:
            self._heading.append(data.strip())
        if self._href:
            self._label.append(data.strip())

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.casefold()
        if lowered == "h3" and self._in_heading:
            self._pending_folder = " ".join(part for part in self._heading if part).strip() or None
            self._in_heading = False
        elif lowered == "dl" and self._dl_depth:
            self._dl_depth -= 1
            if self._folder_stack:
                self._folder_stack.pop()
        elif lowered == "a" and self._href:
            label = " ".join(part for part in self._label if part)
            destination = html.unescape(self._href)
            metadata = [f"{key.replace('_', ' ')}: {value}" for key, value in self._attributes.items()]
            prefix = " / ".join(self._folder_stack)
            title = f"{prefix} / {label}" if prefix and label else label or prefix
            if len(self.records) < 5000:
                self.records.append({"title": label[:2048], "url": destination[:4096], "folder": prefix[:1024],
                                     "added_at": self._attributes.get("add_date", "")[:64],
                                     "modified_at": self._attributes.get("last_modified", "")[:64]})
                value = f"{title} — {destination}" if title else destination
                if metadata:
                    value += " (" + "; ".join(metadata) + ")"
                if len(self.links) < 5000:
                    self.links.append(value[:4096])
            self._href = ""
            self._attributes = {}


def email_message_record(message) -> dict[str, object]:
    """Extract bounded, inert email text and safe text attachments in memory."""
    bodies: list[str] = []
    attachment_names: list[str] = []
    attachment_bytes = 0
    for part in message.walk() if message.is_multipart() else [message]:
        if part.get_content_disposition() == "attachment":
            filename = Path(part.get_filename() or "").name
            extension = Path(filename).suffix.casefold()
            raw_attachment = part.get_payload(decode=True) or b""
            if extension not in SAFE_TEXT_ATTACHMENT_EXTENSIONS or not raw_attachment or len(raw_attachment) > MAX_EMAIL_ATTACHMENT_BYTES or attachment_bytes + len(raw_attachment) > MAX_EMAIL_ATTACHMENT_TOTAL_BYTES:
                continue
            attachment_bytes += len(raw_attachment)
            attachment_names.append(filename)
            try:
                attachment_text = raw_attachment.decode(part.get_content_charset() or "utf-8", errors="replace")
            except LookupError:
                attachment_text = raw_attachment.decode("utf-8", errors="replace")
            if extension in {".html", ".htm", ".xml"}:
                attachment_text = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>|<[^>]+>", " ", attachment_text, flags=re.IGNORECASE | re.DOTALL)
            bodies.append(f"[Text attachment: {filename}]\n{_limit(attachment_text)}")
            continue
        if part.get_content_maintype() != "text":
            continue
        try:
            value = part.get_content() if hasattr(part, "get_content") else part.get_payload(decode=True)
            if isinstance(value, bytes):
                value = value.decode(part.get_content_charset() or "utf-8", errors="replace")
        except (LookupError, UnicodeDecodeError):
            continue
        if part.get_content_subtype() == "html":
            value = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>|<[^>]+>", " ", str(value), flags=re.IGNORECASE | re.DOTALL)
        bodies.append(str(value))
    return {"subject": str(message.get("subject", "")), "sender": str(message.get("from", "")),
            "date": str(message.get("date", "")), "content": _limit("\n".join(bodies)),
            "attachment_names": attachment_names}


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


def extract_content_details(path: Path, cancel: threading.Event | None = None) -> tuple[str, list[dict[str, object]], list[str]]:
    """Extract searchable text, OCR lines, and page text while staying local."""
    extension = path.suffix.casefold()
    try:
        if path.stat().st_size > (MAX_VIDEO_BYTES if extension in VIDEO_EXTENSIONS else MAX_TEXT_BYTES):
            return "", [], []
    except OSError:
        return "", [], []

    if extension in VIDEO_EXTENSIONS:
        import cv2

        capture = cv2.VideoCapture(str(path))
        if not capture.isOpened():
            capture.release()
            return "", [], []
        try:
            fps = float(capture.get(cv2.CAP_PROP_FPS))
            frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = frame_count / fps if fps > 0 else 0
            timestamps = list(range(0, max(1, int(duration)), 10))[:24]
            pages: list[str] = []
            lines: list[dict[str, object]] = []
            for seconds in timestamps:
                capture.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
                ok, frame = capture.read()
                if not ok or frame is None:
                    continue
                height, width = frame.shape[:2]
                if width * height > MAX_IMAGE_PIXELS:
                    scale = (MAX_IMAGE_PIXELS / (width * height)) ** 0.5
                    frame = cv2.resize(frame, (max(1, int(width * scale)), max(1, int(height * scale))), interpolation=cv2.INTER_AREA)
                    height, width = frame.shape[:2]
                text, frame_lines = _ocr_image(frame, width, height)
                if text:
                    stamp = f"{seconds // 60:02d}:{seconds % 60:02d}"
                    pages.append(f"[Frame at {stamp}]\n{text}")
                    for line in frame_lines:
                        line["timestamp"] = stamp
                    lines.extend(frame_lines[: max(0, MAX_OCR_LINES - len(lines))])
            return _limit("\n\n".join(pages)), lines, pages
        finally:
            capture.release()

    if extension in {".doc", ".ppt", ".xls"}:
        from recallx_api.legacy_office import extract_legacy_office

        text, _reason = extract_legacy_office(path, cancel)
        return _limit(text), [], []

    if extension in {".eml", ".mbox"}:
        try:
            message_store = mailbox.mbox(path) if extension == ".mbox" else None
            messages = [BytesParser(policy=policy.default).parsebytes(path.read_bytes())] if extension == ".eml" else message_store
            parts: list[str] = []
            try:
                for message_index, message in enumerate(messages or []):
                    if message_index >= 500:
                        break
                    record = email_message_record(message)
                    headers = [f"Subject: {record['subject']}", f"From: {record['sender']}", f"Date: {record['date']}"]
                    message_text = "\n".join([*headers, str(record["content"])])
                    remaining = MAX_EXTRACTED_CHARACTERS - sum(map(len, parts))
                    if remaining <= 0:
                        break
                    parts.append(message_text[:remaining])
            finally:
                if message_store is not None:
                    message_store.close()
            return _limit("\n\n".join(parts)), [], []
        except (OSError, ValueError, mailbox.Error):
            return "", [], []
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

    if extension in {".docx", ".pptx", ".xlsx"}:
        text = extract_text(path)
        if extension in {".pptx", ".xlsx"}:
            pages = _office_sections(path)
            return text, [], pages
        return text, [], []

    if extension == ".csv":
        try:
            raw = path.read_bytes().decode("utf-8-sig", errors="replace")
            rows = list(csv.reader(io.StringIO(raw)))
            text = _limit("\n".join("\t".join(row) for row in rows))
            return text, [], []
        except (OSError, csv.Error):
            return "", [], []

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
    if extension in {".doc", ".ppt", ".xls"}:
        from recallx_api.legacy_office import extract_legacy_office

        text, _reason = extract_legacy_office(path)
        return _limit(text)
    if extension in {".zip", ".epub"}:
        return _archive_text(path)
    if extension in TEXT_EXTENSIONS:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig", errors="replace")
        if extension == ".html":
            parser = _BookmarkParser()
            try:
                parser.feed(text)
                links = "\n".join(dict.fromkeys(parser.links))
                text = links or re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>|<[^>]+>", " ", text, flags=re.IGNORECASE | re.DOTALL)
            except Exception:
                text = re.sub(r"<[^>]+>", " ", text)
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
        sections = _office_sections(path)
        if extension == ".pptx":
            return "\n".join(f"[Slide {index}]\n{section}" for index, section in enumerate(sections, 1))
        if extension == ".xlsx":
            return "\n".join(f"[Sheet {index}]\n{section}" for index, section in enumerate(sections, 1))
        return "\n".join(sections)

    return ""


def _office_sections(path: Path) -> list[str]:
    """Extract bounded text sections from Word, PowerPoint slides, or workbook sheets."""
    extension = path.suffix.casefold()
    if extension not in {".docx", ".pptx", ".xlsx"}:
        return []
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if len(members) > MAX_ARCHIVE_MEMBERS:
                return []
            total_unpacked = sum(member.file_size for member in members)
            if total_unpacked > MAX_ARCHIVE_TOTAL_UNPACKED_BYTES:
                return []
            names = [name for name in archive.namelist() if name == "word/document.xml"]
            if extension == ".pptx":
                names = _office_related_parts(archive, "ppt/presentation.xml", "ppt/_rels/presentation.xml.rels", "sldId", "ppt/slides/")
                if not names:
                    names = sorted(
                        (name for name in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)),
                        key=lambda name: int(re.search(r"slide(\d+)", name).group(1)),
                    )
            elif extension == ".xlsx":
                names = _office_related_parts(archive, "xl/workbook.xml", "xl/_rels/workbook.xml.rels", "sheet", "xl/worksheets/")
                if not names:
                    names = sorted(
                        (name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)),
                        key=lambda name: int(re.search(r"sheet(\d+)", name).group(1)),
                    )
                shared_strings: list[str] = []
                if "xl/sharedStrings.xml" in archive.namelist() and archive.getinfo("xl/sharedStrings.xml").file_size <= MAX_TEXT_BYTES:
                    shared_root = _parse_safe_xml(archive.read("xl/sharedStrings.xml"))
                    shared_strings = ["".join(node.text or "" for node in item.iter() if node.tag.endswith("}t")) for item in shared_root]
            parts: list[str] = []
            size = 0
            for section_index, name in enumerate(names[:300], 1):
                info = archive.getinfo(name)
                if info.file_size > MAX_TEXT_BYTES or (info.file_size and (info.compress_size == 0 or info.file_size / info.compress_size > 100)):
                    continue
                xml_data = archive.read(name)
                root = _parse_safe_xml(xml_data)
                if extension == ".xlsx":
                    sheet_rows = []
                    for row in (node for node in root.iter() if node.tag.endswith("}row")):
                        cells: dict[int, str] = {}
                        for cell in (node for node in row if node.tag.endswith("}c")):
                            address = re.match(r"[A-Z]+", cell.attrib.get("r", ""))
                            column = 0
                            if address:
                                for char in address.group(0):
                                    column = column * 26 + ord(char) - ord("A") + 1
                            kind = cell.attrib.get("t")
                            value_node = next((node for node in cell if node.tag.endswith("}v")), None)
                            inline_node = next((node for node in cell if node.tag.endswith("}is")), None)
                            value = ""
                            if kind == "s" and value_node is not None:
                                try:
                                    value = shared_strings[int(value_node.text or "")]
                                except (ValueError, IndexError):
                                    pass
                            elif inline_node is not None:
                                value = "".join(node.text or "" for node in inline_node.iter() if node.tag.endswith("}t"))
                            elif value_node is not None and kind != "b":
                                value = value_node.text or ""
                            cells[column or len(cells) + 1] = value
                        if cells:
                            sheet_rows.append("\t".join(cells.get(index, "") for index in range(1, min(max(cells), 256) + 1)))
                    section_text = "\n".join(sheet_rows)
                else:
                    section_text = " ".join(node.text or "" for node in root.iter() if node.tag.endswith("}t"))
                parts.append(section_text)
                size += len(section_text)
                if size >= MAX_EXTRACTED_CHARACTERS:
                    break
            return parts
    except (OSError, ValueError, zipfile.BadZipFile, ElementTree.ParseError, KeyError, RuntimeError):
        return []


def extract_text_with_errors(path: Path) -> tuple[str, bool]:
    """Return extracted text and whether the file parser failed."""
    try:
        return extract_text(path), False
    except Exception:
        return "", True
