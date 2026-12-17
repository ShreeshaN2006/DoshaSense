"""Bundled demonstration documents for a live ingestion walkthrough.

The pack lives in sample_documents/demo_pack and contains one file per supported
format. Every file is synthetic Ayurvedic demonstration material. Ingesting the
pack is idempotent: a file whose name and SHA-256 are already indexed is
skipped, so the button can be pressed more than once during a presentation.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from .config import DOCUMENTS, ROOT
from .database import connect, get, init_db, new_id, now, query
from .ingestion import save_document

PACK_DIR = ROOT / "sample_documents" / "demo_pack"
PUBLISHER = "DoshaSense demonstration pack"

PACK: tuple[dict, ...] = (
    {
        "file": "01_prakriti_assessment_report.md",
        "title": "Prakriti Assessment Report",
        "source": "Demo · Prakriti assessment",
        "source_type": "assessment",
        "region": "India",
        "language": "English",
        "sensitive": True,
        "note": "Synthetic assessment record; no real patient and no confirmed constitution.",
    },
    {
        "file": "02_lipid_panel_lab_report.html",
        "title": "Lipid Panel Laboratory Report",
        "source": "Demo · Lipid panel report",
        "source_type": "lab_report",
        "region": "India",
        "language": "English",
        "sensitive": True,
        "note": "Synthetic laboratory report; values are fabricated and deliberately incomplete.",
    },
    {
        "file": "03_physician_consultation_note.txt",
        "title": "Physician Consultation Note",
        "source": "Demo · Consultation note",
        "source_type": "clinical_note",
        "region": "India",
        "language": "English",
        "sensitive": True,
        "note": "Synthetic consultation note; no diagnosis or treatment advice.",
    },
    {
        "file": "04_prescription_reconciliation.docx",
        "title": "Prescription Reconciliation Sheet",
        "source": "Demo · Prescription reconciliation",
        "source_type": "prescription",
        "region": "India",
        "language": "English",
        "sensitive": True,
        "note": "Synthetic prescription sheet; dose and follow-up are deliberately incomplete.",
    },
    {
        "file": "05_reference_range_excerpt.pdf",
        "title": "Clinical Reference Range Excerpt",
        "source": "Demo · Reference range excerpt",
        "source_type": "reference_text",
        "region": "India",
        "language": "English",
        "sensitive": False,
        "note": "Synthetic three-page reference excerpt; page numbers preserved per passage.",
    },
)


def _ensure_source(entry: dict) -> str:
    existing = get("SELECT source_id FROM sources WHERE name=? AND publisher=?", (entry["source"], PUBLISHER))
    if existing:
        return existing["source_id"]
    source_id = new_id("SRC")
    with connect() as db:
        db.execute(
            "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (source_id, entry["source"], PUBLISHER, entry["source_type"], None, None, None,
             entry["region"], entry["language"], entry["note"], "approved",
             int(entry["sensitive"]), "Bundled demonstration pack.", now()))
    return source_id


def summary(document: dict) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT COUNT(*) AS passages, COUNT(DISTINCT page_number) AS pages, "
            "MIN(ordinal) AS first_ordinal FROM passages WHERE document_id=?",
            (document["document_id"],)).fetchone()
    sections = [item["section"] for item in query(
        "SELECT section FROM passages WHERE document_id=? AND section IS NOT NULL AND section != '' "
        "GROUP BY section ORDER BY MIN(ordinal)", (document["document_id"],))]
    first = get("SELECT text FROM passages WHERE document_id=? ORDER BY ordinal LIMIT 1",
                (document["document_id"],))
    return {
        "file": document["file_name"],
        "title": document["title"],
        "format": document["file_type"],
        "document_id": document["document_id"],
        "passages": row["passages"],
        "pages": row["pages"],
        "sections": sections,
        "hash": (document["file_hash"] or "")[:16],
        "warning": document["warning"],
        "preview": (first["text"][:220] + "…") if first and len(first["text"]) > 220 else (first["text"] if first else ""),
    }


def remove_pack() -> dict:
    """Remove the pack again so a demonstration can start from a clean corpus.

    Refuses to delete when a research request already cites pack passages, because
    those evidence rows would be left without a passage.
    """
    sources = [row["source_id"] for row in query(
        "SELECT source_id FROM sources WHERE publisher=?", (PUBLISHER,))]
    if not sources:
        return {"sources": 0, "documents": 0, "passages": 0, "blocked": 0}
    marks = ",".join("?" * len(sources))
    documents = [row["document_id"] for row in query(
        f"SELECT document_id FROM documents WHERE source_id IN ({marks})", tuple(sources))]
    passages = 0
    if documents:
        dmarks = ",".join("?" * len(documents))
        blocked = get(
            f"SELECT COUNT(*) AS n FROM evidence WHERE passage_id IN "
            f"(SELECT passage_id FROM passages WHERE document_id IN ({dmarks}))",
            tuple(documents))["n"]
        if blocked:
            return {"sources": 0, "documents": 0, "passages": 0, "blocked": blocked}
        passages = get(
            f"SELECT COUNT(*) AS n FROM passages WHERE document_id IN ({dmarks})",
            tuple(documents))["n"]
        with connect() as db:
            db.execute(f"DELETE FROM passages WHERE document_id IN ({dmarks})", tuple(documents))
            db.execute(f"DELETE FROM documents WHERE source_id IN ({marks})", tuple(sources))
    with connect() as db:
        db.execute(f"DELETE FROM sources WHERE source_id IN ({marks})", tuple(sources))
    for document_id in documents:
        for path in DOCUMENTS.glob(f"{document_id}_*"):
            path.unlink(missing_ok=True)
    return {"sources": len(sources), "documents": len(documents), "passages": passages, "blocked": 0}


def ingest_pack() -> dict:
    """Index every missing pack file and report what extraction produced."""
    init_db()
    documents: list[dict] = []
    ingested = skipped = passages = 0
    for entry in PACK:
        path: Path = PACK_DIR / entry["file"]
        if not path.exists():
            documents.append({"file": entry["file"], "status": "missing", "format": path.suffix.lower(),
                              "passages": 0, "pages": 0, "sections": [], "hash": "",
                              "error": "Run scripts/build_demo_pack.py to generate the DOCX and PDF files."})
            continue
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        existing = get("SELECT * FROM documents WHERE file_name=? AND file_hash=?", (entry["file"], digest))
        if existing:
            item = summary(existing)
            item["status"] = "already indexed"
            documents.append(item)
            skipped += 1
            continue
        try:
            document = save_document(_ensure_source(entry), entry["file"], content, entry["title"])
        except Exception as exc:  # surface extraction failures in the demonstration output
            documents.append({"file": entry["file"], "status": "failed", "format": path.suffix.lower(),
                              "passages": 0, "pages": 0, "sections": [], "hash": digest[:16],
                              "error": str(exc)})
            continue
        item = summary(document)
        item["status"] = "indexed"
        documents.append(item)
        ingested += 1
        passages += item["passages"]
    return {"ingested": ingested, "skipped": skipped, "passages": passages, "documents": documents}
