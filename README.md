# DoshaSense — Agentic Ayurvedic Medical Report Checker

DoshaSense is a local-first academic prototype that checks Ayurvedic medical reports — laboratory panels, Prakriti assessments, prescriptions and reference notes — against approved passages, verifies each finding, explains agent activity, records provenance, and holds generated dossiers for human review.

## Quick start

No API key, no network access and no cloud account are needed. Everything below runs on one machine.

**1. Create the environment (Python 3.11+)**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Or let the script do it, including the seed data: `.\setup.ps1 -LoadDemo`

**2. Seed the four-report demonstration corpus and start the server**

```powershell
python -m backend.seed_demo
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. On later runs, `.\run.ps1` starts the server directly.

**3. Confirm it is working**

| Where | What you should see |
|---|---|
| Overview | 4 indexed documents, 4 indexed passages (the counters animate up) |
| Report check → **Start investigation** | `3 passages · 3 claims · citation coverage 100% · retries 0` |
| Report check → **Run abstention test** then **Start investigation** | `ABSTAINED · 0 passages · retries 1` |
| Evaluation | 9 runs · 0.128 s · 66.7 % recall@k · 0.0 % semantic support |
| Ingestion | button reads **Load demonstration pack**, corpus lists 4 documents |

**4. Load the five-format demonstration pack (optional)**

Ingestion → **Load demonstration pack** adds 30 passages from five synthetic Ayurvedic records across Markdown, HTML, TXT, DOCX and PDF: `5 newly indexed · 0 already present · 30 passages added`. A second press reports `0 newly indexed · 5 already present`.

Return to the seeded state afterwards so the evaluation numbers match the report:

```powershell
python scripts\reset_demo_pack.py
```

**5. Run the checks**

```powershell
python -m pytest -q        # 9 passed
```

**6. Rebuild the evaluation and the review documents (optional)**

```powershell
python evaluation\evaluate.py
python presentation\figures.py
python presentation\create_cat3_deck.py
python presentation\build_script.py
python documentation\build_cat3_report.py
```

Outputs: `evaluation/results.csv`, `presentation/assets/chart_*.png`, `presentation/DoshaSense_CAT3_8_Slide_Review.pptx`, `presentation/PRESENTATION_SCRIPT.docx` and `documentation/DoshaSense_CAT3_Report.docx`. Open the report in Word and refresh its fields (Ctrl+A, F9) so the contents list and page numbers fill in.

**If the server will not start**, port 8000 is probably taken: `netstat -ano | findstr :8000` then `taskkill /PID <pid> /F`.

## Architecture

```text
Browser UI → FastAPI → Query Understanding Agent
                    → Orchestrator
                    → Report Retrieval Agent
                    → BM25 + TF-IDF vector fusion
                    → Evidence Verification Agent
                    → Dossier Synthesis Agent
                    → Explainability/Audit Agent
                    → Human Review Gate
```

The two primary agents are independently implemented in `backend/app/agents/research_agent.py` and `backend/app/agents/verification_agent.py`. Retrieved text is treated as untrusted evidence, never as executable instructions.

## Windows setup

```powershell
cd "C:\path\to\DoshaSense"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m backend.seed_demo
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Or use:

```powershell
.\setup.ps1 -LoadDemo
.\run.ps1
```

Open `http://127.0.0.1:8000`.

## Demonstration

Ask:

```text
Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.
```

The demo corpus is synthetic and deliberately includes supporting, partially supported, unknown-date and conflicting material. Try the **abstention test** in the Report check workspace for an unanswerable question.

## Ingestion demonstration pack

`sample_documents/demo_pack/` holds five synthetic Ayurvedic records, one per supported format, with a README that explains what each file demonstrates. Load them in either of two ways:

- In the browser: **Ingestion → Load demonstration pack**. The panel lists every file with its format, passage count, preserved page numbers, detected sections and hash prefix, and each indexed document can expand its extracted passages.
- From the terminal: `.\.venv\Scripts\python.exe scripts\demo_ingest.py`, which prints the same table and writes `documentation/ingestion_demo_report.txt`.

`scripts/build_demo_pack.py` regenerates the DOCX and PDF members of the pack. `scripts/reset_demo_pack.py` removes the pack again and restores the four-report seeded corpus, after which the evaluation numbers match the report exactly. Everything in the pack is synthetic demonstration material, not a real medical record.

Ingestion is guarded: re-uploading the same file to the same source is refused instead of duplicating the corpus, and a document can be removed from the interface only while no report check cites its passages. DOCX tables are extracted as passages (one row per passage) rather than silently dropped.

## Evaluation view

The **Evaluation** page reads `evaluation/results.csv` directly: per-variant aggregates, the three generated figures, and every recorded run. Regenerate it with `python evaluation\evaluate.py` and the charts with `python presentation\figures.py`; the page never recomputes metrics on its own.

## HTTP interface

`documentation/API.md` lists every route. The ones added for the demonstration and the Evaluation page are:

- `POST /api/demo/ingest` — load the bundled demonstration pack (idempotent)
- `GET /api/documents/{document_id}/passages` — extracted passages with page and section labels
- `DELETE /api/documents/{document_id}` — remove a document that no report check cites
- `GET /api/evaluation/results` — the recorded evaluation session behind the Evaluation page

## Local mode and optional LLM

The app works without credentials. BM25 and TF-IDF vector retrieval are both active locally. English, Hindi, and Kannada script detection is included with finite terminology expansion for Ayurvedic terms; original report passages are not silently translated. The default verifier checks citation integrity and explicitly labels semantic verification as unavailable. A structured LLM verifier can be configured through `.env.example`, with bounded retries and validated JSON, but no API is required for the demonstration.

## Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluation\evaluate.py
```

Evaluation output is written to `evaluation/results.csv`. It is a demonstration measurement only and does not establish that agentic RAG is more accurate than baseline RAG.

## Safety and limitations

DoshaSense does not provide a diagnosis, prescription, dose adjustment, treatment recommendation, laboratory certification or definitive clinical opinion, and it processes no real patient record: every seeded and packed file is synthetic, and sensitive records are displayed with their access terms. Report dates, reference versions and permissions are shown explicitly. Human review is required before relying on a dossier.
