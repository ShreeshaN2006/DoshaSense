from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient

from backend.app.database import connect, get, query
from backend.app.ingestion import save_document
from backend.app.main import app
from backend.app.retrieval import retrieve
from backend.seed_demo import seed


def test_demo_hybrid_retrieval_and_hashes(isolated):
    assert seed() == {"sources": 4, "documents": 4, "passages": 4}
    results = retrieve("cholesterol lipid panel reference range", True, "general", "India")
    assert results
    assert results[0]["lexical_score"] >= 0
    assert results[0]["semantic_score"] >= 0
    passage = get("SELECT * FROM passages WHERE passage_id=?", (results[0]["passage_id"],))
    assert passage["passage_hash"] == hashlib.sha256(passage["text"].encode()).hexdigest()


def test_unapproved_source_is_excluded(isolated):
    from backend.app.database import new_id, now
    source_id = new_id("SRC")
    with connect() as db:
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (source_id, "Pending", "Test", "lab_report", None, None, None, "India", "English", None, "pending", 0, None, now()))
    save_document(source_id, "test.txt", b"unique moonstone haemoglobin evidence")
    assert retrieve("unique moonstone", True) == []
    assert retrieve("unique moonstone", False)


def test_orchestration_claims_abstention_and_review(isolated):
    seed()
    client = TestClient(app)
    response = client.post("/api/research", json={"question": "Check the lipid panel report for cholesterol values outside the reference range.", "language": "English", "region": "India", "category": "general", "workflow_variant": "B3"})
    assert response.status_code == 200
    result = response.json()
    assert result["evidence"]
    assert result["claims"]
    report_id = result["report"]["report_id"]
    reviewed = client.post(f"/api/reports/{report_id}/review", json={"decision": "approved", "reviewer": "Tester", "note": "Reviewed evidence"})
    assert reviewed.status_code == 200 and reviewed.json()["status"] == "approved"
    changed = client.put(f"/api/reports/{report_id}", json={"markdown": "edited"})
    assert changed.status_code == 200 and changed.json()["status"] == "draft"
    abstention = client.post("/api/research", json={"question": "What did the cartilage biopsy of the lunar algal specimen show?", "language": "English", "region": "India", "category": "general", "workflow_variant": "B3"})
    assert abstention.status_code == 200 and abstention.json()["metrics"]["abstained"] is True


def test_markdown_and_html_sections_are_preserved(tmp_path):
    from backend.app.ingestion import extract

    markdown = tmp_path / "note.md"
    markdown.write_text("# Title\n\nIntro paragraph.\n\n## 1. Scope\n\nBody one.\n\n## 2. Limits\n\nBody two.\n", encoding="utf-8")
    assert [(b.section, b.text) for b in extract(markdown)] == [
        ("Title", "Intro paragraph."), ("1. Scope", "Body one."), ("2. Limits", "Body two.")]

    page = tmp_path / "note.html"
    page.write_text(
        "<html><body><script>ignore()</script><h1>Heading</h1><p>First para.</p>"
        "<h2>Detail</h2><ul><li>One item.</li></ul></body></html>", encoding="utf-8")
    assert [(b.section, b.text) for b in extract(page)] == [
        ("Heading", "First para."), ("Detail", "One item.")]


def test_docx_tables_become_passages(tmp_path):
    from docx import Document

    from backend.app.ingestion import extract

    document = Document()
    document.add_heading("Recorded prescription", level=1)
    document.add_paragraph("Body paragraph.")
    table = document.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Preparation"
    table.rows[0].cells[1].text = "Frequency"
    table.rows[1].cells[0].text = "Ashwagandha churna"
    table.rows[1].cells[1].text = "Twice daily"
    path = tmp_path / "table.docx"
    document.save(path)

    blocks = extract(path)
    texts = [block.text for block in blocks]
    assert "Body paragraph." in texts
    assert "Ashwagandha churna | Twice daily" in texts
    assert all(block.section == "Recorded prescription" for block in blocks)


def test_duplicate_upload_and_cited_document_guard(isolated):
    seed()
    client = TestClient(app)
    source = next(item for item in client.get("/api/sources").json()
                  if item["source_type"] == "lab_report")
    payload = b"Unique synthetic text about a moonstone haemoglobin value."
    first = client.post(f"/api/documents/upload?source_id={source['source_id']}",
                        files={"file": ("note.txt", payload, "text/plain")})
    assert first.status_code == 200
    again = client.post(f"/api/documents/upload?source_id={source['source_id']}",
                        files={"file": ("note.txt", payload, "text/plain")})
    assert again.status_code == 400 and "already indexed" in again.json()["detail"]

    uploaded = first.json()["document_id"]
    assert client.delete(f"/api/documents/{uploaded}").json()["deleted"] is True

    run = client.post("/api/research", json={"question": "Check the lipid panel report for cholesterol values.", "workflow_variant": "B3"})
    assert run.status_code == 200
    passage_id = run.json()["evidence"][0]["passage_id"]
    document_id = get("SELECT document_id FROM passages WHERE passage_id=?", (passage_id,))["document_id"]
    blocked = client.delete(f"/api/documents/{document_id}")
    assert blocked.status_code == 409


def test_evaluation_results_endpoint():
    client = TestClient(app)
    data = client.get("/api/evaluation/results").json()
    assert data["rows"]
    assert {item["variant"] for item in data["variants"]} == {"B1", "B2", "B3"}
    assert all(item["runs"] == 3 for item in data["variants"])


def test_demo_pack_ingests_every_supported_format(isolated):
    from backend.app.demo_pack import ingest_pack

    result = ingest_pack()
    assert result["ingested"] == 5 and result["skipped"] == 0
    formats = {item["format"] for item in result["documents"]}
    assert formats == {".md", ".html", ".txt", ".docx", ".pdf"}
    assert all(item["passages"] >= 1 for item in result["documents"])
    pdf = next(item for item in result["documents"] if item["format"] == ".pdf")
    assert pdf["pages"] == 3
    markdown = next(item for item in result["documents"] if item["format"] == ".md")
    assert len(markdown["sections"]) >= 3

    again = ingest_pack()
    assert again["ingested"] == 0 and again["skipped"] == 5

    from backend.app.demo_pack import remove_pack

    removed = remove_pack()
    assert removed["sources"] == 5 and removed["documents"] == 5
    assert removed["passages"] >= 20 and removed["blocked"] == 0
    from backend.app.database import query

    assert query("SELECT COUNT(*) AS n FROM documents")[0]["n"] == 0


def test_upload_endpoint_and_health(isolated):
    client = TestClient(app)
    source = client.post("/api/sources", json={"name": "Upload source", "source_type": "demonstration", "permission_status": "approved"}).json()
    upload = client.post(f"/api/documents/upload?source_id={source['source_id']}", files={"file": ("notes.txt", b"A stored passage", "text/plain")})
    assert upload.status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"
