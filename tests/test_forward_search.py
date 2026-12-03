"""Strong exact comparators vs independent oracles (Prompt §3.2, G2/G3)."""

import random

import pytest

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.forward_oracle import forward_thresholds, reachable_forward
from dart_ev.incremental.forward_search import (
    DemandDrivenBackward,
    ForwardModel,
    forward_transform,
    menu_site_paths,
    menu_thresholds,
    path_threshold,
    replay_arcs,
)
from dart_ev.incremental.reference import full_direct


def random_graph(rng):
    layers = rng.randint(2, 5)
    width = rng.randint(2, 4)
    capacity = rng.choice([12, 20, 30])
    reserve = rng.randint(0, 4)
    states = [(f"n{loc}", layer) for layer in range(layers) for loc in range(width)]
    index_of = {state: i for i, state in enumerate(states)}
    arcs, arc_id = [], 0
    for layer in range(layers - 1):
        for loc in range(width):
            for _ in range(rng.randint(1, 3)):
                target = (f"n{rng.randrange(width)}", layer + rng.randint(1, layers - 1 - layer))
                samples = tuple(rng.randint(-6, 9) for _ in range(rng.randint(1, 4)))
                arcs.append(Arc(arc_id, index_of[(f"n{loc}", layer)], index_of[target], samples))
                arc_id += 1
    terminals = []
    for state in states:
        if rng.random() < 0.25:
            terminals.append((index_of[state], rng.randint(0, 3)))
    grid = Grid(0, layers - 1, 1, capacity, reserve)
    return Graph(grid, states, arcs, terminals)


def check_graph(graph, source=0):
    model = ForwardModel(graph)
    oracle = forward_thresholds(graph, source)
    direct = full_direct(graph)[source]
    assert oracle == direct
    k = 3
    ranked = model.rank_thresholds(source, k)
    assert [row["threshold_wh"] for row in ranked] == sorted(oracle.values())[:k]
    demand = DemandDrivenBackward(graph, k)
    index = Index(graph, k)
    assert [label.need_wh for label in index.labels(source)] == sorted(oracle.values())[:k]
    assert [value for value, _ in demand.thresholds(source)] == sorted(oracle.values())[:k]
    for label in demand.labels(source):
        assert oracle[label.site] == label.need_wh
        witness = demand.witness(source, label.site)
        replay = replay_arcs(graph, source, label.need_wh, witness["arc_ids"])
        assert label.site in graph.terminals[replay["terminal_state"]]
    for row in ranked:
        site, value = row["site"], row["threshold_wh"]
        assert oracle[site] == value
        assert site not in model.sites_at(value - 1, source) if value > graph.grid.reserve_wh else True
        witness = row["witness"]
        replay = replay_arcs(graph, source, value, witness["arc_ids"])
        assert site in graph.terminals[replay["terminal_state"]]
    for battery in range(graph.grid.reserve_wh, graph.grid.capacity_wh + 1):
        expected = reachable_forward(graph, source, battery)
        assert model.sites_at(battery, source) == frozenset(expected)
        reply = model.known_charge(source, battery, 2)
        assert (len(expected) >= 2) == (reply["status"] == "ok")
        for witness in reply["witnesses"]:
            replay = replay_arcs(graph, source, battery, witness["arc_ids"])
            assert witness["site"] in graph.terminals[replay["terminal_state"]]
    # Menu: earliest paths priced exactly cannot beat the exact threshold.
    sites = sorted(oracle)
    menu = menu_site_paths(graph, source, sites, paths_per_site=3)
    priced = menu_thresholds(graph, source, menu)
    for site, value in priced.items():
        assert value >= oracle[site]
    for arc_path_owner, paths in menu.items():
        for arc_ids in paths:
            need, _ = path_threshold(graph, source, arc_ids)
            assert need is None or need >= oracle[arc_path_owner]


def test_demo_graph_comparators():
    check_graph(demo_graph(), source=0)


def test_forward_transform_matches_direct_simulation():
    rng = random.Random(20261203)
    for _ in range(300):
        capacity, reserve = 20, 3
        samples = tuple(rng.randint(-9, 9) for _ in range(rng.randint(1, 5)))
        shift, cap, requirement = forward_transform(samples, capacity, reserve)
        for battery in range(reserve, capacity + 1):
            charge, feasible = battery, True
            for demand in samples:
                charge -= demand
                if charge < reserve:
                    feasible = False
                    break
                charge = min(charge, capacity)
            if battery < (requirement if requirement is not None else capacity + 1):
                assert not feasible
            else:
                assert feasible and charge == min(cap, battery - shift)


def test_random_graphs_against_oracles():
    rng = random.Random(20261204)
    for _ in range(250):
        check_graph(random_graph(rng), source=0)


def test_comparators_after_updates_and_cache_invalidation():
    graph = demo_graph()
    model = ForwardModel(graph)
    demand = DemandDrivenBackward(graph, 2)
    before = demand.thresholds(0)
    graph.apply(Batch(delete=(0,)))
    with pytest.raises(ValueError):
        model.sites_at(graph.grid.capacity_wh, 0)
    model = ForwardModel(graph)
    after = demand.thresholds(0)  # revision change must invalidate memoized rows
    direct = full_direct(graph)[0]
    assert {site: value for value, site in after} == {
        site: value for site, value in sorted(direct.items(), key=lambda kv: kv[1])[:2]
    }
    assert model.sites_at(graph.grid.capacity_wh, 0) == frozenset(direct)
    assert before != after or not direct
