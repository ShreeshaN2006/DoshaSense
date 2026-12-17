from __future__ import annotations

import json

from .agents.explainability_agent import explain
from .agents.query_agent import analyze
from .agents.research_agent import retrieve_evidence
from .agents.synthesis_agent import synthesize
from .agents.verification_agent import detect_conflicts, verify
from .database import audit, connect, new_id, now
from .schemas import ResearchRequest


def run(request: ResearchRequest) -> dict:
    request_id = new_id("REQ")
    plan = {"max_steps": 12, "max_retrieval_retries": 2, "max_report_revisions": 2, "max_tool_retries": 2, "states": ["RECEIVED", "VALIDATED", "PLANNED", "RETRIEVING", "VERIFYING", "DRAFTING", "PENDING_REVIEW"]}
    with connect() as db:
        db.execute("INSERT INTO research_requests VALUES (?,?,?,?,?,?,?,?,?,?,?)", (request_id, request.question, request.language, None, request.region, request.category, request.workflow_variant, "RECEIVED", json.dumps(plan), None, now()))
    audit(request_id, "Orchestrator", "state_transition", {"state": "RECEIVED"})
    analysis = analyze(request_id, request.question, request.language, request.region)
    with connect() as db:
        db.execute("UPDATE research_requests SET intent=?, language=?, region=?, status=?, plan_json=? WHERE request_id=?", (analysis["intent"], analysis["language"], analysis["region"], "VALIDATED", json.dumps(plan), request_id))
    audit(request_id, "Orchestrator", "plan_created", plan)
    evidence = retrieve_evidence(request_id, analysis.get("expanded_query", request.question), request.approved_only, request.category, analysis["region"])
    retries = 0
    if request.workflow_variant in {"B2", "B3"} and not evidence:
        retries = 1
        audit(request_id, "Orchestrator", "targeted_retrieval_retry", {"retry": retries, "reason": "initial evidence set empty"})
        evidence = retrieve_evidence(request_id, " ".join(analysis["entities"]) or request.question, request.approved_only, "general", analysis["region"], retries)
    claims = verify(request_id, evidence, request.workflow_variant)
    conflicts = detect_conflicts(request_id, evidence)
    draft = synthesize(request_id, request.question, analysis, evidence, claims, conflicts)
    explanation = explain(request_id, analysis, evidence, claims, conflicts)
    metrics = {"retrieved_passages": len(evidence), "claim_count": len(claims), "retries": retries, "abstained": not bool(evidence), "citation_coverage": round(sum(bool(item["passage_id"]) for item in claims) / max(len(claims), 1), 3)}
    with connect() as db:
        db.execute("UPDATE research_requests SET status='PENDING_REVIEW', metrics_json=? WHERE request_id=?", (json.dumps(metrics), request_id))
    audit(request_id, "Orchestrator", "state_transition", {"state": "PENDING_REVIEW", "metrics": metrics})
    return {"request_id": request_id, "analysis": analysis, "evidence": evidence, "claims": claims, "conflicts": conflicts, "explanation": explanation, "report": draft, "metrics": metrics}
