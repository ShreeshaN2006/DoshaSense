"""Remove the bundled demonstration pack so a presentation can start clean.

Deletes only the sources whose publisher is the demonstration pack, their
documents, passages and stored files. It refuses to run when a research request
already cites a pack passage, so recorded evidence is never orphaned.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.demo_pack import remove_pack  # noqa: E402


def main() -> None:
    result = remove_pack()
    if result["blocked"]:
        print(f"Refused: {result['blocked']} evidence rows cite pack passages. "
              "Run a new demonstration request instead of deleting the corpus.")
        return
    print(f"Removed {result['sources']} sources, {result['documents']} documents "
          f"and {result['passages']} passages from the demonstration pack.")


if __name__ == "__main__":
    main()
