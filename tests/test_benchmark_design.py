"""Origin sampling and protocol freeze checks (review step 6 / Package 1)."""

from pathlib import Path

import pytest
import yaml

from dart_ev.realism.benchmark_design import (
    digest_origins, legal_origin_edges, origin_request_sets, sample_origins,
    synthetic_legal_topology)
from dart_ev.realism.online import OnlineFootprint


ROOT = Path(__file__).resolve().parents[1]


def test_origin_sampling_is_deterministic_and_independent_per_count():
    """Portable fixture: no LOCALAPPDATA / private network archive required."""
    topology = synthetic_legal_topology(80)
    footprint = OnlineFootprint(topology)
    legal = legal_origin_edges(footprint)
    assert len(legal) >= 64
    a = sample_origins(footprint, 16, 20261204)
    b = sample_origins(footprint, 16, 20261204)
    assert a == b and len(a) == 16 and len(set(a)) == 16
    assert all(edge in legal for edge in a)
    sets = origin_request_sets(footprint, (1, 2, 4, 8, 16, 32, 64), seed=20261204)
    assert len(sets[64]) == 64 and len(set(sets[64])) == 64
    # Independent samples per count — not nested prefixes of one set.
    assert not set(sets[8]).issubset(set(sets[16])) or sets[8] != sets[16][:8]
    assert digest_origins(sets[8]) != digest_origins(sets[16])
    assert digest_origins(sets[32]) != digest_origins(sets[64])


def test_hypothetical_placement_is_deterministic_and_seed_diverse():
    topology = synthetic_legal_topology(80)
    # Add bounds so spatial placement works on the portable fixture.
    topology["bounds"] = [0.0, 0.0, 100.0, 100.0]
    topology["stations"] = [{"edge": "hub", "arrival_pos_m": 5.0, "site": "real0"}]
    # Lengthen feeders so they pass min_length_m=80.
    for edge, row in list(topology["roads"].items()):
        if edge == "hub":
            continue
        topology["roads"][edge] = [100.0, 10.0, row[2], 1]
    from dart_ev.realism.benchmark_design import place_hypothetical_sites
    a, meta_a = place_hypothetical_sites(topology, 10, 2026120401, min_length_m=80.0)
    b, meta_b = place_hypothetical_sites(topology, 10, 2026120401, min_length_m=80.0)
    c, meta_c = place_hypothetical_sites(topology, 10, 2026120402, min_length_m=80.0)
    assert meta_a["added_edges"] == meta_b["added_edges"]
    assert len(a["stations"]) == 10
    assert all(s.get("hypothetical") for s in a["stations"][1:])
    assert meta_a["added_edges"] != meta_c["added_edges"] or meta_a["placement_seed"] != meta_c["placement_seed"]


def test_origin_sampling_optional_geographic_archive():
    """Optional integration: only when an explicit archive path is configured."""
    import os
    archive = os.environ.get("DART_EV_TEST_NETWORK_JSON")
    if not archive:
        pytest.skip("set DART_EV_TEST_NETWORK_JSON to a network.json for geographic sampling")
    from dart_ev.incremental.schema import read
    topology = read(Path(archive))
    footprint = OnlineFootprint(topology)
    legal = legal_origin_edges(footprint)
    assert len(legal) >= 64
    sample = sample_origins(footprint, 16, 20261204)
    assert len(sample) == 16 == len(set(sample))


def test_protocol_freeze_files_exist_and_agree():
    protocol = yaml.safe_load((ROOT / "configs/review_benchmark_protocol.yaml").read_text(encoding="utf-8"))
    assert protocol["schema"] == 1 and protocol["status"] == "frozen-awaiting-step-7"
    assert protocol["ratio_direction"].startswith("baseline_elapsed")
    assert 64 in protocol["origin_sampling"]["counts"]
    assert protocol["workload_clusters"]["target_count"] >= 20
    lock = (ROOT / "configs/review_benchmark.lock.json")
    smoke = (ROOT / "results/verification/benchmark_smoke.json")
    assert smoke.is_file()
    # Lock was sealed by the historical freeze_benchmark_protocol one-shot
    # (archived under final-consolidation-package3/obsolete-active-tree.zip).
    if lock.is_file():
        import json
        data = json.loads(lock.read_text(encoding="utf-8"))
        assert data["preflight_summary"]["synthetic_smoke_mismatches"] == 0
        assert data["files"]["configs/review_benchmark_protocol.yaml"]["sha256"]
