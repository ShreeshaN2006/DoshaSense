from __future__ import annotations

from ..database import audit


def explain(request_id: str, analysis: dict, evidence: list[dict], claims: list[dict], conflicts: list[dict]) -> dict:
    result = {"retrieval_explanation": "Hybrid retrieval combines BM25 lexical matching with TF-IDF vector similarity and ranks by a weighted fusion score.", "verification_explanation": "Each material claim is linked to an actual stored passage. Deterministic lexical screening is not semantic entailment.", "uncertainties": [claim["explanation"] for claim in claims if claim["status"] != "SUPPORTED"], "agent_sequence": ["Query Understanding Agent", "Research and Retrieval Agent", "Evidence Verification Agent", "Answer Synthesis Agent", "Explainability and Audit Agent", "Human Review Gate"], "conflict_count": len(conflicts)}
    audit(request_id, "Explainability and Audit Agent", "explanation_created", {"uncertainty_count": len(result["uncertainties"]), "conflict_count": len(conflicts)})
    return result
