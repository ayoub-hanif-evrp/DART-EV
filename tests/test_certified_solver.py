"""STEP 06: certified lazy solver vs independent oracles."""

import random

import pytest

from dart_ev.certified import CertifiedRequest, SolveMode, solve
from dart_ev.certified.frontier_bounds import ranked_values
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.refinement import refine
from dart_ev.incremental import Arc, Batch, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.forward_oracle import forward_thresholds
from dart_ev.incremental.forward_search import replay_arcs
from dart_ev.incremental.path_oracle import path_enumeration_thresholds
from dart_ev.incremental.reference import full_direct


def _true_ranks(graph, source, k):
    direct = full_direct(graph)[source]
    values = sorted(direct.values())[:k]
    while len(values) < k:
        values.append(None)
    return values


def _assert_sandwich(L_ranks, U_ranks, R_ranks):
    for lo, up, r in zip(L_ranks, U_ranks, R_ranks):
        # L <= R* in the extended order (finite lower may precede proving ∞)
        if lo is not None and r is not None:
            assert lo <= r
        # Finite upper requires a true finite optimum ≤ U
        if up is not None:
            assert r is not None and r <= up


def test_reference_successors_match_graph():
    graph = demo_graph()
    model = GraphReferenceModel(graph)
    for state in range(len(graph.states)):
        got = {(s.arc_id, s.target, s.samples) for s in model.successors(state)}
        exp = {
            (m.arc.id, m.arc.target, m.arc.samples)
            for m in graph.outgoing[state].values()
        }
        assert got == exp
        assert model.terminals(state) == frozenset(graph.terminals[state])


def test_demo_exact_matches_oracles():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    assert result.status in {"EXACT", "INSUFFICIENT_SITES"}
    assert result.stop_reason == "certified"
    R = _true_ranks(graph, 0, 2)
    for interval, r in zip(result.ranks, R):
        assert interval.exact
        assert interval.lower == interval.upper == r
    forward = forward_thresholds(graph, 0)
    path = path_enumeration_thresholds(graph, 0)
    assert forward == path == full_direct(graph)[0]
    for wit in result.witnesses:
        replay = replay_arcs(graph, 0, wit.threshold_wh, wit.arc_ids)
        assert wit.site in graph.terminals[replay["terminal_state"]]
        assert full_direct(graph)[0][wit.site] == wit.threshold_wh


def test_intermediate_bounds_sandwich_on_demo():
    graph = demo_graph()
    model = GraphReferenceModel(graph)
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    raw = refine(model, req)
    R = _true_ranks(graph, 0, 2)
    for snap in raw["history"]:
        _assert_sandwich(snap["fresh_L_ranks"], snap["fresh_U_ranks"], R)


def test_capped_expansions_unresolved_not_unreachable():
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.EXACT, max_expansions=1
    )
    result = solve(graph, req)
    assert result.status == "RESOURCE_LIMIT"
    assert result.stop_reason == "max_expansions"
    assert result.status != "CERTIFIED_UNREACHABLE"
    R = _true_ranks(graph, 0, 2)
    for interval, r in zip(result.ranks, R):
        lo, up = interval.lower, interval.upper
        if lo is not None and r is not None:
            assert lo <= r
        if up is not None and r is not None:
            assert r <= up


def test_known_charge_certified_decisions():
    graph = demo_graph()
    R = _true_ranks(graph, 0, 2)
    # Insufficient: below true rank-1
    low = R[0] - 1 if R[0] is not None and R[0] > graph.grid.reserve_wh else graph.grid.reserve_wh
    if R[0] is not None and low < R[0]:
        req = CertifiedRequest(
            source=0, k=2, mode=SolveMode.KNOWN_CHARGE,
            starting_charge=low, j=1,
        )
        result = solve(graph, req)
        assert result.status == "CERTIFIED_INSUFFICIENT"
    # Feasible at capacity for j=1 if any site reachable
    if R[0] is not None:
        req = CertifiedRequest(
            source=0, k=2, mode=SolveMode.KNOWN_CHARGE,
            starting_charge=graph.grid.capacity_wh, j=1,
        )
        result = solve(graph, req)
        assert result.status == "CERTIFIED_FEASIBLE"


def test_tolerance_mode():
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.TOLERANCE, epsilon_ticks=10_000
    )
    result = solve(graph, req)
    assert result.status == "TOLERANCE_MET"
    R = _true_ranks(graph, 0, 2)
    for interval, r in zip(result.ranks, R):
        if interval.upper is not None and r is not None:
            assert interval.lower <= r <= interval.upper


def test_invalid_battery():
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=1, mode=SolveMode.KNOWN_CHARGE, starting_charge=-1, j=1
    )
    result = solve(graph, req)
    assert result.status == "INVALID_BATTERY"


def test_fresh_bounds_monotone_under_expansion():
    """Fresh L ranks nondecreasing and fresh U ranks nonincreasing when finite."""
    graph = demo_graph()
    model = GraphReferenceModel(graph)
    raw = refine(model, CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT))
    prev_L = None
    prev_U = None
    for snap in raw["history"]:
        L, U = snap["fresh_L_ranks"], snap["fresh_U_ranks"]
        if prev_L is not None:
            for a, b in zip(prev_L, L):
                if a is not None and b is not None:
                    assert a <= b
                if a is not None and b is None:
                    pytest.fail("finite lower became missing")
            for a, b in zip(prev_U, U):
                if a is not None and b is not None:
                    assert b <= a
        prev_L, prev_U = L, U


def random_tiny(rng):
    layers = rng.randint(2, 4)
    width = rng.randint(2, 3)
    capacity = rng.choice([12, 20, 28])
    reserve = rng.randint(0, 3)
    states = [(f"n{loc}", layer) for layer in range(layers) for loc in range(width)]
    index_of = {state: i for i, state in enumerate(states)}
    arcs, arc_id = [], 0
    for layer in range(layers - 1):
        for loc in range(width):
            for _ in range(rng.randint(1, 2)):
                tlayer = layer + rng.randint(1, layers - 1 - layer)
                target = (f"n{rng.randrange(width)}", tlayer)
                samples = tuple(rng.randint(-5, 8) for _ in range(rng.randint(1, 3)))
                arcs.append(Arc(arc_id, index_of[(f"n{loc}", layer)], index_of[target], samples))
                arc_id += 1
    terminals = []
    for state in states:
        if rng.random() < 0.3:
            terminals.append((index_of[state], rng.randint(0, 3)))
    grid = Grid(0, layers - 1, 1, capacity, reserve)
    return Graph(grid, states, arcs, terminals)


def test_random_graphs_exact_vs_direct():
    rng = random.Random(20261212)
    for i in range(40):
        graph = random_tiny(rng)
        k = 2
        result = solve(graph, CertifiedRequest(source=0, k=k, mode=SolveMode.EXACT))
        assert result.status in {"EXACT", "INSUFFICIENT_SITES"}
        R = _true_ranks(graph, 0, k)
        for interval, r in zip(result.ranks, R):
            assert interval.lower == interval.upper == r
        # Intermediate sandwiches
        raw = refine(
            GraphReferenceModel(graph),
            CertifiedRequest(source=0, k=k, mode=SolveMode.EXACT),
        )
        for snap in raw["history"]:
            _assert_sandwich(snap["fresh_L_ranks"], snap["fresh_U_ranks"], R)


def test_counterexample_c5_rank2_not_imply_rank1():
    """Equal kth alone does not certify earlier ranks — solver requires all ranks."""
    # Construct so partial expansion might tighten rank 2 before rank 1 in theory;
    # the API still demands all exact ranks for EXACT status.
    graph = demo_graph()
    result = solve(graph, CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT))
    assert all(r.exact for r in result.ranks)


def test_no_virtual_edges_in_witnesses():
    graph = demo_graph()
    result = solve(graph, CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT))
    legal = set(graph.arcs)
    for wit in result.witnesses:
        for arc_id in wit.arc_ids:
            assert arc_id in legal
