#!/usr/bin/env python3
"""Freeze or verify the P5 evidence inventory without touching P4 outputs."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from stage5_1_p5_archive import require, save, sha_file
from stage5_1_p5_raw import LOCK_COMMIT, REVIEWED, load
from stage5_1_verify_raw import canonical_hash

FOLDER = Path("results/stage5_1/p5")
REPORTS = (
    "INDEPENDENT_AUDIT.md", "CLAIM_EVIDENCE_MATRIX.md", "P5_REPRODUCIBILITY.md", "P5_NARRATIVE_AND_DTA.md", "PROGRESS.md",
)
INDEPENDENT_HELPERS = ("stage5_1_verify_raw.py", "stage5_1_p3_review.py", "stage5_1_p3_r1_review.py")


def content_hash(path):
    if path.suffix in (".csv", ".json", ".md", ".py"):
        return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()
    return sha_file(path)


def produce():
    archive, raw, forecasts, statistic, clean = (load(FOLDER/name) for name in (
        "full_archive_audit.json", "raw_audit.json", "forecast_audit.json", "numerical_audit.json", "clean_checkout_audit.json",
    ))
    require(archive["status"] == "VERIFIED_FULL_P4_ARCHIVE" and all(x["status"] == "PASS" for x in (raw, forecasts, statistic, clean)),
            "review evidence must pass before release")
    require(raw["archive_sha256"] == archive["archive_sha256"] and raw["planned"] == 1200 and raw["statuses"] == {"control":80,"valid":1120},
            "full archive and verified run inventories differ")
    require(load(FOLDER/"discrepancy_ledger.json")["material_discrepancies"] == 0 and clean["confirmatory_simulations"] == 0,
            "material findings or an unexpected evaluation run block release")
    paths = [f for f in FOLDER.rglob("*") if f.is_file() and f.name != "results_manifest.json"]
    paths += list(Path("scripts").glob("stage5_1_p5_*.py"))
    paths += [Path("scripts")/name for name in INDEPENDENT_HELPERS]
    paths += [Path("reports/stage5_1")/name for name in REPORTS]
    body = {"status": "VALIDATED_FOR_FROZEN_CONDITIONAL_SIMULATION_AWAITING_INDEPENDENT_ACCEPTANCE",
            "p4_reviewed_commit": REVIEWED, "p4_lock_commit": LOCK_COMMIT, "lock_id": raw["lock_id"],
            "full_archive_sha256": archive["archive_sha256"], "full_archive_members": archive["member_count"],
            "p6_authorized": False, "sha256_by_file": {path.as_posix():content_hash(path) for path in sorted(paths)}}
    save(FOLDER/"results_manifest.json", {**body,"results_id":canonical_hash(body)})


def verify():
    manifest = load(FOLDER/"results_manifest.json")
    identity = manifest.pop("results_id")
    require(canonical_hash(manifest) == identity, "P5 manifest identity differs")
    for name, expected in manifest["sha256_by_file"].items():
        require(content_hash(Path(name)) == expected, f"P5 evidence file differs: {name}")
    print(identity, len(manifest["sha256_by_file"]), "verified release files", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    if not args.verify:
        produce()
    verify()
