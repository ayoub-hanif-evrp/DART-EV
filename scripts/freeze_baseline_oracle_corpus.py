#!/usr/bin/env python3
"""Freeze STEP 02 reference oracle corpus receipt under results/v2/baseline_oracle/."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2" / "baseline_oracle"

DEV_SEEDS = list(range(42000, 42040))
HOLDOUT_SEEDS = list(range(43000, 43020))


def main() -> int:
    import dart_ev
    from dart_ev.incremental.fixtures import demo_graph
    from dart_ev.incremental.forward_oracle import forward_thresholds
    from dart_ev.incremental.path_oracle import path_enumeration_thresholds
    from dart_ev.incremental.reference import full_direct
    from dart_ev.incremental.verification import exhaustive

    OUT.mkdir(parents=True, exist_ok=True)
    demo = demo_graph()
    demo_fwd = forward_thresholds(demo, 0)
    demo_path = path_enumeration_thresholds(demo, 0)
    demo_direct = full_direct(demo)[0]
    assert demo_fwd == demo_path == demo_direct

    exh = exhaustive()
    env = {
        "python_version": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "dart_ev_version": getattr(dart_ev, "__version__", "0.1.0"),
    }
    (OUT / "environment.json").write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")

    corpus = {
        "kind": "step02_baseline_oracle_corpus",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "service_contract": "docs/research_v2/SERVICE_CONTRACT.md",
        "service_contract_version": "dart-ev-reference-service-v1",
        "oracles": [
            "forward_oracle.forward_thresholds",
            "path_oracle.path_enumeration_thresholds",
            "reference.full_direct",
        ],
        "trusted_computing_base_note": (
            "Path and forward oracles share only the sample-wise forward battery rule; "
            "they do not call Inverse.compile or Index. full_direct uses reverse_steps. "
            "path_oracle is a new STEP 02 module; locked forward_oracle.py was not amended."
        ),
        "development_seeds": DEV_SEEDS,
        "holdout_seeds": HOLDOUT_SEEDS,
        "demo_graph_thresholds_source0": {str(k): v for k, v in sorted(demo_fwd.items())},
        "exhaustive_receipt": exh,
        "historical_correctness_receipt": "results/verification/correctness_receipt.json",
        "historical_comparator_corpus": "results/source/comparator_verification.json",
        "pytest_modules": [
            "tests/test_independent_oracle.py",
            "tests/test_exactness_adversarial.py",
            "tests/test_forward_search.py",
            "tests/test_incremental.py",
            "tests/test_service_adapters.py",
        ],
    }
    path = OUT / "corpus.json"
    path.write_text(json.dumps(corpus, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (OUT / "corpus.sha256").write_text(f"{digest}  corpus.json\n", encoding="utf-8")
    print(json.dumps({"out": str(OUT), "corpus_sha256": digest, "exhaustive": exh}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
