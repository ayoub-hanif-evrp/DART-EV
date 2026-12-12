"""STEP 04A: selectively invalidated demand cache vs oracles."""

import random

import pytest

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.incremental import Arc, Batch, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph, tiny, tiny_edit
from dart_ev.incremental.forward_search import DemandDrivenBackward, replay_arcs
from dart_ev.incremental.reference import full_direct


def _values(solver, source):
    return [need for need, _ in solver.thresholds(source)]


def test_demo_matches_demand_and_direct():
    graph = demo_graph()
    k = 2
    selective = SelectiveDemandCache(graph, k)
    demand = DemandDrivenBackward(graph, k)
    assert _values(selective, 0) == _values(demand, 0)
    direct = full_direct(graph)[0]
    for label in selective.labels(0):
        assert direct[label.site] == label.need_wh
        wit = selective.witness(0, label.site)
        replay = replay_arcs(graph, 0, label.need_wh, wit["arc_ids"])
        assert label.site in graph.terminals[replay["terminal_state"]]


def test_noop_batch_preserves_cache():
    graph = demo_graph()
    selective = SelectiveDemandCache(graph, 2)
    before = selective.thresholds(0)
    hits = selective.costs.cache_hits
    dirty, _, _ = graph.apply(Batch())
    selective.observe_apply(dirty, Batch())
    assert dirty == set()
    assert selective.thresholds(0) == before
    assert selective.costs.cache_hits > hits
    assert selective.costs.invalidations == 0


def test_arc_delete_invalidates_and_matches_rebuild():
    graph = demo_graph()
    selective = SelectiveDemandCache(graph, 2)
    selective.thresholds(0)
    batch = Batch(delete=(0,))
    dirty, _, _ = graph.apply(batch)
    selective.observe_apply(dirty, batch)
    demand = DemandDrivenBackward(graph, 2)
    assert _values(selective, 0) == _values(demand, 0)
    assert selective.costs.invalidations >= 1
    assert selective.costs.lazy_recomputes >= 1


def test_terminal_toggle_and_upsert():
    graph = demo_graph()
    selective = SelectiveDemandCache(graph, 2)
    selective.thresholds(0)
    # Disable site at state 2, add parallel arc.
    batch = Batch(
        upsert=(Arc(10, 0, 1, (5, -1)),),
        terminals=((2, 101, False),),
    )
    dirty, _, _ = graph.apply(batch)
    selective.observe_apply(dirty, batch)
    demand = DemandDrivenBackward(graph, 2)
    assert _values(selective, 0) == _values(demand, 0)
    direct = full_direct(graph)[0]
    for need, site in selective.thresholds(0):
        assert direct[site] == need


def test_parent_dirties_when_nonwinning_child_changes():
    """A non-winning alternative child route must still invalidate the parent."""
    # origin --a--> mid --b--> siteA; mid --c--> siteB (worse)
    grid = Grid(0, 2, 1, 30, 2)
    states = [("o", 0), ("m", 1), ("a", 2), ("b", 2)]
    arcs = [
        Arc(0, 0, 1, (3,)),
        Arc(1, 1, 2, (4,)),   # to site 1
        Arc(2, 1, 3, (10,)),  # to site 2, worse
    ]
    terminals = [(2, 1), (3, 2)]
    graph = Graph(grid, states, arcs, terminals)
    selective = SelectiveDemandCache(graph, 2)
    before = selective.thresholds(0)
    assert before[0][1] == 1  # site 1 cheaper
    # Improve the previously non-winning arc to site 2.
    batch = Batch(upsert=(Arc(2, 1, 3, (1,)),))
    dirty, _, _ = graph.apply(batch)
    selective.observe_apply(dirty, batch)
    after = selective.thresholds(0)
    demand = DemandDrivenBackward(graph, 2)
    assert after == demand.thresholds(0)
    assert after != before or after[0][0] != before[0][0]


def test_mixed_tiny_edits_against_full_rebuild():
    rng, grid, states, arcs, terminals, allowed = tiny(404)
    graph = Graph(grid, states, arcs, terminals)
    next_id = max((a.id for a in arcs), default=-1) + 1
    selective = SelectiveDemandCache(graph, 3)
    for _ in range(12):
        try:
            batch = tiny_edit(rng, graph, allowed, next_id)
            if batch.upsert:
                next_id = max(next_id, max(a.id for a in batch.upsert) + 1)
            dirty, _, _ = graph.apply(batch)
        except ValueError:
            continue
        selective.observe_apply(dirty, batch)
        demand = DemandDrivenBackward(graph, 3)
        for source in range(min(3, len(graph.states))):
            assert _values(selective, source) == _values(demand, source)


def test_unobserved_revision_clears_conservatively():
    graph = demo_graph()
    selective = SelectiveDemandCache(graph, 2)
    selective.thresholds(0)
    graph.apply(Batch(delete=(1,)))
    # No observe_apply → sync clears.
    demand = DemandDrivenBackward(graph, 2)
    assert _values(selective, 0) == _values(demand, 0)
    assert selective.costs.full_clears >= 1
