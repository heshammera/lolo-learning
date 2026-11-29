"""Bounded, read-only extraction of source material; never generates lessons."""
import base64
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

MAX_BYTES = 512 * 1024
MAX_TEXT = 80000
MAX_BLOCKS = 250
MAX_PAGES = 25
MAX_EXPANDED_ZIP = 12 * 1024 * 1024

class SourceError(ValueError):
    pass

def extract(kind, raw):
    if kind not in ("pdf", "docx") or not 0 < len(raw) <= MAX_BYTES:
        raise SourceError("INVALID_FILE")
    blocks, warnings = [], set()
    total = 0
    def add(ref, role, text):
        nonlocal total
        if not isinstance(text, str):
            raise SourceError("INVALID_TEXT")
        text = text.replace("\x00", "")
        if len(blocks) >= MAX_BLOCKS or total + len(text) > MAX_TEXT:
            raise SourceError("CONTENT_LIMIT")
        blocks.append({"ref": ref, "kind": role, "text": text})
        total += len(text)
    if kind == "pdf":
        from pypdf import PdfReader
        if not raw.startswith(b"%PDF-"):
            raise SourceError("INVALID_FILE")
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise SourceError("ENCRYPTED_PDF")
        pages = len(reader.pages)
        if not 1 <= pages <= MAX_PAGES:
            raise SourceError("PAGE_LIMIT")
        warnings.add("PDF_LAYOUT_REVIEW")
        for index, page in enumerate(reader.pages, 1):
            contents = page.get_contents()
            if contents is not None and len(contents.get_data()) > 4 * 1024 * 1024:
                raise SourceError("CONTENT_LIMIT")
            text = page.extract_text() or ""
            add("page:"+str(index), "page", text)
            if len(text.strip()) < 20:
                warnings.add("POSSIBLE_SCAN_OR_LOW_TEXT")
        if not any(b["text"].strip() for b in blocks):
            warnings.add("NO_EXTRACTABLE_TEXT")
    else:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            names = [m.filename for m in members]
            if len(members) > 500 or len(names) != len(set(names)) or sum(m.file_size for m in members) > MAX_EXPANDED_ZIP:
                raise SourceError("ARCHIVE_LIMIT")
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise SourceError("INVALID_FILE")
            if any("vbaproject" in n.lower() or n.lower().startswith("word/embeddings/") for n in names):
                raise SourceError("UNSUPPORTED_EMBEDDED_CONTENT")
            if any(n.startswith("word/media/") for n in names):
                warnings.add("IMAGES_NOT_EXTRACTED")
            warnings.add("WORD_LAYOUT_REVIEW")
        document = Document(io.BytesIO(raw))
        for index, part in enumerate(document.iter_inner_content(), 1):
            ref = "block:"+str(index)
            if isinstance(part, Paragraph):
                style = part.style.name if part.style else ""
                add(ref, "heading" if style.startswith("Heading") or style == "Title" else "paragraph", part.text)
            elif isinstance(part, Table):
                warnings.add("TABLE_LAYOUT_REVIEW")
                for row_index, row in enumerate(part.rows, 1):
                    if any(cell.tables for cell in row.cells):
                        warnings.add("NESTED_TABLE_NOT_EXTRACTED")
                    add(ref+"/row:"+str(row_index), "table-row", " | ".join(cell.text for cell in row.cells))
        if not any(b["text"].strip() for b in blocks):
            warnings.add("NO_EXTRACTABLE_TEXT")
    return {"format": kind, "sha256": hashlib.sha256(raw).hexdigest(),
            "blocks": blocks, "warnings": sorted(warnings), "reviewRequired": True}

def inspect_source(kind, encoded):
    if kind not in ("pdf", "docx") or not isinstance(encoded, str) or len(encoded) > ((MAX_BYTES+2)//3)*4:
        raise SourceError("INVALID_FILE")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise SourceError("INVALID_FILE") from None
    if not 0 < len(raw) <= MAX_BYTES:
        raise SourceError("INVALID_FILE")
    # Isolate parsers with CPU/time/address-space limits; do not pass service secrets.
    env = {"PATH": os.defpath, "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": os.pathsep.join(str(Path(p or ".").resolve()) for p in sys.path)}
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), kind],
                                input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=12, env=env, check=False)
        if result.returncode or len(result.stdout) > 600000:
            raise SourceError("PARSER_FAILED")
        payload = json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        if isinstance(exc, SourceError):
            raise
        raise SourceError("PARSER_FAILED") from None
    if "error" in payload:
        raise SourceError(payload["error"])
    return payload

if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    try:
        answer = extract(sys.argv[1], sys.stdin.buffer.read(MAX_BYTES+1))
    except SourceError as exc:
        answer = {"error": str(exc)}
    except Exception:
        answer = {"error": "PARSER_FAILED"}
    sys.stdout.write(json.dumps(answer, ensure_ascii=False))
