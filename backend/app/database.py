from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from .config import DATABASE, ensure_paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
 source_id TEXT PRIMARY KEY, name TEXT NOT NULL, publisher TEXT, source_type TEXT NOT NULL,
 original_url TEXT, publication_date TEXT, effective_date TEXT, region TEXT, language TEXT,
 licence_terms TEXT, permission_status TEXT NOT NULL DEFAULT 'pending', sensitive INTEGER NOT NULL DEFAULT 0,
 notes TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents (
 document_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(source_id), title TEXT NOT NULL,
 file_name TEXT NOT NULL, file_path TEXT NOT NULL, file_type TEXT NOT NULL, file_hash TEXT NOT NULL,
 version TEXT NOT NULL DEFAULT '1', extraction_status TEXT NOT NULL, warning TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS passages (
 passage_id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
 ordinal INTEGER NOT NULL, text TEXT NOT NULL, page_number INTEGER, section TEXT, passage_hash TEXT NOT NULL,
 translated INTEGER NOT NULL DEFAULT 0, sensitive INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS research_requests (
 request_id TEXT PRIMARY KEY, question TEXT NOT NULL, language TEXT, intent TEXT, region TEXT,
 category TEXT, workflow_variant TEXT NOT NULL, status TEXT NOT NULL, plan_json TEXT, metrics_json TEXT,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
 evidence_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES research_requests(request_id) ON DELETE CASCADE,
 passage_id TEXT NOT NULL REFERENCES passages(passage_id), lexical_score REAL, semantic_score REAL,
 fused_score REAL, retrieval_method TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
 claim_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES research_requests(request_id) ON DELETE CASCADE,
 claim_text TEXT NOT NULL, passage_id TEXT, status TEXT NOT NULL, explanation TEXT NOT NULL,
 verifier_method TEXT NOT NULL, human_review_required INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conflicts (
 conflict_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES research_requests(request_id) ON DELETE CASCADE,
 passage_a TEXT NOT NULL, passage_b TEXT NOT NULL, explanation TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
 event_id TEXT PRIMARY KEY, request_id TEXT, agent TEXT NOT NULL, event_type TEXT NOT NULL,
 details_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
 report_id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES research_requests(request_id),
 markdown TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft', revision INTEGER NOT NULL DEFAULT 1,
 approved_revision INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
 review_id TEXT PRIMARY KEY, report_id TEXT NOT NULL REFERENCES reports(report_id), revision INTEGER NOT NULL,
 decision TEXT NOT NULL, reviewer TEXT NOT NULL, note TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS report_revisions (
 report_id TEXT NOT NULL REFERENCES reports(report_id), revision INTEGER NOT NULL,
 markdown TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(report_id, revision)
);
CREATE INDEX IF NOT EXISTS idx_passages_document ON passages(document_id);
CREATE INDEX IF NOT EXISTS idx_evidence_request ON evidence(request_id);
CREATE INDEX IF NOT EXISTS idx_claims_request ON claims(request_id);
CREATE INDEX IF NOT EXISTS idx_audit_request ON audit_events(request_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    ensure_paths()
    db = sqlite3.connect(str(DATABASE))
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    with connect() as db:
        db.executescript(SCHEMA)
        db.execute("INSERT OR IGNORE INTO report_revisions SELECT report_id, revision, markdown, updated_at FROM reports")


def query(sql: str, values: tuple = ()) -> list[dict]:
    with connect() as db:
        return [dict(row) for row in db.execute(sql, values).fetchall()]


def get(sql: str, values: tuple = ()) -> dict | None:
    with connect() as db:
        row = db.execute(sql, values).fetchone()
        return dict(row) if row else None


def audit(request_id: str | None, agent: str, event_type: str, details: dict) -> None:
    with connect() as db:
        db.execute("INSERT INTO audit_events VALUES (?,?,?,?,?,?)", (new_id("AUD"), request_id, agent, event_type, json.dumps(details, ensure_ascii=False), now()))
