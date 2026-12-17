# RAG Pipeline Documentation

## Overview

DoshaSense implements a local, hybrid RAG pipeline combining BM25 lexical retrieval with TF-IDF vector similarity. The pipeline is designed for transparency, auditability, and conservative verification.

## Pipeline Stages

### 1. Document Ingestion

**Location**: `backend/app/ingestion.py`

```python
def save_document(source_id, filename, content, title=None, translated=False):
    # 1. Validate format (.pdf, .docx, .txt, .md, .html)
    # 2. Check file size (< 25 MB)
    # 3. Compute SHA-256 file hash
    # 4. Check for duplicates (same source + same hash)
    # 5. Save file to data/documents/
    # 6. Extract text by format
    # 7. Chunk with overlap
    # 8. Store passages with metadata
```

**Supported Formats**:
- **PDF**: Page-level extraction via PyMuPDF (fitz), page numbers preserved
- **DOCX**: Heading styles become sections; table rows become passages
- **TXT**: Single passage or chunked with overlap
- **Markdown**: `#`-`####` headings become sections; paragraphs become passages
- **HTML**: `<h1>`-`<h4>` become sections; `<p>` and `<li>` become passages

**Chunking Strategy**:
- Default size: 1000 characters
- Default overlap: 160 characters
- Break at word boundaries when possible
- Preserve section and page metadata per chunk

**Integrity**:
- File SHA-256 stored in `documents.file_hash`
- Passage SHA-256 stored in `passages.passage_hash`
- Verification agent re-computes and compares on every check

### 2. Query Processing

**Location**: `backend/app/agents/query_agent.py`

```python
def analyze(request_id, question, language, region):
    # 1. Language detection (Unicode script)
    # 2. Terminology expansion (finite Ayurvedic term map)
    # 3. Intent classification (keyword-based)
    # 4. Entity extraction (predefined clinical terms)
    # 5. Region detection (keyword-based)
    # 6. Missing parameter identification
```

**Terminology Expansion** (finite, inspectable):
- Hindi/Kannada script terms → English equivalents
- No translation of original passages
- Expansion added to query for retrieval only

### 3. Hybrid Retrieval

**Location**: `backend/app/retrieval.py`

```python
def retrieve(question, approved_only, category, region, limit=8):
    # 1. Build SQL filter (approved_only, source_type, region)
    # 2. Fetch candidate passages from SQLite
    # 3. Tokenize query and corpus (stopword removal)
    # 4. BM25 Okapi scores
    # 5. TF-IDF vectorization (1-2 grams)
    # 6. Cosine similarity vs query vector
    # 7. Normalize and fuse: 0.55 × BM25_norm + 0.45 × TF-IDF
    # 8. Filter zero-score passages
    # 9. Sort by fused score, return top-k
```

**Scoring Details**:
- BM25: `rank_bm25.BM25Okapi` with default parameters
- TF-IDF: `sklearn.feature_extraction.text.TfidfVectorizer`
  - tokenizer: custom (Unicode word chars, stopwords removed)
  - ngram_range: (1, 2)
  - No IDF smoothing (default)
- Normalization: BM25 normalized by max score in result set
- Fusion weights: 0.55 lexical, 0.45 semantic (fixed)

**Filters**:
- `approved_only`: Only sources with `permission_status='approved'`
- `category`: Match `sources.source_type` (lab_report, assessment, prescription, etc.)
- `region`: Match `sources.region` or NULL

### 4. Evidence Persistence

**Location**: `backend/app/agents/research_agent.py`

```python
def retrieve_evidence(request_id, question, approved_only, category, region, retry=0):
    evidence = retrieve(question, approved_only, category, region)
    # Store in evidence table with all scores
    for item in evidence:
        db.execute("INSERT INTO evidence VALUES (...)",
                   (evidence_id, request_id, passage_id,
                    lexical_score, semantic_score, fused_score,
                    retrieval_method, timestamp))
    audit(request_id, "Research and Retrieval Agent", "evidence_retrieved", ...)
    return evidence
```

### 5. Verification

**Location**: `backend/app/agents/verification_agent.py`

**Offline Mode (default)**:
```python
def check_claim(text, item, baseline=False, ...):
    # 1. Citation integrity: compare stored text + SHA-256
    # 2. Generate warnings (missing dates, region, etc.)
    # 3. Return NOT VERIFIED with explanation
    #    "Semantic verification unavailable. A real citation is not proof of support."
```

**Structured LLM Judge (optional)**:
- Requires `DOSHASENSE_LLM_BASE_URL`, `MODEL`, `API_KEY`
- System prompt: bounded judge, no diagnosis/prescription
- Output schema: `JudgeResult` (status, explanation, quote)
- Validates quote exists in source passage
- 3 retries with exponential backoff for transient errors

**Claim Proposals**:
- Default: first 6 evidence passages become claims
- Each claim: `{claim_text: passage_text, passage_id: passage_id}`
- Verification runs per claim

**Conflict Detection**:
- Pairwise passage comparison
- Heuristic: ≥6 shared words + opposing dose language ("twice daily" vs "once daily")
- Flagged for human review, not treated as proven contradiction

### 6. Synthesis

**Location**: `backend/app/agents/synthesis_agent.py`

Generates Markdown dossier with:
- Metadata (question, language, intent, region)
- Disclaimer (not diagnosis/prescription)
- Summary of check
- Claim list with status badges
- Evidence passages with scores and metadata
- Conflict documentation
- Limitations section
- Source list
- Persisted as `reports` table + `data/reports/{report_id}.md`

### 7. Explainability

**Location**: `backend/app/agents/explainability_agent.py`

Returns:
- Retrieval method description
- Verification method description
- Uncertainty list (explanations from non-SUPPORTED claims)
- Agent execution sequence
- Conflict count

## Evaluation Metrics

Recorded in `research_requests.metrics_json`:
- `retrieved_passages`: Count of evidence items
- `claim_count`: Number of claims generated
- `retries`: Retrieval retry attempts
- `abstained`: Boolean (B3 only, true when no evidence)
- `citation_coverage`: Fraction of claims with passage_id

Exported to `evaluation/results.csv`:
- Per-query, per-variant latency
- Recall@k, Precision@k, MRR
- Citation coverage
- Claim support precision (requires LLM judge)
- Conflict flags

## Limitations

1. **No semantic embeddings**: TF-IDF is a lightweight fallback
2. **No entailment verification**: Offline mode = NOT VERIFIED
3. **Keyword-based intent/entity**: Finite, not learned
4. **Synthetic corpus only**: No real medical data
5. **Single-language retrieval**: Expansion helps but no cross-lingual embeddings
6. **Fixed fusion weights**: Not tuned per domain