from __future__ import annotations

from ..database import audit, connect, new_id, now
from ..retrieval import retrieve


def retrieve_evidence(request_id: str, question: str, approved_only: bool, category: str, region: str | None, retry: int = 0) -> list[dict]:
    evidence = retrieve(question, approved_only, category, region)
    with connect() as db:
        for item in evidence:
            db.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?)", (new_id("EVD"), request_id, item["passage_id"], item["lexical_score"], item["semantic_score"], item["fused_score"], item["retrieval_method"], now()))
    audit(request_id, "Research and Retrieval Agent", "evidence_retrieved", {"count": len(evidence), "retry": retry, "retrieval": "BM25 + TF-IDF vector fusion", "approved_only": approved_only})
    return evidence
