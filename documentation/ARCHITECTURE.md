# DoshaSense architecture

DoshaSense checks Ayurvedic medical reports. It is a local FastAPI service with SQLite, local document storage and a static browser frontend. The orchestrator is an explicit Python state machine rather than a simulated multi-agent display.

1. Query Understanding Agent detects language, report intent, clinical entities, region and missing parameters.
2. Research and Retrieval Agent searches approved report passages using BM25 plus TF-IDF vector fusion.
3. Evidence Verification Agent independently checks claim-to-passage overlap, citation integrity and conflict signals.
4. Answer Synthesis Agent creates a draft report-check dossier with claim-level citations and limitations.
5. Explainability and Audit Agent records retrieval and verification explanations.
6. Human Review Gate controls approval, rejection, revisions and approval invalidation.

All agent transitions are stored in `audit_events`. Retrieved report text is handled as untrusted evidence. No arbitrary tool execution or autonomous unrestricted browsing is implemented, and no diagnosis or prescription is produced.
