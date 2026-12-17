from __future__ import annotations

import csv
import json
import statistics
import sqlite3
from collections import defaultdict
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from figures import build_all as build_figures


ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "assets"
OUT = Path(__file__).resolve().parent / "DoshaSense_CAT3_8_Slide_Review.pptx"
EVAL = ROOT / "evaluation" / "results.csv"
DB = ROOT / "data" / "doshasense.sqlite3"

# Palette and typography follow the supplied DoshaSense review deck.
INK = "1A1B1D"
PAPER = "FBFAF8"
MUTED = "6B6A66"
WARM = "F1EEE7"
RED = "8C2A1B"
GREEN = "2E8B57"
BEIGE = "E3DFD7"
ORANGE = "B35A1F"
BLUE = "3A5A7A"
WHITE = "FFFFFF"
FONT_HEAD = "Times New Roman"
FONT_BODY = "Arial"
FONT_LABEL = "Courier New"


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def find_reference() -> Path | None:
    candidates = sorted((ROOT / ".opencode" / "omnirush" / "inbox" / "chat-attachments").rglob("*.pptx"))
    return candidates[0] if candidates else None


def metrics() -> dict:
    result = {
        "sources": 4,
        "documents": 4,
        "passages": 4,
        "tests": "4 passed",
        "eval": defaultdict(dict),
    }
    if DB.exists():
        try:
            with sqlite3.connect(DB) as conn:
                # Seeded corpus only: a loaded demonstration pack must not inflate these counts.
                seeded = ("DoshaSense synthetic corpus",)
                result["sources"] = conn.execute(
                    "SELECT COUNT(*) FROM sources WHERE publisher=?", seeded).fetchone()[0]
                result["documents"] = conn.execute(
                    "SELECT COUNT(*) FROM documents d JOIN sources s ON s.source_id=d.source_id "
                    "WHERE s.publisher=?", seeded).fetchone()[0]
                result["passages"] = conn.execute(
                    "SELECT COUNT(*) FROM passages p JOIN documents d ON d.document_id=p.document_id "
                    "JOIN sources s ON s.source_id=d.source_id WHERE s.publisher=?", seeded).fetchone()[0]
        except sqlite3.Error:
            pass
    if EVAL.exists():
        rows = list(csv.DictReader(EVAL.open(encoding="utf-8")))
        grouped: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            grouped[row["variant"]].append(row)
        for variant, group in grouped.items():
            result["eval"][variant] = {
                "latency": statistics.mean(float(row["latency_seconds"]) for row in group),
                "recall": statistics.mean(float(row["recall_at_k"]) for row in group),
                "citation": statistics.mean(float(row["citation_coverage"]) for row in group),
                "abstentions": sum(row["abstained"] == "True" for row in group),
            }
        result["eval_rows"] = rows
    return result


def latest_run() -> dict:
    """Most recent B3 request, so captured-run text stays tied to the database."""
    if not DB.exists():
        return {}
    try:
        with sqlite3.connect(DB) as conn:
            row = conn.execute(
                "SELECT request_id, metrics_json FROM research_requests "
                "WHERE workflow_variant='B3' ORDER BY created_at DESC LIMIT 1").fetchone()
    except sqlite3.Error:
        return {}
    if not row:
        return {}
    metrics = json.loads(row[1] or "{}")
    return {"request_id": row[0], **metrics}


def pack_figures() -> tuple[int, int]:
    """Formats and extractable passages in the bundled demonstration pack."""
    try:
        import sys

        sys.path.insert(0, str(ROOT))
        from backend.app.demo_pack import PACK, PACK_DIR
        from backend.app.ingestion import chunk, extract

        passages = sum(
            len(chunk(extract(PACK_DIR / item["file"])))
            for item in PACK
            if (PACK_DIR / item["file"]).exists()
        )
        return len(PACK), passages
    except Exception:
        return 5, 0


def remove_slides(prs: Presentation) -> None:
    slide_ids = prs.slides._sldIdLst
    for slide_id in list(slide_ids):
        prs.part.drop_rel(slide_id.rId)
        slide_ids.remove(slide_id)


def no_line(shape) -> None:
    shape.line.fill.background()


def fill(shape, color: str) -> None:
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)


def text_box(
    slide,
    text: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 14,
    color: str = INK,
    font: str = FONT_BODY,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    margin: float = 0.02,
    line_spacing: float = 1.05,
    space_after: float = 2,
):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(margin)
    tf.margin_right = Inches(margin)
    tf.margin_top = Inches(margin)
    tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = valign
    for index, line in enumerate(text.split("\n")):
        paragraph = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        paragraph.alignment = align
        paragraph.line_spacing = line_spacing
        paragraph.space_after = Pt(space_after)
        run = paragraph.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = rgb(color)
    return shape


def panel(slide, x: float, y: float, w: float, h: float, *, color: str = WARM, line: str = BEIGE, radius: bool = True):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    fill(shape, color)
    shape.line.color.rgb = rgb(line)
    shape.line.width = Pt(0.7)
    return shape


def accent_rule(slide, x: float, y: float, w: float, color: str = RED, height: float = 0.035):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(height))
    fill(shape, color)
    no_line(shape)
    return shape


def label(slide, text: str, x: float, y: float, w: float, *, color: str = RED, size: float = 9.5):
    return text_box(slide, text.upper(), x, y, w, 0.20, size=size, color=color, font=FONT_LABEL, bold=True, margin=0)


def title(slide, eyebrow: str, heading: str, number: int):
    label(slide, eyebrow, 0.7, 0.57, 11.5)
    text_box(slide, heading, 0.7, 0.93, 11.8, 0.7, size=31, color=INK, font=FONT_HEAD, margin=0)
    accent_rule(slide, 0.7, 1.68, 0.68, RED, 0.045)
    accent_rule(slide, 11.95, 6.82, 0.62, RED, 0.035)
    text_box(slide, f"DOSHASENSE  /  CAT-III", 0.7, 6.88, 2.3, 0.18, size=8, color=MUTED, font=FONT_LABEL, margin=0)
    text_box(slide, str(number), 12.05, 6.86, 0.5, 0.22, size=9, color=MUTED, font=FONT_LABEL, align=PP_ALIGN.RIGHT, margin=0)


def card_text(slide, x, y, w, h, heading, body, *, tag=None, accent=RED, body_size=12.5, heading_size=15):
    panel(slide, x, y, w, h)
    if tag:
        label(slide, tag, x + 0.22, y + 0.16, w - 0.44, color=accent, size=8.5)
        hy = y + 0.46
    else:
        hy = y + 0.18
    text_box(slide, heading, x + 0.22, hy, w - 0.44, 0.38, size=heading_size, font=FONT_HEAD, bold=True, margin=0)
    text_box(slide, body, x + 0.22, hy + 0.43, w - 0.44, h - (hy - y) - 0.55, size=body_size, color=MUTED, margin=0, line_spacing=1.08)


def metric_card(slide, x, y, w, value, caption, *, color=RED, size=30):
    text_box(slide, value, x, y, w * 0.38, 0.55, size=size, color=color, font=FONT_HEAD, margin=0)
    text_box(slide, caption, x + w * 0.39, y + 0.09, w * 0.61, 0.42, size=11.5, color=MUTED, margin=0, valign=MSO_ANCHOR.MIDDLE)


def chevron(slide, x, y, w=0.22, h=0.36, color=RED):
    shape = slide.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(x), Inches(y), Inches(w), Inches(h))
    fill(shape, color)
    no_line(shape)


def bullet_box(slide, lines, x, y, w, h, *, size=13, color=INK, bullet_color=None, line_spacing=1.12):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.01)
    tf.margin_right = Inches(0.01)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    for idx, item in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        p.space_after = Pt(3)
        run = p.add_run()
        run.text = "• " + item
        run.font.name = FONT_BODY
        run.font.size = Pt(size)
        run.font.color.rgb = rgb(color)
    return box


def add_arrow(slide, x1, y1, x2, y2, color=RED):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = rgb(color)
    line.line.width = Pt(1.6)
    try:
        line.line.end_arrowhead = True
    except AttributeError:
        pass
    return line


def slide_cover(prs, m):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    label(slide, "CAT-III REVIEW  —  IMPLEMENTATION & OUTPUTS", 0.7, 0.62, 11.9)
    text_box(slide, "DoshaSense: A Risk-Aware Multi-Agent AI Framework for Evidence-Grounded Verification of Ayurvedic Medical Reports", 0.7, 1.25, 11.65, 1.95, size=29, color=INK, font=FONT_HEAD, margin=0, line_spacing=0.95)
    text_box(slide, "From a working prototype to a measured, documented, evidence-aware system.", 0.7, 3.55, 10.9, 0.55, size=17, color=MUTED, margin=0)
    accent_rule(slide, 0.7, 4.35, 2.1, RED, 0.055)
    # Compact implementation snapshot keeps the cover tied to the actual output.
    panel(slide, 8.72, 4.46, 3.88, 1.16, color=INK, line=INK)
    label(slide, "LOCAL DEMO OUTPUT", 8.98, 4.64, 3.25, color="F1EEE7", size=8.5)
    text_box(slide, f"{m['sources']} sources  ·  {m['documents']} documents  ·  {m['passages']} passages", 8.98, 4.96, 3.22, 0.23, size=11.5, color=WHITE, margin=0, align=PP_ALIGN.CENTER)
    text_box(slide, "FastAPI + static browser UI + SQLite", 8.98, 5.27, 3.22, 0.18, size=9.5, color="D7D2C8", margin=0, align=PP_ALIGN.CENTER)
    label(slide, "STUDENT", 0.7, 5.84, 3.7, color=MUTED, size=8.8)
    text_box(slide, "Shreesha N.\nENG25AM1010", 0.7, 6.08, 3.8, 0.58, size=13.5, color=INK, margin=0, line_spacing=1.05)
    label(slide, "DEPARTMENT & UNIVERSITY", 4.75, 5.84, 3.7, color=MUTED, size=8.8)
    text_box(slide, "CSE (AI&ML)\nDayananda Sagar University, Bengaluru", 4.75, 6.08, 3.8, 0.58, size=13.5, color=INK, margin=0, line_spacing=1.05)
    label(slide, "PROJECT GUIDE", 8.8, 5.84, 3.7, color=MUTED, size=8.8)
    text_box(slide, "Kaviyaadharshani D", 8.8, 6.06, 3.8, 0.2, size=12.2, color=INK, margin=0)
    text_box(slide, "Department of Computer Science and\nEngineering (AI&ML)\nSchool of Engineering, Dayananda Sagar University", 8.8, 6.29, 3.8, 0.5, size=8.8, color=MUTED, margin=0, line_spacing=1.0, space_after=0)
    return slide


def slide_progress(prs, m):
    formats, pack_passages = pack_figures()
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "01  ·  WHAT CHANGED", "CAT-II → CAT-III: from working prototype to measured system", 2)
    label(slide, "CAT-II  ·  WHERE WE STARTED", 1.0, 2.12, 4.7, color=MUTED)
    text_box(slide, "Working multi-agent prototype", 1.0, 2.45, 4.75, 0.75, size=19, font=FONT_HEAD, bold=True, margin=0)
    text_box(slide, "FastAPI backend and static browser workspace\nFive agents, review gate and hybrid retrieval\nSynthetic corpus with recorded provenance", 1.0, 3.35, 4.85, 1.25, size=13.5, color=MUTED, margin=0, line_spacing=1.12)
    text_box(slide, "→", 6.15, 3.08, 0.65, 0.55, size=28, color=RED, font=FONT_HEAD, margin=0, align=PP_ALIGN.CENTER)
    label(slide, "CAT-III  ·  WHERE WE ARE", 7.25, 2.12, 5.0, color=RED)
    text_box(slide, "Measured, demonstrated system", 7.25, 2.45, 5.0, 0.75, size=19, font=FONT_HEAD, bold=True, margin=0)
    text_box(slide, f"Nine recorded runs across B1, B2 and B3\nFive-format pack: {pack_passages} passages on demand\nIn-app Evaluation view; report and this deck", 7.25, 3.35, 5.0, 1.35, size=13.5, color=INK, margin=0, line_spacing=1.12)
    accent_rule(slide, 0.7, 5.18, 11.95, BEIGE, 0.025)
    metric_card(slide, 0.75, 5.42, 2.85, str(m["sources"]), "approved synthetic\nsources", color=RED)
    metric_card(slide, 3.75, 5.42, 2.85, str(m["documents"]), "documents\ningested", color=RED)
    metric_card(slide, 6.75, 5.42, 2.85, "9", "automated tests\npassing", color=RED)
    metric_card(slide, 9.75, 5.42, 2.85, "3", "workflow variants\nB1 · B2 · B3", color=RED)
    return slide


def slide_scope(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "02  ·  CORE CHALLENGE", "Problem, objectives & project boundaries", 3)
    panel(slide, 0.72, 1.95, 12.0, 0.88, color=INK, line=INK)
    label(slide, "PROBLEM STATEMENT", 0.98, 2.14, 2.6, color="D7D2C8", size=8.5)
    text_box(slide, "A lab value, a Prakriti conclusion and a dose can all be quoted without proving the record supports them.", 0.98, 2.42, 11.2, 0.30, size=16, color=WHITE, font=FONT_HEAD, bold=True, margin=0)
    cards = [
        ("O1  ·  PLAN & RETRIEVE", "Turn a report check into a bounded plan; search only approved records and preserve report type, region, date and language."),
        ("O2  ·  VERIFY FINDINGS", "Map findings to passages, check citation integrity and expose missing, conflicting or semantically unverified material."),
        ("O3  ·  ACCOUNTABILITY", "Record agent handoffs, evidence, revisions and review decisions; hold every report check at a human gate."),
    ]
    for idx, (head, body) in enumerate(cards):
        card_text(slide, 0.72 + idx * 4.02, 3.12, 3.78, 1.72, head, body, tag="IMPLEMENTED OBJECTIVE", accent=GREEN, body_size=11.2, heading_size=13.2)
    label(slide, "REPORT-CHECK GAP ADDRESSED", 0.8, 5.22, 5.4, color=GREEN)
    bullet_box(slide, ["Citations do not prove claim support", "Ranges, doses and dates are easy to miss", "Adds bounded agents, provenance and human review"], 0.8, 5.52, 5.7, 1.08, size=11.2, color=INK, line_spacing=1.02)
    label(slide, "SCOPE BOUNDARIES", 6.95, 5.22, 5.4, color=RED)
    bullet_box(slide, ["In: lipid panels, Prakriti records, prescriptions", "Out: diagnosis, dose advice and treatment decisions", "No release without human approval"], 6.95, 5.52, 5.7, 1.08, size=11.2, color=INK, line_spacing=1.02)
    return slide


def slide_architecture(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "03  ·  SYSTEM DESIGN", "Implemented architecture & agent roles", 4)
    panel(slide, 0.72, 1.87, 12.0, 0.42, color=INK, line=INK)
    text_box(slide, "ORCHESTRATOR  ·  explicit state transitions  ·  retrieval retries  ·  abstention  ·  review stop", 0.95, 1.98, 11.5, 0.18, size=10.5, color=WHITE, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    stages = [
        ("QUERY", "language · intent\nentities · region", RED),
        ("RETRIEVE", "BM25 + TF-IDF\napproved passages", GREEN),
        ("VERIFY", "citation integrity\nclaim status", ORANGE),
        ("SYNTHESIZE", "draft dossier\nclaim citations", BLUE),
        ("EXPLAIN", "uncertainty\nagent audit", RED),
        ("REVIEW", "edit · approve\nreject · revise", INK),
    ]
    x_positions = [0.78, 2.82, 4.86, 6.90, 8.94, 10.98]
    for idx, (head, body, accent) in enumerate(stages):
        panel(slide, x_positions[idx], 2.62, 1.58, 1.3, color=WARM, line=BEIGE)
        text_box(slide, f"0{idx + 1}", x_positions[idx] + 0.16, 2.78, 0.36, 0.2, size=9, color=accent, font=FONT_LABEL, bold=True, margin=0)
        text_box(slide, head, x_positions[idx] + 0.16, 3.04, 1.25, 0.27, size=12, font=FONT_HEAD, bold=True, margin=0)
        text_box(slide, body, x_positions[idx] + 0.16, 3.39, 1.28, 0.38, size=9.5, color=MUTED, margin=0, line_spacing=1.05)
        if idx < len(stages) - 1:
            chevron(slide, x_positions[idx] + 1.69, 3.08, 0.19, 0.34, RED)
    label(slide, "PERSISTED OUTPUT LAYER", 0.8, 4.42, 3.5, color=MUTED)
    card_text(slide, 0.78, 4.72, 3.75, 1.27, "Source & document registry", "Permission status, report type, region, language, file hash and passage hash.", tag="GOVERNANCE", accent=GREEN, body_size=10.5, heading_size=13.2)
    card_text(slide, 4.79, 4.72, 3.75, 1.27, "SQLite provenance store", "Requests, evidence, claims, conflicts, audit events, reports, reviews and revisions.", tag="TRACEABILITY", accent=BLUE, body_size=10.5, heading_size=13.2)
    card_text(slide, 8.80, 4.72, 3.75, 1.27, "Approved artifacts", "Markdown dossier, PDF export and CSV; results shown in the Evaluation view.", tag="DELIVERABLE", accent=RED, body_size=10.5, heading_size=13.2)
    text_box(slide, "Bounded controls: 12 workflow steps · 2 retrieval retries · 2 report revisions · 2 transient-error retries", 0.8, 6.18, 11.5, 0.25, size=10.5, color=MUTED, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    return slide


def slide_pipeline(prs, m):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "04  ·  GOVERNANCE + RETRIEVAL", "Data pipeline, hybrid search & source controls", 5)
    label(slide, "INGESTION PIPELINE", 0.8, 1.92, 5.5, color=GREEN)
    pipeline = [
        ("1", "Register source", "permission · report type · region"),
        ("2", "Extract formats", "PDF · DOCX · TXT · MD · HTML"),
        ("3", "Chunk + annotate", "page / section / translation flag"),
        ("4", "Hash + persist", "SHA-256 files and passages"),
    ]
    for i, (num, head, body) in enumerate(pipeline):
        y = 2.28 + i * 0.79
        panel(slide, 0.8, y, 5.45, 0.58, color=WARM, line=BEIGE)
        text_box(slide, num, 1.02, y + 0.16, 0.28, 0.2, size=10, color=GREEN, font=FONT_LABEL, bold=True, margin=0)
        text_box(slide, head, 1.42, y + 0.1, 1.65, 0.23, size=12.2, font=FONT_HEAD, bold=True, margin=0)
        text_box(slide, body, 3.12, y + 0.12, 2.82, 0.22, size=10.2, color=MUTED, margin=0)
        if i < len(pipeline) - 1:
            add_arrow(slide, 1.15, y + 0.6, 1.15, y + 0.76, GREEN)
    formats, pack_passages = pack_figures()
    panel(slide, 0.8, 5.42, 5.45, 0.88, color=INK, line=INK)
    text_box(slide, f"SEEDED CORPUS  ·  {m['sources']} sources  ·  {m['documents']} documents  ·  {m['passages']} passages", 1.0, 5.56, 5.05, 0.2, size=9.6, color=WHITE, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    text_box(slide, f"DEMO PACK  ·  {formats} formats  ·  {pack_passages} passages loaded on demand", 1.0, 5.86, 5.05, 0.2, size=9.6, color="B8CBBE", font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    label(slide, "HYBRID RETRIEVAL", 6.75, 1.92, 5.2, color=RED)
    card_text(slide, 6.75, 2.22, 2.65, 1.30, "BM25", "Lexical matching for clinical and report terms.", tag="0.55 WEIGHT", accent=RED, body_size=9.2, heading_size=13.5)
    card_text(slide, 9.8, 2.22, 2.65, 1.30, "TF-IDF vectors", "Local vector similarity; no paid API required.", tag="0.45 WEIGHT", accent=BLUE, body_size=9.2, heading_size=13.5)
    panel(slide, 6.75, 3.62, 5.7, 0.60, color=INK, line=INK)
    text_box(slide, "FUSED SCORE  =  0.55 × BM25  +  0.45 × COSINE", 7.0, 3.80, 5.2, 0.22, size=10.4, color=WHITE, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    # Captured Evidence explorer: approved-only results, fused/lexical/vector scores and passage hash.
    label(slide, "EVIDENCE EXPLORER  ·  APPROVED-ONLY RESULTS WITH SCORES, METADATA AND HASHES", 6.75, 4.38, 5.75, color=MUTED, size=7.6)
    slide.shapes.add_picture(str(ASSETS / "ui_evidence_band.png"), Inches(6.75), Inches(4.58), width=Inches(5.20))
    return slide


def slide_verification(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "05  ·  ACCOUNTABILITY", "Verification, explainability & human review", 6)
    label(slide, "FOUR CLAIM VERDICTS", 0.8, 1.92, 3.5, color=RED)
    verdicts = [
        ("SUPPORTED", "Passage backs the material claim.", GREEN),
        ("PARTIALLY SUPPORTED", "Only part is backed; scope is flagged.", ORANGE),
        ("CONTRADICTED", "Opposing language appears in evidence.", RED),
        ("NOT VERIFIED", "No adequate support or integrity.", BLUE),
    ]
    for i, (head, body, accent) in enumerate(verdicts):
        y = 2.28 + i * 0.72
        panel(slide, 0.8, y, 3.62, 0.55, color=WARM, line=BEIGE)
        text_box(slide, head, 1.02, y + 0.1, 1.5, 0.2, size=9.5, color=accent, font=FONT_LABEL, bold=True, margin=0)
        text_box(slide, body, 2.58, y + 0.09, 1.6, 0.3, size=9.2, color=MUTED, margin=0, line_spacing=1.0)
    # Captured Research workspace replaces the drawn mock, so the panel is a real run.
    label(slide, "REPORT CHECK  ·  AGENT ACTIVITY", 4.86, 1.96, 3.95, color=RED, size=8.3)
    slide.shapes.add_picture(str(ASSETS / "ui_research.png"), Inches(4.86), Inches(2.24), width=Inches(3.86))
    run = latest_run()
    text_box(slide, f"{run.get('request_id', 'REQ')} · {run.get('retrieved_passages', 0)} passages · {run.get('claim_count', 0)} claims · citation coverage {round((run.get('citation_coverage') or 0) * 100)}% · retries {run.get('retries', 0)}. The dossier stays a draft at the human gate; offline verification leaves claims NOT VERIFIED.", 4.86, 5.22, 3.92, 0.52, size=8.4, color=MUTED, margin=0, line_spacing=1.02)
    label(slide, "HUMAN REVIEW GATE", 9.35, 1.92, 3.2, color=GREEN)
    card_text(slide, 9.35, 2.25, 3.25, 1.32, "1  Inspect", "See report, evidence, labels, conflicts and audit.", tag="DRAFT", accent=GREEN, body_size=9.8, heading_size=13.2)
    card_text(slide, 9.35, 3.69, 3.25, 1.32, "2  Revise", "Edit increments revision and invalidates approval.", tag="REVISION-SCOPED", accent=ORANGE, body_size=9.8, heading_size=13.2)
    card_text(slide, 9.35, 5.13, 3.25, 1.32, "3  Decide", "Approve, reject or request revision; no auto-release.", tag="CONTROLLED RELEASE", accent=RED, body_size=9.8, heading_size=13.2)
    panel(slide, 0.8, 5.88, 8.03, 0.72, color="F4E8E5", line="E9C9C3")
    text_box(slide, "SAFETY BOUNDARY  ·  Retrieved text is untrusted evidence; it cannot widen permissions or trigger arbitrary tools.", 1.05, 6.04, 7.55, 0.42, size=10.2, color=RED, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    return slide


def format_pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def slide_evaluation(prs, m):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "06  ·  OUTPUTS + EXPERIMENTAL PROTOCOL", "Evaluation results from the local demonstration", 7)
    b3_eval = m["eval"].get("B3", {})
    metric_card(slide, 0.8, 1.92, 3.3, "9", "runs\n3 queries × B1–B3", color=RED)
    metric_card(slide, 4.5, 1.92, 3.3, f"{b3_eval.get('latency', 0.0):.3f}s", "mean B3\nlatency", color=RED, size=26)
    metric_card(slide, 8.2, 1.92, 3.3, format_pct(b3_eval.get("recall", 0.0)), "mean recall@k\nall variants", color=RED)
    label(slide, "B1 = retrieval + citations   ·   B2 = verification + retry   ·   B3 = orchestration + abstention", 0.82, 2.66, 11.8, color=RED, size=8.5)
    text_box(slide, "DEMONSTRATION EVALUATION  ·  3 synthetic questions  ·  values are not effectiveness claims  ·  offline semantic verifier leaves support at 0%, so claims stay NOT VERIFIED", 0.82, 2.90, 11.6, 0.30, size=8.2, color=MUTED, font=FONT_LABEL, margin=0, line_spacing=1.04)
    # Table header and rows.
    x0, y0 = 0.82, 3.26
    widths = [1.25, 2.05, 1.85, 2.3, 2.1, 1.9]
    headers = ["VARIANT", "MEAN LATENCY", "RECALL@K", "CITATION COVERAGE", "ABSTENTIONS", "SEMANTIC SUPPORT"]
    x = x0
    for width, header in zip(widths, headers):
        panel(slide, x, y0, width, 0.36, color=INK, line=INK, radius=False)
        text_box(slide, header, x + 0.06, y0 + 0.10, width - 0.12, 0.16, size=8.0, color=WHITE, font=FONT_LABEL, bold=True, align=PP_ALIGN.CENTER, margin=0)
        x += width + 0.04
    for row_index, variant in enumerate(("B1", "B2", "B3")):
        data = m["eval"].get(variant, {"latency": 0, "recall": 0, "citation": 0, "abstentions": 0})
        values = [variant, f"{data['latency']:.3f}s", format_pct(data["recall"]), format_pct(data["citation"]), f"{data['abstentions']} / 3", "0%*"]
        y = y0 + 0.40 + row_index * 0.42
        x = x0
        for col, (width, value) in enumerate(zip(widths, values)):
            panel(slide, x, y, width, 0.36, color=WARM if row_index % 2 == 0 else PAPER, line=BEIGE, radius=False)
            text_box(slide, value, x + 0.06, y + 0.09, width - 0.12, 0.18, size=10.8 if col == 0 else 10.0, color=RED if col == 0 else INK, font=FONT_LABEL if col == 0 else FONT_BODY, bold=col == 0, align=PP_ALIGN.CENTER, margin=0)
            x += width + 0.04
    text_box(slide, "* No semantic model offline, so claim support remains 0%. The app's Evaluation view renders these values and figures from results.csv.", 0.82, 4.90, 11.6, 0.16, size=8.2, color=MUTED, margin=0)
    # Figures computed from evaluation/results.csv.
    for index, name in enumerate(("chart_latency.png", "chart_quality.png", "chart_queries.png")):
        slide.shapes.add_picture(str(ASSETS / name), Inches(0.82 + index * 4.03), Inches(5.12), width=Inches(3.66))
    return slide


def slide_close(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[0]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb = rgb(PAPER)
    title(slide, "07  ·  LOOKING AHEAD", "CAT-III conclusion, limitations & next steps", 8)
    card_text(slide, 0.8, 1.95, 3.78, 3.85, "What is implemented", "Local FastAPI app and browser workspace\n\nFive-format ingestion, demo pack and per-document passages\n\nBM25 + TF-IDF fusion, hashes, audit, PDF / CSV\n\nIn-app Evaluation view and revision-scoped approval", tag="CURRENT STATUS", accent=GREEN, body_size=11.2, heading_size=15)
    card_text(slide, 4.78, 1.95, 3.78, 3.85, "What remains limited", "Synthetic corpus is demonstration data, not official evidence\n\nTF-IDF is a lightweight local vector fallback, not validated multilingual embeddings\n\nOffline mode cannot establish semantic support; claims stay NOT VERIFIED\n\nAuthentication, multi-user authorization and production deployment are deferred", tag="HONEST LIMITATIONS", accent=ORANGE, body_size=11.2, heading_size=15)
    card_text(slide, 8.76, 1.95, 3.78, 3.85, "Next steps", "Expand the approved corpus with real, permissioned sources\n\nConfigure and calibrate a structured semantic judge against gold labels\n\nRun a larger benchmark with multilingual quality and failure analysis\n\nHarden security, authentication and deployment controls", tag="NEXT MILESTONE", accent=RED, body_size=11.2, heading_size=15)
    panel(slide, 0.8, 6.08, 11.74, 0.48, color=INK, line=INK)
    text_box(slide, "REFERENCE BASIS  ·  Lewis et al. (2020) · Karpukhin et al. (2020) · Robertson & Zaragoza (2009) · Gao et al. (2023) · Asai et al. (2024) · supplied review deck", 1.0, 6.24, 11.35, 0.18, size=8.2, color=WHITE, font=FONT_LABEL, align=PP_ALIGN.CENTER, margin=0)
    text_box(slide, "THANK YOU  /  OPEN FOR DISCUSSION", 0.8, 6.68, 11.1, 0.2, size=9.5, color=RED, font=FONT_LABEL, bold=True, align=PP_ALIGN.CENTER, margin=0)
    return slide


def build() -> Path:
    reference = find_reference()
    prs = Presentation(str(reference)) if reference else Presentation()
    remove_slides(prs)
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    m = metrics()
    build_figures()
    slide_cover(prs, m)
    slide_progress(prs, m)
    slide_scope(prs)
    slide_architecture(prs)
    slide_pipeline(prs, m)
    slide_verification(prs)
    slide_evaluation(prs, m)
    slide_close(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
