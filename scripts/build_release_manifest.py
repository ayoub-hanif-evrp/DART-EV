"""Rebuild results/verification/release_manifest.json deposit checksums.

Preserves the deposited file set, refreshes sha256/bytes for every entry,
and adds the decisive-panel deposit files. Run after any publication build
that changes deposited artifacts; scripts/verify_final_release.py then
reconciles manuscript values against the refreshed inventory.
"""

from hashlib import file_digest
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results/verification/release_manifest.json"
EXTRA = [
    "configs/decisive_manifest.json",
    "configs/decisive_amendment_01.json",
    "results/source/comparator_verification.json",
    "results/source/decisive_extensions.json",
    "results/source/decisive_fresh_rows.json",
    "results/source/decisive_menu3.json",
    "results/source/decisive_rows.json",
    "results/source/decisive_summary.json",
    "results/source/decisive_rows_wh.json",
    "results/source/decisive_summary_wh.json",
    "results/source/decisive_extensions_wh.json",
    "results/source/decisive_menu3_wh.json",
    "results/source/menu_diagnostic_wh.json",
    "results/source/decisive_fresh_rows_wh.json",
    "results/verification/unit_correction.json",
    "results/source/menu_diagnostic.json",
]


def entry(path):
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": file_digest(stream, "sha256").hexdigest()}


def main():
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    names = sorted(set(files) | set(EXTRA))
    refreshed = {name: entry(ROOT / name) for name in names}
    MANIFEST.write_text(
        json.dumps({"count": len(refreshed), "files": refreshed}, separators=(",", ":")) + "\n",
        encoding="utf-8")
    print(f"release manifest refreshed: {len(refreshed)} files")


if __name__ == "__main__":
    main()
