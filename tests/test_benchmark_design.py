"""Origin sampling and protocol freeze checks (review step 6)."""

from pathlib import Path

import yaml

from dart_ev.realism.benchmark_design import (
    digest_origins, legal_origin_edges, origin_request_sets, sample_origins)
from dart_ev.realism.online import OnlineFootprint
from dart_ev.realism.release_study import inputs


ROOT = Path(__file__).resolve().parents[1]


def test_origin_sampling_is_deterministic_and_independent_per_count():
    topology = inputs()[3]
    footprint = OnlineFootprint(topology)
    legal = legal_origin_edges(footprint)
    assert len(legal) >= 64
    a = sample_origins(footprint, 16, 20261204)
    b = sample_origins(footprint, 16, 20261204)
    assert a == b and len(a) == 16 and len(set(a)) == 16
    sets = origin_request_sets(footprint, (1, 2, 4, 8, 16), seed=20261204)
    # Independent samples per count — not nested prefixes of one set.
    assert not set(sets[8]).issubset(set(sets[16])) or sets[8] != sets[16][:8]
    assert digest_origins(sets[8]) != digest_origins(sets[16])


def test_protocol_freeze_files_exist_and_agree():
    protocol = yaml.safe_load((ROOT / "configs/review_benchmark_protocol.yaml").read_text(encoding="utf-8"))
    assert protocol["schema"] == 1 and protocol["status"] == "frozen-awaiting-step-7"
    assert protocol["ratio_direction"].startswith("baseline_elapsed")
    assert 64 in protocol["origin_sampling"]["counts"]
    assert protocol["workload_clusters"]["target_count"] >= 20
    lock = (ROOT / "configs/review_benchmark.lock.json")
    smoke = (ROOT / "results/verification/benchmark_smoke.json")
    assert smoke.is_file()
    # Lock is written by scripts/freeze_benchmark_protocol.py after the smoke receipt.
    if lock.is_file():
        import json
        data = json.loads(lock.read_text(encoding="utf-8"))
        assert data["preflight_summary"]["synthetic_smoke_mismatches"] == 0
        assert data["files"]["configs/review_benchmark_protocol.yaml"]["sha256"]
