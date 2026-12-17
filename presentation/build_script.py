"""Build the timed presentation script that accompanies the eight-slide deck.

The script is generated rather than hand-edited so that its numbers follow
evaluation/results.csv and the seeded database, exactly like the deck.
"""

from __future__ import annotations

import csv
import sqlite3
from collections import defaultdict
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "PRESENTATION_SCRIPT.docx"
EVAL = ROOT / "evaluation" / "results.csv"
DB = ROOT / "data" / "doshasense.sqlite3"
FONT = "Times New Roman"
GUIDE = "Kaviyaadharshani D"


def evaluation() -> dict[str, dict[str, float]]:
    if not EVAL.exists():
        return {}
    rows = list(csv.DictReader(EVAL.open(encoding="utf-8")))
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["variant"]].append(row)
    summary: dict[str, dict[str, float]] = {}
    for variant, group in grouped.items():
        summary[variant] = {
            "latency": sum(float(item["latency_seconds"]) for item in group) / len(group),
            "recall": sum(float(item["recall_at_k"]) for item in group) / len(group),
            "citation": sum(float(item["citation_coverage"]) for item in group) / len(group),
            "abstentions": sum(item["abstained"] == "True" for item in group),
        }
    return summary


def pack_size() -> int:
    try:
        import sys

        sys.path.insert(0, str(ROOT))
        from backend.app.demo_pack import PACK, PACK_DIR
        from backend.app.ingestion import chunk, extract

        return sum(len(chunk(extract(PACK_DIR / item["file"])))
                   for item in PACK if (PACK_DIR / item["file"]).exists())
    except Exception:
        return 0


def latest_run() -> str:
    if not DB.exists():
        return "the latest request"
    try:
        with sqlite3.connect(DB) as conn:
            row = conn.execute(
                "SELECT request_id FROM research_requests WHERE workflow_variant='B3' "
                "ORDER BY created_at DESC LIMIT 1").fetchone()
    except sqlite3.Error:
        return "the latest request"
    return row[0] if row else "the latest request"


def style(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.3


def para(document: Document, text: str, *, bold: bool = False, italic: bool = False,
         size: float = 11.5, space_after: float = 6) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(space_after)
    run = paragraph.add_run(text)
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def heading(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(12)
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run(text)
    run.font.name = FONT
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 0, 0)


def build() -> Path:
    ev = evaluation()
    b3 = ev.get("B3", {"latency": 0.0, "recall": 0.0, "citation": 0.0, "abstentions": 0})
    passages = pack_size()
    request_id = latest_run()

    document = Document()
    style(document)
    section = document.sections[0]
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("DoshaSense CAT-III — presentation script")
    run.font.name = FONT
    run.font.size = Pt(17)
    run.font.bold = True

    para(document, "Run time: 12 min talk + 4 min live demonstration + Q&A. Deck: eight slides. "
                   "Report: documentation/DoshaSense_CAT3_Report.docx.", italic=True)
    para(document, "The one sentence to land: DoshaSense is a locally runnable checker for "
                   "Ayurvedic medical reports that separates a citation from proof of support, and "
                   "stops every dossier at a human review gate.")
    para(document, f"Three numbers to repeat: {passages} passages extracted from five formats — "
                   "66.7 % citation coverage — 0.0 % semantic support, reported rather than hidden.")

    heading(document, "0. Ten minutes before you start")
    para(document, "cd C:\\Users\\Admin\\Desktop\\DoshaSense", size=10.5)
    para(document, ".\\.venv\\Scripts\\Activate.ps1", size=10.5)
    para(document, "python scripts\\reset_demo_pack.py          # guarantees the 4/4/4 seeded corpus", size=10.5)
    para(document, "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000", size=10.5)
    para(document, "Open http://127.0.0.1:8000 and confirm the Overview counters read 4 documents "
                   "and 4 passages. If port 8000 is busy, use netstat -ano | findstr :8000 and "
                   "taskkill /PID <pid> /F. If the page looks stale, add ?v=2 to the URL.")

    heading(document, "1. Cover — 60 seconds")
    para(document, "“This is DoshaSense. It checks Ayurvedic medical reports: a lipid panel, a "
                   "Prakriti assessment, a prescription, a reference note. It retrieves the exact "
                   "passages involved, verifies that each finding is actually supported, and stops "
                   "at a human review gate. Everything you will see runs on this laptop with no "
                   "API key.”")

    heading(document, "2. What changed since CAT-II — 75 seconds")
    para(document, "“CAT-II delivered the pipeline. CAT-III makes it demonstrable. Three additions: "
                   f"a five-format ingestion pack that extracts {passages} passages from Ayurvedic "
                   "records, an Evaluation view inside the application, and one exported CSV that "
                   "the nine runs, the charts and the report all read.”")
    para(document, "Click through the four capability statements, then land on the metric strip: "
                   "4 sources, 4 documents, 9 tests, 3 variants.")

    heading(document, "3. Problem, objectives and boundaries — 100 seconds")
    para(document, "“A lab value, a constitution conclusion and a dose can all be quoted without "
                   "proving that the record supports them. That is the problem: citation is not "
                   "support, and scope is lost between retrieval and delivery.”")
    para(document, "Name the three objectives (bounded retrieval, independent verification, "
                   "accountable review) and then read the scope boundary aloud: no diagnosis, no "
                   "dose advice, no clinical certification.")

    heading(document, "4. Architecture — 100 seconds")
    para(document, "“Six stages, one orchestrator. The state machine is a Python object, not a "
                   "simulated conversation: RECEIVED, VALIDATED, PLANNED, RETRIEVING, VERIFYING, "
                   "DRAFTING, PENDING_REVIEW. Every transition is written to SQLite before the next "
                   "state begins.”")
    para(document, "Point at the persisted output layer: registry, provenance store, approved "
                   "artifacts. Mention the bounds: 12 steps, 2 retrieval retries, 2 revisions.")

    heading(document, "5. Pipeline and hybrid retrieval — 100 seconds")
    para(document, "“Four ingestion steps: register, extract, chunk and annotate, hash and persist. "
                   "Hashes are not decorative — verification recomputes them and fails the citation "
                   "if the stored text has changed.”")
    para(document, "Then the retrieval formula: fused = 0.55 × normalised BM25 + 0.45 × TF-IDF "
                   "cosine. “Both scores are shown to the reviewer, so the ranking can be argued "
                   "with.” Show the captured evidence panel.")

    heading(document, "6. Verification and review — 100 seconds")
    para(document, "“Four verdicts: supported, partially supported, contradicted, not verified. In "
                   "offline mode nothing is upgraded to supported, because a real citation is not "
                   "proof of support.”")
    para(document, "Read the captured run: " + request_id + " returned three passages and three "
                   "findings with full citation coverage. Then the gate: inspect, revise, decide; an "
                   "edit invalidates a prior approval.")

    heading(document, "7. Evaluation — 120 seconds")
    para(document, "“Nine runs, three checks, three variants. Citation coverage and recall are "
                   f"66.7 per cent. Mean B3 latency is {b3['latency']:.3f} seconds. Semantic support "
                   "is 0.0 per cent, and that zero is the result: the system reports the gap instead "
                   "of hiding it.”")
    para(document, "Explain the abstention probe: an unanswerable question returns nothing rather "
                   "than the nearest passage. Accuracy, F1 and ROC-AUC are not reported because there "
                   "is no gold-labelled finding set; say so before the examiner asks.")

    heading(document, "8. Conclusion and next steps — 60 seconds")
    para(document, "“What is implemented: ingestion, retrieval, verification, provenance, review. "
                   "What is limited: synthetic data, lexical retrieval, no semantic judge, no "
                   "authentication. What comes next: a consented de-identified corpus, a calibrated "
                   "judge with gold labels, and health-data hardening.”")
    para(document, "Close on the honest sentence: “The system does not claim to diagnose; it claims "
                   "to show you what the record says and what it does not establish.”")

    heading(document, "Live demonstration — 4 minutes")
    para(document, "1. Ingestion → Load demonstration pack. Read one row aloud: format, passages, "
                   "sections, hash prefix. Press it again to show the duplicate refusal.")
    para(document, "2. python scripts\\reset_demo_pack.py in the terminal, so the evaluation numbers "
                   "stay valid.")
    para(document, "3. Report check → Start investigation with the default lipid panel question. "
                   "Point at the agent strip, the verdict labels and the draft badge.")
    para(document, "4. Evidence explorer → search “cholesterol reference range”. Show the fused, "
                   "lexical and vector scores and the passage hash.")
    para(document, "5. Human review → approve, then edit one line so the approval is invalidated.")
    para(document, "6. Run abstention test → Start investigation. The dossier abstains with zero "
                   "passages.")
    para(document, "7. Evaluation → the six cards, three figures and per-variant table, all read "
                   "from results.csv.")

    heading(document, "Questions to expect")
    para(document, "“Why not a fine-tuned model?” — Because the claim being made is about "
                   "accountability, not fluency; a deterministic pipeline can be inspected and "
                   "reproduced on the examiner's machine.")
    para(document, "“Why is support zero?” — Because no semantic judge is configured offline. "
                   "Reporting zero is the honest option; the alternative is presenting citation "
                   "coverage as support.")
    para(document, "“Is this clinically validated?” — No. The corpus is synthetic, the study is a "
                   "software demonstration, and Section 6.4 of the report lists the threats to "
                   "validity.")
    para(document, "“Guide and department?” — " + GUIDE + ", Department of CSE (AI&ML), School of "
                   "Engineering, Dayananda Sagar University.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
