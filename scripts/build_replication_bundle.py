"""Write results/verification/replication_bundle.json (deposit-ready index).

Documents the compact redistributable package already in git plus the
local-only raw archive index.  Does not upload, mint a DOI, or claim public
availability of raw trees.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results/verification/release_manifest.json"
ARCHIVES = ROOT / "results/verification/archives.json"
OUT = ROOT / "results/verification/replication_bundle.json"


def git_head():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:  # noqa: BLE001
        return None


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    archives = json.loads(ARCHIVES.read_text(encoding="utf-8"))
    head = git_head()
    review = archives.get("review_revision_step9") or {}
    bundle = {
        "schema": 1,
        "kind": "minimal-replication-bundle-index",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "code_ref": head,
        "public_availability": {
            "compact_git_deposit": True,
            "raw_archives": "local-only",
            "zenodo_doi": None,
            "note": "No Zenodo upload or DOI without researcher approval. "
                    "Raw ZIPs are machine-local; do not claim public access.",
        },
        "software_license": {
            "status": "decision_required",
            "file": None,
            "note": "No LICENSE in repository; researcher must authorize before public release.",
        },
        "compact_commands": [
            "python -m pip install -c requirements.lock.txt -e \".[dev,publication,data]\"",
            "python -m pytest",
            "dart-ev demo",
            "dart-ev reproduce",
            "python scripts/verify_final_release.py",
            "python scripts/verify_unit_correction.py",
            "python scripts/restore_local_archives.py verify",
        ],
        "dependencies": {
            "python": "3.11 or 3.12",
            "lockfile": "requirements.lock.txt",
            "sumo_for_raw_rerun": "1.28.0 (SUMO_HOME); not required for compact reproduce",
        },
        "compact_deposit": {
            "manifest": "results/verification/release_manifest.json",
            "policy": manifest.get("policy"),
            "file_count": manifest.get("count"),
            "integrity": "canonical SHA-256 (LF-normalized text; raw binary)",
        },
        "raw_archive_index": {
            "receipt": "results/verification/archives.json",
            "archives_root": "%LOCALAPPDATA%/DART-EV-archives or $DART_EV_ARCHIVES",
            "pre_final_release": {
                "path": archives.get("path_relative_to_localappdata"),
                "zips": ["baseline-tree.zip", "local-prior-raw-and-prompt.zip",
                         "final-release-raw.zip"],
            },
            "review_revision_step9": {
                "path": review.get("path_relative_to_archives_root"),
                "public_availability": review.get("public_availability"),
                "zips": sorted((review.get("zips") or {})),
            },
            "runtime_fit_archive": "DART-EV-archives/realism-correction-31218479fe16/raw",
        },
        "source_citations": [
            "docs/data_provenance.md",
            "datasets/casablanca_sumo/PROVENANCE.md",
            "docs/archives.md",
            "docs/reproducibility.md",
        ],
        "portable_paths": {
            "compact_reproduction": "relative repo paths only",
            "raw_restore": "DART_EV_ARCHIVES env override supported by scripts/restore_local_archives.py",
            "avoid": "hardcoded private absolute Windows paths in deposited commands",
        },
        "field_scope": {
            "local_field_calibration": False,
            "sumo_traffic_is_measured": False,
            "ved_validates_local_trajectories": False,
            "charger_operating_status": "unobserved",
            "fixed_reserve_is_certified_safety_limit": False,
        },
    }
    OUT.write_bytes((json.dumps(bundle, indent=2) + "\n").encode("utf-8"))
    print("wrote", OUT, "code_ref", head, "files", manifest.get("count"))


if __name__ == "__main__":
    main()
