from __future__ import annotations

from ..config import REPORTS
from ..database import audit, connect, new_id, now
from ..languages import MESSAGES


def synthesize(request_id: str, question: str, analysis: dict, evidence: list[dict], claims: list[dict], conflicts: list[dict]) -> dict:
    language = analysis.get("language", "English")
    title, review_note, gap_note, passage_note = MESSAGES.get(language, MESSAGES["English"])
    lines = [f"# DoshaSense {title}", "", f"**Report check:** {question}", f"**Detected language:** {analysis['language']}", f"**Intent:** {analysis['intent']}", f"**Region:** {analysis.get('region') or 'Not specified'}", "**Status:** Draft — human review required", "", "> DoshaSense checks the internal consistency and evidence trail of Ayurvedic medical reports. It does not diagnose, prescribe, or replace the treating physician's judgement.", "", "## Summary of the check", "", "The indexed report passages were reviewed at passage level. The system reports what the records state and what they leave unverified; it does not present an unsupported clinical conclusion as an established finding.", "", review_note, "", "## Key findings", ""]
    for claim in claims:
        lines += [f"- **{claim['status']}** {claim['claim_text']} — `{claim['passage_id'] or 'no citation'}`"]
    lines += ["", "## Supporting evidence", ""]
    for item in evidence:
        lines += [f"### {item['passage_id']} · {item['title']}", f"Publisher: {item.get('publisher') or 'Unknown'} | Report type: {item['source_type']} | Region: {item.get('region') or 'Unknown'} | Date: {item.get('publication_date') or 'Unknown'}", f"Relevance: {item['fused_score']} · `{item['retrieval_method']}`", f"> {item['text']}", ""]
    lines += ["## Conflicting or missing evidence", ""]
    lines += [f"- {item['explanation']} (`{item['passage_a']}` vs `{item['passage_b']}`)" for item in conflicts] or ["- No conflict was detected by the bounded verification routine."]
    lines += ["", "## Limitations", "", f"- {gap_note}", "- Retrieval and lexical screening do not establish clinical truth, a diagnosis or a treatment decision.", "- Unknown dates are not treated as current.", "- Demonstration documents are synthetic and not real medical records.", "- Human review is required before relying on this dossier.", f"- {passage_note}", "", "## Sources", ""]
    lines += [f"- `{item['passage_id']}` — {item['title']} — source `{item['source_id']}`" for item in evidence] or ["- No source matched the permitted corpus."]
    markdown = "\n".join(lines)
    report_id = new_id("RPT")
    path = REPORTS / f"{report_id}.md"
    path.write_text(markdown, encoding="utf-8")
    with connect() as db:
        db.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?)", (report_id, request_id, markdown, "draft", 1, None, now(), now()))
    audit(request_id, "Answer Synthesis Agent", "draft_created", {"report_id": report_id, "claim_count": len(claims)})
    return {"report_id": report_id, "markdown": markdown}
