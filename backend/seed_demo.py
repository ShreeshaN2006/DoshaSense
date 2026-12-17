from __future__ import annotations

import hashlib
from pathlib import Path

from backend.app.config import DOCUMENTS
from backend.app.database import connect, get, init_db, new_id, now


RECORDS = [
    ("Synthetic Ayurvedic Lipid Panel Report", "lab_report", "India", "DEMONSTRATION MATERIAL — NOT A REAL LABORATORY REPORT. The fasting lipid panel recorded for the demonstration patient gives total cholesterol 232 mg/dL, LDL cholesterol 141 mg/dL, HDL cholesterol 44 mg/dL and triglycerides 148 mg/dL. The reporting laboratory marks total cholesterol as above range against its 200 mg/dL reference limit and records the sample as fasting. The report carries no collection date and no laboratory accreditation number, so its currency and provenance cannot be established.", "Synthetic local material; not a real laboratory report.", 0),
    ("Synthetic Prakriti Assessment Record", "assessment", "India", "DEMONSTRATION MATERIAL — NOT A REAL CLINICAL ASSESSMENT. Prakriti is recorded as Vata-Pitta with Kapha involvement in the digestive history. The pulse record describes a Vata-predominant rhythm, the digestion record notes irregular appetite with bloating, and the sleep record notes light and broken sleep. The assessment concludes that the Prakriti record agrees with the pulse and digestion findings, but the concluding paragraph is not linked to any individual observation.", "Synthetic local material; not a real assessment record.", 1),
    ("Synthetic Prescription Reconciliation Note", "prescription", "India", "DEMONSTRATION MATERIAL — NOT A REAL PRESCRIPTION. The reconciliation note records Ashwagandha churna 5 ml twice daily after meals and a Dashamoola decoction once daily before food for fourteen days. It records the prescriber, the dispensing date and the batch number, but not the patient weight, the indication or any follow-up instruction. The note also states that the churna dose was carried forward from an earlier prescription that is not attached.", "Synthetic local material; not a real prescription.", 1),
    ("Synthetic Clinical Reference Range Note", "reference_text", "India", "DEMONSTRATION MATERIAL — NOT AN OFFICIAL CLINICAL GUIDELINE. A clinical reference note states that total cholesterol within range is below 200 mg/dL, that triglycerides within range are below 150 mg/dL, and that a fasting sample is required before either value is interpreted. The same note records the Ashwagandha churna dose as once daily in the reference formulary and requires that any divergence from the formulary be justified in the case record.", "Synthetic local material; not an official guideline.", 0),
]


def seed() -> dict:
    init_db()
    if get("SELECT source_id FROM sources WHERE publisher='DoshaSense synthetic corpus' LIMIT 1"):
        return {"sources": 0, "documents": 0, "passages": 0}
    counts = {"sources": 0, "documents": 0, "passages": 0}
    for title, source_type, region, text, note, sensitive in RECORDS:
        source_id = new_id("SRC")
        document_id = new_id("DOC")
        filename = title.replace(" ", "_") + ".txt"
        path = DOCUMENTS / f"{document_id}_{filename}"
        path.write_text(text, encoding="utf-8")
        timestamp = now()
        with connect() as db:
            db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (source_id, title, "DoshaSense synthetic corpus", source_type, None, None, None, region, "English", note, "approved", sensitive, "Synthetic demonstration only.", timestamp))
            db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?,?)", (document_id, source_id, title, filename, str(path), ".txt", hashlib.sha256(text.encode()).hexdigest(), "1", "ok", "Synthetic demonstration document.", timestamp))
            db.execute("INSERT INTO passages VALUES (?,?,?,?,?,?,?,?,?)", (new_id("PAS"), document_id, 1, text, None, None, hashlib.sha256(text.encode()).hexdigest(), 0, sensitive))
        counts = {"sources": counts["sources"] + 1, "documents": counts["documents"] + 1, "passages": counts["passages"] + 1}
    return counts


if __name__ == "__main__":
    print(seed())
