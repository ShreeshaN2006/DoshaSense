# Ingestion demonstration pack

Five synthetic Ayurvedic files, one per supported format, used to show extraction, chunking, metadata capture and hashing during a presentation. Nothing in this folder is a real medical record: every file is fabricated demonstration material and must not be cited as clinical evidence.

| File | Format | What it demonstrates |
| --- | --- | --- |
| `01_prakriti_assessment_report.md` | Markdown | `#`/`##` headings become passage sections; several paragraphs become separate passages |
| `02_lipid_panel_lab_report.html` | HTML | Heading tags become sections, lists and paragraphs become passages, scripts and styles are dropped |
| `03_physician_consultation_note.txt` | TXT | Plain text is chunked with overlap; the note is marked as a sensitive health record |
| `04_prescription_reconciliation.docx` | DOCX | Word heading styles become sections; body paragraphs and dose-table rows become passages |
| `05_reference_range_excerpt.pdf` | PDF | Page numbers are preserved per extracted passage across three pages |

## Two ways to run it

From the browser: **Ingestion → Load demonstration pack**. The upload list shows each file with its format, passage count, pages, detected sections and hash prefix, and every document card can reveal its extracted passages.

From the terminal:

```powershell
.\.venv\Scripts\python.exe scripts\demo_ingest.py
```

The script ingests any missing files, skips files that are already indexed, prints the extraction table, and writes the same table to `documentation/ingestion_demo_report.txt`.

## Rebuilding the binary files

The Markdown, HTML and TXT files are plain text and can be edited directly. The DOCX and PDF are generated:

```powershell
.\.venv\Scripts\python.exe scripts\build_demo_pack.py
```

The generator overwrites `04_prescription_reconciliation.docx` and `05_reference_range_excerpt.pdf` and leaves the text files untouched.
