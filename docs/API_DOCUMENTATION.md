# API Documentation

## Base URL
```
http://127.0.0.1:8000
```

## Authentication
None required (local prototype). All endpoints are open.

## Content Type
```
Content-Type: application/json
```

## Endpoints

### Health Check
```
GET /api/health
```
**Response**:
```json
{
  "status": "ok",
  "mode": "local_demo",
  "llm_configured": false
}
```

### Dashboard Summary
```
GET /api/dashboard
```
**Response**:
```json
{
  "counts": {
    "documents": 4,
    "passages": 4,
    "requests": 0,
    "evidence": 0,
    "unresolved_claims": 0,
    "draft_reports": 0
  },
  "categories": [
    {"source_type": "lab_report", "count": 1},
    {"source_type": "assessment", "count": 1},
    {"source_type": "prescription", "count": 1},
    {"source_type": "reference_text", "count": 1}
  ],
  "recent": []
}
```

---

## Source Management

### Register Source
```
POST /api/sources
```
**Request Body**:
```json
{
  "name": "string (required, 1-240 chars)",
  "publisher": "string (optional)",
  "source_type": "lab_report | assessment | prescription | clinical_note | reference_text | demonstration | other",
  "original_url": "string (optional)",
  "publication_date": "string (optional, ISO format)",
  "effective_date": "string (optional, ISO format)",
  "region": "string (optional)",
  "language": "string (default: English)",
  "licence_terms": "string (optional)",
  "permission_status": "pending | approved | excluded (default: pending)",
  "sensitive": "boolean (default: false)",
  "notes": "string (optional)"
}
```
**Response**: Created source object with `source_id`

### List Sources
```
GET /api/sources
```
**Response**: Array of source objects

---

## Document Management

### Upload Document
```
POST /api/documents/upload?source_id={source_id}
```
**Content-Type**: `multipart/form-data`
**Parameters**:
- `source_id` (query): Registered source ID
- `file` (form): Document file (max 25 MB)
- `title` (form, optional): Document title
- `translated` (form, optional): Boolean

**Supported Formats**: `.pdf`, `.docx`, `.txt`, `.md`, `.markdown`, `.html`, `.htm`

**Response**: Created document object with `document_id`, `passage_count`

**Errors**:
- `400`: Unsupported format, empty file, too large, duplicate (same source + hash), source not found

### List Documents
```
GET /api/documents
```
**Response**: Array of document objects with:
- `document_id`, `title`, `file_name`, `file_type`, `file_hash`
- `passage_count`, `page_count`, `section_count`
- `source_name`, `permission_status`, `source_type`
- `warning` (for layout-sensitive formats)

### Get Document Passages
```
GET /api/documents/{document_id}/passages
```
**Response**: Array of passage objects:
```json
{
  "passage_id": "PAS-...",
  "ordinal": 1,
  "text": "passage text",
  "page_number": 1,
  "section": "Section Name",
  "passage_hash": "sha256...",
  "translated": 0,
  "sensitive": 0
}
```

### Delete Document
```
DELETE /api/documents/{document_id}
```
**Constraints**: Fails (409) if document passages are cited by any evidence row

**Response**: `{"document_id": "...", "deleted": true}`

---

## Demonstration Pack

### Ingest Demo Pack
```
POST /api/demo/ingest
```
**Response**:
```json
{
  "ingested": 5,
  "skipped": 0,
  "passages": 30,
  "documents": [
    {
      "file": "01_prakriti_assessment_report.md",
      "status": "indexed",
      "format": ".md",
      "passages": 7,
      "pages": 0,
      "sections": [...],
      "hash": "50356b263f04b666",
      "warning": null,
      "preview": "..."
    },
    ...
  ]
}
```
Idempotent: re-running skips already-indexed files.

---

## Evidence Search

### Search Passages
```
GET /api/evidence/search?q={query}&category={category}&region={region}
```
**Parameters**:
- `q` (required): Search query
- `category` (optional, default: "general"): Report type filter
- `region` (optional): Region filter

**Response**: Array of evidence objects with scores:
```json
{
  "passage_id": "PAS-...",
  "text": "...",
  "title": "Document Title",
  "source_name": "Source Name",
  "source_type": "lab_report",
  "region": "India",
  "publication_date": "2024-01-15",
  "lexical_score": 12.34,
  "semantic_score": 0.85,
  "fused_score": 8.92,
  "retrieval_method": "BM25 + TF-IDF vector fusion",
  "page_number": 1,
  "section": "Section Name"
}
```

---

## Research Orchestration

### Start Research
```
POST /api/research
```
**Request Body** (`ResearchRequest`):
```json
{
  "question": "string (required, 8-2000 chars)",
  "language": "auto | English | Hindi | Kannada (default: auto)",
  "region": "string (optional)",
  "category": "string (default: general)",
  "approved_only": "boolean (default: true)",
  "workflow_variant": "B1 | B2 | B3 (default: B3)"
}
```

**Response**:
```json
{
  "request_id": "REQ-...",
  "analysis": {...},
  "evidence": [...],
  "claims": [...],
  "conflicts": [...],
  "explanation": {...},
  "report": {"report_id": "RPT-...", "markdown": "..."},
  "metrics": {
    "retrieved_passages": 3,
    "claim_count": 3,
    "retries": 0,
    "abstained": false,
    "citation_coverage": 1.0
  }
}
```

### Get Research Detail
```
GET /api/research/{request_id}
```
**Response**: Full research record with:
- `request`: Original request + analysis
- `evidence`: Full evidence with source metadata
- `claims`: All claims with verification details
- `conflicts`: Detected conflicts
- `audit`: Complete audit event chain
- `report`: Generated dossier

---

## Audit Trail

### Get Request Audit
```
GET /api/audit/{request_id}
```
**Response**: Array of audit events:
```json
{
  "event_id": "AUD-...",
  "request_id": "REQ-...",
  "agent": "Query Understanding Agent",
  "event_type": "query_analyzed",
  "details_json": "{...}",
  "created_at": "2026-11-18T10:30:00.000000+00:00"
}
```

---

## Report Management

### List Reports
```
GET /api/reports
```
**Response**: Array of report summaries with `report_id`, `question`, `status`, `revision`, `approved_revision`, timestamps

### Edit Report
```
PUT /api/reports/{report_id}
```
**Request Body** (`ReportEdit`):
```json
{"markdown": "updated markdown content"}
```
**Effects**: Increments revision, clears approval, writes to file
**Response**: Updated report object

### Review Report
```
POST /api/reports/{report_id}/review
```
**Request Body** (`ReviewRequest`):
```json
{
  "decision": "approved | rejected | revision_requested",
  "reviewer": "string (required, 1-120 chars)",
  "note": "string (optional)"
}
```
**Response**: Updated report object with new status

### Download Report PDF
```
GET /api/reports/{report_id}/pdf
```
**Response**: PDF file download (`application/pdf`)

---

## Evaluation

### Get Evaluation Results
```
GET /api/evaluation/results
```
**Response**:
```json
{
  "rows": [...],           // Raw CSV rows
  "variants": [            // Per-variant aggregates
    {
      "variant": "B3",
      "runs": 3,
      "latency": 0.13666,
      "recall": 0.667,
      "citation": 1.0,
      "support": 0.0,
      "precision": 0.667,
      "abstentions": 1
    }
  ],
  "charts": ["chart_latency.png", "chart_quality.png", "chart_queries.png"],
  "generated": "18 Nov 2026"
}
```

### Export Evaluation CSV
```
GET /api/evaluation/export
```
**Response**: CSV file download with all recorded runs

---

## Error Responses

All errors follow this format:
```json
{
  "detail": "Error description"
}
```

**Common Status Codes**:
- `200`: Success
- `400`: Bad request (validation, duplicate, etc.)
- `404`: Not found
- `409`: Conflict (e.g., document cited, cannot delete)
- `500`: Internal server error

---

## Example Usage

### Complete Flow: Check a Lipid Panel

```bash
# 1. Start research
curl -X POST http://127.0.0.1:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.",
    "language": "English",
    "region": "India",
    "category": "lab_report",
    "workflow_variant": "B3"
  }'

# 2. Get report ID from response, then review
curl -X POST http://127.0.0.1:8000/api/reports/RPT-.../review \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "approved",
    "reviewer": "Dr. Reviewer",
    "note": "Evidence supports findings"
  }'

# 3. Download PDF
curl http://127.0.0.1:8000/api/reports/RPT-.../pdf -o report.pdf
```

### Search Evidence Directly

```bash
curl "http://127.0.0.1:8000/api/evidence/search?q=cholesterol%20reference%20range&category=lab_report"
```

### Load Demo Pack

```bash
curl -X POST http://127.0.0.1:8000/api/demo/ingest
```