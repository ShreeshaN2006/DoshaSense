from __future__ import annotations

import re

from ..database import audit
from ..languages import detect, expand


def analyze(request_id: str, question: str, requested_language: str = "auto", region: str | None = None) -> dict:
    if requested_language != "auto":
        language = requested_language
    elif re.search(r"[\u0900-\u097F]", question):
        language = "Hindi"
    elif re.search(r"[\u0C80-\u0CFF]", question):
        language = "Kannada"
    else:
        language = "English"
    lowered = expand(question).casefold()
    if re.search(r"\b(cholesterol|triglyceride\w*|lipid|haemoglobin|hemoglobin|creatinine|blood sugar|thyroid|panel|range)\b", lowered):
        intent = "lab_report_check"
    elif re.search(r"\b(prakriti|vikriti|vata|pitta|kapha|dosha|pulse|agni|digestion)\b", lowered):
        intent = "prakriti_assessment"
    elif re.search(r"\b(prescription|dose|dosage|medicine|tablet|churna|kashayam|decoction)\b", lowered):
        intent = "prescription_review"
    elif any(word in lowered for word in ("report", "finding", "observation", "record")):
        intent = "report_consistency_check"
    else:
        intent = "general_report_review"
    entities = [term for term in ("cholesterol", "triglyceride", "prakriti", "vata", "pitta", "kapha", "pulse", "digestion", "ashwagandha", "turmeric", "dose") if term in lowered]
    detected_region = region
    if not detected_region:
        for name, pattern in [("India", r"\b(india|indian)\b"), ("Karnataka", r"\b(karnataka|bengaluru|bangalore)\b"), ("United States", r"\b(usa|us|united states)\b"), ("European Union", r"\b(eu|european union)\b"), ("United Kingdom", r"\b(uk|united kingdom)\b")]:
            if re.search(pattern, lowered):
                detected_region = name
                break
    missing = []
    if intent == "general_report_review" and not entities:
        missing.append("report type")
    result = {"language": language, "detected_language": detect(question), "expanded_query": expand(question), "intent": intent, "entities": entities, "region": detected_region, "missing_parameters": missing, "clarification_needed": bool(missing), "language_method": "Unicode-script detection and finite terminology expansion; not general translation"}
    audit(request_id, "Query Understanding Agent", "query_analyzed", result)
    return result
