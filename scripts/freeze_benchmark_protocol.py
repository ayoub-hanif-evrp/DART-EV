"""Write the immutable lock for configs/review_benchmark_protocol.yaml."""

import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "configs/review_benchmark_protocol.yaml"
MENU = ROOT / "configs/menu_protocol.yaml"
LOCK = ROOT / "configs/review_benchmark.lock.json"
SMOKE = ROOT / "results/verification/benchmark_smoke.json"

INPUTS = [
    "configs/review_benchmark_protocol.yaml",
    "configs/menu_protocol.yaml",
    "src/dart_ev/realism/service_adapters.py",
    "src/dart_ev/realism/benchmark_boundaries.py",
    "src/dart_ev/realism/benchmark_design.py",
    "src/dart_ev/realism/menu_replay.py",
    "results/verification/benchmark_smoke.json",
]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    files = {}
    for name in INPUTS:
        path = ROOT / name
        files[name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    smoke = json.loads(SMOKE.read_text(encoding="utf-8"))
    cells = smoke["casablanca_preflight"]["cells"]
    lock = {
        "schema": 1,
        "name": "review-fair-benchmark",
        "status": "frozen-awaiting-step-7",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "protocol": "configs/review_benchmark_protocol.yaml",
        "files": files,
        "preflight_summary": {
            "legal_origin_edges": smoke["casablanca_preflight"]["legal_origin_edges"],
            "cells_ok": sum(1 for c in cells if c.get("status") == "ok"),
            "cells_resource_limit": sum(1 for c in cells if c.get("status") == "resource_limit"),
            "synthetic_smoke_mismatches": len(smoke["synthetic_smoke"]["cross_check_mismatches"]),
        },
        "note": "Immutable pre-run receipt for Step 7. Do not edit; amend transparently if needed.",
    }
    LOCK.write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))
    print(json.dumps(lock["preflight_summary"], indent=1))
    print("wrote", LOCK)


if __name__ == "__main__":
    main()
