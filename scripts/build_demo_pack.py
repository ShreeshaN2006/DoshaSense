"""Generate the binary files of the ingestion demonstration pack.

Markdown, HTML and TXT are authored directly; the DOCX and PDF need a writer, so
this script produces them reproducibly. Everything written here is synthetic
Ayurvedic demonstration material, not a real medical record of any kind.
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "sample_documents" / "demo_pack"
DOCX_OUT = PACK / "04_prescription_reconciliation.docx"
PDF_OUT = PACK / "05_reference_range_excerpt.pdf"

NOTICE = ("SYNTHETIC DEMONSTRATION DOCUMENT — prepared for the DoshaSense prototype. "
          "This is not a real prescription, laboratory report, clinical record or guideline, "
          "and it must not be cited as clinical evidence of any kind.")


def build_docx() -> Path:
    document = Document()
    document.add_heading("Synthetic Prescription Reconciliation Sheet", level=1)
    document.add_paragraph(NOTICE)

    document.add_heading("1. Prescriber and dispensing details", level=1)
    document.add_paragraph(
        "This section records who prescribed the preparation, when it was dispensed and which "
        "batch was supplied. It is the first place a reviewer looks, and it is usually the first "
        "place a synthetic sheet fails: the prescriber is named, the indication is not.")
    document.add_paragraph(
        "The hypothetical prescriber is recorded as a physician at a teaching clinic, the "
        "dispensing date is recorded without a year, and the batch number is recorded without "
        "an expiry date. Those details are fabricated for extraction only and carry no "
        "technical meaning.")

    document.add_heading("2. Recorded prescription", level=1)
    table = document.add_table(rows=4, cols=3)
    table.style = "Table Grid"
    for column, value in enumerate(("Preparation", "Recorded dose", "Frequency")):
        table.rows[0].cells[column].text = value
    for row, values in enumerate((("Ashwagandha churna", "5 ml", "twice daily after meals"),
                                  ("Dashamoola decoction", "15 ml", "once daily before food"),
                                  ("Anu taila", "2 drops", "each nostril in the morning")), start=1):
        for column, value in enumerate(values):
            table.rows[row].cells[column].text = value

    document.add_heading("3. Reconciliation findings", level=1)
    document.add_paragraph(
        "Reconciliation compares the sheet against the clinical reference note that ships with "
        "this pack. The reference note records the churna dose as once daily, while this sheet "
        "records twice daily. The sheet does not justify the divergence, which is exactly the "
        "kind of gap the prototype is built to surface rather than resolve.")
    document.add_paragraph(
        "The decoction and the nasal preparation are recorded only on this sheet, so no "
        "reconciliation is possible for either of them. A reviewer can see that the evidence "
        "set is one-sided, which is a different problem from a confirmed conflict.")

    document.add_heading("4. Missing information", level=1)
    document.add_paragraph(
        "The sheet records no patient weight, no indication, no duration for two of the three "
        "preparations, and no follow-up instruction. In a real record those omissions would be "
        "material rather than cosmetic, and the review gate would hold the dossier until they "
        "were supplied.")
    document.add_paragraph(
        "No laboratory values are attached and no earlier prescription is attached, even though "
        "the sheet states that the dose was carried forward. The sheet is therefore incomplete "
        "by design, and any check that depends on it must display those gaps instead of "
        "presenting a conclusion.")
    document.save(DOCX_OUT)
    return DOCX_OUT


def build_pdf() -> Path:
    styles = getSampleStyleSheet()
    title = ParagraphStyle("DemoTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=17, leading=21)
    heading = ParagraphStyle("DemoHeading", parent=styles["Heading2"], fontName="Times-Bold", fontSize=13, leading=17, spaceBefore=8)
    text = ParagraphStyle("DemoBody", parent=styles["BodyText"], fontName="Times-Roman", fontSize=11, leading=15, spaceAfter=8)
    notice = ParagraphStyle("DemoNotice", parent=text, fontName="Times-Italic", textColor="#7a1f14")

    document = SimpleDocTemplate(
        str(PDF_OUT), pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title="Synthetic Clinical Reference Range Excerpt", author="DoshaSense demonstration corpus")
    story = [
        Paragraph("Synthetic Clinical Reference Range Excerpt", title),
        Paragraph(NOTICE, notice),
        Spacer(1, 8),
        Paragraph("1. Scope of the excerpt", heading),
        Paragraph(
            "This fictional excerpt describes reference limits used to interpret a fasting lipid "
            "panel in an Ayurvedic teaching clinic. It exists so that the prototype can "
            "demonstrate page-aware PDF extraction: each passage produced from this file carries "
            "the page number on which it appeared.", text),
        PageBreak(),
        Paragraph("2. Recorded reference limits", heading),
        Paragraph(
            "The excerpt states that total cholesterol within range is below 200 mg/dL, that "
            "triglycerides within range are below 150 mg/dL, and that a fasting sample is "
            "required before either value is interpreted. It records the Ashwagandha churna dose "
            "as once daily in the reference formulary, without a weight-based adjustment.", text),
        PageBreak(),
        Paragraph("3. Recorded gaps", heading),
        Paragraph(
            "The excerpt names no issuing authority, carries no version number and states no "
            "effective date, so the currency of the limits cannot be established. Because of "
            "those gaps the correct system behaviour is not a confident answer: the correct "
            "behaviour is a claim labelled as unverified, a visible warning about the missing "
            "version and date, and a dossier held at the human review gate.", text),
    ]
    document.build(story)
    return PDF_OUT


def build() -> list[Path]:
    PACK.mkdir(parents=True, exist_ok=True)
    return [build_docx(), build_pdf()]


if __name__ == "__main__":
    for path in build():
        print(path)
