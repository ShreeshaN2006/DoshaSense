# Agent Workflow Documentation

## Orchestration Overview

The orchestrator (`backend/app/orchestration.py`) implements an explicit state machine with six agents and a human review gate. Each agent transition is recorded in the audit log.

## State Machine

```
RECEIVED → VALIDATED → PLANNED → RETRIEVING → VERIFYING → DRAFTING → PENDING_REVIEW
```

## Agent Definitions

### 1. Query Understanding Agent
**File**: `backend/app/agents/query_agent.py`
**Function**: `analyze(request_id, question, language, region)`

**Inputs**: Raw question, requested language, optional region
**Outputs**: 
- `language`: "English" | "Hindi" | "Kannada"
- `detected_language`: Unicode script detection result
- `expanded_query`: Original + terminology expansion
- `intent`: One of 5 categories
- `entities`: List of detected clinical terms
- `region`: Detected or provided region
- `missing_parameters`: List of gaps
- `clarification_needed`: Boolean

**Audit Event**: `query_analyzed`

### 2. Research & Retrieval Agent
**File**: `backend/app/agents/research_agent.py`
**Function**: `retrieve_evidence(request_id, question, approved_only, category, region, retry)`

**Inputs**: Expanded query, filter parameters, retry count
**Outputs**: List of evidence dicts with scores
**Side Effects**: 
- INSERT into `evidence` table
- Audit event: `evidence_retrieved`

**Retry Logic** (B2/B3 only):
- If initial evidence empty and variant in {B2, B3}
- Retry once with entity-only query
- Audit event: `targeted_retrieval_retry`

### 3. Evidence Verification Agent
**File**: `backend/app/agents/verification_agent.py`
**Functions**: 
- `verify(request_id, evidence, workflow, proposed)`
- `detect_conflicts(request_id, evidence)`
- `check_claim(text, item, baseline, request_id, provider)`

**Verification Modes**:
| Variant | Method | Retries | Abstention |
|---------|--------|---------|------------|
| B1 | Citation integrity only | 0 | No |
| B2 | Lexical screen + optional LLM | 1 | No |
| B3 | Lexical screen + optional LLM | 1 | Yes |

**Claim Status Values**:
- `SUPPORTED` - Every material part verified (LLM only)
- `PARTIALLY SUPPORTED` - Some parts verified (LLM only)
- `CONTRADICTED` - Explicit opposing text (LLM only)
- `NOT VERIFIED` - Default offline; citation integrity failed; or LLM unavailable

**Abstention** (B3 only):
- Triggered when `evidence` is empty after retries
- Creates single claim: "No verified answer can be established..."
- Status: `NOT VERIFIED`, method: `abstention`
- Metrics: `abstained: true`

**Conflict Detection**:
- Pairwise passage text comparison
- Heuristic: ≥6 shared words + opposing dose frequency
- Creates `conflicts` records with explanation
- Audit event: `conflict_screening`

**Audit Events**: `claims_checked`, `conflict_screening`, `invalid_citation_rejected`

### 4. Answer Synthesis Agent
**File**: `backend/app/agents/synthesis_agent.py`
**Function**: `synthesize(request_id, question, analysis, evidence, claims, conflicts)`

**Output**: Markdown dossier with:
1. Header (title, question, language, intent, region)
2. Disclaimer
3. Summary of check
4. Key findings (claims with status)
5. Supporting evidence (passages with metadata)
6. Conflicting/missing evidence
7. Limitations
8. Sources

**Side Effects**:
- INSERT into `reports` table
- Write `data/reports/{report_id}.md`
- Audit event: `draft_created`

### 5. Explainability & Audit Agent
**File**: `backend/app/agents/explainability_agent.py`
**Function**: `explain(request_id, analysis, evidence, claims, conflicts)`

**Output**:
- `retrieval_explanation`: Fixed text describing BM25+TF-IDF fusion
- `verification_explanation`: Fixed text about citation integrity vs semantic entailment
- `uncertainties`: List of explanations from non-SUPPORTED claims
- `agent_sequence`: Ordered list of 6 agents
- `conflict_count`: Integer

**Audit Event**: `explanation_created`

### 6. Human Review Gate
**API Endpoints**:
- `GET /api/reports` - List all reports
- `PUT /api/reports/{report_id}` - Edit markdown (increments revision, clears approval)
- `POST /api/reports/{report_id}/review` - Submit decision
- `GET /api/reports/{report_id}/pdf` - Download PDF

**Review Decisions**:
- `approved` - Sets `reports.status='approved'`, `approved_revision=current`
- `rejected` - Sets `reports.status='rejected'`
- `revision_requested` - Sets `reports.status='draft'`

**Edit Behavior**:
- Any edit increments `revision`
- Clears `approved_revision`
- Audit event: `approval_invalidated_by_edit`
- Writes new markdown to file

**Audit Event**: `review_decision`

## Orchestration Flow

```python
def run(request: ResearchRequest) -> dict:
    # 1. Create request_id, init plan
    request_id = new_id("REQ")
    plan = {...}
    INSERT research_requests (RECEIVED)
    audit(RECEIVED)

    # 2. Query Understanding
    analysis = analyze(...)
    UPDATE research_requests (VALIDATED, intent, language, region)
    audit(plan_created)

    # 3. Retrieval
    evidence = retrieve_evidence(...)
    retries = 0
    if variant in {B2, B3} and not evidence:
        retries = 1
        evidence = retrieve_evidence(..., retry=1)

    # 4. Verification
    claims = verify(request_id, evidence, variant)
    conflicts = detect_conflicts(request_id, evidence)

    # 5. Synthesis
    draft = synthesize(...)

    # 6. Explainability
    explanation = explain(...)

    # 7. Metrics & Final State
    metrics = {...}
    UPDATE research_requests (PENDING_REVIEW, metrics_json)
    audit(PENDING_REVIEW)

    return {request_id, analysis, evidence, claims, conflicts, explanation, report, metrics}
```

## Audit Trail

Every agent transition creates an `audit_events` record:

| Field | Description |
|-------|-------------|
| `event_id` | Unique identifier (AUD-...) |
| `request_id` | Links to research_requests |
| `agent` | Agent name (e.g., "Query Understanding Agent") |
| `event_type` | Transition type (e.g., "query_analyzed") |
| `details_json` | Structured event data |
| `created_at` | ISO timestamp |

**Querying Audit Trail**:
- `GET /api/audit/{request_id}` - Full event chain
- `GET /api/research/{request_id}` - Includes audit in response
- Frontend: Audit tab shows chronological events

## Error Handling

| Scenario | Behavior |
|----------|----------|
| Empty evidence (B1) | Creates claims from empty set → abstention-like NOT VERIFIED |
| Empty evidence (B2/B3) | One retry with entity query; if still empty → abstention (B3) |
| LLM unavailable | Falls back to offline mode (NOT VERIFIED) |
| LLM quote validation fails | Marks claim NOT VERIFIED, logs error |
| Citation integrity fails | Claim status NOT VERIFIED, explanation notes failure |
| Database error | Transaction rollback, exception propagated |

## Configuration

Workflow variant controlled by `ResearchRequest.workflow_variant`:
- Default: "B3"
- Options: "B1", "B2", "B3"

Plan parameters (in `orchestration.py`):
- `max_steps`: 12
- `max_retrieval_retries`: 2
- `max_report_revisions`: 2
- `max_tool_retries`: 2