from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.database import init_db
from backend.app.orchestration import run
from backend.app.retrieval import retrieve
from backend.app.schemas import ResearchRequest


QUERIES = [
    {"question": "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.", "expected": ["cholesterol", "triglyceride"]},
    {"question": "Does the Prakriti assessment agree with the pulse and digestion findings recorded in the same report?", "expected": ["prakriti", "pulse"]},
    {"question": "What did the cartilage biopsy of the lunar algal specimen show?", "expected": ["cartilage", "specimen"]},
]


def main() -> None:
    init_db()
    Path("evaluation/results.csv").parent.mkdir(exist_ok=True)
    with Path("evaluation/results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["query", "variant", "latency_seconds", "passages", "claims", "abstained", "citation_coverage", "recall_at_k", "precision_at_k", "mrr", "claim_support_precision", "conflict_flags"])
        for item in QUERIES:
            question = item["question"]
            for variant in ("B1", "B2", "B3"):
                started = time.perf_counter()
                result = run(ResearchRequest(question=question, workflow_variant=variant, region="India"))
                metrics = result["metrics"]
                retrieved = retrieve(question, True, "general", "India")
                relevant = [item for result_item in retrieved if any(term in result_item["text"].casefold() for term in item["expected"])]
                recall = 1.0 if relevant else 0.0
                precision = round(len(relevant) / max(len(retrieved), 1), 3)
                mrr = round(1 / (next((index + 1 for index, result_item in enumerate(retrieved) if result_item in relevant), 999)), 3) if relevant else 0.0
                supported = sum(claim["status"] == "SUPPORTED" for claim in result["claims"])
                support_precision = round(supported / max(len(result["claims"]), 1), 3)
                writer.writerow([question, variant, round(time.perf_counter() - started, 5), metrics["retrieved_passages"], metrics["claim_count"], metrics["abstained"], metrics["citation_coverage"], recall, precision, mrr, support_precision, len(result["conflicts"])])
    print("Wrote evaluation/results.csv. This is a demonstration evaluation, not evidence of clinical effectiveness.")


if __name__ == "__main__":
    main()
