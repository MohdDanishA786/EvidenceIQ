"""Parse bytes without executing document content or writing user filenames."""
import csv
import hashlib
import io
import re
import zipfile
from pathlib import PurePath

from ..config import settings
from ..schemas import Document, Evidence


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:24]


def safe_name(name: str) -> str:
    name = name.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w. -]", "_", name).strip(" .")
    if not name:
        raise ValueError("Invalid filename")
    return name[:180]


def ingest(name: str, data: bytes) -> Document:
    name = safe_name(name)
    ext = PurePath(name).suffix.lower().lstrip(".")
    if ext not in {"pdf", "csv", "xlsx", "txt"}:
        raise ValueError("Unsupported file type")
    if len(data) > settings.max_bytes:
        raise ValueError("File exceeds size limit")
    if not data:
        raise ValueError("Empty document")
    doc_id = digest(data)
    items = []
    ocr = False

    def add(text, **location):
        if not text.strip():
            return
        eid = digest(repr((doc_id, location, len(items), text)).encode())
        items.append(Evidence(doc_id, eid, name, ext, text, **location))

    try:
        if ext == "pdf":
            import pymupdf
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                for i, page in enumerate(pdf, 1):
                    text = page.get_text()
                    if not text.strip():
                        ocr = True
                    add(text, page=i)
        elif ext == "xlsx":
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 10000 or sum(e.file_size for e in entries) > settings.max_bytes * 10:
                    raise ValueError("Spreadsheet expansion exceeds limit")
            from openpyxl import load_workbook
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            try:
                for sheet in book:
                    header = None
                    for i, row in enumerate(sheet.iter_rows(values_only=True), 1):
                        if any(v is not None for v in row):
                            text = " | ".join("" if v is None else str(v) for v in row)
                            add(text, sheet=sheet.title, row=i, context=header)
                            if header is None:
                                header = text
            finally:
                book.close()
        elif ext == "csv":
            reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""))
            previous = 0
            header = None
            for i, row in enumerate(reader, 1):
                start = previous + 1
                previous = reader.line_num
                text = " | ".join(row)
                add(text, row=i, line=start, context=header)
                if header is None and text.strip():
                    header = text
        else:
            for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
                add(line, line=i)
    except Exception as exc:
        raise ValueError("Corrupted or unreadable document") from exc
    if not items and not ocr:
        raise ValueError("Empty document")
    return Document(doc_id, name, ext, items, ocr)
