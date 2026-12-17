# Installation Guide

## Prerequisites

- **Python 3.11+** (tested on 3.11.9)
- **Windows 10/11** (primary), Linux, macOS
- **Git** (for version control)
- **4 GB RAM** minimum (8 GB recommended)

## Quick Start (Windows PowerShell)

```powershell
# 1. Clone repository
git clone https://github.com/ShreeshaN2006/doshasense.git
cd doshasense

# 2. Run setup script (creates venv, installs deps, seeds demo)
.\setup.ps1 -LoadDemo

# 3. Start server
.\run.ps1

# 4. Open browser
# http://127.0.0.1:8000
```

## Manual Installation

### 1. Create Virtual Environment

```powershell
# Windows
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux/macOS
python3.11 -m venv .venv
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Initialize Database & Seed Demo

```bash
python -m backend.seed_demo
```

Expected output:
```json
{"sources": 4, "documents": 4, "passages": 4}
```

### 4. Start Server

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Server runs at: **http://127.0.0.1:8000**

### 5. Verify Installation

Open browser to http://127.0.0.1:8000

Expected dashboard:
- **4 indexed documents**
- **4 indexed passages**
- **Report check** → "Start investigation" shows: `3 passages · 3 claims · citation coverage 100% · retries 0`
- **Abstention test** → "Run abstention test" then "Start investigation" shows: `ABSTAINED · 0 passages · retries 1`

## Optional: Load Demonstration Pack

The demo pack contains 5 synthetic Ayurvedic documents (one per supported format):

**Via Browser**:
1. Navigate to **Ingestion** tab
2. Click **"Load demonstration pack"**
3. Observe: `5 newly indexed · 0 already present · 30 passages added`

**Via Terminal**:
```bash
python scripts/demo_ingest.py
```

**Reset to Seeded State**:
```bash
python scripts/reset_demo_pack.py
```

## Optional: Configure LLM Verifier

For semantic verification (beyond citation integrity), configure an OpenAI-compatible endpoint:

```bash
# Create .env from template
copy .env.example .env
```

Edit `.env`:
```env
DOSHASENSE_LLM_BASE_URL=http://localhost:11434/v1
DOSHASENSE_LLM_API_KEY=ollama
DOSHASENSE_LLM_MODEL=llama3.1
```

Supported providers:
- **Ollama** (local): `http://localhost:11434/v1`
- **OpenAI**: `https://api.openai.com/v1`
- **Any OpenAI-compatible** endpoint

**Note**: The system works fully without LLM configuration. Offline mode uses deterministic citation-integrity verification only.

## Run Tests

```bash
# Unit & integration tests
python -m pytest -v

# Expected: 9 passed
```

## Run Evaluation

```bash
# Generate evaluation/results.csv
python evaluation/evaluate.py

# Generate charts
python presentation/figures.py

# View in browser: Evaluation tab
```

## Generate Presentation & Report

```bash
# PowerPoint deck
python presentation/create_cat3_deck.py

# Presentation script
python presentation/build_script.py

# Documentation report (requires python-docx)
python documentation/build_cat3_report.py

# Outputs:
# presentation/DoshaSense_CAT3_8_Slide_Review.pptx
# presentation/PRESENTATION_SCRIPT.docx
# documentation/DoshaSense_CAT3_Report.docx
```

## Troubleshooting

### Port 8000 Already in Use
```powershell
netstat -ano | findstr :8000
taskkill /PID <pid> /F
```

### Module Import Errors
```bash
# Ensure venv is activated
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Database Errors
```bash
# Delete and re-seed
del data\doshasense.sqlite3
python -m backend.seed_demo
```

### PDF/DOCX Generation Issues
```bash
# Requires reportlab, python-docx
pip install reportlab==4.2.5 python-docx==1.1.2
```

### Frontend Not Loading
- Ensure `frontend/` directory exists
- Check `backend/app/config.py` → `STATIC` path
- Server must be started from project root

## Directory Structure

```
DoshaSense/
├── backend/           # FastAPI application
│   ├── app/
│   │   ├── agents/    # 6 agent implementations
│   │   ├── main.py    # API routes
│   │   └── ...
│   └── seed_demo.py   # Demo data seeder
├── frontend/          # Static HTML/CSS/JS
├── data/              # SQLite + document storage
├── docs/              # Technical documentation
├── evaluation/        # Evaluation scripts & results
├── presentation/      # Deck generation
├── documentation/     # Report generation
├── sample_documents/  # Demo pack source files
├── scripts/           # Utility scripts
├── tests/             # Pytest suite
├── requirements.txt
├── setup.ps1
├── run.ps1
└── README.md
```

## Development Mode

```bash
# Auto-reload on code changes
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DOSHASENSE_DATA_DIR` | No | `./data` | Data directory override |
| `DOSHASENSE_LLM_BASE_URL` | No | - | LLM endpoint |
| `DOSHASENSE_LLM_API_KEY` | No | - | LLM API key |
| `DOSHASENSE_LLM_MODEL` | No | - | LLM model name |

## Uninstall

```bash
# Remove virtual environment
rmdir /s .venv

# Remove data (optional)
rmdir /s data

# Remove project
cd ..
rmdir /s doshasense
```