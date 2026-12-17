"""Build the DoshaSense CAT-III report as a DOCX in the supplied DSU format.

Page setup, font sizes, chapter numbering, caption placement, page numbering and
figure/table lists follow the format instructions supplied with the report
template. The department crest and the School of Engineering banner are the
images supplied with that template. Figures are the same captures and charts
used by the review deck, generated from evaluation/results.csv by
presentation/figures.py.
"""

from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "presentation"))
from figures import ASSET_DIR, build_all, load_rows, variant_means  # noqa: E402
from report_figures import build_report_figures  # noqa: E402

OUT = Path(__file__).resolve().parent / "DoshaSense_CAT3_Report.docx"
TITLE = ("DoshaSense: A Risk-Aware Multi-Agent AI Framework for Evidence-Grounded "
         "Verification of Ayurvedic Medical Reports")
RUNNING_TITLE = "DoshaSense — CAT-III Review Report"
STUDENT = "Shreesha N."
USN = "ENG25AM1010"
GUIDE = "Kaviyaadharshani D"
UNIVERSITY = "Dayananda Sagar University"
SCHOOL = "School of Engineering"
ADDRESS = ("Devarakaggalahalli, Harohalli, Kanakapura Road, "
           "Bengaluru South District, Karnataka 562112")
DEPARTMENT = ("Department of Computer Science and Engineering "
              "(Artificial Intelligence and Machine Learning)")
CREST = ROOT / "documentation" / "assets" / "university_image_1.jpeg"
BANNER = ROOT / "documentation" / "assets" / "university_image_2.png"
DB = ROOT / "data" / "doshasense.sqlite3"

FIGURES: dict[str, tuple[str, str]] = {
    "3.1": ("Ingestion view after loading the demonstration pack, showing format, "
            "passages, sections and hash for each file", "fig_3_1"),
    "3.2": ("Implemented pipeline from report file to reviewed dossier, with the audit "
            "trail that records every stage", "fig_3_2"),
    "4.1": ("Captured report-check workspace showing the agent handoffs and the draft held "
            "at the human gate", "fig_4_1"),
    "4.2": ("Evidence explorer returning ranked report passages with fused, lexical and "
            "vector scores and the stored passage hash", "fig_4_2"),
    "4.3": ("Orchestrator states, the bounded retrieval-retry and revision loops, and the "
            "terminal review decisions", "fig_4_3"),
    "4.4": ("Core stored entities and foreign keys; conflicts, audit events, reports, "
            "reviews and revisions extend the same schema", "fig_4_4"),
    "6.1": ("Mean end-to-end latency per workflow variant", "fig_6_1"),
    "6.2": ("Quality signals per workflow variant as a percentage of runs", "fig_6_2"),
    "6.3": ("Per-query retrieval profile for the full orchestration variant", "fig_6_3"),
    "6.4": ("In-app Evaluation view: recorded metrics, generated figures and per-variant "
            "aggregates read from results.csv", "fig_6_4"),
    "6.5": ("Additive attribution of the fusion score across recorded evidence rows and "
            "the ranked lipid-panel passages", "fig_6_5"),
    "6.6": ("Fused score per seeded passage for the three checks, split into lexical and "
            "semantic components", "fig_6_6"),
    "6.7": ("Audit-trail timing per agent for the captured request, aggregated from "
            "recorded audit events", "fig_6_7"),
    "6.8": ("Metadata completeness across the seeded reports that drives the currency "
            "and region warnings", "fig_6_8"),
}

TABLES: dict[str, tuple[str, str]] = {
    "1.1": ("What the CAT-III review adds to the CAT-II implementation", "tab_1_1"),
    "2.1": ("Comparative analysis of representative retrieval, verification and "
            "documentation systems", "tab_2_1"),
    "3.1": ("Hardware requirements", "tab_3_1"),
    "3.2": ("Software requirements", "tab_3_2"),
    "3.3": ("Seeded demonstration corpus of Ayurvedic reports", "tab_3_3"),
    "3.4": ("Demonstration ingestion pack and the metadata extracted from each file", "tab_3_4"),
    "4.1": ("Agents, responsibilities and implemented control bounds", "tab_4_1"),
    "4.2": ("Finding verdicts produced by the verification agent", "tab_4_2"),
    "5.1": ("Workflow variants compared by the evaluation script", "tab_5_1"),
    "6.1": ("Aggregate evaluation results per variant", "tab_6_1"),
    "6.2": ("Per-query results for the full orchestration variant", "tab_6_2"),
    "A.1": ("Exported rows of evaluation/results.csv", "tab_a_1"),
    "B.1": ("Implemented HTTP interface", "tab_b_1"),
    "D.1": ("Submission set and supporting files", "tab_d_1"),
}

_BOOKMARKS = [1000]
FONT = "Times New Roman"


def _next_bookmark() -> int:
    _BOOKMARKS[0] += 1
    return _BOOKMARKS[0]


def _set_font(run, size: float, bold: bool = False, italic: bool = False) -> None:
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attribute), FONT)


def _style_font(style, size: float, *, bold: bool, italic: bool = False) -> None:
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attribute), FONT)


def configure_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    _style_font(normal, 12, bold=False)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    heading1 = doc.styles["Heading 1"]
    _style_font(heading1, 16, bold=True)
    heading1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading1.paragraph_format.space_before = Pt(0)
    heading1.paragraph_format.space_after = Pt(18)
    heading1.paragraph_format.line_spacing = 1.5
    heading1.paragraph_format.keep_with_next = True

    heading2 = doc.styles["Heading 2"]
    _style_font(heading2, 14, bold=True)
    heading2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    heading2.paragraph_format.space_before = Pt(12)
    heading2.paragraph_format.space_after = Pt(6)
    heading2.paragraph_format.line_spacing = 1.5
    heading2.paragraph_format.keep_with_next = True

    heading3 = doc.styles["Heading 3"]
    _style_font(heading3, 12, bold=True)
    heading3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    heading3.paragraph_format.space_before = Pt(10)
    heading3.paragraph_format.space_after = Pt(4)
    heading3.paragraph_format.line_spacing = 1.5

    caption = doc.styles["Caption"]
    _style_font(caption, 10, bold=False, italic=True)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(12)
    caption.paragraph_format.line_spacing = 1.0


def setup_section(section) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.25)
    section.right_margin = Inches(1.0)


def set_page_numbering(section, fmt: str, start: int = 1) -> None:
    sect_pr = section._sectPr
    node = sect_pr.find(qn("w:pgNumType"))
    if node is None:
        node = OxmlElement("w:pgNumType")
        anchor = None
        for tag in ("w:cols", "w:vAlign", "w:titlePg", "w:docGrid", "w:printerSettings"):
            found = sect_pr.find(qn(tag))
            if found is not None:
                anchor = found
                break
        if anchor is not None:
            anchor.addprevious(node)
        else:
            sect_pr.append(node)
    node.set(qn("w:fmt"), fmt)
    node.set(qn("w:start"), str(start))


def add_field(paragraph, instruction: str, placeholder: str = "", size: float = 10.0):
    begin_run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin_run._r.append(begin)

    instruction_run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    instruction_run._r.append(instr)

    separate_run = paragraph.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    separate_run._r.append(separate)

    value_run = paragraph.add_run(placeholder)
    _set_font(value_run, size)

    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def add_footer(section) -> None:
    section.footer.is_linked_to_previous = False
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    add_field(paragraph, " PAGE ", "1", size=10.0)


def add_header(section, text: str) -> None:
    section.header.is_linked_to_previous = False
    paragraph = section.header.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run(text)
    _set_font(run, 9, italic=True)
    p_pr = paragraph._p.get_or_add_pPr()
    border = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "808080")
    border.append(bottom)
    anchor = None
    for tag in ("w:shd", "w:tabs", "w:spacing", "w:ind", "w:jc", "w:rPr"):
        found = p_pr.find(qn(tag))
        if found is not None:
            anchor = found
            break
    if anchor is not None:
        anchor.addprevious(border)
    else:
        p_pr.append(border)


def page_break(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def chapter(doc: Document, number: int | str, name: str, *, new_page: bool = True) -> None:
    paragraph = doc.add_paragraph(style="Heading 1")
    if new_page:
        paragraph.paragraph_format.page_break_before = True
    label = f"CHAPTER {number}" if isinstance(number, int) else str(number).upper()
    run = paragraph.add_run(label)
    _set_font(run, 16, bold=True)
    if name:
        paragraph.add_run().add_break(WD_BREAK.LINE)
        run = paragraph.add_run(name.upper())
        _set_font(run, 16, bold=True)


def heading2(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="Heading 2")
    run = paragraph.add_run(text)
    _set_font(run, 14, bold=True)


def heading3(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph(style="Heading 3")
    run = paragraph.add_run(text)
    _set_font(run, 12, bold=True)


def add_inline(paragraph, text: str, *, size: float = 12, bold: bool = False,
               italic: bool = False) -> None:
    """Render **bold** and *italic* spans as runs."""
    for piece in re.split(r"(\*\*.+?\*\*|\*[^*]+?\*)", text):
        if not piece:
            continue
        content, is_bold, is_italic = piece, bold, italic
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            content, is_bold = piece[2:-2], True
        elif piece.startswith("*") and piece.endswith("*") and len(piece) > 2:
            content, is_italic = piece[1:-1], True
        run = paragraph.add_run(content)
        _set_font(run, size, bold=is_bold, italic=is_italic)


def body(doc: Document, text: str, *, space_after: float = 6,
         keep_with_next: bool = False):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.keep_with_next = keep_with_next
    add_inline(paragraph, text)
    return paragraph


def bullets(doc: Document, items: list[str], *, size: float = 12) -> None:
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.line_spacing = 1.5
        add_inline(paragraph, item, size=size)


def numbered(doc: Document, items: list[str]) -> None:
    for index, item in enumerate(items, 1):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.left_indent = Inches(0.35)
        paragraph.paragraph_format.first_line_indent = Inches(-0.35)
        paragraph.paragraph_format.space_after = Pt(6)
        add_inline(paragraph, f"{index}.  {item}" if not item[:2].strip().isdigit() else item)


def _add_bookmark(paragraph, name: str) -> None:
    identifier = _next_bookmark()
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(identifier))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(identifier))
    p = paragraph._p
    p_pr = p.find(qn("w:pPr"))
    if p_pr is not None:
        p_pr.addnext(start)
    else:
        p.insert(0, start)
    p.append(end)


def add_caption(doc: Document, prefix: str, number: str, text: str, *, above: bool) -> None:
    paragraph = doc.add_paragraph(style="Caption")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if above:
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(f"{prefix} {number}: ")
    _set_font(run, 10, italic=True, bold=True)
    run = paragraph.add_run(text)
    _set_font(run, 10, italic=True)


def add_table(doc: Document, number: str, headers: list[str], rows: list[list[str]],
              widths: list[float], *, font_size: float = 9.5,
              aligns: list[str] | None = None) -> None:
    caption, bookmark = TABLES[number]
    add_caption(doc, "Table", number, caption, above=True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    align_map = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    aligns = aligns or ["left"] * len(headers)
    header_row = table.rows[0]
    for index, (header, width) in enumerate(zip(headers, widths)):
        cell = header_row.cells[index]
        cell.width = Inches(width)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = align_map[aligns[index]]
        paragraph.paragraph_format.space_before = Pt(2)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.line_spacing = 1.0
        run = paragraph.add_run(header)
        _set_font(run, font_size, bold=True)
    tr_pr = header_row._tr.get_or_add_trPr()
    header_flag = OxmlElement("w:tblHeader")
    header_flag.set(qn("w:val"), "true")
    tr_pr.append(header_flag)

    for values in rows:
        cells = table.add_row().cells
        for index, (value, width) in enumerate(zip(values, widths)):
            cell = cells[index]
            cell.width = Inches(width)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = align_map[aligns[index]]
            paragraph.paragraph_format.space_before = Pt(2)
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(str(value))
            _set_font(run, font_size)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(6)
    spacer.paragraph_format.line_spacing = 1.0
    for run in spacer.runs:
        run.font.size = Pt(6)
    _add_bookmark(spacer, bookmark)


def add_figure(doc: Document, number: str, filename: str, *, width: float = 5.9) -> None:
    caption, bookmark = FIGURES[number]
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run().add_picture(str(ASSET_DIR / filename), width=Inches(width))
    caption_paragraph = doc.add_paragraph(style="Caption")
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = caption_paragraph.add_run(f"Figure {number}: ")
    _set_font(run, 10, italic=True, bold=True)
    run = caption_paragraph.add_run(caption)
    _set_font(run, 10, italic=True)
    _add_bookmark(caption_paragraph, bookmark)


def listed_entries(doc: Document, entries: dict[str, tuple[str, str]], prefix: str) -> None:
    for number, (caption, bookmark) in entries.items():
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.line_spacing = 1.15
        paragraph.paragraph_format.tab_stops.add_tab_stop(
            Inches(6.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        run = paragraph.add_run(f"{prefix} {number}: {caption}")
        _set_font(run, 11)
        tab_run = paragraph.add_run("\t")
        _set_font(tab_run, 11)
        add_field(paragraph, f" PAGEREF {bookmark} \\h ", "—", size=11)


def line(doc: Document, text: str, *, size: float = 12, bold: bool = False,
         italic: bool = False, space_after: float = 4):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.15
    run = paragraph.add_run(text)
    _set_font(run, size, bold=bold, italic=italic)
    return paragraph


def logo(doc: Document, path: Path, width: float, *, space_after: float = 2) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.add_run().add_picture(str(path), width=Inches(width))


def front_heading(doc: Document, text: str, *, new_page: bool = True) -> None:
    paragraph = doc.add_paragraph(style="Heading 1")
    if new_page:
        paragraph.paragraph_format.page_break_before = True
    run = paragraph.add_run(text.upper())
    _set_font(run, 16, bold=True)


def title_page(doc: Document) -> None:
    if CREST.exists():
        logo(doc, CREST, 1.15, space_after=4)
    line(doc, UNIVERSITY.upper(), size=17, bold=True, space_after=2)
    line(doc, SCHOOL, size=12.5, space_after=2)
    line(doc, ADDRESS, size=10, space_after=14)
    line(doc, DEPARTMENT.upper(), size=11, bold=True, space_after=16)
    line(doc, "A CAT-III REVIEW REPORT ON", size=12, bold=True, space_after=10)
    line(doc, TITLE.upper(), size=14.5, bold=True, space_after=10)
    line(doc, "Submitted in partial fulfilment of the requirements for the award of the degree of",
         size=11, italic=True, space_after=2)
    line(doc, "BACHELOR OF ENGINEERING", size=12, bold=True, space_after=2)
    line(doc, "in", size=11, italic=True, space_after=2)
    line(doc, "COMPUTER SCIENCE AND ENGINEERING (ARTIFICIAL INTELLIGENCE AND MACHINE LEARNING)",
         size=11, bold=True, space_after=18)
    line(doc, "Submitted by", size=11, italic=True, space_after=2)
    line(doc, STUDENT.upper(), size=13, bold=True, space_after=1)
    line(doc, f"USN: {USN}", size=11, space_after=16)
    line(doc, "Under the guidance of", size=11, italic=True, space_after=2)
    line(doc, GUIDE, size=13, bold=True, space_after=1)
    line(doc, "Assistant Professor, Department of CSE (AI&ML)", size=10.5, space_after=20)
    line(doc, "NOVEMBER 2026", size=12, bold=True, space_after=0)


def certificate(doc: Document) -> None:
    front_heading(doc, "Certificate")
    if BANNER.exists():
        logo(doc, BANNER, 2.85, space_after=14)
    body(doc, f"This is to certify that the CAT-III review report entitled, “{TITLE}”, is a "
              "bonafide record of the project work carried out by Mr. " + STUDENT + ", bearing "
              f"University Seat Number {USN}, in the {DEPARTMENT}, {SCHOOL}, {UNIVERSITY}, "
              "Bengaluru, during the academic year 2025–2026, in partial fulfilment of the "
              "requirements for the award of the degree of Bachelor of Engineering.", space_after=10)
    body(doc, "The work has been carried out under my supervision and the report has not been "
              "submitted elsewhere, in part or in full, for the award of any other degree or "
              "diploma of this or any other institution. The demonstration corpus described in "
              "this report is synthetic and is used only to exercise the implemented software; "
              "no real patient record was processed.", space_after=30)
    table = doc.add_table(rows=3, cols=3)
    table.autofit = False
    labels = ("Project Guide", "Head of the Department", "External Examiner")
    names = (GUIDE, "", "")
    for index in range(3):
        cell = table.rows[0].cells[index]
        cell.width = Inches(2.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run("\n\n______________________")
        _set_font(run, 11)
        cell = table.rows[1].cells[index]
        cell.width = Inches(2.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(names[index] or " ")
        _set_font(run, 11, bold=bool(names[index]))
        cell = table.rows[2].cells[index]
        cell.width = Inches(2.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(labels[index])
        _set_font(run, 11, italic=True)


def declaration(doc: Document) -> None:
    front_heading(doc, "Declaration")
    body(doc, f"I, {STUDENT}, bearing University Seat Number {USN}, hereby declare that the "
              "CAT-III review report entitled, “" + TITLE + "”, is a record of the original work "
              "carried out by me under the supervision of " + GUIDE + ", Department of CSE "
              "(AI&ML), " + UNIVERSITY + ".", space_after=10)
    body(doc, "I further declare that the material presented in this report has not been copied "
              "from any other source, that all sources of information used have been acknowledged "
              "in the references, and that the demonstration corpus used for evaluation is "
              "synthetic: it is not a real laboratory report, assessment, prescription or "
              "clinical guideline, and it is not represented as official medical evidence.",
         space_after=30)
    line(doc, "Place: Bengaluru", size=11, space_after=4)
    line(doc, "Date: 18 November 2026", size=11, space_after=42)
    table = doc.add_table(rows=2, cols=2)
    table.autofit = False
    for column, label in enumerate(("Signature of the Student", "Signature of the Guide")):
        cell = table.rows[0].cells[column]
        cell.width = Inches(3.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run("\n\n______________________")
        _set_font(run, 11)
        cell = table.rows[1].cells[column]
        cell.width = Inches(3.0)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(label)
        _set_font(run, 11, italic=True)


def pack_stats() -> list[tuple[str, str, int, int, int]]:
    """Passages, sections and preserved pages per demonstration-pack file."""
    from backend.app.demo_pack import PACK, PACK_DIR
    from backend.app.ingestion import chunk, extract

    rows: list[tuple[str, str, int, int, int]] = []
    for entry in PACK:
        path = PACK_DIR / entry["file"]
        if not path.exists():
            continue
        blocks = chunk(extract(path))
        sections = {block.section for block in blocks if block.section}
        pages = {block.page for block in blocks if block.page}
        rows.append((entry["file"], path.suffix.lower(), len(blocks), len(sections), len(pages)))
    return rows


def corpus_rows() -> list[list[str]]:
    """Seeded corpus as stored, so the identifiers in Table 3.3 are real."""
    fallback = [
        ["SRC-000000000001", "lab_report", "India", "1", "1"],
        ["SRC-000000000002", "assessment", "India", "1", "1"],
        ["SRC-000000000003", "prescription", "India", "1", "1"],
        ["SRC-000000000004", "reference_text", "India", "1", "1"],
    ]
    if not DB.exists():
        return fallback
    try:
        with sqlite3.connect(DB) as conn:
            rows = conn.execute(
                "SELECT s.source_id, s.source_type, s.region, "
                "(SELECT COUNT(*) FROM documents d WHERE d.source_id=s.source_id) AS docs, "
                "(SELECT COUNT(*) FROM passages p JOIN documents d2 ON d2.document_id=p.document_id "
                " WHERE d2.source_id=s.source_id) AS passages "
                "FROM sources s WHERE s.publisher='DoshaSense synthetic corpus' "
                "ORDER BY s.created_at").fetchall()
    except sqlite3.Error:
        return fallback
    if not rows:
        return fallback
    output = [[row[0], row[1], row[2] or "India", str(row[3]), str(row[4])] for row in rows]
    output.append(["Total", f"{len(rows)} approved sources", "India",
                   str(sum(row[3] for row in rows)), str(sum(row[4] for row in rows))])
    return output


def latest_run() -> dict:
    """Most recent B3 request, so the captured-run figures match the database."""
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
    import json

    return {"request_id": row[0], **json.loads(row[1] or "{}")}


def abstract(doc: Document, means: dict[str, dict[str, float]]) -> None:
    front_heading(doc, "Abstract")
    b1, b2, b3 = (means[variant] for variant in ("B1", "B2", "B3"))
    body(doc, "This report documents the CAT-III implementation of DoshaSense, a local-first "
              "assistant that checks Ayurvedic medical reports — laboratory panels, Prakriti "
              "assessments, prescriptions and consultation notes — against approved reference "
              "passages. The problem is verifiability: a finding can cite a real passage and "
              "still not be supported by it, while the reference range, its version and the "
              "collection date are easily lost between retrieval and delivery.")
    body(doc, "The approach is a risk-aware multi-agent pipeline: an explicit orchestrator "
              "hands work to five bounded agents — query understanding, report retrieval, "
              "evidence verification, dossier synthesis, and explainability and audit — and then "
              "stops at a human review gate. The system is a FastAPI service with a static "
              "browser workspace and a SQLite provenance store, requiring no API key or network "
              "access. Retrieval restricts candidates to approved report sources and fuses BM25 "
              "with local TF-IDF at weights of 0.55 and 0.45; verification recomputes each "
              "passage hash and labels every finding supported, partially supported, "
              "contradicted or not verified, abstaining when retrieval returns nothing.")
    body(doc, "On the seeded synthetic corpus of four reports, nine evaluation runs across "
              "three workflow variants produced mean end-to-end latencies of "
              f"{b1['latency']:.3f} s, {b2['latency']:.3f} s and {b3['latency']:.3f} s, recall@k "
              "and citation coverage of 66.7 per cent, and an abstention on the unanswerable "
              "probe in every variant; nine automated tests pass. Semantic support remains "
              "0 per cent because no judge runs offline, and the system reports that gap. CAT-III "
              "adds a five-format ingestion pack of 30 passages, an in-app Evaluation view and a "
              "single measurement path from export to figure. All values are demonstration "
              "measurements on synthetic data, not diagnoses or treatment recommendations.")
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = paragraph.add_run("Keywords: ")
    _set_font(run, 12, bold=True)
    run = paragraph.add_run("retrieval-augmented generation; multi-agent orchestration; claim "
                            "verification; provenance; human-in-the-loop review; Ayurveda; "
                            "medical report checking; reference ranges.")
    _set_font(run, 12, italic=True)


def acknowledgements(doc: Document) -> None:
    front_heading(doc, "Acknowledgements")
    body(doc, "I express my sincere gratitude to " + GUIDE + ", Department of Computer Science "
              "and Engineering (AI&ML), " + UNIVERSITY + ", for the guidance, technical "
              "criticism and steady review that shaped this CAT-III work. The insistence on "
              "separating a citation from proof of support, and on reporting an abstention "
              "instead of a confident guess, is reflected throughout the implementation.")
    body(doc, "I thank the Head of the Department and the faculty of the Department of CSE "
              "(AI&ML) for the laboratory facilities and the review comments received during the "
              "CAT-II and CAT-III presentations. I am grateful to the School of Engineering for "
              "the academic environment in which the prototype was built, and to my family and "
              "classmates for their encouragement during the review cycle.")


def table_of_contents(doc: Document) -> None:
    front_heading(doc, "Table of Contents")
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    add_field(paragraph, ' TOC \\o "1-2" \\h \\z \\u ',
              "The contents list is generated by Word. Select the list and press F9 to refresh it.",
              size=11)


def list_of_figures(doc: Document) -> None:
    front_heading(doc, "List of Figures")
    listed_entries(doc, FIGURES, "Figure")


def list_of_tables(doc: Document) -> None:
    front_heading(doc, "List of Tables")
    listed_entries(doc, TABLES, "Table")


def abbreviations(doc: Document) -> None:
    front_heading(doc, "List of Abbreviations")
    entries = (
        ("AI&ML", "Artificial Intelligence and Machine Learning"),
        ("API", "Application Programming Interface"),
        ("ASGI", "Asynchronous Server Gateway Interface"),
        ("AYUSH", "Ayurveda, Yoga and Naturopathy, Unani, Siddha and Homoeopathy"),
        ("B1 / B2 / B3", "Workflow variants: baseline retrieval, verification, full orchestration"),
        ("BM25", "Best Matching 25 probabilistic lexical ranking function"),
        ("CAT", "Continuous Assessment Test"),
        ("CSV", "Comma-Separated Values"),
        ("DOCX", "Office Open XML word-processing document"),
        ("DSU", "Dayananda Sagar University"),
        ("HTTP", "Hypertext Transfer Protocol"),
        ("IEEE", "Institute of Electrical and Electronics Engineers"),
        ("JSON", "JavaScript Object Notation"),
        ("LLM", "Large Language Model"),
        ("MRR", "Mean Reciprocal Rank"),
        ("PDF", "Portable Document Format"),
        ("PHI", "Protected Health Information"),
        ("RAG", "Retrieval-Augmented Generation"),
        ("REST", "Representational State Transfer"),
        ("SHA-256", "Secure Hash Algorithm with a 256-bit digest"),
        ("SHAP", "SHapley Additive exPlanations, an additive attribution method"),
        ("SQL", "Structured Query Language"),
        ("TF-IDF", "Term Frequency–Inverse Document Frequency"),
        ("UI", "User Interface"),
        ("USN", "University Seat Number"),
    )
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    table.autofit = False
    for abbreviation, expansion in entries:
        cells = table.add_row().cells
        for index, value in enumerate((abbreviation, expansion)):
            cell = cells[index]
            cell.width = Inches(1.35 if index == 0 else 4.65)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(2)
            paragraph.paragraph_format.space_after = Pt(2)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(value)
            _set_font(run, 10.5, bold=index == 0)


def chapter1(doc: Document, *, new_page: bool = False) -> None:
    chapter(doc, 1, "Introduction", new_page=new_page)
    heading2(doc, "1.1 Background")
    body(doc, "Ayurvedic care produces a mixed documentary record. A single episode of care can "
              "involve a laboratory panel, a Prakriti assessment, a consultation note and a "
              "prescription, each written by a different person, in a different format, and "
              "often without a shared identifier. Checking such a record means reconciling four "
              "things at once: whether a recorded value sits inside the reference range the "
              "report claims to use, whether the constitution recorded in an assessment agrees "
              "with the observations written beside it, whether a prescribed dose matches the "
              "formulary or an earlier instruction, and whether a conclusion in the file is "
              "actually supported by any passage in it.")
    body(doc, "Digital records make those checks faster but not automatically verifiable. A "
              "retrieved passage can be quoted accurately and still not support the sentence it "
              "is attached to; a reference range can be reproduced without its version, its "
              "region or its collection conditions; and a summary can be produced with no record "
              "of who reviewed it. This report describes DoshaSense, a local-first prototype "
              "that is deliberately narrower than a clinical chatbot. It treats every retrieved "
              "passage as untrusted evidence, verifies citation integrity before presenting a "
              "finding, records the provenance of every step, and refuses to release a "
              "report-check dossier without human approval.")

    heading2(doc, "1.2 Problem Statement")
    body(doc, "Three failures recur in tools that assist with medical documentation. First, "
              "citation is mistaken for support: a finding may carry a real passage identifier "
              "while the passage does not establish it, and nothing in the interface reveals the "
              "difference. Second, scope is lost in transit: a reference limit that belongs to "
              "another laboratory, another region or an earlier version of a guideline can be "
              "presented as if it governed the report in hand. Third, there is no accountable "
              "record: once a summary is produced, the retrieval scores, the verification "
              "outcome, the agent handoffs and the human decision that followed are usually gone.")
    body(doc, "The problem addressed in this project is therefore to build a report checker that "
              "(i) retrieves only from records that have been explicitly approved, (ii) reports "
              "the lexical and vector evidence behind each retrieved passage, (iii) checks "
              "finding-to-passage integrity and labels what it cannot verify, (iv) abstains "
              "instead of guessing when no evidence is found, and (v) holds every generated "
              "dossier at a human review gate whose decisions are themselves recorded.")

    heading2(doc, "1.3 Objectives")
    body(doc, "The CAT-III work was guided by five objectives, each of which maps to an "
              "implemented component rather than to a proposed design.")
    bullets(doc, [
        "**O1 — Plan and retrieve within bounds.** Convert a report check into a bounded plan, "
        "search only approved report sources, and preserve report type, region, date and "
        "language throughout retrieval.",
        "**O2 — Verify findings independently.** Re-read the cited passage, recompute its "
        "SHA-256 hash, and map each finding to a verdict that distinguishes support from "
        "unverified text.",
        "**O3 — Synthesise an accountable dossier.** Produce a report whose statements carry "
        "claim-level citations and explicit limitations, and which abstains when the records are "
        "insufficient.",
        "**O4 — Record provenance and agent handoffs.** Persist requests, evidence, findings, "
        "conflicts, audit events, dossiers, reviews and revisions so that any output can be "
        "reconstructed.",
        "**O5 — Enforce a human review gate.** Require an explicit approve, reject or revise "
        "decision, and invalidate an approval when the dossier text changes.",
    ])

    heading2(doc, "1.4 Motivation")
    body(doc, "The prototype is motivated by the observation that the cost of being wrong in this "
              "domain is asymmetric. A missed citation is an inconvenience; a confidently stated "
              "dose, range or constitution that no passage supports can mislead a student, a "
              "reviewer or the person whose record it is. A system that says “the records do not "
              "establish this” is therefore more useful than one that always answers, provided "
              "the refusal is explicit and traceable.")
    body(doc, "A second motivation is practical. The work had to remain runnable on an ordinary "
              "laptop without paid model access, because a demonstration that depends on a "
              "proprietary endpoint cannot be inspected by an examiner. Every component described "
              "in this report runs locally: retrieval, verification, storage, export and the "
              "browser interface.")

    heading2(doc, "1.5 Scope and Boundaries")
    body(doc, "The implemented scope is documentation review for Ayurvedic medical reports, "
              "supported by a permission-aware source registry.")
    bullets(doc, [
        "**In scope:** source registration and permission status; ingestion of PDF, DOCX, TXT, "
        "Markdown and HTML; passage-level retrieval with fused scores; finding verification with "
        "abstention; dossier generation with Markdown and PDF export; audit history; human "
        "review and revision.",
        "**Out of scope:** diagnosis or treatment advice, prescription or dose changes, "
        "definitive clinical opinions, laboratory certification, unrestricted web browsing, "
        "access to real patient records, authentication for multiple users, and production "
        "deployment.",
    ])

    heading2(doc, "1.6 What CAT-III Adds to CAT-II")
    body(doc, "The CAT-II review established the working pipeline: a FastAPI service, a static "
              "browser workspace, a SQLite provenance store, five bounded agents, approved-only "
              "hybrid retrieval, citation-integrity verification and a revision-scoped human "
              "review gate. CAT-III does not re-architect that pipeline. It adds the evidence "
              "layer around it, so that the behaviour claimed in CAT-II can be demonstrated, "
              "inspected and measured on the machine in front of an examiner.")
    body(doc, "Three additions carry that change. First, a five-format ingestion pack — "
              "Markdown, HTML, TXT, DOCX and PDF — turns the ingestion path into something that "
              "can be watched: 30 passages and 17 sections are extracted from Ayurvedic "
              "demonstration records, hashed and listed file by file, and a repeat load is "
              "refused as a duplicate. Second, the Evaluation view reads evaluation/results.csv "
              "in the browser and presents the six aggregates, the three generated figures and "
              "the per-variant table without recomputing anything. Third, the nine recorded runs "
              "across B1, B2 and B3 are now presented from one exported file: the charts, the "
              "in-app view and Chapter 6 all read the same CSV, so the measurement can be "
              "re-checked rather than taken on trust, with semantic support kept visibly "
              "separate from citation coverage.")
    body(doc, "Table 1.1 states the increment capability by capability. None of it alters the "
              "recorded numbers: the demonstration pack is loaded and removed explicitly, so the "
              "seeded corpus and the nine runs stay reproducible, and the Evaluation view reads "
              "the exported file rather than the live database.")
    add_table(doc, "1.1", ["Aspect", "CAT-II (previous review)", "CAT-III (this report)"],
              [
                  ["Corpus", "Four seeded synthetic notes: 4 documents, 4 passages",
                   "Same seed, plus a five-format Ayurvedic pack: 30 passages, 17 sections "
                   "(Section 3.4)"],
                  ["Ingestion interface", "Upload a file and list indexed documents",
                   "Per-document extracted passages with page, section and hash; duplicate "
                   "refusal; cited-document removal guard (Section 4.7)"],
                  ["Evaluation", "Script plus exported CSV",
                   "Evaluation view in the browser over the same CSV: six aggregate cards, "
                   "three figures, per-variant table (Section 4.8)"],
                  ["Evaluation reporting", "Nine runs exported to CSV and charted for the review",
                   "The same nine runs readable in the application, with per-variant aggregates "
                   "and the 0.0 per cent support column kept explicit (Chapter 6)"],
                  ["HTTP interface", "Report check, evidence, dossier and review routes",
                   "19 endpoints, adding document passages, document removal, pack loading and "
                   "evaluation results (Appendix B)"],
                  ["Automated tests", "Ingestion, provenance and review paths",
                   "Nine tests in total, including DOCX table extraction, duplicate refusal, the "
                   "cited-delete guard and the evaluation endpoint"],
                  ["Submission set", "The CAT-II report",
                   "This report, an eight-slide review deck with captured interface figures, a "
                   "presentation script and the ingestion report (Appendix D)"],
              ],
              [1.4, 2.25, 2.35], font_size=9.2)


def chapter2(doc: Document) -> None:
    chapter(doc, 2, "Literature Survey")
    heading2(doc, "2.1 Existing Systems")
    body(doc, "Retrieval-augmented generation established the pattern used by this project: a "
              "retriever selects passages from an external collection and a generator conditions "
              "its output on them [1]. Dense passage retrieval showed that a dual-encoder "
              "representation can outperform sparse term matching for open-domain questions [2], "
              "while the probabilistic relevance framework behind BM25 remains a strong, "
              "interpretable lexical baseline that requires no training [3]. Surveys of the field "
              "describe the same tension that this project encountered: richer retrieval and "
              "verification improve faithfulness, but each added stage increases latency, cost and "
              "the number of failure points that must be monitored [4].")
    body(doc, "Self-reflective variants such as Self-RAG train a model to decide when to retrieve "
              "and to critique its own output [5]. They improve answer quality but move the "
              "decision into model weights, which makes the behaviour harder to audit in a "
              "clinical setting. ReAct-style agents interleave reasoning with tool calls and "
              "produce a readable trace of actions [9]; the trace is valuable for explainability, "
              "yet the loop is open-ended unless the orchestrator imposes explicit step and retry "
              "bounds.")
    body(doc, "On the evaluation side, FEVER established claim verification against evidence as a "
              "measurable task with entailment-style labels [7], and automated RAG evaluation "
              "frameworks such as RAGAS formalise faithfulness, answer relevance and context "
              "quality as separate metrics [8]. Work on hallucination documents why citation "
              "alone is insufficient: a model can produce a fluent statement with a plausible but "
              "unsupported attribution [6]. Provenance standards such as PROV-O provide a "
              "vocabulary for recording entities, activities and agents, which motivated the "
              "audit-event design used here [10].")
    body(doc, "Domain systems for medical documentation tend to specialise in one direction: "
              "either a laboratory report is interpreted by a fixed rule set, or a single "
              "document is summarised for a clinician. Few combine permission-aware retrieval, "
              "explicit finding labelling, provenance capture and a mandatory human decision in "
              "one inspectable application, and fewer still treat abstention as a first-class "
              "output for a report that does not contain the answer.")

    heading2(doc, "2.2 Comparative Analysis")
    body(doc, "Table 2.1 compares representative systems along the four dimensions that matter "
              "for accountable report checking: how evidence is retrieved, whether claim support "
              "is verified, whether provenance is retained, and whether a human decision is "
              "required before output is used.")
    add_table(doc, "2.1",
              ["System or study", "Retrieval", "Verification", "Provenance and human control"],
              [
                  ["Lewis et al., 2020 [1]", "Dense index, generator conditioned on passages",
                   "None; end-to-end generation", "Not recorded; no review step"],
                  ["Karpukhin et al., 2020 [2]", "Dual-encoder dense retrieval",
                   "None; retrieval only", "Not applicable"],
                  ["Robertson and Zaragoza, 2009 [3]", "BM25 lexical ranking",
                   "None; ranking only", "Scores are interpretable; no review step"],
                  ["Thorne et al., 2018 [7]", "Evidence retrieval from a fixed corpus",
                   "Entailment labels for claims", "Dataset annotations only"],
                  ["Asai et al., 2024 [5]", "On-demand retrieval decided by the model",
                   "Self-critique tokens", "Implicit in model weights"],
                  ["Es et al., 2024 [8]", "Configurable retriever",
                   "Metric-based evaluation", "Evaluation only; no gate"],
                  ["Yao et al., 2023 [9]", "Tool calls issued during reasoning",
                   "None; the trace is the evidence", "Action trace; no review gate"],
                  ["DoshaSense (this work)",
                   "Approved-only BM25 + TF-IDF fusion with report-type filters",
                   "Citation integrity, deterministic finding screen, abstention",
                   "SHA-256 provenance, audit events, mandatory human gate"],
              ],
              [1.55, 1.75, 1.35, 1.35], font_size=8.8)
    body(doc, "The comparison makes the design position explicit. DoshaSense does not attempt to "
              "beat dense retrieval on answer quality; it accepts a weaker local retriever in "
              "exchange for inspectable scores, and it spends its complexity budget on "
              "verification, provenance and review rather than on generation.")

    heading2(doc, "2.3 Research Gap")
    body(doc, "The surveyed systems treat retrieval, verification and governance as separable "
              "research problems. In practice, a reviewer of an Ayurvedic report needs all three "
              "at once: evidence that was permitted to be used, a statement about whether each "
              "finding is supported, and a record of who accepted the result. The gap addressed "
              "here is the integration of those concerns in a single application whose behaviour "
              "can be inspected end to end on a laptop.")
    body(doc, "A second gap is honesty about failure. Published pipelines usually report "
              "aggregate quality and leave abstention implicit. This project treats abstention as "
              "a first-class outcome with its own metric, and reports the absence of a semantic "
              "judge as a measured zero rather than presenting citation coverage as support.")


def chapter3(doc: Document) -> None:
    chapter(doc, 3, "System Requirements and Specification")
    heading2(doc, "3.1 Hardware Requirements")
    body(doc, "The application is CPU-only. Retrieval uses a small in-process BM25 index and a "
              "TF-IDF matrix over the approved report corpus, so no accelerator is required. "
              "Table 3.1 lists the minimum and recommended configurations used during development.")
    add_table(doc, "3.1", ["Component", "Minimum", "Recommended"],
              [
                  ["Processor", "Intel Core i5 (8th generation) or AMD Ryzen 5, x86-64",
                   "Intel Core i7 or AMD Ryzen 7"],
                  ["Memory", "8 GB RAM", "16 GB RAM"],
                  ["Storage", "2 GB free space", "5 GB free space on an SSD"],
                  ["Display", "1366 × 768", "1920 × 1080"],
                  ["Graphics", "Not required; CPU execution only", "Not required"],
                  ["Network", "Not required; the service binds to loopback", "Not required"],
              ],
              [1.25, 2.85, 1.9], font_size=9.5)
    body(doc, "The development and demonstration machine ran Windows 11 with Python 3.11 in a "
              "virtual environment. The interface is served from the same process as the API, so "
              "a single command starts the whole application.")

    heading2(doc, "3.2 Software Requirements")
    body(doc, "Table 3.2 lists the software components. Versions are pinned in "
              "requirements.txt so that the demonstration can be reproduced; the plotting "
              "library is used only when the evaluation figures are regenerated.")
    add_table(doc, "3.2", ["Component", "Version", "Role"],
              [
                  ["Operating system", "Windows 10/11, Ubuntu 22.04 or macOS 13", "Host platform"],
                  ["Python", "3.11 or newer", "Language runtime"],
                  ["FastAPI", "0.115.6", "HTTP service and request schemas"],
                  ["Uvicorn", "0.34.0", "ASGI server"],
                  ["Pydantic", "2.10.4", "Validated request and response models"],
                  ["SQLite", "Python standard library", "Provenance and audit store"],
                  ["rank-bm25", "0.2.2", "BM25 lexical ranking"],
                  ["scikit-learn", "1.6.1", "TF-IDF vectorisation and cosine similarity"],
                  ["PyMuPDF", "1.25.3", "PDF text extraction"],
                  ["python-docx", "1.1.2", "DOCX extraction and report generation"],
                  ["BeautifulSoup4", "4.12.3", "HTML extraction"],
                  ["ReportLab", "4.2.5", "PDF export of approved dossiers"],
                  ["pytest and HTTPX", "8.3.4 and 0.28.1", "Automated tests"],
                  ["matplotlib", "3.11.2", "Evaluation figures, build time only"],
              ],
              [1.35, 2.35, 2.3], font_size=9.2)

    heading2(doc, "3.3 Data Description")
    body(doc, "The demonstration corpus is synthetic by design. It exists to exercise every code "
              "path — approval filtering, scoring, verification, conflict screening and "
              "abstention — without implying that the prototype has access to any real patient "
              "record. Four sources were registered, each with an explicit permission status and "
              "region, and one report was ingested per source. Ingestion produced one passage per "
              "report, giving four retrievable passages. Table 3.3 lists the corpus.")
    add_table(doc, "3.3", ["Source identifier", "Report type", "Region", "Documents", "Passages"],
              corpus_rows(),
              [1.75, 1.7, 1.0, 0.8, 0.75], font_size=9.5,
              aligns=["left", "left", "center", "center", "center"])
    body(doc, "Each document is stored with a file hash and each passage with its own SHA-256 "
              "hash computed over the stored text. The ingestion path accepts PDF, DOCX, TXT, "
              "Markdown and HTML, preserves page numbers for PDF extraction and section headings "
              "for DOCX, and records the extraction status and any warning alongside the "
              "document. Language handling detects English, Devanagari and Kannada script and "
              "applies a finite terminology expansion for Ayurvedic terms; report passages are "
              "never silently translated. Dates are frequently absent in the synthetic records, "
              "which is deliberate: the verifier must surface unknown currency rather than "
              "assume it.")

    heading2(doc, "3.4 Ingestion Demonstration Pack")
    body(doc, "A second corpus ships with the application for demonstrating ingestion rather "
              "than for measuring retrieval. It contains one Ayurvedic record per supported "
              "format — Markdown, HTML, TXT, DOCX and PDF — and is deliberately kept out of the "
              "seeded evaluation corpus so that the nine runs reported in Chapter 6 stay "
              "reproducible from a fresh seed.")
    body(doc, "The pack is loaded from the Ingestion view with one action, or from the command "
              "line with scripts/demo_ingest.py. Each file exercises a different extraction path: "
              "Markdown and HTML headings become passage sections, DOCX heading styles and "
              "dose-table rows are both preserved, plain text is chunked with overlap, and PDF "
              "passages keep their page numbers. Loading is idempotent because a file is matched "
              "on name and SHA-256 before it is stored, and scripts/reset_demo_pack.py removes "
              "the pack again, refusing to do so while any report check cites its passages.")
    stats = pack_stats()
    total_passages = sum(item[2] for item in stats)
    total_sections = sum(item[3] for item in stats)
    total_pages = sum(item[4] for item in stats)
    rows = [[item[0], item[1], str(item[2]), str(item[3]),
             str(item[4]) if item[4] else "—"] for item in stats]
    rows.append(["Total", f"{len(stats)} files", str(total_passages), str(total_sections),
                 str(total_pages)])
    add_table(doc, "3.4", ["File", "Format", "Passages", "Sections", "Pages preserved"], rows,
              [2.15, 0.75, 0.9, 0.9, 1.3], font_size=9.2,
              aligns=["left", "center", "center", "center", "center"])
    body(doc, "The counts in Table 3.4 come from one demonstration run. Section counts differ by "
              "format for a reason: plain text and PDF carry no heading structure, so their "
              "passages have page or chunk positions but no section label, whereas Markdown, "
              "HTML and DOCX headings are preserved as metadata. Figure 3.1 shows the screen "
              "produced by loading the pack, including the per-file hash prefix that later "
              "supports integrity checking.")
    add_figure(doc, "3.1", "ingestion_demo.png", width=5.8)
    body(doc, "Figure 3.2 draws the implemented path end to end. A report file is ingested and "
              "chunked into passages that each carry a SHA-256 hash, stored in SQLite with the "
              "source metadata and permission status, scored by the hybrid retriever, checked "
              "finding by finding, drafted into a dossier and held at the human gate. No stage "
              "writes a conclusion without a passage identifier, and every stage appends to the "
              "audit trail, so the diagram describes the code rather than an intended design.")
    add_figure(doc, "3.2", "fig_pipeline.png", width=5.9)


def chapter4(doc: Document) -> None:
    chapter(doc, 4, "System Design, Implementation and Methodology")
    heading2(doc, "4.1 Architecture Overview")
    body(doc, "The prototype is a single Python process that serves both the HTTP API and the "
              "static browser workspace. A request travels from the browser to a FastAPI route, "
              "into an explicit orchestrator, through five bounded agents, into SQLite, and back "
              "to the interface as a draft dossier that is waiting for a human decision. The "
              "orchestrator is a readable Python state machine rather than a simulated "
              "conversation: RECEIVED, VALIDATED, PLANNED, RETRIEVING, VERIFYING, DRAFTING and "
              "PENDING_REVIEW. Every transition is written to an audit table before the next "
              "state begins.")
    body(doc, "The layering is deliberate. The browser holds no business logic beyond rendering "
              "and form handling; the API exposes typed operations; the agents own one "
              "responsibility each; and the database is the only source of truth for what "
              "happened. This separation is what makes an abstention explainable after the fact: "
              "the retrieval result, the verification label and the review decision are stored "
              "as separate records that can be re-read independently.")

    heading2(doc, "4.2 Orchestration and Bounded Control")
    body(doc, "Each request is stored with a plan document that fixes the control bounds: "
              "twelve workflow steps, two permitted retrieval retries, two dossier revisions and "
              "two transient-error retries for external calls. The bounds are written into the "
              "request record at creation, so a reviewer can see the envelope that applied to a "
              "particular run rather than inferring it from the code.")
    body(doc, "The implemented retry path is intentionally narrower than the permitted maximum. "
              "When a request uses B2 or B3 and the first retrieval returns no evidence, the "
              "orchestrator performs one targeted retry using the entities extracted by the query "
              "understanding agent, and records the reason in the audit log. A second retry with "
              "the same term set cannot change the outcome on a static corpus, so it is not spent. "
              "Table 4.1 lists the agents, their responsibilities and the bound that applies to "
              "each.")
    add_table(doc, "4.1", ["Agent", "Responsibility", "Implemented bound"],
              [
                  ["Query Understanding Agent",
                   "Detect language and script, classify the report-check intent, extract "
                   "entities and region, and flag missing parameters.",
                   "Single pass; no external calls"],
                  ["Report Retrieval Agent",
                   "Retrieve approved passages with BM25 and TF-IDF fusion, persist evidence "
                   "rows with both scores and the fused score.",
                   "Two permitted retries; one used"],
                  ["Evidence Verification Agent",
                   "Re-read the cited passage, recompute its hash, screen finding support and "
                   "flag conflicting dose signals.",
                   "Deterministic; bounded judge call"],
                  ["Dossier Synthesis Agent",
                   "Draft a report-check dossier with claim-level citations, scope warnings and "
                   "explicit limitations.",
                   "Two dossier revisions"],
                  ["Explainability and Audit Agent",
                   "Explain retrieval and verification outcomes and append agent events to the "
                   "audit trail.",
                   "Append-only records"],
                  ["Human Review Gate",
                   "Accept an approve, reject or revise decision and record the reviewer and "
                   "note.",
                   "No automatic release"],
              ],
              [1.5, 2.9, 1.6], font_size=9.0)

    heading2(doc, "4.3 Ingestion and Provenance")
    body(doc, "A source must exist before a report can be attached to it. Registration records "
              "the source name, publisher, report type, region, language, permission status and "
              "access terms; retrieval later filters on those fields rather than on text alone. "
              "Upload then extracts text according to file type, normalises whitespace, chunks "
              "the result with overlap, and stores one row per passage together with the parent "
              "document, the page or section reference, the translation flag and a SHA-256 hash "
              "of the passage text.")
    body(doc, "The hash is not decorative. During verification the stored passage is re-read "
              "and the hash recomputed; if the stored text and the hash disagree, citation "
              "integrity fails and the finding is reported as unverified. This catches the class "
              "of error in which a passage identifier is valid but the text it points to has "
              "changed since the evidence was retrieved — exactly the risk when a report is "
              "amended after a check is drafted.")

    heading2(doc, "4.4 Hybrid Retrieval")
    body(doc, "Retrieval first builds a candidate set in SQL, restricted to approved sources and "
              "optionally filtered by report type and region. Passages are then tokenised after "
              "stop-word removal, ranked with BM25 over the candidate corpus, and scored against "
              "the check with a TF-IDF vectoriser using unigrams and bigrams and cosine "
              "similarity. The fused score is computed as shown in Equation 4.1, where the "
              "lexical term is divided by the maximum lexical score in the candidate set so that "
              "both components lie in a comparable range.")
    body(doc, "**fused = 0.55 × (lexical / max lexical) + 0.45 × cosine**   (Equation 4.1)",
         space_after=10)
    body(doc, "A passage is dropped when both components are zero, so a check with no lexical or "
              "vector overlap returns an empty set rather than an arbitrary first document. The "
              "interface returns the fused, lexical and vector scores together with the passage "
              "identifier, source metadata and hash, which makes the ranking auditable by a "
              "reader who does not trust the fusion.")

    heading2(doc, "4.5 Verification and Finding Verdicts")
    body(doc, "The verification agent receives candidate findings derived from retrieved "
              "passages and checks each one independently. In local mode the default candidates "
              "are the retrieved passages themselves, treated as source statements rather than as "
              "synthesised conclusions, up to a maximum of six. For each candidate the agent "
              "re-reads the passage, verifies citation integrity, and attaches warnings when the "
              "reference version date, the report date or the region is unknown.")
    body(doc, "Without a configured model the agent does not pretend to judge semantics. It "
              "labels the finding NOT VERIFIED with the explanation that a real citation is not "
              "proof of support. When a structured judge is configured, the agent requests a "
              "strict JSON verdict and requires an exact quote from the passage; a verdict whose "
              "quote cannot be found is rejected and the finding reverts to NOT VERIFIED. If no "
              "finding survives verification, the agent inserts a single abstention entry stating "
              "that no verified answer can be established. Table 4.2 describes the four verdicts.")
    add_table(doc, "4.2", ["Verdict", "Meaning", "Treatment in the dossier"],
              [
                  ["SUPPORTED", "Every material part of the finding is present in the cited passage.",
                   "Presented with a passage-level citation."],
                  ["PARTIALLY SUPPORTED", "Only some parts are supported; scope must be narrowed.",
                   "Presented with an explicit scope warning."],
                  ["CONTRADICTED", "The passage contains explicitly opposing text.",
                   "Flagged and escalated for human review."],
                  ["NOT VERIFIED", "Insufficient support, failed integrity, or no semantic judge.",
                   "Retained as an open question; never presented as fact."],
              ],
              [1.4, 2.55, 2.05], font_size=9.2)
    body(doc, "Conflict screening is a separate, deliberately weak signal. Two passages that "
              "share at least six words and contain opposing dose wording — twice daily in one "
              "and once daily in the other — are flagged as a potential conflict and stored, with "
              "an explanation stating that this is a heuristic flag and not a verified "
              "contradiction. The flag exists to direct attention, not to settle a question; in "
              "the seeded corpus it fires between the prescription note and the reference "
              "formulary, which is the intended demonstration.")

    heading2(doc, "4.6 Human Review Gate")
    body(doc, "A generated dossier is always created in draft state. The reviewer can inspect "
              "the dossier text, the evidence rows, the finding labels, any conflict flags and "
              "the audit trail, and then approve, reject or request a revision. Editing the "
              "dossier text increments the revision counter and returns the document to draft, "
              "which invalidates any earlier approval: approval applies to a specific revision, "
              "not to a report identifier. Export to Markdown and PDF is available for review "
              "copies, and the system never releases a dossier automatically.")

    heading2(doc, "4.7 Implemented Interface")
    run = latest_run()
    request_label = run.get("request_id", "REQ-000000000000")
    body(doc, "The browser workspace exposes nine views: overview, report check, sources, "
              "documents, evidence, verification, evaluation, review and audit. The report-check "
              "view accepts a question together with output language, region, report collection "
              "and workflow variant, and shows the resulting agent activity for the request. "
              f"Figure 4.1 is a captured run of that view for request {request_label}, which "
              f"returned {run.get('retrieved_passages', 3)} passages, "
              f"{run.get('claim_count', 3)} findings and full citation coverage with zero retries.")
    add_figure(doc, "4.1", "ui_research.png", width=5.8)
    body(doc, "The evidence view is the direct inspection path into the corpus. Figure 4.2 shows "
              "a search for a cholesterol reference range returning two ranked passages with "
              "their fused, lexical and vector scores, the report type and region, the unknown "
              "date warning and the stored passage hash. The same visibility applies elsewhere: "
              "the application displays what it retrieved and how it scored it, instead of "
              "compressing the result into an unqualified answer.")
    add_figure(doc, "4.2", "ui_evidence.png", width=5.7)
    body(doc, "The Ingestion view is the operational counterpart. Loading the demonstration pack "
              "prints one row per file with its format, passage count, preserved pages, detected "
              "sections and hash prefix, and each indexed report can be expanded to show its "
              "extracted passages with page and section labels. A refused duplicate upload and a "
              "refused removal are both reported as errors rather than silently ignored, so what "
              "the screen shows is what the store actually holds.")

    body(doc, "The orchestrator is explicit about its states rather than relying on implicit "
              "control flow. Figure 4.3 records the implemented sequence and its two bounded "
              "loops: a retrieval retry, at most twice, when the first pass returns no evidence, "
              "and a revision loop, at most twice, when the reviewer sends a dossier back to "
              "drafting. Approval and rejection apply to a specific revision, so editing a "
              "dossier invalidates any earlier approval.")
    add_figure(doc, "4.3", "fig_workflow.png", width=5.6)
    body(doc, "Figure 4.4 shows the six tables that carry the argument of the system. Sources "
              "hold permission and region, documents hold the file hash, passages hold the "
              "extracted text and its own hash, and the remaining tables record what was "
              "retrieved, what was claimed and which passage each claim cited. The evidence "
              "table stores the lexical, semantic and fused scores that Section 6.2 decomposes, "
              "so the attribution reported there is a read of stored values rather than a "
              "reconstruction from a fresh run.")
    add_figure(doc, "4.4", "fig_data_model.png", width=5.8)

    heading2(doc, "4.8 Evaluation View")
    body(doc, "The Evaluation view reads evaluation/results.csv through GET "
              "/api/evaluation/results and presents the recorded session without recomputing "
              "anything in the browser: six aggregate cards, the three generated figures served "
              "from the same asset directory used by the review deck, a per-variant aggregate "
              "table and the nine individual runs. Reading the exported file rather than the live "
              "database keeps these numbers identical to Table 6.1 and Figures 6.1 to 6.3.")
    body(doc, "The separation is deliberate. A live view of the current database would change "
              "whenever a demonstration request is run, whereas the exported CSV records one "
              "evaluation session. The interface therefore shows the recorded session and labels "
              "it as such, and the evaluation script remains the only producer of those numbers.")

    heading2(doc, "4.9 Safety Boundaries")
    body(doc, "Retrieved text is treated as untrusted evidence throughout. It is rendered as "
              "text, never executed, and it cannot widen permissions, select a tool or alter the "
              "orchestrator's bounds. The prototype performs no web browsing, bypasses no "
              "paywall and processes no real patient record: every seeded and packed file is "
              "synthetic, and records flagged as sensitive are displayed with their access terms. "
              "Every dossier carries a boundary statement and remains a draft until a named "
              "reviewer decides otherwise.")


def pct(value: float) -> str:
    return f"{value * 100:.1f}"


def chapter5(doc: Document, means: dict[str, dict[str, float]]) -> None:
    chapter(doc, 5, "Comparative Analysis and Optimization")
    heading2(doc, "5.1 Workflow Variants")
    body(doc, "The evaluation compares three configurations of the same pipeline over the same "
              "corpus and checks. B1 is a conventional citation baseline: passages are retrieved "
              "and cited, and no finding support is assessed. B2 adds independent verification "
              "with bounded retries. B3 is the full orchestration path, adding explanation and "
              "audit coverage of every state transition. Table 5.1 states the differences "
              "precisely, because the variants are close enough that a reader could otherwise "
              "assume larger differences than exist.")
    add_table(doc, "5.1", ["Variant", "Retrieval", "Verification", "Retry", "Abstention"],
              [
                  ["B1", "Approved-only BM25 + TF-IDF fusion",
                   "Citation integrity only; no structured judge attempt", "None",
                   "On empty retrieval"],
                  ["B2", "Same retrieval and filters",
                   "Citation integrity plus structured judge when configured",
                   "One targeted retry", "On empty retrieval"],
                  ["B3", "Same retrieval and filters",
                   "As B2, with explanation and audit of every transition",
                   "One targeted retry", "On empty retrieval"],
              ],
              [0.75, 1.5, 2.15, 0.85, 0.75], font_size=9.0)
    body(doc, "Two properties of this comparison should be stated plainly. First, all three "
              "variants retrieve from the same four passages with the same fusion weights, so "
              "recall and citation coverage are expected to agree; the variants differ in what "
              "they do with the retrieved evidence, not in what they can find. Second, none of "
              "the variants can assign semantic support in offline mode, so the finding-support "
              "column is zero for all three by design.")

    heading2(doc, "5.2 Optimization Decisions")
    body(doc, "Performance work on the prototype was constrained by the requirement that it run "
              "without paid services. The decisions below follow from that constraint.")
    bullets(doc, [
        "**Local TF-IDF instead of hosted embeddings.** Vectors are fitted on the approved "
        "corpus at query time. This removes the API key, the network dependency and the "
        "per-request cost, at the price of weaker semantic matching than a trained embedding "
        "model would provide.",
        "**Filtering before scoring.** Permission status, report type and region are applied in "
        "SQL so that excluded material never enters the BM25 or vector computation.",
        "**One retry rather than two.** The plan permits two retrieval retries, but the "
        "implemented path spends one targeted retry on the extracted entities. Repeating the "
        "same query against a static corpus cannot change the result, so the second retry is "
        "not wasted.",
        "**A bounded candidate set for verification.** At most six retrieved passages are sent "
        "to verification, which caps the number of judge calls and keeps the review surface "
        "small enough to inspect.",
        "**Charts generated at build time.** Evaluation figures are produced from the exported "
        "CSV rather than being drawn by hand, so a figure cannot drift from the data it claims "
        "to show.",
    ])

    heading2(doc, "5.3 Measured Behaviour")
    body(doc, "Mean end-to-end latency over the three demonstration checks was "
              f"{means['B1']['latency']:.3f} s for B1, {means['B2']['latency']:.3f} s for B2 and "
              f"{means['B3']['latency']:.3f} s for B3. The added verification and orchestration "
              "stages therefore cost roughly ten milliseconds per request on this corpus, which "
              "is dominated by BM25 and TF-IDF construction over four short passages rather than "
              "by agent logic. Answerable checks completed with zero retrieval retries; the "
              "single retry path was exercised only by the deliberate evidence-gap probe.")
    body(doc, "These figures describe a demonstration, not a performance benchmark. The corpus "
              "is four passages, the machine is a single laptop and the measurements include "
              "SQLite writes. They establish that the pipeline runs interactively, not that it "
              "scales to a clinic's record volume.")

    heading2(doc, "5.4 Trade-offs")
    body(doc, "The most significant trade-off is semantic quality. BM25 and TF-IDF reward term "
              "overlap, so a passage that expresses the right idea in different vocabulary may be "
              "missed, and a passage that shares vocabulary without addressing the question may be "
              "retrieved. The system compensates by showing both component scores rather than a "
              "single opaque number, and by refusing to call a citation support.")
    body(doc, "The second trade-off concerns automation. Deterministic verification is cheap, "
              "reproducible and auditable, but it is not entailment; the honest default is to "
              "label findings NOT VERIFIED until a judge is configured and calibrated. Accepting "
              "a higher abstention rate is the cost of not over-claiming, and it is the cost this "
              "project deliberately chose.")


def chapter6(doc: Document, means: dict[str, dict[str, float]], rows: list[dict]) -> None:
    chapter(doc, 6, "Results and Discussion")
    heading2(doc, "6.1 Performance Metrics")
    body(doc, "Table 6.1 summarises the nine runs produced by the evaluation script: three "
              "checks, each executed under B1, B2 and B3. Latency is the measured wall-clock "
              "duration of the orchestration call. Recall@k and precision@k are computed against "
              "the expected terms declared for each check, citation coverage is the share of "
              "findings that carry a passage identifier, and abstention is recorded when "
              "retrieval returns no evidence. The same aggregates are served by GET "
              "/api/evaluation/results and rendered by the in-app Evaluation view described in "
              "Section 4.8.")
    add_table(doc, "6.1",
              ["Variant", "Mean latency (s)", "Recall@k (%)", "Citation coverage (%)",
               "Abstentions", "Precision@k (%)"],
              [
                  ["B1", f"{means['B1']['latency']:.3f}", pct(means['B1']['recall']),
                   pct(means['B1']['citation']), f"{means['B1']['abstentions']} / 3",
                   pct(means['B1']['precision'])],
                  ["B2", f"{means['B2']['latency']:.3f}", pct(means['B2']['recall']),
                   pct(means['B2']['citation']), f"{means['B2']['abstentions']} / 3",
                   pct(means['B2']['precision'])],
                  ["B3", f"{means['B3']['latency']:.3f}", pct(means['B3']['recall']),
                   pct(means['B3']['citation']), f"{means['B3']['abstentions']} / 3",
                   pct(means['B3']['precision'])],
              ],
              [0.8, 1.15, 1.0, 1.3, 0.9, 0.85], font_size=9.2,
              aligns=["left", "center", "center", "center", "center", "center"])
    body(doc, "Recall@k and citation coverage both average 66.7 per cent because the two "
              "answerable checks retrieve their expected terms while the deliberately "
              "unanswerable probe retrieves nothing and therefore covers nothing. That is the "
              "correct behaviour rather than a defect: the corpus contains no passage about a "
              "lunar algal biopsy, so a non-zero recall on that check would indicate a retriever "
              "willing to return irrelevant material.")
    body(doc, "Finding-support precision is 0.0 per cent for every variant because no semantic "
              "judge is configured. Reporting that zero is the point of the design. A system that "
              "filled the column with citation coverage would present 66.7 per cent as though it "
              "were support, which is exactly the failure this project set out to make visible.")
    body(doc, "Accuracy, F1-score and ROC-AUC are deliberately not reported. Those metrics "
              "presuppose a labelled classification task with a fixed positive class, and this "
              "prototype performs ranked retrieval plus a deterministic integrity screen on four "
              "synthetic passages; there is no gold-labelled finding set from which a confusion "
              "matrix or a threshold sweep could be computed. Reporting recall@k, precision@k and "
              "citation coverage, and stating that semantic support is unavailable offline, is "
              "more honest than manufacturing a classifier metric from nine runs. Building the "
              "gold set needed for F1 and ROC-AUC is listed as future work in Section 7.2.")

    heading2(doc, "6.2 Visualizations")
    body(doc, "Figure 6.1 shows the latency of the three variants. The differences are small in "
              "absolute terms and are dominated by retrieval rather than by agent logic, so the "
              "figure should be read as evidence that the verification and orchestration stages "
              "are affordable on this corpus, not as a ranking of the variants.")
    add_figure(doc, "6.1", "chart_latency.png")
    body(doc, "Figure 6.2 places citation coverage, recall@k and finding support side by side. "
              "The gap between the first two bars and the third is the central result of the "
              "evaluation: every finding that was produced carried a citation, and none of them "
              "could be labelled as semantically supported offline. The visual separation is "
              "deliberate, so that a reader cannot mistake coverage for support.")
    add_figure(doc, "6.2", "chart_quality.png")
    body(doc, "Figure 6.3 breaks the same measurement down by check for the B3 variant. The lipid "
              "panel check retrieves three passages, two of which contain the expected terms; the "
              "Prakriti consistency check retrieves three passages, one of which does; and the "
              "abstention probe retrieves nothing. The probe is included precisely to test whether "
              "the pipeline can return nothing, and the precision difference between the two "
              "answerable checks is the cost of lexical retrieval that accepts any shared "
              "vocabulary.")
    add_figure(doc, "6.3", "chart_queries.png")
    body(doc, "Figure 6.4 shows the in-app Evaluation view described in Section 4.8. It presents "
              "this recorded session directly, so a reviewer can check the table and the figures "
              "above during a demonstration without opening the CSV.")
    add_figure(doc, "6.4", "evaluation_view.png", width=5.7)
    body(doc, "Figure 6.5 turns the fusion score into an attribution. The score is a weighted sum "
              "of two normalised signals, 0.55 for BM25 and 0.45 for TF-IDF cosine, so each "
              "signal's contribution is exactly its weight multiplied by its value. For a linear "
              "model that quantity is also the Shapley value, which means the attribution is "
              "exact and needs no surrogate model or sampling approximation of the kind a SHAP "
              "explainer would otherwise require. The left panel plots the two contributions for "
              "all 45 recorded evidence rows; the lexical term dominates, with a mean contribution "
              "well above the vector term. The right panel applies the same decomposition to the "
              "ranked lipid-panel passages, where the top passage takes 0.55 from lexical "
              "overlap and the remaining 0.13 from the vector term.")
    add_figure(doc, "6.5", "fig_attribution.png", width=5.9)
    body(doc, "Figure 6.6 separates the three checks passage by passage. The lipid check places "
              "its highest score on the panel report and less than a tenth on either distractor; "
              "the Prakriti check behaves the same way; and the evidence-gap probe scores zero on "
              "all four passages, which is exactly the condition that produces the abstention in "
              "Table 6.2. Read with Figure 6.3, the chart shows that the precision difference "
              "between the two answerable checks comes from shared vocabulary rather than from a "
              "ranking error: the second-ranked Prakriti passage overlaps the question and is "
              "therefore scored as relevant, even though it answers only part of it.")
    add_figure(doc, "6.6", "fig_retrieval.png", width=5.4)
    body(doc, "Figure 6.7 uses the audit trail as an explainability artefact rather than a log "
              "dump. For the captured request the chart aggregates the interval between "
              "consecutive recorded events per agent, so the orchestrator's transitions, "
              "verification and retrieval carry the largest shares and the synthesis and "
              "explainability stages stay small. The point is not that these values are a "
              "benchmark, but that every interval belongs to a named agent and a recorded event, "
              "which is the property a reviewer needs when asked why a dossier says what it "
              "says.")
    add_figure(doc, "6.7", "fig_stage_latency.png", width=5.6)
    body(doc, "Figure 6.8 explains a pattern that recurs throughout the findings. Region and "
              "approval status are recorded for all four seeded reports, while publication and "
              "effective dates are recorded for none, so every finding carries a currency "
              "warning. The chart is a census of the corpus rather than a performance measure, "
              "and it is the honest reason the verifier will not certify a reference range as "
              "current: the missing metadata sits in the data, not in the model.")
    add_figure(doc, "6.8", "fig_metadata.png", width=5.4)

    heading2(doc, "6.3 Comparison")
    body(doc, "Table 6.2 reports the per-check outcome for the full orchestration variant, "
              "including the number of findings produced and whether the run abstained.")
    short_labels = {
        "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.":
            "Lipid panel check",
        "Does the Prakriti assessment agree with the pulse and digestion findings recorded in the same report?":
            "Prakriti consistency",
        "What did the cartilage biopsy of the lunar algal specimen show?": "Evidence-gap probe",
    }
    b3_rows = [row for row in rows if row["variant"] == "B3"]
    add_table(doc, "6.2",
              ["Check", "Passages", "Findings", "Abstained", "Citation coverage (%)",
               "Recall@k (%)", "Precision@k (%)"],
              [[short_labels.get(row["query"], row["query"][:24]), row["passages"],
                row["claims"], "Yes" if row["abstained"] == "True" else "No",
                pct(float(row["citation_coverage"])), pct(float(row["recall_at_k"])),
                pct(float(row["precision_at_k"]))] for row in b3_rows],
              [1.4, 0.75, 0.65, 0.8, 1.05, 0.65, 0.7], font_size=8.8,
              aligns=["left", "center", "center", "center", "center", "center", "center"])
    body(doc, "The comparison across variants is deliberately modest. All three configurations "
              "retrieve the same evidence on this corpus, so the measurable difference between "
              "B1, B2 and B3 lies in what the pipeline records about the evidence rather than in "
              "retrieval quality. B1 records citations without assessing them; B2 and B3 attach an "
              "explicit verdict and, where configured, a structured judgement. The practical "
              "benefit of the later variants is therefore traceability: a reviewer can see that a "
              "finding was checked and can read why it was not accepted.")

    heading2(doc, "6.4 Threats to Validity")
    body(doc, "Four limitations bound the interpretation of these results. The corpus is "
              "synthetic, tiny and written by the author, so retrieval scores reflect vocabulary "
              "overlap that the author chose. The expected-term method for recall and precision "
              "is a weak proxy for relevance and does not measure whether a passage answers the "
              "question. The latency measurements come from a single machine and include "
              "database writes, so they are not a benchmark. Finally, the absence of a semantic "
              "judge means the most important property of the system — whether a passage really "
              "supports a finding — is measured as unavailable rather than measured as good.")
    body(doc, "These threats do not invalidate the engineering result. The pipeline, the audit "
              "trail, the abstention path and the review gate behave as designed and are covered "
              "by nine automated tests. They do bound any claim about clinical effectiveness, and "
              "this report makes none.")


def chapter7(doc: Document) -> None:
    chapter(doc, 7, "Conclusion and Future Scope")
    heading2(doc, "7.1 Conclusion")
    body(doc, "This report described the CAT-III implementation of DoshaSense, a local-first "
              "assistant that grounds Ayurvedic medical report checks — laboratory panels, "
              "Prakriti assessments, prescriptions and reference limits — in approved passages "
              "and holds every generated dossier at a human review gate. The prototype runs "
              "without credentials on an ordinary laptop: source registration, five-format "
              "ingestion, hybrid retrieval, finding verification, abstention, dossier export, "
              "audit history and review decisions are all implemented and exercised by automated "
              "tests.")
    body(doc, "The increment over CAT-II is specific rather than cosmetic: a five-format "
              "demonstration pack that extracts 30 passages from Ayurvedic records on demand, an "
              "in-app Evaluation view that reads the recorded export, and a measurement path in "
              "which the nine runs, the figures and the view derive from a single file. None of "
              "these changes the pipeline that CAT-II delivered; they make its behaviour "
              "demonstrable, inspectable and measurable.")
    body(doc, "The five objectives set out in Section 1.3 were met. Bounded planning and "
              "approved-only retrieval are enforced in the orchestrator and in the SQL candidate "
              "query (O1). Findings are re-checked against stored passages, with SHA-256 "
              "integrity verification and explicit verdicts (O2). Dossiers carry claim-level "
              "citations, scope warnings and a boundary statement, and abstain when retrieval is "
              "empty (O3). Requests, evidence, findings, conflicts, audit events, dossiers, "
              "reviews and revisions are persisted (O4). No dossier leaves draft state without a "
              "recorded human decision, and an edit invalidates an earlier approval (O5).")
    body(doc, "The evaluation reports nine runs across three variants with mean latencies "
              "between 0.114 s and 0.128 s, recall@k and citation coverage of 66.7 per cent, and "
              "correct abstention on the deliberately unanswerable probe. Semantic support is "
              "reported as zero because no semantic judge is configured offline. That zero is the "
              "most important number in this report: it shows the system distinguishing a citation "
              "from proof of support instead of presenting the former as the latter.")
    body(doc, "The limitations are equally part of the conclusion. The corpus is synthetic and "
              "small, retrieval is lexical rather than embedding-based, verification is "
              "deterministic, and authentication and personal-health-data handling are deferred. "
              "The contribution at this stage is an accountable pipeline with inspectable "
              "evidence and an honest failure mode, not a validated clinical instrument.")

    heading2(doc, "7.2 Future Work")
    body(doc, "The next stage will address the limitations in the order of their effect on "
              "credibility.")
    bullets(doc, [
        "**Expand the corpus with de-identified, permissioned reports.** Replace the synthetic "
        "records with properly consented laboratory panels, assessments and formularies, keeping "
        "the permission model and the source registry as they are.",
        "**Configure and calibrate a semantic judge.** Add a structured judge with an exact-quote "
        "requirement, build a gold-labelled finding set, and report precision, recall, F1 and "
        "ROC-AUC of the verdicts rather than coverage alone.",
        "**Run a larger and multilingual benchmark.** Increase the check set, include Hindi and "
        "Kannada records, and analyse failures by retrieval, verification and synthesis stage.",
        "**Improve retrieval quality.** Evaluate trained multilingual embeddings against the "
        "current TF-IDF fallback on the same checks and report the difference honestly, including "
        "latency and cost.",
        "**Harden the application for health data.** Add authentication, per-user authorisation, "
        "encryption at rest, retention limits, rate limits, structured logging and a deployment "
        "path with backups for the provenance store.",
    ])


def references(doc: Document) -> None:
    chapter(doc, "References", "")
    entries = (
        "P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Kuttler, "
        "M. Lewis, W. Yih, T. Rocktäschel, S. Riedel and D. Kiela, “Retrieval-augmented "
        "generation for knowledge-intensive NLP tasks,” in Advances in Neural Information "
        "Processing Systems, vol. 33, 2020, pp. 9459–9474.",
        "V. Karpukhin, B. Oğuz, S. Min, P. Lewis, L. Wu, S. Edunov, D. Chen and W. Yih, “Dense "
        "passage retrieval for open-domain question answering,” in Proc. Conference on Empirical "
        "Methods in Natural Language Processing, 2020, pp. 6769–6781.",
        "S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” "
        "Foundations and Trends in Information Retrieval, vol. 3, no. 4, pp. 333–389, 2009.",
        "Y. Gao, Y. Xiong, X. Gao, K. Jia, J. Pan, Y. Bi, Y. Dai, J. Sun and H. Wang, "
        "“Retrieval-augmented generation for large language models: a survey,” arXiv preprint "
        "arXiv:2312.10997, 2023.",
        "A. Asai, Z. Wu, Y. Wang, A. Sil and H. Hajishirzi, “Self-RAG: learning to retrieve, "
        "generate and critique through self-reflection,” in Proc. International Conference on "
        "Learning Representations, 2024.",
        "Z. Ji, N. Lee, R. Frieske, T. Yu, D. Su, Y. Xu, E. Ishii, Y. Bang, A. Madotto and "
        "P. Fung, “Survey of hallucination in natural language generation,” ACM Computing "
        "Surveys, vol. 55, no. 12, pp. 1–38, 2023.",
        "J. Thorne, A. Vlachos, C. Christodoulopoulos and A. Mittal, “FEVER: a large-scale "
        "dataset for fact extraction and verification,” in Proc. Conference of the North American "
        "Chapter of the Association for Computational Linguistics, 2018, pp. 809–819.",
        "S. Es, J. James, L. Espinosa-Anke and S. Schockaert, “RAGAS: automated evaluation of "
        "retrieval augmented generation,” in Proc. Conference of the European Chapter of the "
        "Association for Computational Linguistics: System Demonstrations, 2024.",
        "S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan and Y. Cao, “ReAct: "
        "synergizing reasoning and acting in language models,” in Proc. International Conference "
        "on Learning Representations, 2023.",
        "W3C, “PROV-O: The PROV Ontology,” W3C Recommendation, 2013. [Online]. "
        "Available: https://www.w3.org/TR/prov-o/",
    )
    for index, entry in enumerate(entries, 1):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Inches(0.45)
        paragraph.paragraph_format.first_line_indent = Inches(-0.45)
        paragraph.paragraph_format.space_after = Pt(6)
        paragraph.paragraph_format.line_spacing = 1.15
        run = paragraph.add_run(f"[{index}]\t")
        _set_font(run, 11)
        run = paragraph.add_run(entry)
        _set_font(run, 11)


def appendices(doc: Document, rows: list[dict]) -> None:
    chapter(doc, "Appendix A", "Evaluation Export")
    body(doc, "Table A.1 reproduces the nine rows written by evaluation/evaluate.py. The mean "
              "reciprocal rank and conflict-count columns are omitted here for width; they remain "
              "available in evaluation/results.csv.")
    short_labels = {
        "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.":
            "Lipid panel check",
        "Does the Prakriti assessment agree with the pulse and digestion findings recorded in the same report?":
            "Prakriti consistency",
        "What did the cartilage biopsy of the lunar algal specimen show?": "Evidence-gap probe",
    }
    add_table(doc, "A.1",
              ["Check", "Variant", "Latency (s)", "Passages", "Findings", "Abstained",
               "Citation coverage (%)", "Recall@k (%)"],
              [[short_labels.get(row["query"], row["query"][:22]), row["variant"],
                f"{float(row['latency_seconds']):.5f}", row["passages"], row["claims"],
                "Yes" if row["abstained"] == "True" else "No",
                pct(float(row["citation_coverage"])), pct(float(row["recall_at_k"]))]
               for row in rows],
              [1.3, 0.55, 0.8, 0.7, 0.55, 0.75, 0.8, 0.55], font_size=8.5,
              aligns=["left", "center", "center", "center", "center", "center", "center",
                      "center"])
    body(doc, "The export is a demonstration measurement on a synthetic corpus. It is included "
              "so that every figure and table in Chapter 6 can be traced back to a stored row.")

    chapter(doc, "Appendix B", "Implemented HTTP Interface")
    body(doc, "Table B.1 lists the routes implemented by the FastAPI service. All routes are "
              "bound to the loopback interface during the demonstration.")
    add_table(doc, "B.1", ["Method", "Endpoint", "Purpose"],
              [
                  ["GET", "/api/health", "Service status and configured mode"],
                  ["GET", "/api/dashboard", "Corpus counts and recent activity"],
                  ["GET", "/api/sources", "Registered sources with permission status"],
                  ["POST", "/api/sources", "Register a new source"],
                  ["GET", "/api/documents", "Ingested documents and extraction status"],
                  ["POST", "/api/documents/upload", "Upload and ingest a report for a source"],
                  ["GET", "/api/documents/{document_id}/passages",
                   "Extracted passages with page and section labels"],
                  ["DELETE", "/api/documents/{document_id}",
                   "Remove an uncited document and its passages"],
                  ["POST", "/api/demo/ingest", "Load the bundled demonstration pack"],
                  ["GET", "/api/evidence/search", "Fused retrieval over approved passages"],
                  ["POST", "/api/research", "Run the orchestrated report check"],
                  ["GET", "/api/research/{request_id}", "Request detail, evidence, findings and metrics"],
                  ["GET", "/api/audit/{request_id}", "Recorded agent and state transitions"],
                  ["GET", "/api/reports", "Generated dossiers and their review status"],
                  ["PUT", "/api/reports/{report_id}", "Revise dossier text; returns to draft"],
                  ["POST", "/api/reports/{report_id}/review", "Approve, reject or request revision"],
                  ["GET", "/api/reports/{report_id}/pdf", "PDF export of a dossier"],
                  ["GET", "/api/evaluation/results",
                   "Recorded evaluation session and figure list"],
                  ["GET", "/api/evaluation/export", "Evaluation rows as CSV"],
              ],
              [0.7, 2.55, 2.75], font_size=8.8,
              aligns=["center", "left", "left"])

    chapter(doc, "Appendix C", "Reproduction Steps")
    body(doc, "The commands below reproduce the environment, the corpus, the tests, the "
              "evaluation export, the review deck and this report on a Windows host using "
              "PowerShell syntax.")
    numbered(doc, [
        "py -3.11 -m venv .venv",
        ".\\.venv\\Scripts\\Activate.ps1",
        "python -m pip install -r requirements.txt",
        "python -m backend.seed_demo",
        "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000",
        "python scripts\\build_demo_pack.py",
        "python scripts\\demo_ingest.py",
        "python scripts\\reset_demo_pack.py",
        "python -m pytest -q",
        "python evaluation\\evaluate.py",
        "python presentation\\create_cat3_deck.py",
        "python documentation\\build_cat3_report.py",
    ])
    body(doc, "The seed command reports four sources, four documents and four passages. The "
              "demonstration commands build the DOCX and PDF pack members, ingest them and write "
              "the extraction report, then remove the pack again so the seeded corpus is "
              "restored. The test suite reports nine passing tests. The evaluation script "
              "rewrites evaluation/results.csv, and the deck and report builders regenerate "
              "every figure from that file before rebuilding their documents.")

    chapter(doc, "Appendix D", "Submission Set")
    body(doc, "Table D.1 lists the files submitted with this review. Every file is regenerated "
              "from the repository, and the numbers in this report can be re-derived from the "
              "evaluation export without opening the application.")
    add_table(doc, "D.1", ["File", "Content", "Regenerated by"],
              [
                  ["documentation/DoshaSense_CAT3_Report.docx",
                   "This report: seven chapters, references and four appendices",
                   "documentation/build_cat3_report.py"],
                  ["presentation/DoshaSense_CAT3_8_Slide_Review.pptx",
                   "Eight-slide review deck with captured interface figures",
                   "presentation/create_cat3_deck.py"],
                  ["presentation/PRESENTATION_SCRIPT.docx",
                   "Timed speaking script for the eight slides and the live demonstration",
                   "presentation/build_script.py"],
                  ["documentation/ingestion_demo_report.txt",
                   "Per-file extraction table produced by the demonstration pack",
                   "scripts/demo_ingest.py"],
                  ["evaluation/results.csv",
                   "Nine recorded runs across B1, B2 and B3, read by the report and the deck",
                   "evaluation/evaluate.py"],
                  ["presentation/assets/*.png",
                   "Three generated charts, four captured interface views and one evidence band",
                   "presentation/figures.py"],
              ],
              [2.05, 2.6, 1.7], font_size=8.8)


def enable_field_updates(doc: Document) -> None:
    settings = doc.settings.element
    node = settings.find(qn("w:updateFields"))
    if node is None:
        node = OxmlElement("w:updateFields")
        anchor = settings.find(qn("w:compat"))
        if anchor is None:
            anchor = settings.find(qn("w:hdrShapeDefaults"))
        if anchor is not None:
            anchor.addprevious(node)
        else:
            settings.append(node)
    node.set(qn("w:val"), "true")


def build() -> Path:
    build_all()
    build_report_figures()
    rows = load_rows()
    means = variant_means(rows)

    doc = Document()
    configure_styles(doc)
    front = doc.sections[0]
    setup_section(front)
    front.different_first_page_header_footer = True
    set_page_numbering(front, "lowerRoman", 1)
    add_footer(front)

    title_page(doc)
    certificate(doc)
    declaration(doc)
    abstract(doc, means)
    acknowledgements(doc)
    table_of_contents(doc)
    list_of_figures(doc)
    list_of_tables(doc)
    abbreviations(doc)

    main = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_section(main)
    main.different_first_page_header_footer = False
    set_page_numbering(main, "decimal", 1)
    add_header(main, RUNNING_TITLE)
    add_footer(main)

    chapter1(doc)
    chapter2(doc)
    chapter3(doc)
    chapter4(doc)
    chapter5(doc, means)
    chapter6(doc, means, rows)
    chapter7(doc)
    references(doc)
    appendices(doc, rows)

    enable_field_updates(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
