from pathlib import Path
import os
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
DATA = Path(os.getenv('DOSHASENSE_DATA_DIR', str(ROOT / 'data'))).resolve()
DOCUMENTS = DATA / "documents"
REPORTS = DATA / "reports"
DATABASE = DATA / "doshasense.sqlite3"
STATIC = ROOT / "frontend"


def ensure_paths() -> None:
    for path in (DATA, DOCUMENTS, REPORTS):
        path.mkdir(parents=True, exist_ok=True)
