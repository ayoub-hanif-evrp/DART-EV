"""STEP 02: independent path-enumeration oracle vs forward/direct/Index."""

from __future__ import annotations

import random

import pytest

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.forward_oracle import forward_thresholds, reachable_forward
from dart_ev.incremental.path_oracle import (
    known_charge_decision,
    path_enumeration_thresholds,
    path_feasible,
    path_min_start,
    simulate_samples,
)
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel, replay_arcs
from dart_ev.incremental.reference import full_direct


def assert_oracle_agreement(graph, source=0, k=2):
    fwd = forward_thresholds(graph, source)
    paths = path_enumeration_thresholds(graph, source)
    direct = full_direct(graph)[source]
    assert fwd == paths == direct
    index = Index(graph, k)
    demand = DemandDrivenBackward(graph, k)
    model = ForwardModel(graph)
    expected = sorted(fwd.values())[:k]
    assert [lab.need_wh for lab in index.labels(source)] == expected
    assert [lab.need_wh for lab in demand.labels(source)] == expected
    assert [row["threshold_wh"] for row in model.rank_thresholds(source, k)] == expected
    for lab in index.labels(source):
        assert lab.need_wh == fwd[lab.site]
        witness = index.witness(source, lab.site)
        replay = replay_arcs(graph, source, lab.need_wh, witness["arc_ids"])
        assert lab.site in graph.terminals[replay["terminal_state"]]
        if lab.need_wh > graph.grid.reserve_wh:
            assert lab.site not in reachable_forward(graph, source, lab.need_wh - 1)


def test_simulate_samples_reserve_and_saturation():
    # Mid-path reserve breach: start 13 → 13-9=4 < reserve 5.
    assert simulate_samples((9, -9), 13, capacity=20, reserve=5) is None
    # Minimal feasible start is 14 → 14-9=5, then 5-(-9)=14.
    assert simulate_samples((9, -9), 14, capacity=20, reserve=5) == 14
    # Saturation clips regenerated energy.
    assert simulate_samples((8, -50), 10, capacity=10, reserve=2) == 10


def test_demo_graph_triple_oracle():
    assert_oracle_agreement(demo_graph(), source=0, k=2)


def test_empty_graph_and_source_terminal():
    graph = Graph(Grid(0, 0, 1, 5, 1), [("o", 0)], [], [(0, 3)])
    assert path_enumeration_thresholds(graph, 0) == {3: 1}
    assert forward_thresholds(graph, 0) == {3: 1}
    assert full_direct(graph)[0] == {3: 1}
    decision = known_charge_decision({3: 1}, 1, j=1, reserve=1, capacity=5)
    assert decision["status"] == "ok"


def test_unreachable_and_insufficient_sites():
    graph = Graph(
        Grid(0, 1, 1, 10, 2),
        [("o", 0), ("s", 1)],
        [Arc(0, 0, 1, (50,))],  # always infeasible
        [(1, 7)],
    )
    assert path_enumeration_thresholds(graph, 0) == {}
    assert forward_thresholds(graph, 0) == {}
    assert Index(graph, 2).labels(0) == []
    decision = known_charge_decision({}, 5, j=1, reserve=2, capacity=10)
    assert decision["status"] == "insufficient_sites"


def test_ties_alternate_sites_same_threshold():
    # Two sites at identical thresholds via parallel one-step arcs.
    graph = Graph(
        Grid(0, 1, 1, 10, 2),
        [("o", 0), ("a", 1), ("b", 1)],
        [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (3,))],
        [(1, 10), (2, 11)],
    )
    thresholds = path_enumeration_thresholds(graph, 0)
    assert thresholds == {10: 5, 11: 5}
    labels = Index(graph, 2).labels(0)
    assert [lab.need_wh for lab in labels] == [5, 5]
    assert {lab.site for lab in labels} == {10, 11}


def test_adversarial_catalogue_vs_path_oracle():
    cases = [
        # Ordered consumption into site.
        (10, 2, [("o", 0), ("s", 1)], [Arc(0, 0, 1, (5,))], [(1, 7)]),
        # Saturation then consumption.
        (10, 2, [("o", 0), ("m", 1), ("s", 2)],
         [Arc(0, 0, 1, (8, -50)), Arc(1, 1, 2, (8,))], [(2, 7)]),
        # Intermediate reserve on (9,-9).
        (20, 5, [("o", 0), ("m", 1), ("s", 2)],
         [Arc(0, 0, 1, (9, -9)), Arc(1, 1, 2, (0,))], [(2, 1)]),
        # Zero reserve.
        (8, 0, [("o", 0), ("s", 1)], [Arc(0, 0, 1, (3,))], [(1, 4)]),
        # Alternative paths to same site; cheaper path wins.
        (20, 2, [("o", 0), ("a", 1), ("b", 1), ("s", 2)],
         [Arc(0, 0, 1, (4,)), Arc(1, 0, 2, (9,)), Arc(2, 1, 3, (1,)), Arc(3, 2, 3, (1,))],
         [(3, 9)]),
    ]
    for capacity, reserve, states, arcs, terminals in cases:
        graph = Graph(Grid(0, max(layer for _, layer in states), 1, capacity, reserve),
                      states, arcs, terminals)
        assert_oracle_agreement(graph, 0, k=2)


def test_noop_and_delete_insert_preserve_oracle_agreement():
    graph = demo_graph()
    assert_oracle_agreement(graph, 0, 2)
    index = Index(graph, 2)
    index.apply(Batch((), (), ()))
    assert_oracle_agreement(graph, 0, 2)
    # Delete arc 0 (origin→junction); thresholds must still match oracles.
    index.apply(Batch((), (0,), ()))
    assert 0 not in graph.arcs
    assert_oracle_agreement(graph, 0, 2)
    # Re-insert a costlier substitute on the same endpoints.
    index.apply(Batch((Arc(0, 0, 1, (9,)),), (), ()))
    assert_oracle_agreement(graph, 0, 2)


def test_random_development_corpus_seeds():
    """Frozen development seeds: path oracle agrees with forward/direct/Index."""
    seeds = list(range(42000, 42040))  # development corpus (40 graphs)
    for seed in seeds:
        rng = random.Random(seed)
        layers = rng.randint(2, 4)
        width = rng.randint(2, 3)
        capacity = rng.choice([8, 12, 16])
        reserve = rng.randint(0, 3)
        states = [(f"n{loc}", layer) for layer in range(layers) for loc in range(width)]
        index_of = {state: i for i, state in enumerate(states)}
        arcs, arc_id = [], 0
        for layer in range(layers - 1):
            for loc in range(width):
                for _ in range(rng.randint(1, 2)):
                    target = (f"n{rng.randrange(width)}", layer + rng.randint(1, layers - 1 - layer))
                    samples = tuple(rng.randint(-4, 6) for _ in range(rng.randint(1, 3)))
                    arcs.append(Arc(arc_id, index_of[(f"n{loc}", layer)], index_of[target], samples))
                    arc_id += 1
        terminals = []
        for state in states:
            if rng.random() < 0.3:
                terminals.append((index_of[state], rng.randint(0, 2)))
        graph = Graph(Grid(0, layers - 1, 1, capacity, reserve), states, arcs, terminals)
        assert_oracle_agreement(graph, 0, k=min(2, 3))


def test_holdout_corpus_seeds_not_in_development():
    """Holdout seeds 43000–43019: same agreement; disjoint from development."""
    dev = set(range(42000, 42040))
    holdout = list(range(43000, 43020))
    assert dev.isdisjoint(holdout)
    for seed in holdout:
        rng = random.Random(seed)
        layers = rng.randint(2, 4)
        width = rng.randint(2, 3)
        capacity = rng.choice([8, 12, 16])
        reserve = rng.randint(0, 3)
        states = [(f"n{loc}", layer) for layer in range(layers) for loc in range(width)]
        index_of = {state: i for i, state in enumerate(states)}
        arcs, arc_id = [], 0
        for layer in range(layers - 1):
            for loc in range(width):
                for _ in range(rng.randint(1, 2)):
                    target = (f"n{rng.randrange(width)}", layer + rng.randint(1, layers - 1 - layer))
                    samples = tuple(rng.randint(-4, 6) for _ in range(rng.randint(1, 3)))
                    arcs.append(Arc(arc_id, index_of[(f"n{loc}", layer)], index_of[target], samples))
                    arc_id += 1
        terminals = [(index_of[state], rng.randint(0, 2))
                     for state in states if rng.random() < 0.3]
        graph = Graph(Grid(0, layers - 1, 1, capacity, reserve), states, arcs, terminals)
        assert_oracle_agreement(graph, 0, k=2)


def test_path_pricing_matches_min_start_helper():
    graph = demo_graph()
    # Price a concrete one-arc path if available.
    outgoing = graph.outgoing[0]
    if not outgoing:
        pytest.skip("no outgoing from source")
    arc_id = next(iter(outgoing))
    need = path_min_start(graph, 0, (arc_id,))
    if need is None:
        assert not path_feasible(graph, 0, (arc_id,), graph.grid.capacity_wh)
    else:
        assert path_feasible(graph, 0, (arc_id,), need)
        if need > graph.grid.reserve_wh:
            assert not path_feasible(graph, 0, (arc_id,), need - 1)
