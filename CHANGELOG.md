# Changelog

All notable changes to DoshaSense are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-18

### Added
- Initial release of DoshaSense agentic RAG assistant
- FastAPI backend with SQLite storage
- BM25 + TF-IDF hybrid retrieval (0.55/0.45 fusion)
- Six-agent orchestration pipeline:
  - Query Understanding Agent (language, intent, entity detection)
  - Research & Retrieval Agent (approved-source passage retrieval)
  - Evidence Verification Agent (citation integrity + conflict detection)
  - Answer Synthesis Agent (dossier generation with citations)
  - Explainability & Audit Agent (retrieval/verification explanations)
  - Human Review Gate (approval/rejection/revision workflow)
- Document ingestion for PDF, DOCX, TXT, Markdown, HTML
- SHA-256 hashing for file and passage integrity
- Chunking with configurable overlap (default 1000/160)
- Section and page number preservation
- Deduplication by file hash
- Demo corpus: 5 synthetic Ayurvedic documents
- Three workflow variants:
  - B1: Baseline retrieval + citations only
  - B2: Verification + bounded retries
  - B3: Full orchestration + abstention
- Evaluation framework with 9 recorded runs
- Static frontend with 9 workspace tabs
- Comprehensive test suite (9 tests passing)
- Documentation: API, Architecture, Evaluation, Limitations, Methodology, Tech Stack

### Security
- No external API calls required (local-first design)
- Optional LLM provider via environment variables only
- No authentication in prototype (deferred for production)

### Known Limitations
- Synthetic demonstration corpus only
- No semantic entailment verification (offline mode)
- Multilingual embedding quality not validated
- No multi-user authorization
- No real patient data processed