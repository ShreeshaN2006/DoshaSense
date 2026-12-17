# Methodology

Documents are extracted, normalized, chunked with overlap, and stored with document and passage SHA-256 hashes. Page numbers are preserved for PDF extraction and sections for DOCX headings when available.

BM25 provides lexical retrieval. A local TF-IDF vectorizer provides a lightweight vector-similarity retrieval path without downloading a large model. The two scores are normalized and fused. This is a practical local fallback, not a claim of multilingual embedding validation.

Verification is intentionally conservative. B1 records citations without claim verification. B2 and B3 run an independent deterministic lexical screen and label the claim `SUPPORTED`, `PARTIALLY SUPPORTED`, or `NOT VERIFIED`; the explanation explicitly states that this is not semantic entailment. A configured future verifier can replace this component.
