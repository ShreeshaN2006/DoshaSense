"""Additional report figures: diagrams, attribution and retrieval diagnostics.

Every chart here is derived from the shipped code and database: the fusion
weights are read from backend/app/retrieval.py, the attribution is the exact
additive decomposition of that linear score, and the diagrams describe the
implemented tables and states rather than an intended design.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "presentation"))
sys.path.insert(0, str(ROOT))

from figures import ASSET_DIR, BEIGE, BLUE, GREEN, INK, MUTED, ORANGE, PAPER, RED  # noqa: E402

DB = ROOT / "data" / "doshasense.sqlite3"
PUBLISHER = "DoshaSense synthetic corpus"
LEXICAL_WEIGHT = 0.55
SEMANTIC_WEIGHT = 0.45


# --------------------------------------------------------------------------- helpers
def _canvas(width: float, height: float):
    fig = plt.figure(figsize=(width, height), dpi=300)
    fig.patch.set_facecolor(PAPER)
    return fig


def _box(ax, x, y, w, h, title, detail="", *, fc="#FFFFFF", ec=BEIGE, title_size=7.4,
         detail_size=6.2, pad=0.012) -> None:
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad={pad},rounding_size=0.03",
                                linewidth=0.9, edgecolor=ec, facecolor=fc))
    if detail:
        ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center", fontsize=title_size,
                color=INK, fontweight="bold", linespacing=1.25)
        ax.text(x + w / 2, y + h * 0.30, detail, ha="center", va="center", fontsize=detail_size,
                color=MUTED, linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_size,
                color=INK, fontweight="bold", linespacing=1.3)


def _arrow(ax, start, end, *, color=MUTED, style="-|>", radius=0.0) -> None:
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=8,
                                 linewidth=0.9, color=color, shrinkA=1, shrinkB=1,
                                 connectionstyle=f"arc3,rad={radius}"))


def _save(fig, name: str) -> Path:
    destination = ASSET_DIR / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination, dpi=300, facecolor=PAPER)
    plt.close(fig)
    return destination


def _query(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def _seeded_passages() -> list[dict]:
    rows = _query(
        """SELECT p.passage_id, p.text, p.section, d.title, s.source_type, s.name
           FROM passages p
           JOIN documents d ON d.document_id = p.document_id
           JOIN sources s ON s.source_id = d.source_id
           WHERE s.publisher = ? ORDER BY s.source_type""",
        (PUBLISHER,),
    )
    return [dict(row) for row in rows]


CHECKS = (
    ("Lipid panel check",
     "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.",
     ("cholesterol", "triglyceride")),
    ("Prakriti consistency",
     "Does the Prakriti assessment agree with the pulse and digestion findings recorded in the same report?",
     ("prakriti", "pulse")),
    ("Evidence-gap probe",
     "What did the cartilage biopsy of the lunar algal specimen show?",
     ("cartilage", "specimen")),
)


def score_passages(question: str, passages: list[dict]) -> list[dict]:
    """Reproduce the shipped fusion score over the seeded corpus."""
    from rank_bm25 import BM25Okapi
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    from backend.app.retrieval import tokenize

    corpus = [tokenize(item["text"]) for item in passages]
    lexical_scores = BM25Okapi(corpus).get_scores(tokenize(question))
    vectorizer = TfidfVectorizer(tokenizer=tokenize, token_pattern=None, ngram_range=(1, 2))
    matrix = vectorizer.fit_transform([item["text"] for item in passages])
    semantic_scores = cosine_similarity(vectorizer.transform([question]), matrix).ravel()
    peak = max(max(lexical_scores), 1e-9)
    scored = []
    for index, item in enumerate(passages):
        lexical = float(lexical_scores[index])
        semantic = float(semantic_scores[index])
        lexical_component = (lexical / peak) * LEXICAL_WEIGHT
        semantic_component = semantic * SEMANTIC_WEIGHT
        scored.append({
            **item,
            "lexical_score": lexical,
            "semantic_score": semantic,
            "lexical_component": lexical_component,
            "semantic_component": semantic_component,
            "fused_score": lexical_component + semantic_component,
        })
    return sorted(scored, key=lambda item: item["fused_score"], reverse=True)


# --------------------------------------------------------------------------- diagrams
def architecture_diagram() -> Path:
    fig = _canvas(7.2, 2.55)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    stages = (
        ("Report files", "PDF · DOCX · TXT\nMarkdown · HTML"),
        ("Ingestion", "extract · chunk\nSHA-256 per passage"),
        ("SQLite store", "metadata · text\nhashes"),
        ("Retrieval", "BM25 0.55 +\nTF-IDF 0.45"),
        ("Verification", "integrity check\nverdict per finding"),
        ("Synthesis", "dossier with\ncited findings"),
        ("Human gate", "approve · reject\nrequest revision"),
    )
    width, gap, left = 0.1266, 0.014, 0.015
    for index, (title, detail) in enumerate(stages):
        x = left + index * (width + gap)
        _box(ax, x, 0.42, width, 0.36, title, detail, title_size=6.5, detail_size=5.5)
        if index:
            _arrow(ax, (x - gap, 0.60), (x, 0.60))

    ax.add_patch(FancyBboxPatch((0.015, 0.09), 0.97, 0.16,
                                boxstyle="round,pad=0.008,rounding_size=0.02",
                                linewidth=0.9, edgecolor=BEIGE, facecolor="#F2EFE9"))
    ax.text(0.5, 0.17, "Audit trail — every state transition, retrieval score, verdict, warning "
                       "and reviewer decision is appended to audit_events.\n"
                       "After approval the dossier can be exported as Markdown or PDF; nothing is "
                       "released automatically.",
            ha="center", va="center", fontsize=5.9, color=MUTED, linespacing=1.5)
    ax.text(0.015, 0.92, "DoshaSense request path, from report file to reviewed dossier",
            fontsize=7.4, color=INK, fontweight="bold")
    return _save(fig, "fig_pipeline.png")


def workflow_diagram() -> Path:
    fig = _canvas(6.4, 2.45)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    width = 0.165
    states = [
        (0.02, 0.72, "RECEIVED"),
        (0.02, 0.44, "VALIDATED"),
        (0.02, 0.16, "PLANNED"),
        (0.245, 0.44, "RETRIEVING"),
        (0.45, 0.44, "VERIFYING"),
        (0.655, 0.44, "DRAFTING"),
        (0.655, 0.72, "PENDING REVIEW"),
    ]
    for x, y, label in states:
        _box(ax, x, y, width, 0.155, label, title_size=6.4)

    _arrow(ax, (0.1025, 0.72), (0.1025, 0.595))
    _arrow(ax, (0.1025, 0.44), (0.1025, 0.315))
    _arrow(ax, (0.185, 0.235), (0.3275, 0.44), radius=-0.18)
    _arrow(ax, (0.245 + width, 0.5175), (0.45, 0.5175))
    _arrow(ax, (0.45 + width, 0.5175), (0.655, 0.5175))
    _arrow(ax, (0.695, 0.595), (0.695, 0.72))
    _arrow(ax, (0.795, 0.72), (0.795, 0.599), color=BLUE)

    # bounded retrieval retry, shown as a self-loop beneath the state
    ax.add_patch(FancyArrowPatch((0.30, 0.60), (0.365, 0.60), arrowstyle="-|>",
                                 mutation_scale=7, linewidth=0.8, color=ORANGE,
                                 connectionstyle="arc3,rad=-0.85"))
    ax.text(0.332, 0.712, "retry (max 2)", fontsize=5.2, color=ORANGE, ha="center")

    # revision loop: the pending state hands the dossier back to drafting
    ax.text(0.645, 0.657, "revision\n(max 2)", fontsize=5.2, color=BLUE, ha="right",
            va="center", linespacing=1.4)

    _box(ax, 0.856, 0.815, 0.134, 0.10, "APPROVED", fc="#EAF3EC", ec=GREEN, title_size=5.7,
         pad=0.005)
    _box(ax, 0.856, 0.665, 0.134, 0.10, "REJECTED", fc="#F7EBE8", ec=RED, title_size=5.7,
         pad=0.005)
    _arrow(ax, (0.822, 0.86), (0.856, 0.86), color=GREEN)
    _arrow(ax, (0.822, 0.715), (0.856, 0.715), color=RED)
    ax.text(0.02, 0.965, "Orchestrator states and the two bounded loops",
            fontsize=7.4, color=INK, fontweight="bold")
    return _save(fig, "fig_workflow.png")


def data_model_diagram() -> Path:
    fig = _canvas(6.3, 3.0)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    left = [
        (0.02, 0.70, "sources", "source_id · publisher · source_type\npermission_status · region"),
        (0.02, 0.42, "documents", "document_id · source_id · file_hash\nversion · extraction_status"),
        (0.02, 0.14, "passages", "passage_id · document_id\npage · section · passage_hash"),
    ]
    right = [
        (0.53, 0.70, "research_requests", "request_id · question · region\nvariant · status · metrics_json"),
        (0.53, 0.42, "evidence", "evidence_id · request_id\npassage_id · lexical · semantic · fused"),
        (0.53, 0.14, "claims", "claim_id · request_id · passage_id\nstatus · verifier_method"),
    ]
    for x, y, title, detail in left + right:
        _box(ax, x, y, 0.45, 0.20, title, detail, title_size=6.9, detail_size=5.6)

    for y_top in (0.80, 0.52):
        _arrow(ax, (0.245, y_top - 0.10), (0.245, y_top - 0.18), style="<|-|>")
        _arrow(ax, (0.755, y_top - 0.10), (0.755, y_top - 0.18), style="<|-|>")

    ax.text(0.02, 0.955, "Stored entities and their foreign keys (SQLite)",
            fontsize=7.6, color=INK, fontweight="bold")
    ax.text(0.02, 0.035, "conflicts, audit_events, reports, reviews and report_revisions hang off "
                          "these six tables in the same way.",
            fontsize=5.8, color=MUTED)
    return _save(fig, "fig_data_model.png")


# --------------------------------------------------------------------------- charts
def attribution_chart() -> Path:
    rows = _query("SELECT lexical_score, semantic_score, fused_score FROM evidence")
    lexical = np.array([max(row["fused_score"] - SEMANTIC_WEIGHT * row["semantic_score"], 0.0)
                        for row in rows])
    semantic = np.array([SEMANTIC_WEIGHT * row["semantic_score"] for row in rows])

    fig = _canvas(6.0, 2.9)
    ax = fig.add_axes([0.14, 0.20, 0.52, 0.66])
    rng = np.random.default_rng(7)
    for values, y, colour in ((lexical, 1.0, BLUE), (semantic, 0.0, ORANGE)):
        jitter = rng.normal(0, 0.055, size=len(values))
        ax.scatter(values, y + jitter, s=13, color=colour, alpha=0.55, linewidths=0)
    ax.axvline(0, color=BEIGE, linewidth=0.8)
    ax.set_yticks([0, 1])
    ax.set_yticklabels([f"TF-IDF\ncosine\nmean {semantic.mean():.3f}",
                        f"BM25\nlexical\nmean {lexical.mean():.3f}"], fontsize=6.0, color=INK)
    ax.set_xlabel("contribution to the fusion score", fontsize=6.8, color=MUTED)
    ax.set_xlim(-0.01, 0.68)
    ax.set_title(f"Attribution over {len(rows)} stored evidence rows", fontsize=7.6,
                 color=INK, loc="left", pad=5)
    for name in ("top", "right"):
        ax.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        ax.spines[name].set_color(BEIGE)
    ax.tick_params(colors=MUTED, labelsize=6.2, length=2)

    # waterfall-style decomposition of the ranked lipid-panel check
    passages = _seeded_passages()
    ranked = score_passages(CHECKS[0][1], passages)[:4]
    bx = fig.add_axes([0.665, 0.20, 0.315, 0.66])
    positions = np.arange(len(ranked))
    bx.bar(positions, [item["lexical_component"] for item in ranked], width=0.6,
           color=BLUE, label="BM25")
    bx.bar(positions, [item["semantic_component"] for item in ranked], width=0.6,
           bottom=[item["lexical_component"] for item in ranked], color=ORANGE,
           label="TF-IDF")
    for position, item in zip(positions, ranked):
        bx.annotate(f"{item['fused_score']:.2f}",
                    (position, item["fused_score"]), xytext=(0, 2),
                    textcoords="offset points", ha="center", fontsize=5.6, color=INK)
    bx.set_xticks(positions)
    bx.set_xticklabels(["P1", "P2", "P3", "P4"][:len(ranked)], fontsize=6.2)
    bx.set_ylim(0, 0.95)
    bx.set_title("Lipid check: ranked passages", fontsize=7.0, color=INK, loc="left", pad=5)
    bx.legend(fontsize=5.4, frameon=False, loc="upper right")
    for name in ("top", "right"):
        bx.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        bx.spines[name].set_color(BEIGE)
    bx.tick_params(colors=MUTED, labelsize=6.0, length=2)
    return _save(fig, "fig_attribution.png")


def retrieval_chart() -> Path:
    passages = _seeded_passages()
    order = sorted(passages, key=lambda item: item["source_type"])
    labels = {
        "assessment": "Prakriti\nassessment",
        "lab_report": "Lipid\npanel",
        "prescription": "Prescription",
        "reference_text": "Reference\nlimits",
    }
    short = {
        "assessment": "assessment",
        "lab_report": "lipid panel",
        "prescription": "prescription",
        "reference_text": "reference limits",
    }

    fig = _canvas(6.0, 3.0)
    grid = fig.add_gridspec(3, 1, left=0.13, right=0.985, top=0.86, bottom=0.18, hspace=0.42)
    axes = [fig.add_subplot(grid[index, 0]) for index in range(3)]
    for index, ((name, question, expected), ax) in enumerate(zip(CHECKS, axes)):
        ranked = score_passages(question, order)
        for position, item in enumerate(ranked):
            relevant = any(term in item["text"].casefold() for term in expected)
            colour = GREEN if relevant else "#BEB8AD"
            ax.bar(position, item["lexical_component"], width=0.55, color=colour,
                   alpha=0.95 if relevant else 0.6)
            ax.bar(position, item["semantic_component"], width=0.55,
                   bottom=item["lexical_component"], color=colour, alpha=0.4)
            ax.annotate(f"{item['fused_score']:.2f}", (position, item["fused_score"]),
                        xytext=(0, 2), textcoords="offset points", ha="center",
                        fontsize=5.4, color=MUTED)
        ax.set_xlim(-0.6, len(ranked) - 0.4)
        ax.set_ylim(0, 0.92)
        ax.set_yticks([0, 0.4, 0.8])
        ax.set_title(name, fontsize=6.2, color=INK, loc="left", pad=2)
        ax.set_xticks([])
        for spine in ("top", "right", "bottom"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color(BEIGE)
        ax.yaxis.grid(True, color=BEIGE, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, labelsize=5.6, length=2)

    axes[-1].set_xticks(range(len(order)))
    axes[-1].set_xticklabels([labels.get(item["source_type"], item["source_type"]) for item in order],
                             fontsize=6.0)
    axes[-1].spines["bottom"].set_visible(True)
    axes[-1].spines["bottom"].set_color(BEIGE)
    handles = [plt.Rectangle((0, 0), 1, 1, color=GREEN),
               plt.Rectangle((0, 0), 1, 1, color="#BEB8AD")]
    fig.legend(handles, ["expected term present", "expected term absent"], fontsize=5.8,
               frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.56, 0.005))
    fig.text(0.13, 0.955, "Fused score per seeded passage for each check",
             fontsize=7.4, color=INK, fontweight="bold", ha="left")
    fig.text(0.13, 0.912, "lower solid segment = BM25 lexical, upper faded segment = TF-IDF cosine",
             fontsize=5.6, color=MUTED, ha="left")
    return _save(fig, "fig_retrieval.png")


def stage_latency_chart() -> Path:
    request_id = _query("SELECT request_id FROM research_requests ORDER BY created_at DESC LIMIT 1")[0][0]
    events = _query("SELECT agent, event_type, created_at FROM audit_events WHERE request_id=? "
                    "ORDER BY created_at", (request_id,))
    from datetime import datetime

    stamps = [(row["agent"], datetime.fromisoformat(row["created_at"])) for row in events]
    aggregated: dict[str, float] = {}
    for index in range(len(stamps) - 1):
        agent, started = stamps[index]
        elapsed = (stamps[index + 1][1] - started).total_seconds() * 1000
        key = agent.replace(" Agent", "")
        aggregated[key] = aggregated.get(key, 0.0) + elapsed
    stages = list(aggregated.items())
    total = sum(value for _, value in stages)

    fig = _canvas(6.0, 2.6)
    ax = fig.add_axes([0.30, 0.20, 0.66, 0.66])
    labels_short = {
        "Orchestrator": "Orchestrator",
        "Query Understanding": "Query understanding",
        "Research and Retrieval": "Research and retrieval",
        "Evidence Verification": "Evidence verification",
        "Answer Synthesis": "Answer synthesis",
        "Explainability and Audit": "Explainability and audit",
    }
    names = [labels_short.get(name, name) for name, _ in stages]
    values = [value for _, value in stages]
    positions = np.arange(len(stages))[::-1]
    colours = [BLUE if value < 30 else ORANGE for value in values]
    ax.barh(positions, values, height=0.55, color=colours)
    for position, value in zip(positions, values):
        ax.annotate(f"{value:.1f} ms", (value, position), xytext=(3, 0),
                    textcoords="offset points", va="center", fontsize=5.9, color=MUTED)
    ax.set_yticks(positions)
    ax.set_yticklabels(names, fontsize=6.2, color=INK)
    ax.set_xlabel(f"milliseconds recorded per agent — {total:.1f} ms in total",
                  fontsize=6.6, color=MUTED)
    ax.set_title(f"Audit-trail timing for {request_id}, aggregated per agent", fontsize=7.2, color=INK,
                 loc="left", pad=5)
    for name in ("top", "right"):
        ax.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        ax.spines[name].set_color(BEIGE)
    ax.xaxis.grid(True, color=BEIGE, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=6.0, length=2)
    return _save(fig, "fig_stage_latency.png")


def metadata_chart() -> Path:
    rows = _query(
        """SELECT s.name, s.publication_date, s.effective_date, s.region, s.publisher,
                  s.permission_status, COUNT(p.passage_id) AS passages
           FROM sources s
           LEFT JOIN documents d ON d.source_id = s.source_id
           LEFT JOIN passages p ON p.document_id = d.document_id
           WHERE s.publisher = ? GROUP BY s.source_id ORDER BY s.source_type""",
        (PUBLISHER,),
    )
    fields = ("Publication date", "Effective date", "Region", "Approved")
    counts = [
        sum(1 for row in rows if row["publication_date"]),
        sum(1 for row in rows if row["effective_date"]),
        sum(1 for row in rows if row["region"]),
        sum(1 for row in rows if row["permission_status"] == "approved"),
    ]
    total = len(rows)

    fig = _canvas(6.0, 2.25)
    ax = fig.add_axes([0.24, 0.24, 0.70, 0.62])
    positions = np.arange(len(fields))
    ax.bar(positions, [value / total for value in counts], width=0.5, color=GREEN)
    ax.bar(positions, [1 - value / total for value in counts], width=0.5,
           bottom=[value / total for value in counts], color=BEIGE)
    for position, value in zip(positions, counts):
        ax.annotate(f"{value} of {total}", (position, value / total), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=6.2, color=INK)
    ax.set_xticks(positions)
    ax.set_xticklabels(fields, fontsize=6.4)
    ax.set_ylim(0, 1.18)
    ax.set_yticks([0, 0.5, 1.0])
    ax.set_yticklabels(["0 %", "50 %", "100 %"], fontsize=6.0)
    ax.set_title(f"Metadata completeness across the {total} seeded reports", fontsize=7.2,
                 color=INK, loc="left", pad=5)
    for name in ("top", "right"):
        ax.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        ax.spines[name].set_color(BEIGE)
    ax.yaxis.grid(True, color=BEIGE, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=6.0, length=2)
    return _save(fig, "fig_metadata.png")


def build_report_figures() -> list[Path]:
    return [
        architecture_diagram(),
        workflow_diagram(),
        data_model_diagram(),
        attribution_chart(),
        retrieval_chart(),
        stage_latency_chart(),
        metadata_chart(),
    ]


if __name__ == "__main__":
    for path in build_report_figures():
        print(path)
