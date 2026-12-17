from __future__ import annotations

import csv
import io
import json
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .agents.synthesis_agent import synthesize
from .config import REPORTS, ROOT, STATIC
from .database import audit, connect, get, init_db, query
from .ingestion import save_document
from .orchestration import run
from .schemas import ReportEdit, ResearchRequest, ReviewRequest, SourceCreate

init_db()
@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="DoshaSense Ayurvedic Report Checker", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "mode": "local_demo", "llm_configured": bool(__import__("os").getenv("DOSHASENSE_LLM_API_KEY"))}


@app.get("/api/dashboard")
def dashboard() -> dict:
    with connect() as db:
        counts = {"documents": db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], "passages": db.execute("SELECT COUNT(*) FROM passages").fetchone()[0], "requests": db.execute("SELECT COUNT(*) FROM research_requests").fetchone()[0], "evidence": db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], "unresolved_claims": db.execute("SELECT COUNT(*) FROM claims WHERE status != 'SUPPORTED'").fetchone()[0], "draft_reports": db.execute("SELECT COUNT(*) FROM reports WHERE status != 'approved'").fetchone()[0]}
    return {"counts": counts, "categories": query("SELECT source_type, COUNT(*) AS count FROM sources GROUP BY source_type"), "recent": query("SELECT request_id, question, status, created_at FROM research_requests ORDER BY created_at DESC LIMIT 8")}


@app.post("/api/sources")
def create_source(source: SourceCreate) -> dict:
    from .database import new_id, now

    source_id = new_id("SRC")
    with connect() as db:
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (source_id, source.name, source.publisher, source.source_type, source.original_url, source.publication_date, source.effective_date, source.region, source.language, source.licence_terms, source.permission_status, int(source.sensitive), source.notes, now()))
    return get("SELECT * FROM sources WHERE source_id=?", (source_id,)) or {}


@app.get("/api/sources")
def list_sources() -> list[dict]:
    return query("SELECT * FROM sources ORDER BY created_at DESC")


@app.post("/api/documents/upload")
async def upload_document(source_id: str, file: UploadFile = File(...), title: str | None = None, translated: bool = False) -> dict:
    try:
        return save_document(source_id, file.filename or "upload", await file.read(), title, translated)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/documents")
def list_documents() -> list[dict]:
    return query("""SELECT d.*, s.name AS source_name, s.permission_status, s.source_type,
        (SELECT COUNT(*) FROM passages p WHERE p.document_id=d.document_id) AS passage_count,
        (SELECT COUNT(DISTINCT p.page_number) FROM passages p WHERE p.document_id=d.document_id AND p.page_number IS NOT NULL) AS page_count,
        (SELECT COUNT(DISTINCT p.section) FROM passages p WHERE p.document_id=d.document_id AND p.section IS NOT NULL AND p.section != '') AS section_count
        FROM documents d JOIN sources s ON s.source_id=d.source_id ORDER BY d.created_at DESC""")


@app.get("/api/documents/{document_id}/passages")
def document_passages(document_id: str) -> list[dict]:
    if not get("SELECT document_id FROM documents WHERE document_id=?", (document_id,)):
        raise HTTPException(status_code=404, detail="Document not found")
    return query("SELECT passage_id, ordinal, text, page_number, section, passage_hash, translated, sensitive FROM passages WHERE document_id=? ORDER BY ordinal", (document_id,))


@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str) -> dict:
    document = get("SELECT * FROM documents WHERE document_id=?", (document_id,))
    if not document:
        raise HTTPException(404, "Document not found")
    cited = get("SELECT COUNT(*) AS n FROM evidence WHERE passage_id IN (SELECT passage_id FROM passages WHERE document_id=?)", (document_id,))["n"]
    if cited:
        raise HTTPException(409, f"Document is cited by {cited} evidence rows and cannot be removed.")
    with connect() as db:
        db.execute("DELETE FROM passages WHERE document_id=?", (document_id,))
        db.execute("DELETE FROM documents WHERE document_id=?", (document_id,))
    Path(document["file_path"]).unlink(missing_ok=True)
    return {"document_id": document_id, "deleted": True}


@app.post("/api/demo/ingest")
def demo_ingest() -> dict:
    from .demo_pack import ingest_pack

    return ingest_pack()


@app.get("/api/evaluation/results")
def evaluation_results() -> dict:
    path = ROOT / "evaluation" / "results.csv"
    if not path.exists():
        return {"rows": [], "variants": [], "charts": [], "generated": None}
    with path.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["variant"], []).append(row)
    variants = []
    for variant in ("B1", "B2", "B3"):
        group = grouped.get(variant) or []
        if not group:
            continue
        variants.append({
            "variant": variant,
            "runs": len(group),
            "latency": round(sum(float(item["latency_seconds"]) for item in group) / len(group), 5),
            "recall": round(sum(float(item["recall_at_k"]) for item in group) / len(group), 4),
            "citation": round(sum(float(item["citation_coverage"]) for item in group) / len(group), 4),
            "support": round(sum(float(item["claim_support_precision"]) for item in group) / len(group), 4),
            "precision": round(sum(float(item["precision_at_k"]) for item in group) / len(group), 4),
            "abstentions": sum(item["abstained"] == "True" for item in group),
        })
    assets = ROOT / "presentation" / "assets"
    charts = [name for name in ("chart_latency.png", "chart_quality.png", "chart_queries.png")
              if (assets / name).exists()]
    return {"rows": rows, "variants": variants, "charts": charts,
            "generated": datetime.fromtimestamp(path.stat().st_mtime).strftime("%d %b %Y")}


@app.get("/api/evidence/search")
def evidence_search(q: str, category: str = "general", region: str | None = None) -> list[dict]:
    from .retrieval import retrieve

    return retrieve(q, True, category, region)


@app.post("/api/research")
def research(request: ResearchRequest) -> dict:
    return run(request)


@app.get("/api/research/{request_id}")
def research_detail(request_id: str) -> dict:
    request = get("SELECT * FROM research_requests WHERE request_id=?", (request_id,))
    if not request:
        raise HTTPException(404, "Research request not found")
    evidence = query("""SELECT e.*, p.text, p.page_number, p.section, p.passage_hash, p.translated, p.sensitive,
        d.title, d.document_id, s.source_id, s.name AS source_name, s.publisher, s.source_type, s.permission_status,
        s.original_url, s.publication_date, s.effective_date, s.region, s.language, s.licence_terms
        FROM evidence e JOIN passages p ON p.passage_id=e.passage_id JOIN documents d ON d.document_id=p.document_id
        JOIN sources s ON s.source_id=d.source_id WHERE e.request_id=? ORDER BY e.fused_score DESC""", (request_id,))
    claims = query("SELECT * FROM claims WHERE request_id=? ORDER BY created_at", (request_id,))
    conflicts = query("SELECT * FROM conflicts WHERE request_id=?", (request_id,))
    audit_events = query("SELECT * FROM audit_events WHERE request_id=? ORDER BY created_at", (request_id,))
    report = get("SELECT * FROM reports WHERE request_id=?", (request_id,))
    return {"request": request, "evidence": evidence, "claims": claims, "conflicts": conflicts, "audit": audit_events, "report": report}


@app.get("/api/audit/{request_id}")
def request_audit(request_id: str) -> list[dict]:
    return query("SELECT * FROM audit_events WHERE request_id=? ORDER BY created_at", (request_id,))


@app.get("/api/reports")
def list_reports() -> list[dict]:
    return query("SELECT r.report_id, r.request_id, r.status, r.revision, r.approved_revision, r.created_at, r.updated_at, q.question FROM reports r JOIN research_requests q ON q.request_id=r.request_id ORDER BY r.updated_at DESC")


@app.put("/api/reports/{report_id}")
def edit_report(report_id: str, edit: ReportEdit) -> dict:
    report = get("SELECT * FROM reports WHERE report_id=?", (report_id,))
    if not report:
        raise HTTPException(404, "Report not found")
    from .database import now

    revision = report["revision"] + 1
    with connect() as db:
        db.execute("UPDATE reports SET markdown=?, status='draft', revision=?, approved_revision=NULL, updated_at=? WHERE report_id=?", (edit.markdown, revision, now(), report_id))
        db.execute("INSERT INTO report_revisions VALUES (?,?,?,?)", (report_id, revision, edit.markdown, now()))
    audit(report["request_id"], "Human Review Gate", "approval_invalidated_by_edit", {"report_id": report_id, "revision": revision})
    (REPORTS / f"{report_id}.md").write_text(edit.markdown, encoding="utf-8")
    return get("SELECT * FROM reports WHERE report_id=?", (report_id,)) or {}


@app.post("/api/reports/{report_id}/review")
def review_report(report_id: str, review: ReviewRequest) -> dict:
    report = get("SELECT * FROM reports WHERE report_id=?", (report_id,))
    if not report:
        raise HTTPException(404, "Report not found")
    from .database import new_id, now

    with connect() as db:
        db.execute("INSERT INTO reviews VALUES (?,?,?,?,?,?,?)", (new_id("REV"), report_id, report["revision"], review.decision, review.reviewer, review.note, now()))
        db.execute("UPDATE reports SET status=?, approved_revision=? WHERE report_id=?", (review.decision, report["revision"] if review.decision == "approved" else None, report_id))
    audit(report["request_id"], "Human Review Gate", "review_decision", {"report_id": report_id, "decision": review.decision, "revision": report["revision"]})
    return get("SELECT * FROM reports WHERE report_id=?", (report_id,)) or {}


@app.get("/api/reports/{report_id}/pdf")
def report_pdf(report_id: str) -> Response:
    report = get("SELECT * FROM reports WHERE report_id=?", (report_id,))
    if not report:
        raise HTTPException(404, "Report not found")
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = []
    for line in report["markdown"].splitlines():
        if not line.strip():
            story.append(Spacer(1, 4))
        else:
            story.append(Paragraph(escape(line.lstrip("# ")).replace("`", ""), styles["Heading2"] if line.startswith("#") else styles["BodyText"]))
    document.build(story)
    return Response(buffer.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={report_id}.pdf"})


@app.get("/api/evaluation/export")
def evaluation_export() -> Response:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["request_id", "variant", "retrieved_passages", "claims", "retries", "abstained", "citation_coverage", "latency_seconds"])
    for item in query("SELECT request_id, workflow_variant, metrics_json FROM research_requests WHERE metrics_json IS NOT NULL"):
        metrics = json.loads(item["metrics_json"])
        writer.writerow([item["request_id"], item["workflow_variant"], metrics.get("retrieved_passages", 0), metrics.get("claim_count", 0), metrics.get("retries", 0), metrics.get("abstained", False), metrics.get("citation_coverage", 0), metrics.get("latency_seconds", "")])
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=evaluation.csv"})


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

ASSETS = ROOT / "presentation" / "assets"
if ASSETS.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS), name="assets")


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")
