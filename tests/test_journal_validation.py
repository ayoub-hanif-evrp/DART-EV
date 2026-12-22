"""Journal validation_v1: independent oracle, medians, audit, fingerprints."""

from __future__ import annotations

import inspect
import random
import statistics

import pytest

from dart_ev.flagship import independent_forward as fwd
from dart_ev.flagship.application import run_casablanca_application
from dart_ev.flagship.figures_pub import fig_compression_placeholder
from dart_ev.flagship.journal_audit import audit_offline
from dart_ev.flagship.journal_render import fixture_repair_example
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.realism.release_study import archive_root


def test_independent_forward_does_not_import_inverse_or_index():
    src = inspect.getsource(fwd)
    assert "from dart_ev.incremental.energy" not in src
    assert "from dart_ev.incremental.index" not in src
    assert "DemandDrivenBackward" not in src
    assert "Index(" not in src


def _tiny():
    grid = Grid(0, 4, 1, 20, 2)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (4,)), Arc(2, 1, 3, (2,)), Arc(3, 2, 4, (1,))]
    terminals = [(3, 0), (4, 1)]
    return Graph(grid, states, arcs, terminals)


def test_forward_matches_index_on_fixture_and_after_edit():
    g = _tiny()
    idx = Index(g, 2)
    site_map = fwd.enumerate_site_thresholds(g, 0)
    expected = sorted(site_map.values())[:2]
    assert [lab.need_wh for lab in idx.labels(0)] == expected
    idx.apply(Batch(upsert=(Arc(2, 1, 3, (6,)), Arc(4, 1, 4, (5,)))))
    site_map = fwd.enumerate_site_thresholds(g, 0)
    expected = sorted(site_map.values())[:2]
    assert [lab.need_wh for lab in idx.labels(0)] == expected
    lab = idx.labels(0)[0]
    wit = idx.witness(0, lab.site)
    fwd.replay_witness(g, 0, lab.need_wh, wit["arc_ids"], lab.site)
    if lab.need_wh > g.grid.reserve_wh:
        below = fwd.enumerate_site_thresholds_at(g, 0, lab.need_wh - 1)
        assert lab.site not in below
        best = fwd.enumerate_site_thresholds(g, 0)
        assert best[lab.site] == lab.need_wh


def test_reserve_equality_and_saturation():
    assert fwd.apply_samples((5,), 7, 10, 2) == 2
    assert fwd.apply_samples((6,), 7, 10, 2) is None
    assert fwd.apply_samples((-20,), 5, 10, 2) == 10


def test_randomized_tiny_instances_match_index():
    rng = random.Random(20261222)
    mismatches = []
    for inst in range(100):
        n_mid = rng.randint(1, 3)
        states = [("o", 0)] + [(f"m{i}", 1) for i in range(n_mid)] + [("t0", 2), ("t1", 2)]
        arcs = []
        aid = 0
        for i in range(n_mid):
            arcs.append(Arc(aid, 0, 1 + i, (rng.randint(1, 5),)))
            aid += 1
            dest = 1 + n_mid + rng.randint(0, 1)
            arcs.append(Arc(aid, 1 + i, dest, (rng.randint(-2, 4),)))
            aid += 1
        g = Graph(Grid(0, 3, 1, 16, 2), states, arcs, [(1 + n_mid, 0), (2 + n_mid, 1)])
        idx = Index(g, 2)
        for _upd in range(2):
            site_map = fwd.enumerate_site_thresholds(g, 0)
            expected = sorted(site_map.values())[:2]
            got = [lab.need_wh for lab in idx.labels(0)]
            if got != expected:
                mismatches.append({"inst": inst, "got": got, "expected": expected, "sites": site_map})
                break
            # random sample edit
            if arcs:
                victim = rng.choice(arcs)
                new = Arc(victim.id, victim.source, victim.target, (rng.randint(1, 6),))
                idx.apply(Batch(upsert=(new,)))
                arcs = [new if a.id == victim.id else a for a in arcs]
    assert mismatches == []


def test_median_even_odd_empty():
    assert statistics.median([634, 1834, 1985, 2484]) == 1909.5
    assert statistics.median([1, 2, 3]) == 2
    with pytest.raises(statistics.StatisticsError):
        statistics.median([])
    assert statistics.median([0, 0]) == 0


def test_application_summary_uses_statistics_median():
    src = inspect.getsource(run_casablanca_application)
    assert "statistics.median" in src
    assert "sorted(premiums)[len(premiums) // 2]" not in src


def test_placeholder_retired():
    with pytest.raises(RuntimeError, match="retired"):
        fig_compression_placeholder()


def test_offline_audit_passes():
    report = audit_offline()
    assert report["status"] == "PASS", report["errors"]
    assert report["application"]["corrected_median_ticks"] == 1909.5
    assert report["application"]["corrected_median_wh"] == 190.95
    assert report["cyclic_local_change_counts"] == [44, 0, 0, 33, 0, 33]


def test_archive_root_override(monkeypatch, tmp_path):
    missing = tmp_path / "empty"
    missing.mkdir()
    monkeypatch.setenv("DART_EV_ARCHIVES", str(missing))
    with pytest.raises(FileNotFoundError, match="DART_EV_ARCHIVES"):
        archive_root()


def test_fingerprint_detects_omitted_field_mutation():
    topo = {"roads": {"a": [10, 5, []]}, "turns": {}, "stations": [{"edge": "a", "site": "s", "arrival_pos_m": 1}],
            "origins": ["a"], "corridors": {}}
    fit = {"traffic": {"normal": {}}, "motion": {}}
    config = {"reserve_wh": 1, "energy_ticks_per_wh": 10}
    vehicle = {"capacity_wh": 10}
    d1 = static_model_fingerprint(topology=topo, fit=fit, config=config, vehicle=vehicle)
    vehicle2 = {"capacity_wh": 11}
    d2 = static_model_fingerprint(topology=topo, fit=fit, config=config, vehicle=vehicle2)
    assert d1 != d2

    class F:
        condition = "normal"
        issue = 0
        event = None
        recent = {}
        units = 10
        cutoff = 0

    a = complete_scenario_digest(static_digest=d1, field=F(), origins=["a"], budget=300, step=5, k=2)
    F.condition = "rush_hour"
    b = complete_scenario_digest(static_digest=d1, field=F(), origins=["a"], budget=300, step=5, k=2)
    assert a != b


def test_fixture_example_has_computed_labels():
    ex = fixture_repair_example()
    assert ex["labels_before"][0]
    assert ex["changed_rows"]
    assert ex["witness"]["arc_ids"]


def test_outage_worst_case_equals_rank():
    sites = {0: 10, 1: 12, 2: 20, 3: 30}
    ranks = sorted(sites.values())
    k, f = 2, 1
    worst = 0
    from itertools import combinations
    for deleted in combinations(sites, f):
        remain = sorted(v for s, v in sites.items() if s not in deleted)
        worst = max(worst, remain[k - 1])
    assert worst == ranks[k + f - 1]
