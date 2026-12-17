# DoshaSense Architecture

## Overview

DoshaSense is a local-first, agentic RAG (Retrieval-Augmented Generation) system for checking Ayurvedic medical reports against approved reference passages. It implements a six-agent orchestration pipeline with explicit state transitions, bounded retries, and a human review gate.

## System Architecture

```mermaid
graph TB
    subgraph Frontend
        UI[Browser UI]
    end

    subgraph Backend
        API[FastAPI Server]
        ORCH[Orchestrator]
        QA[Query Understanding Agent]
        RA[Research & Retrieval Agent]
        VA[Evidence Verification Agent]
        SA[Answer Synthesis Agent]
        EA[Explainability & Audit Agent]
        HRG[Human Review Gate]
        DB[(SQLite Database)]
        FS[File Storage]
    end

    UI -->|HTTP/JSON| API
    API --> ORCH
    ORCH --> QA
    ORCH --> RA
    ORCH --> VA
    ORCH --> SA
    ORCH --> EA
    ORCH --> HRG
    ORCH --> DB
    SA --> FS
    RA --> DB
    VA --> DB
    EA --> DB
    HRG --> DB
```

## Agent Responsibilities

### 1. Query Understanding Agent (`query_agent.py`)
- Language detection (English, Hindi, Kannada via Unicode script detection)
- Finite terminology expansion for Ayurvedic terms (no translation)
- Intent classification: lab_report_check, prakriti_assessment, prescription_review, report_consistency_check, general_report_review
- Entity extraction (cholesterol, triglyceride, prakriti, vata, pitta, kapha, pulse, digestion, ashwagandha, turmeric, dose)
- Region detection from query text
- Missing parameter identification

### 2. Research & Retrieval Agent (`research_agent.py`)
- Hybrid retrieval: BM25 (lexical) + TF-IDF cosine similarity (vector)
- Score fusion: 0.55 × normalized BM25 + 0.45 × TF-IDF
- Filters: approved-only sources, report type, region
- Top-k retrieval (default k=8)
- Evidence persistence with scores

### 3. Evidence Verification Agent (`verification_agent.py`)
- **Citation integrity check**: SHA-256 verification of stored passage vs retrieved
- **Deterministic lexical screening** (offline mode): NOT VERIFIED by default
- **Structured LLM judge** (optional): SUPPORTED / PARTIALLY SUPPORTED / CONTRADICTED / NOT VERIFIED
- Conflict detection: lexical opposition heuristics (e.g., "twice daily" vs "once daily")
- Bounded retries for empty evidence (B2/B3 variants)
- Abstention when no evidence retrieved (B3)

### 4. Answer Synthesis Agent (`synthesis_agent.py`)
- Draft dossier generation in Markdown
- Claim-level citations with passage IDs
- Evidence listing with metadata (source, date, region, relevance score)
- Conflict and gap documentation
- Explicit limitations section
- Report persistence with revision tracking

### 5. Explainability & Audit Agent (`explainability_agent.py`)
- Retrieval method explanation
- Verification method explanation
- Uncertainty collection from unverified claims
- Agent sequence recording
- Conflict count reporting

### 6. Human Review Gate (API endpoints)
- Draft report retrieval
- Revision editing (invalidates prior approval)
- Approve / Reject / Request Revision decisions
- Reviewer attribution and notes
- Audit trail integration

## Data Flow

```mermaid
sequenceDiagram
    participant User
    participant API
    participant Orchestrator
    participant QA
    participant RA
    participant VA
    participant SA
    participant EA
    participant HRG

    User->>API: POST /api/research {question, variant}
    API->>Orchestrator: run(request)
    Orchestrator->>QA: analyze(question)
    QA-->>Orchestrator: {language, intent, entities, region}
    Orchestrator->>RA: retrieve_evidence(expanded_query)
    RA-->>Orchestrator: evidence[passage_id, scores]
    Orchestrator->>VA: verify(evidence, variant)
    VA-->>Orchestrator: claims[status, explanation]
    VA-->>Orchestrator: conflicts[]
    Orchestrator->>SA: synthesize(question, analysis, evidence, claims, conflicts)
    SA-->>Orchestrator: {report_id, markdown}
    Orchestrator->>EA: explain(analysis, evidence, claims, conflicts)
    EA-->>Orchestrator: explanation
    Orchestrator->>HRG: store draft, await review
    Orchestrator-->>API: {request_id, evidence, claims, report, explanation, metrics}
    API-->>User: Response
```

## Database Schema

| Table | Purpose |
|-------|---------|
| `sources` | Registered knowledge sources with permission status |
| `documents` | Indexed documents with file metadata and hashes |
| `passages` | Extracted text chunks with page/section, SHA-256 |
| `research_requests` | Orchestrated queries with plan and metrics |
| `evidence` | Retrieved passages with lexical/semantic/fused scores |
| `claims` | Verified claims with status and explanations |
| `conflicts` | Detected passage conflicts |
| `audit_events` | Complete agent transition log |
| `reports` | Draft dossiers with revision control |
| `reviews` | Human review decisions |
| `report_revisions` | Full revision history |

## Retrieval Pipeline

```mermaid
graph LR
    Q[Query] --> T[Tokenize]
    T --> BM25[BM25 Okapi]
    T --> TFIDF[TF-IDF Vectorizer]
    BM25 --> LS[Lexical Scores]
    TFIDF --> SS[Semantic Scores]
    LS --> F[Fusion: 0.55×BM25 + 0.45×TF-IDF]
    SS --> F
    F --> R[Rank & Top-K]
    R --> E[Evidence Records]
```

## Configuration

Key configuration in `backend/app/config.py`:
- Data directories (documents, reports, database)
- Static file serving
- Path resolution from project root

Environment variables (`.env`):
- `DOSHASENSE_DATA_DIR` - Override data directory
- `DOSHASENSE_LLM_BASE_URL` - Optional LLM endpoint
- `DOSHASENSE_LLM_API_KEY` - Optional LLM key
- `DOSHASENSE_LLM_MODEL` - Optional LLM model

## Workflow Variants

| Variant | Retrieval | Verification | Retries | Abstention |
|---------|-----------|--------------|---------|------------|
| B1 | BM25+TF-IDF | Citation only | 0 | No |
| B2 | BM25+TF-IDF | Lexical screen | 1 | No |
| B3 | BM25+TF-IDF | Lexical screen | 1 | Yes |

## Security Boundaries

- Retrieved text treated as untrusted evidence
- No tool execution or autonomous browsing
- No clinical decision output
- Human review required for all dossiers
- Optional LLM provider with bounded retries and JSON validation