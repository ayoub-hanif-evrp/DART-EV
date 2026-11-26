"""Stage 3 RCSP, verifier, and T2 identity tests."""
from __future__ import annotations

import math

import networkx as nx
import pytest

from dart_ev.accessibility.rcsp import (
    enumerate_best_path,
    energy_constrained_shortest_path,
    order_statistic_Tk,
    verify_T2_identity,
)
from dart_ev.accessibility.verify import independent_traverse
from dart_ev.network.graph import EdgeMeta, NetworkGraph
from dart_ev.traffic.costs import EdgeCostModel


def _chain_graph():
    g = nx.DiGraph()
    edges = {
        "a": EdgeMeta("a", 1000, 10, 100, "0", "1", [(0, 0), (1000, 0)]),
        "b": EdgeMeta("b", 1000, 10, 100, "1", "2", [(1000, 0), (2000, 0)]),
        "c": EdgeMeta("c", 1000, 10, 100, "2", "3", [(2000, 0), (3000, 0)]),
        "fast": EdgeMeta("fast", 3000, 50, 60, "0", "3", [(0, 0), (0, 3000)]),  # faster but longer→more energy if alpha*dist
    }
    for e in edges:
        g.add_node(e)
    g.add_edge("a", "b")
    g.add_edge("b", "c")
    # fast is parallel from a's from? connect a->fast? Use fast as alternate from a side
    # Make fast reachable: a connects to fast? Better: origin a, dest c via a-b-c or via short-cut
    return NetworkGraph(__file__, g, {k: v for k, v in edges.items() if k != "fast"}, (0, 0, 3000, 0))


def test_same_edge_zero():
    graph = _chain_graph()
    r = energy_constrained_shortest_path(
        graph, "a", "a", time_of=lambda e: 10, energy_of=lambda e: 0.1, budget_kwh=1.0
    )
    assert r.status == "ok" and r.time_s == 0 and r.energy_kwh == 0


def test_energy_infeasible_fast_vs_slow():
    """Fast unconstrained path may exceed budget; slower feasible path wins."""
    g = nx.DiGraph()
    edges = {
        "o": EdgeMeta("o", 10, 10, 1, "0", "1", [(0, 0), (10, 0)]),
        "fast": EdgeMeta("fast", 5000, 100, 50, "1", "2", [(10, 0), (5010, 0)]),
        "slow": EdgeMeta("slow", 500, 10, 50, "1", "2", [(10, 0), (510, 0)]),
        "d": EdgeMeta("d", 10, 10, 1, "2", "3", [(0, 0), (10, 0)]),
    }
    for e in edges:
        g.add_node(e)
    g.add_edge("o", "fast")
    g.add_edge("o", "slow")
    g.add_edge("fast", "d")
    g.add_edge("slow", "d")
    graph = NetworkGraph(__file__, g, edges, (0, 0, 1, 1))
    # energy = 0.001 * length_m
    time_of = lambda e: edges[e].free_flow_time_s
    energy_of = lambda e: edges[e].length_m * 0.001
    B = 0.6  # slow path energy ~0.51; fast ~5.01
    ref = enumerate_best_path(graph, "o", "d", time_of=time_of, energy_of=energy_of, budget_kwh=B)
    sol = energy_constrained_shortest_path(graph, "o", "d", time_of=time_of, energy_of=energy_of, budget_kwh=B)
    assert ref.status == "ok" and sol.status == "ok"
    assert "slow" in sol.edges
    assert "fast" not in sol.edges
    assert abs(ref.time_s - sol.time_s) < 1e-9


def test_T2_identity():
    times = {"s1": 10.0, "s2": 20.0, "s3": 15.0}
    assert verify_T2_identity(times)
    assert order_statistic_Tk(times, 2) == 15.0


def test_independent_verify_catches_bad_hash_and_od():
    graph = _chain_graph()
    ok = independent_traverse(
        graph, ["b", "c"], origin_edge="a", dest_site_edge="c",
        time_of=lambda e: 10, energy_of=lambda e: 0.01, budget_kwh=10,
        expected_path_id="deadbeef",
    )
    assert not ok.ok and "path_hash_mismatch" in ok.reasons
    bad = independent_traverse(
        graph, ["c"], origin_edge="a", dest_site_edge="c",
        time_of=lambda e: 10, energy_of=lambda e: 0.01, budget_kwh=10,
    )
    assert not bad.ok  # illegal first hop a->c


def test_causal_age_cap(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        600: {"e1": {"traveltime": 40.0, "sampledSeconds": 10.0, "end": 660}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    # at as_of=1000, without age cap would use 600; with max_age 300, end=660 age=340 > 300 → stale excluded
    snap = model.build_snapshot(1000, max_age_s=300)
    tt, imp, _ = snap.travel_time("e1", tiny_graph.edges["e1"].free_flow_time_s)
    assert imp  # fell back — no fresh observation
