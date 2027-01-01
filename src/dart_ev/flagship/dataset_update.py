"""Stage missing reviewer-revision materials for a later dataset update.

The published archive is read, never rewritten. Nothing is published here.
"""

from __future__ import annotations

import csv
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dataset_update"
PUBLISHED = ROOT / "EV-Charging-Accessibility-Dataset"

COPIES = (
    (ROOT / "configs" / "flagship" / "reviewer_followup", OUT / "06_experimental_configurations" / "reviewer_followup"),
    (ROOT / "configs" / "flagship" / "review2", OUT / "06_experimental_configurations" / "review2"),
    (ROOT / "results" / "flagship" / "reviewer_followup", OUT / "08_experimental_results" / "reviewer_followup"),
    (ROOT / "results" / "flagship" / "review2", OUT / "08_experimental_results" / "review2"),
)

SKIP_DIR_NAMES = {"__pycache__"}
SKIP_SUFFIXES = {".pyc"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _copy_tree(source: Path, destination: Path):
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for path in source.rglob("*"):
        if any(part in SKIP_DIR_NAMES for part in path.relative_to(source).parts):
            continue
        if path.suffix in SKIP_SUFFIXES:
            continue
        target = destination / path.relative_to(source)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def stage():
    OUT.mkdir(parents=True, exist_ok=True)
    for source, destination in COPIES:
        if not source.exists():
            raise SystemExit(f"missing source {source}")
        _copy_tree(source, destination)
    published_08 = sorted(p.name for p in (PUBLISHED / "08_experimental_results").iterdir() if p.is_dir())
    readme = f"""# Dataset update staging

This folder stages analysis materials that are absent from the published archive
`EV-Charging-Accessibility-Dataset/`. It is not a publication and does not change
the DOI.

Published `08_experimental_results/` currently contains: {", ".join(published_08)}.
It does not contain `reviewer_followup` or `review2`.

Contents:

- `06_experimental_configurations/` frozen follow-up and review-2 protocols
- `08_experimental_results/` tables, figures, handoffs, analysis deposits and
  timing job records

Raw SUMO traces remain under `tmp/` and are not copied. The published dataset
folders were not modified. This staging folder is not a Zenodo deposit.
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    rows = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.csv":
            rows.append({
                "path": path.relative_to(OUT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": _sha256(path),
            })
    with (OUT / "MANIFEST.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"])
        writer.writeheader()
        writer.writerows(rows)
    print("staged", len(rows), "files")
    return rows


if __name__ == "__main__":
    stage()
