from __future__ import annotations

import math
import re
from collections import Counter

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .database import query

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "what", "which", "does", "this", "that", "about", "evidence", "source", "sources", "find", "show", "please"}


def tokenize(text: str) -> list[str]:
    return [word.casefold() for word in re.findall(r"[\wÀ-ÖØ-öø-ÿ]+", text) if word.casefold() not in STOP]


def retrieve(question: str, approved_only: bool = True, category: str | None = None, region: str | None = None, limit: int = 8) -> list[dict]:
    clauses = ["1=1"]
    values: list[str] = []
    if approved_only:
        clauses.append("s.permission_status='approved'")
    if category and category != "general":
        clauses.append("s.source_type=?")
        values.append(category)
    if region:
        clauses.append("(s.region=? OR s.region IS NULL)")
        values.append(region)
    documents = query(f"""SELECT p.*, d.title, d.document_id, d.version, s.source_id, s.name AS source_name,
        s.publisher, s.source_type, s.permission_status, s.original_url, s.publication_date, s.effective_date,
        s.region, s.language, s.licence_terms, s.sensitive AS source_sensitive
        FROM passages p JOIN documents d ON d.document_id=p.document_id JOIN sources s ON s.source_id=d.source_id
        WHERE {' AND '.join(clauses)}""", tuple(values))
    if not documents or not tokenize(question):
        return []
    corpus = [tokenize(item["text"]) for item in documents]
    query_tokens = tokenize(question)
    bm25 = BM25Okapi(corpus)
    lexical_scores = bm25.get_scores(query_tokens)
    vectorizer = TfidfVectorizer(tokenizer=tokenize, token_pattern=None, ngram_range=(1, 2))
    matrix = vectorizer.fit_transform([item["text"] for item in documents])
    semantic_scores = cosine_similarity(vectorizer.transform([question]), matrix).ravel()
    ranked = []
    for index, item in enumerate(documents):
        lexical = float(lexical_scores[index])
        semantic = float(semantic_scores[index])
        if lexical <= 0 and semantic <= 0:
            continue
        item = dict(item)
        item.update({"lexical_score": round(lexical, 5), "semantic_score": round(semantic, 5), "fused_score": round((lexical / max(max(lexical_scores), 1)) * 0.55 + semantic * 0.45, 5), "retrieval_method": "BM25 + TF-IDF vector fusion"})
        ranked.append(item)
    return sorted(ranked, key=lambda item: item["fused_score"], reverse=True)[:limit]
