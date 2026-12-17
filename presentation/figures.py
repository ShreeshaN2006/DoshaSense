"""Shared figures for the DoshaSense CAT-III deck and report.

Charts are derived only from evaluation/results.csv. Colours and typography
follow the supplied review deck so figures sit inside the same visual system.
"""

from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = Path(__file__).resolve().parent / "assets"
EVAL = ROOT / "evaluation" / "results.csv"

INK = "#1A1B1D"
MUTED = "#6B6A66"
PAPER = "#FBFAF8"
BEIGE = "#E3DFD7"
RED = "#8C2A1B"
GREEN = "#2E8B57"
BLUE = "#3A5A7A"
ORANGE = "#B35A1F"

VARIANTS = ("B1", "B2", "B3")
VARIANT_LABELS = ("B1 retrieval", "B2 verify", "B3 orchestration")
QUERY_LABELS = {
    "Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.": "Lipid panel check",
    "Does the Prakriti assessment agree with the pulse and digestion findings recorded in the same report?": "Prakriti consistency",
    "What did the cartilage biopsy of the lunar algal specimen show?": "Abstention probe",
}


def load_rows() -> list[dict]:
    with EVAL.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def variant_means(rows: list[dict]) -> dict[str, dict[str, float]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["variant"]].append(row)
    means: dict[str, dict[str, float]] = {}
    for variant in VARIANTS:
        group = grouped.get(variant, [])
        if not group:
            continue
        means[variant] = {
            "latency": statistics.mean(float(row["latency_seconds"]) for row in group),
            "recall": statistics.mean(float(row["recall_at_k"]) for row in group),
            "precision": statistics.mean(float(row["precision_at_k"]) for row in group),
            "citation": statistics.mean(float(row["citation_coverage"]) for row in group),
            "support": statistics.mean(float(row["claim_support_precision"]) for row in group),
            "abstentions": sum(row["abstained"] == "True" for row in group),
        }
    return means


def _style(ax) -> None:
    ax.set_facecolor(PAPER)
    for name in ("top", "right"):
        ax.spines[name].set_visible(False)
    for name in ("left", "bottom"):
        ax.spines[name].set_color(BEIGE)
    ax.tick_params(colors=MUTED, labelsize=7.5, length=2)
    ax.yaxis.grid(True, color=BEIGE, linewidth=0.7)
    ax.xaxis.grid(False)
    ax.set_axisbelow(True)


def _figure():
    """Every chart shares one canvas so figures align in a row."""
    fig = plt.figure(figsize=(5.2, 2.35), dpi=300)
    fig.patch.set_facecolor(PAPER)
    ax = fig.add_axes([0.115, 0.215, 0.865, 0.655])
    return fig, ax


def _save(fig, dest: Path) -> Path:
    fig.savefig(dest, dpi=300, facecolor=PAPER)
    plt.close(fig)
    return dest


def chart_latency(means: dict[str, dict[str, float]]) -> Path:
    fig, ax = _figure()
    values = [means[variant]["latency"] * 1000 for variant in VARIANTS]
    bars = ax.bar(range(len(VARIANTS)), values, width=0.55, color=(GREEN, ORANGE, RED))
    for bar, value in zip(bars, values):
        ax.annotate(
            f"{value:.0f} ms",
            (bar.get_x() + bar.get_width() / 2, value),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            fontsize=7.5,
            color=INK,
        )
    ax.set_ylim(0, max(values) * 1.25)
    ax.set_xticks(range(len(VARIANTS)))
    ax.set_xticklabels(VARIANT_LABELS, fontsize=7.5)
    ax.set_ylabel("milliseconds", fontsize=7.5, color=MUTED)
    ax.set_title("Mean end-to-end latency (ms)", fontsize=8.6, color=INK, loc="left", pad=6)
    _style(ax)
    return _save(fig, ASSET_DIR / "chart_latency.png")


def chart_quality(means: dict[str, dict[str, float]]) -> Path:
    fig, ax = _figure()
    series = (
        ("Citation coverage", "citation", GREEN),
        ("Recall@k", "recall", BLUE),
        ("Claim support", "support", RED),
    )
    width = 0.26
    positions = list(range(len(VARIANTS)))
    for index, (name, key, color) in enumerate(series):
        values = [means[variant][key] * 100 for variant in VARIANTS]
        offsets = [pos + (index - 1) * width for pos in positions]
        bars = ax.bar(offsets, values, width=width, color=color, label=name)
        for bar, value in zip(bars, values):
            ax.annotate(
                f"{value:.0f}",
                (bar.get_x() + bar.get_width() / 2, value),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                fontsize=6.3,
                color=INK,
            )
    ax.set_xticks(positions)
    ax.set_xticklabels(VARIANT_LABELS, fontsize=7.5)
    ax.set_ylim(0, 108)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("% of runs", fontsize=7.5, color=MUTED)
    ax.set_title("Quality signals by variant (% of runs)", fontsize=8.6, color=INK, loc="left", pad=6)
    ax.legend(fontsize=6.6, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    _style(ax)
    return _save(fig, ASSET_DIR / "chart_quality.png")


def chart_queries(rows: list[dict]) -> Path:
    fig, ax = _figure()
    b3_rows = [row for row in rows if row["variant"] == "B3"]
    labels = [QUERY_LABELS.get(row["query"], row["query"][:22]) for row in b3_rows]
    recall = [float(row["recall_at_k"]) * 100 for row in b3_rows]
    precision = [float(row["precision_at_k"]) * 100 for row in b3_rows]
    positions = list(range(len(b3_rows)))
    width = 0.34
    recall_bars = ax.bar([pos - width / 2 for pos in positions], recall, width=width, color=BLUE, label="Recall@k")
    precision_bars = ax.bar([pos + width / 2 for pos in positions], precision, width=width, color=ORANGE, label="Precision@k")
    for bars in (recall_bars, precision_bars):
        for bar in bars:
            ax.annotate(
                f"{bar.get_height():.0f}",
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                fontsize=6.3,
                color=INK,
            )
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylim(0, 108)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("% of retrieved set", fontsize=7.5, color=MUTED)
    ax.set_title("Per-query retrieval profile (B3)", fontsize=8.6, color=INK, loc="left", pad=6)
    ax.legend(fontsize=6.6, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    _style(ax)
    return _save(fig, ASSET_DIR / "chart_queries.png")


def evidence_band(top: float = 0.30, bottom: float = 0.03) -> Path:
    """Crop the evidence capture to the search panel and ranked passage."""
    source = ASSET_DIR / "ui_evidence.png"
    destination = ASSET_DIR / "ui_evidence_band.png"
    image = Image.open(source)
    width, height = image.size
    image.crop((0, round(height * top), width, round(height * (1 - bottom)))).save(destination, optimize=True)
    return destination


def build_all() -> list[Path]:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    means = variant_means(rows)
    return [
        chart_latency(means),
        chart_quality(means),
        chart_queries(rows),
        evidence_band(),
    ]


if __name__ == "__main__":
    for path in build_all():
        print(path)
