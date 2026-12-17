from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .config import DOCUMENTS
from .database import connect, get, new_id, now


SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".markdown", ".html", ".htm"}


@dataclass
class Block:
    text: str
    page: int | None = None
    section: str | None = None


HEADING = re.compile(r"^(#{1,4})\s+(.+)$")


def markdown_blocks(text: str) -> list[Block]:
    """Split Markdown into blank-line paragraphs, carrying the last heading as section."""
    blocks: list[Block] = []
    section: str | None = None
    paragraph: list[str] = []

    def flush() -> None:
        if paragraph:
            blocks.append(Block(" ".join(paragraph), section=section))
            paragraph.clear()

    for line in text.splitlines():
        stripped = line.strip()
        heading = HEADING.match(stripped)
        if heading:
            flush()
            section = heading.group(2).strip()
        elif not stripped:
            flush()
        else:
            paragraph.append(stripped)
    flush()
    return blocks


def html_blocks(raw: str) -> list[Block]:
    """Keep heading structure: h1-h4 set the section, p and li become passages."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    blocks: list[Block] = []
    section: str | None = None
    for element in soup.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        if element.name == "p" and element.find(["p", "li"]):
            continue
        text = re.sub(r"\s+", " ", element.get_text(" ")).strip()
        if not text:
            continue
        if element.name.startswith("h"):
            section = text
        else:
            blocks.append(Block(text, section=section))
    return blocks


def extract(path: Path) -> list[Block]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace")
        return [Block(text)] if text.strip() else []
    if suffix in {".md", ".markdown"}:
        return markdown_blocks(path.read_text(encoding="utf-8", errors="replace"))
    if suffix in {".html", ".htm"}:
        return html_blocks(path.read_text(encoding="utf-8", errors="replace"))
    if suffix == ".pdf":
        import fitz

        with fitz.open(path) as document:
            return [Block(page.get_text("text"), number) for number, page in enumerate(document, 1) if page.get_text("text").strip()]
    if suffix == ".docx":
        from docx import Document

        return docx_blocks(Document(path))
    raise ValueError("Supported formats: PDF, DOCX, TXT, Markdown, HTML")


def docx_blocks(document) -> list[Block]:
    """Walk the DOCX body in order so heading sections survive and tables are kept."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[Block] = []
    section: str | None = None
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = Paragraph(child, document)
            text = paragraph.text.strip()
            if not text:
                continue
            if paragraph.style is not None and paragraph.style.name.lower().startswith("heading"):
                section = text
            else:
                blocks.append(Block(text, section=section))
        elif tag == "tbl":
            for row in Table(child, document).rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    blocks.append(Block(" | ".join(cells), section=section))
    return blocks


def chunk(blocks: list[Block], size: int = 1000, overlap: int = 160) -> list[Block]:
    output: list[Block] = []
    for block in blocks:
        text = re.sub(r"\s+", " ", block.text).strip()
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start, end)
                if boundary > start + size // 2:
                    end = boundary
            value = text[start:end].strip()
            if value:
                output.append(Block(value, block.page, block.section))
            if end >= len(text):
                break
            start = max(start + 1, end - overlap)
    return output


def save_document(source_id: str, filename: str, content: bytes, title: str | None = None, translated: bool = False) -> dict:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError("Unsupported document format")
    if not content:
        raise ValueError("The uploaded document is empty")
    if len(content) > 25 * 1024 * 1024:
        raise ValueError("The maximum upload size is 25 MB")
    source = get("SELECT * FROM sources WHERE source_id=?", (source_id,))
    if not source:
        raise ValueError("Register the source before uploading a document")
    file_hash = hashlib.sha256(content).hexdigest()
    duplicate = get("SELECT document_id FROM documents WHERE source_id=? AND file_hash=?", (source_id, file_hash))
    if duplicate:
        raise ValueError(
            f"This file is already indexed for the selected source as {duplicate['document_id']}. "
            "Remove that document first if you intend to re-ingest it.")
    document_id = new_id("DOC")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
    path = DOCUMENTS / f"{document_id}_{safe}"
    path.write_bytes(content)
    try:
        passages = chunk(extract(path))
        if not passages:
            raise ValueError("No extractable text found")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    timestamp = now()
    with connect() as db:
        db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?,?)", (document_id, source_id, title or Path(filename).stem, filename, str(path), suffix, file_hash, "1", "ok", "Layout may be incomplete; inspect extracted passages." if suffix in {".pdf", ".docx", ".html", ".htm"} else None, timestamp))
        for ordinal, passage in enumerate(passages, 1):
            db.execute("INSERT INTO passages VALUES (?,?,?,?,?,?,?,?,?)", (new_id("PAS"), document_id, ordinal, passage.text, passage.page, passage.section, hashlib.sha256(passage.text.encode()).hexdigest(), int(translated), int(source["sensitive"])))
    return get("SELECT * FROM documents WHERE document_id=?", (document_id,)) or {}
