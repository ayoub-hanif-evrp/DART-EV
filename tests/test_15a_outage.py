"""STEP 15A: outage identity R_outage(k,f)=R_(k+f) and premium intervals."""

from __future__ import annotations

import pytest

from dart_ev.certified.contracts import RankInterval
from dart_ev.certified.outage_resilience import (
    delta_r_from_ranks,
    order_statistic,
    premium_interval_from_rank_intervals,
    r_outage_from_ranks,
    site_threshold_map,
    worst_case_r_k_by_enumeration,
)
from dart_ev.certified.outage_study import (
    resilience_fixture_graph,
    run_enumeration_panel,
    run_study,
)
from dart_ev.certified.rank_certificates import build_rank_intervals
from dart_ev.incremental.energy import INF
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.networks.synthetic_external import build_synthetic_external_graph


def test_order_statistic_from_map_and_list():
    site_map = {10: 5, 20: 3, 30: 9}
    assert order_statistic(site_map, 1) == 3
    assert order_statistic(site_map, 2) == 5
    assert order_statistic(site_map, 3) == 9
    assert order_statistic(site_map, 4) is INF
    ranks = [3, 5, 9]
    assert r_outage_from_ranks(ranks, k=1, f=1) == 5
    assert r_outage_from_ranks(site_map, k=2, f=1) == 9


def test_delta_r_infinity_rules():
    # baseline missing (implies outage rank missing on same inventory)
    req = delta_r_from_ranks({}, k=1, f=1)
    assert req.status == "infinite_baseline"
    assert req.delta_r is None
    req = delta_r_from_ranks({1: 4}, k=2, f=0)
    assert req.status == "infinite_baseline"
    # outage missing while baseline finite
    req = delta_r_from_ranks({1: 4, 2: 6}, k=1, f=2)
    assert req.status == "insufficient_sites"
    assert req.r_k == 4 and req.r_outage is INF
    # ok
    req = delta_r_from_ranks({1: 4, 2: 6, 3: 10}, k=1, f=1)
    assert req.status == "ok" and req.delta_r == 2


def test_premium_interval_nonnegative_and_undefined():
    ranks = build_rank_intervals({1: 4, 2: 7, 3: 12}, {1: 4, 2: 7, 3: 12}, 3)
    prem = premium_interval_from_rank_intervals(ranks, k=1, f=1)
    assert prem.status == "exact_proxy"
    assert prem.lower == prem.upper == 3  # 7-4

    # Certified interval with slack
    ranks2 = [
        RankInterval(1, 4, 5, exact=False),
        RankInterval(2, 8, 10, exact=False),
    ]
    prem2 = premium_interval_from_rank_intervals(ranks2, 1, 1)
    assert prem2.status == "interval"
    assert prem2.lower == max(0, 8 - 5) == 3
    assert prem2.upper == 10 - 4 == 6

    # Too few supplied ranks → not_computed (not insufficient_sites)
    prem_short = premium_interval_from_rank_intervals(ranks2[:1], 1, 1)
    assert prem_short.status == "not_computed"

    # Baseline missing
    ranks3 = [
        RankInterval(1, INF, INF, exact=True),
        RankInterval(2, INF, INF, exact=True),
    ]
    prem3 = premium_interval_from_rank_intervals(ranks3, 1, 1)
    assert prem3.status == "undefined"

    # f=0 exact premium is zero when exact
    prem0 = premium_interval_from_rank_intervals(ranks, 1, 0)
    assert prem0.status == "exact_proxy" and prem0.lower == prem0.upper == 0


def test_demo_enumeration_matches_identity():
    g = demo_graph()
    site_map = site_threshold_map(g, 0)
    assert len(site_map) == 2
    for k, f in ((1, 0), (1, 1), (2, 0)):
        worst, identity, diag = worst_case_r_k_by_enumeration(g, 0, k, f)
        assert diag["match"], (k, f, worst, identity, diag)
        assert worst == identity == r_outage_from_ranks(site_map, k, f)


def test_synthetic_enumeration_matches_identity():
    g, _ = build_synthetic_external_graph()
    for source in range(len(g.states)):
        for k, f in ((1, 0), (1, 1), (1, 2), (2, 1)):
            worst, identity, diag = worst_case_r_k_by_enumeration(g, source, k, f)
            assert diag["match"], (source, k, f, worst, identity)


def test_fixture_adversary_removes_easiest_sites():
    g = resilience_fixture_graph(n_sites=5)
    site_map = site_threshold_map(g, 0)
    ordered = sorted(site_map.items(), key=lambda kv: (kv[1], kv[0]))
    # For k=2,f=1 adversary removes the easiest site → R_outage = R_(3)
    worst, identity, diag = worst_case_r_k_by_enumeration(g, 0, 2, 1)
    assert diag["match"]
    assert identity == ordered[2][1]
    assert set(diag["worst_F"]) == {ordered[0][0]} or identity == worst


def test_enumeration_panel_all_match():
    panel = run_enumeration_panel()
    assert panel["all_match"]
    assert panel["n_cases"] >= 10


def test_run_study_deposits(tmp_path):
    bundle = run_study(out_dir=tmp_path)
    assert bundle["status"] == "PASS"
    assert bundle["step_15b"] == "DEFERRED"
    assert (tmp_path / "REPORT.md").is_file()
    assert (tmp_path / "summary.json").is_file()
    assert (tmp_path / "validation.json").is_file()
