"""Stage missing reviewer-revision materials for a later dataset update.

The published archive is read, never rewritten. Nothing is published here.
"""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dataset_update"
PUBLISHED = ROOT / "EV-Charging-Accessibility-Dataset-V1"

COPIES = (
    (ROOT / "configs" / "flagship" / "reviewer_followup", OUT / "06_experimental_configurations" / "reviewer_followup"),
    (ROOT / "configs" / "flagship" / "review2", OUT / "06_experimental_configurations" / "review2"),
    (ROOT / "results" / "flagship" / "reviewer_followup", OUT / "08_experimental_results" / "reviewer_followup"),
    (ROOT / "results" / "flagship" / "review2", OUT / "08_experimental_results" / "review2"),
)

SKIP_DIR_NAMES = {"__pycache__"}
SKIP_SUFFIXES = {".pyc"}
TEXT_SUFFIXES = {".md", ".csv", ".json", ".jsonl", ".txt", ".yaml", ".yml", ".svg"}
FINAL_OUT = ROOT / "dataset_update_final_revision"
FINAL_COPIES = (
    (ROOT / "configs" / "flagship" / "final_revision", FINAL_OUT / "06_experimental_configurations" / "final_revision"),
    (ROOT / "results" / "flagship" / "final_revision", FINAL_OUT / "08_experimental_results" / "final_revision"),
)


def _lf_bytes(path: Path, data: bytes) -> bytes:
    if path.suffix.lower() in TEXT_SUFFIXES or path.name in {"README.md", "MANIFEST.csv"}:
        return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return data


def _write_staged(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_lf_bytes(path, data))


def _copy_tree(source: Path, destination: Path):
    if destination.exists():
        for path in sorted(destination.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
        destination.rmdir()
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
            _write_staged(target, path.read_bytes())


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
    (OUT / "README.md").write_bytes(readme.replace("\r\n", "\n").encode("utf-8"))
    rows = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.csv":
            data = path.read_bytes()
            normalized = _lf_bytes(path, data)
            if normalized != data:
                path.write_bytes(normalized)
                data = normalized
            rows.append({
                "path": path.relative_to(OUT).as_posix(),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })
    manifest = OUT / "MANIFEST.csv"
    with manifest.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    mismatches = verify_manifest()
    if mismatches:
        raise SystemExit(f"manifest mismatches: {len(mismatches)}")
    print("staged", len(rows), "files")
    return rows


def _copy_file(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    _write_staged(destination, Path(source).read_bytes())


def stage_final_revision():
    FINAL_OUT.mkdir(parents=True, exist_ok=True)
    for source, destination in FINAL_COPIES:
        if not source.exists():
            raise SystemExit(f"missing source {source}")
        _copy_tree(source, destination)
    figure_copies = (
        (ROOT / "results" / "figures" / "main", FINAL_OUT / "08_experimental_results" / "figures_main",
         ("F11_second_site_gap", "F12_gap_reversals", "F13_realization_common_charge", "F14_energy_accessibility")),
        (ROOT / "results" / "figures" / "supplementary", FINAL_OUT / "08_experimental_results" / "figures_supplementary",
         ("F15_rounding_penalties",)),
    )
    for source_dir, dest_dir, names in figure_copies:
        dest_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            for ext in (".pdf", ".svg", ".png"):
                _copy_file(source_dir / f"{name}{ext}", dest_dir / f"{name}{ext}")
    source_dir = FINAL_OUT / "08_experimental_results" / "source_data"
    source_dir.mkdir(parents=True, exist_ok=True)
    for name in (
        "F11_second_site_gap.csv", "F12_gap_reversals.csv", "F13_realization_common_charge.csv",
        "F14_energy_accessibility.csv", "F15_rounding_penalties.csv",
    ):
        _copy_file(ROOT / "results" / "source_data" / name, source_dir / name)
    table_copies = (
        (ROOT / "results" / "tables" / "main", FINAL_OUT / "08_experimental_results" / "tables_main",
         ("T10_second_site_gap", "T11_gap_resolution", "T12_common_charge_margins",
          "T13_energy_accessibility", "T14_correctness", "T15_traffic_realizations")),
        (ROOT / "results" / "tables" / "supplementary", FINAL_OUT / "08_experimental_results" / "tables_supplementary",
         ("ST07_rounding",)),
    )
    for source_dir, dest_dir, names in table_copies:
        dest_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            for ext in (".csv", ".md"):
                _copy_file(source_dir / f"{name}{ext}", dest_dir / f"{name}{ext}")
    rows = []
    for path in sorted(FINAL_OUT.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.csv":
            data = path.read_bytes()
            normalized = _lf_bytes(path, data)
            if normalized != data:
                path.write_bytes(normalized)
                data = normalized
            rows.append({
                "path": path.relative_to(FINAL_OUT).as_posix(),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })
    manifest = FINAL_OUT / "MANIFEST.csv"
    with manifest.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "bytes", "sha256"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    mismatches = verify_final_manifest()
    if mismatches:
        raise SystemExit(f"final-revision manifest mismatches: {len(mismatches)}")
    print("staged final revision", len(rows), "files")
    return rows


def verify_final_manifest():
    mismatches = []
    manifest = FINAL_OUT / "MANIFEST.csv"
    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    listed = set()
    for row in rows:
        path = FINAL_OUT / row["path"]
        listed.add(row["path"])
        if not path.is_file():
            mismatches.append({"path": row["path"], "kind": "missing"})
            continue
        data = path.read_bytes()
        if int(row["bytes"]) != len(data) or row["sha256"] != hashlib.sha256(data).hexdigest():
            mismatches.append({
                "path": row["path"],
                "kind": "checksum",
                "manifest_bytes": int(row["bytes"]),
                "actual_bytes": len(data),
            })
        if path.suffix.lower() in TEXT_SUFFIXES and b"\r\n" in data:
            mismatches.append({"path": row["path"], "kind": "crlf"})
    for path in FINAL_OUT.rglob("*"):
        if path.is_file() and path.name != "MANIFEST.csv":
            rel = path.relative_to(FINAL_OUT).as_posix()
            if rel not in listed:
                mismatches.append({"path": rel, "kind": "unlisted"})
    if b"\r\n" in manifest.read_bytes():
        mismatches.append({"path": "MANIFEST.csv", "kind": "crlf"})
    return mismatches


def verify_manifest():
    mismatches = []
    manifest = OUT / "MANIFEST.csv"
    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    listed = set()
    for row in rows:
        path = OUT / row["path"]
        listed.add(row["path"])
        if not path.is_file():
            mismatches.append({"path": row["path"], "kind": "missing"})
            continue
        data = path.read_bytes()
        if int(row["bytes"]) != len(data) or row["sha256"] != hashlib.sha256(data).hexdigest():
            mismatches.append({
                "path": row["path"],
                "kind": "checksum",
                "manifest_bytes": int(row["bytes"]),
                "actual_bytes": len(data),
            })
        if path.suffix.lower() in TEXT_SUFFIXES and b"\r\n" in data:
            mismatches.append({"path": row["path"], "kind": "crlf"})
    for path in OUT.rglob("*"):
        if path.is_file() and path.name != "MANIFEST.csv":
            rel = path.relative_to(OUT).as_posix()
            if rel not in listed:
                mismatches.append({"path": rel, "kind": "unlisted"})
    if b"\r\n" in manifest.read_bytes():
        mismatches.append({"path": "MANIFEST.csv", "kind": "crlf"})
    return mismatches


if __name__ == "__main__":
    stage()
    leftover = verify_manifest()
    print("manifest_ok", not leftover, "mismatches", len(leftover))
