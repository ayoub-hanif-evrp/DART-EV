"""Freeze Package 2 protocol + lock BEFORE confirmatory outcomes."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "configs/package2_corrected_campaign.yaml"
LOCK = ROOT / "configs/package2_corrected_campaign.lock.json"
PARENT = ROOT / "configs/review_benchmark_protocol.yaml"
PARENT_LOCK = ROOT / "configs/review_benchmark.lock.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if LOCK.is_file():
        existing = json.loads(LOCK.read_text(encoding="utf-8"))
        print(json.dumps({"status": "already_frozen", "sealed_utc": existing["sealed_utc"]}, indent=1))
        return 0
    missing = [p for p in (PROTOCOL, PARENT, PARENT_LOCK) if not p.is_file()]
    if missing:
        raise SystemExit(f"missing files: {missing}")
    sealed = {
        "schema": 1,
        "kind": "package2_corrected_campaign_lock",
        "status": "frozen-awaiting-execution",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timing_contract": "package1-corrected-v1",
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "python": sys.version.split()[0],
            "machine": platform.machine(),
        },
        "files": {
            "configs/package2_corrected_campaign.yaml": {
                "sha256": sha(PROTOCOL), "bytes": PROTOCOL.stat().st_size},
            "configs/review_benchmark_protocol.yaml": {
                "sha256": sha(PARENT), "bytes": PARENT.stat().st_size},
            "configs/review_benchmark.lock.json": {
                "sha256": sha(PARENT_LOCK), "bytes": PARENT_LOCK.stat().st_size},
            "results/verification/fair_campaign_timing_amendment.json": {
                "sha256": sha(ROOT / "results/verification/fair_campaign_timing_amendment.json"),
                "bytes": (ROOT / "results/verification/fair_campaign_timing_amendment.json").stat().st_size,
            },
        },
        "notes": (
            "Frozen before Package 2 confirmatory outcomes. "
            "Old Step 7 lifecycle ratios remain INVALID_AS_EQUAL_SERVICE_EVIDENCE."
        ),
    }
    LOCK.write_bytes((json.dumps(sealed, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"status": "frozen", "sealed_utc": sealed["sealed_utc"], "lock": str(LOCK)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
