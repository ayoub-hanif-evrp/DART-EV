"""Stage 4 mandatory evaluator corrections."""
from __future__ import annotations

import math

from dart_ev.accessibility.verify import independent_traverse
from dart_ev.network.graph import EdgeMeta, NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel, IntervalRecord
from dart_ev.util.hashing import hash_edge_sequence


def _tiny_graph() -> NetworkGraph:
    import networkx as nx

    edges = {
        "a": EdgeMeta("a", 100.0, 10.0, 10.0, "n0", "n1", [(0, 0), (100, 0)]),
        "b": EdgeMeta("b", 100.0, 10.0, 10.0, "n1", "n2", [(100, 0), (200, 0)]),
        "c": EdgeMeta("c", 100.0, 10.0, 10.0, "n2", "n3", [(200, 0), (300, 0)]),
    }
    g = nx.DiGraph()
    for eid in edges:
        g.add_node(eid)
    g.add_edge("a", "b")
    g.add_edge("b", "c")
    return NetworkGraph(net_path=__file__, nx_digraph=g, edges=edges, bbox=(0, 0, 300, 0))


def test_sequential_realized_uses_later_bin_not_departure_snapshot():
    g = _tiny_graph()
    # bin 0-60: b slow; bin 60-120: b fast — path enters b after 60s
    intervals = {
        0: {
            "a": IntervalRecord(0, 60, 50.0, 10.0, 2.0),
            "b": IntervalRecord(0, 60, 200.0, 10.0, 0.5),
        },
        60: {
            "a": IntervalRecord(60, 120, 50.0, 10.0, 2.0),
            "b": IntervalRecord(60, 120, 20.0, 10.0, 5.0),
        },
    }
    cost = EdgeCostModel(g, interval_table=intervals, bin_seconds=60)
    # Depart at 20 → a=50 → enter b at 70 → bin[60,120)=20; frozen still uses t=20 containing bin for both
    seq2 = cost.traverse(["a", "b"], 20.0, mode="realized", horizon_s=200.0)
    fro2 = cost.traverse(["a", "b"], 20.0, mode="realized_frozen_departure", censor_beyond_horizon=False)
    assert seq2.status == "ok"
    assert fro2.status == "ok"
    assert abs(fro2.total_time_s - 250.0) < 1e-6  # a=50, b=200 at t=20
    assert abs(seq2.total_time_s - 70.0) < 1e-6  # 50 + 20
    assert seq2.total_time_s != fro2.total_time_s


def test_horizon_censor_beyond_last_bin():
    g = _tiny_graph()
    intervals = {
        0: {"a": IntervalRecord(0, 60, 50.0, 10.0, 2.0)},
    }
    cost = EdgeCostModel(g, interval_table=intervals, bin_seconds=60)
    trav = cost.traverse(["a"], 0.0, mode="realized", horizon_s=40.0)
    assert trav.status == "censored_horizon"


def test_empty_path_corrupt_hash_fails():
    g = _tiny_graph()
    vr = independent_traverse(
        g,
        [],
        origin_edge="a",
        dest_site_edge="a",
        time_of=lambda e: 1.0,
        energy_of=lambda e: 0.0,
        budget_kwh=10.0,
        expected_path_id="definitely_corrupt_hash",
    )
    assert vr.ok is False
    assert "path_hash_mismatch_empty" in vr.reasons


def test_k_order_statistic_differs():
    from dart_ev.accessibility.rcsp import order_statistic_Tk

    times = {"s1": 10.0, "s2": 30.0, "s3": 50.0}
    assert order_statistic_Tk(times, 1) == 10.0
    assert order_statistic_Tk(times, 2) == 30.0
    assert order_statistic_Tk(times, 1) != order_statistic_Tk(times, 2)


def test_fixed_pair_worst_is_max():
    from dart_ev.accessibility.policies import fixed_pair_worst_loss

    w, st = fixed_pair_worst_loss([100.0, 250.0])
    assert st == "ok"
    assert w == 250.0


def test_enumerate_path_cap_is_unresolved():
    from dart_ev.accessibility.rcsp import enumerate_best_path

    g = _tiny_graph()
    # Force tiny max_paths so enumeration caps
    r = enumerate_best_path(
        g,
        "a",
        "c",
        time_of=lambda e: 10.0,
        energy_of=lambda e: 0.0,
        budget_kwh=10.0,
        max_paths=0,
    )
    assert r.status == "unresolved"
    assert r.certified is False


def test_speed_integrated_differs_when_bins_change():
    from dart_ev.stage4.speed_integrate import traverse_speed_integrated
    from dart_ev.traffic.costs import EdgeCostModel, IntervalRecord

    g = _tiny_graph()
    intervals = {
        0: {"a": IntervalRecord(0, 60, 100.0, 10.0, 1.0)},  # slow
        60: {"a": IntervalRecord(60, 120, 10.0, 10.0, 10.0)},  # fast
    }
    cost = EdgeCostModel(g, interval_table=intervals, bin_seconds=60)
    # length 100m; at speed 1 m/s needs 100s → crosses into fast bin
    spd = traverse_speed_integrated(cost, g, ["a"], 0.0, horizon_s=200.0)
    seq = cost.traverse(["a"], 0.0, mode="realized", horizon_s=200.0)
    assert spd.status == "ok"
    assert seq.status == "ok"
    # Sequential uses full containing-bin traveltime 100s; speed-integrate finishes faster after bin change
    assert spd.total_time_s < seq.total_time_s
