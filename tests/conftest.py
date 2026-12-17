from __future__ import annotations

import pytest

from backend.app import config, database
from backend.app import ingestion
from backend.app.agents import synthesis_agent


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    data = tmp_path / "data"
    documents = data / "documents"
    reports = data / "reports"
    monkeypatch.setattr(config, "DATA", data)
    monkeypatch.setattr(config, "DOCUMENTS", documents)
    monkeypatch.setattr(config, "REPORTS", reports)
    monkeypatch.setattr(config, "DATABASE", data / "test.sqlite3")
    monkeypatch.setattr(database, "DATABASE", data / "test.sqlite3")
    monkeypatch.setattr(database, "ensure_paths", lambda: [p.mkdir(parents=True, exist_ok=True) for p in (data, documents, reports)])
    monkeypatch.setattr(ingestion, "DOCUMENTS", documents)
    monkeypatch.setattr(synthesis_agent, "REPORTS", reports)
    database.init_db()
    return tmp_path
