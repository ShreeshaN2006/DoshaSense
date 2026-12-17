"""Ingest the bundled demonstration pack and print the extraction output.

Use before or during a presentation: the table shows, per file, the format, the
number of passages, whether page numbers were preserved, which sections were
detected and the hash prefix. The same text is written to
documentation/ingestion_demo_report.txt for the submission appendix.
"""

from __future__ import annotations

import sys
import textwrap
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.demo_pack import PACK_DIR, ingest_pack  # noqa: E402

REPORT = ROOT / "documentation" / "ingestion_demo_report.txt"


def render(result: dict) -> str:
    lines: list[str] = []
    lines.append("DoshaSense - ingestion demonstration output")
    lines.append("=" * 108)
    lines.append(f"Generated : {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"Pack      : {PACK_DIR}")
    lines.append(f"Result    : {result['ingested']} indexed, {result['skipped']} already indexed, "
                 f"{result['passages']} new passages")
    lines.append("")
    header = f"{'FILE':<40}{'FMT':<7}{'STATUS':<18}{'PASSAGES':>9}{'PAGES':>7}{'SECTIONS':>10}{'HASH':>18}"
    lines.append(header)
    lines.append("-" * len(header))
    for item in result["documents"]:
        sections = len(item.get("sections") or [])
        lines.append(
            f"{item['file']:<40}{item['format']:<7}{item['status']:<18}"
            f"{item['passages']:>9}{item.get('pages', 0):>7}{sections:>10}{item.get('hash', ''):>18}")
    lines.append("")

    lines.append("DETECTED SECTIONS")
    lines.append("-" * 108)
    for item in result["documents"]:
        sections = item.get("sections") or []
        if sections:
            lines.append(f"{item['file']}")
            for section in sections:
                lines.append(f"   - {section}")
        else:
            lines.append(f"{item['file']}")
            lines.append("   - no section metadata (plain text is chunked without headings)")
    lines.append("")

    lines.append("FIRST EXTRACTED PASSAGE")
    lines.append("-" * 108)
    for item in result["documents"]:
        lines.append(f"{item['file']}  ({item['format']})")
        if item.get("error"):
            lines.append("   " + item["error"])
            lines.append("")
            continue
        for row in textwrap.wrap(item.get("preview") or "(no extractable text)", width=100):
            lines.append("   " + row)
        lines.append("")

    lines.append("NOTE")
    lines.append("-" * 108)
    lines.append("Every file in this pack is synthetic Ayurvedic demonstration material. None of it is a")
    lines.append("real patient record, laboratory report, prescription or clinical guideline, and none of it")
    lines.append("supports a diagnosis, a prescription or a treatment decision.")
    return "\n".join(lines) + "\n"


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:  # pragma: no cover - older interpreters
        pass
    result = ingest_pack()
    report = render(result)
    print(report)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT}")


if __name__ == "__main__":
    main()
