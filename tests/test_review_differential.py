"""Review-driven differential checks against independent references.

Each case compares truncated DART-EV ranks with the sparse all-site index
and with a raw-sample forward oracle. Incremental repair is compared with
a fresh rebuild after every listed mutation.
"""

from __future__ import annotations

import random

from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.independent_certificate import certify_ranks, propagate_max_charge
from dart_ev.flagship.independent_forward import apply_samples
from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.energy import INF
from dart_ev.incremental.path_oracle import path_enumeration_thresholds
from dart_ev.incremental.reference import full_direct


def _graph(capacity, reserve, states, arcs, terminals, deadline=None):
    last = max(layer for _, layer in states)
    return Graph(
        Grid(0, last if deadline is None else deadline, 1, capacity, reserve),
        states,
        arcs,
        terminals,
    )


def _ranked(values, k):
    ordered = sorted(values)
    while len(ordered) < k:
        ordered.append(INF)
    return ordered[:k]


def _index_ranks(index, state, k):
    labels = index.labels(state)
    return _ranked([lab.need_wh for lab in labels], k)


def _assert_against_oracles(graph, k=2):
    topk = Index(graph, k, all_sites=False)
    allsite = Index(graph, k, all_sites=True)
    direct = full_direct(graph)
    for state in range(len(graph.states)):
        expected_map = direct[state]
        expected = _ranked(expected_map.values(), k)
        assert _index_ranks(topk, state, k) == expected
        assert _index_ranks(allsite, state, k) == expected
        assert {site: lab.need_wh for site, lab in allsite.rows[state].items()} == expected_map
        if graph.grid.capacity_wh - graph.grid.reserve_wh <= 40:
            enumerated = path_enumeration_thresholds(graph, state)
            assert enumerated == expected_map
            fwd = {}
            for charge in range(graph.grid.reserve_wh, graph.grid.capacity_wh + 1):
                for site in propagate_max_charge(graph, state, charge)["sites"]:
                    fwd.setdefault(site, charge)
            assert fwd == expected_map
        ranks = [None if v is INF else v for v in expected]
        sites = []
        remaining = dict(expected_map)
        for value in expected:
            if value is INF:
                break
            match = next(site for site, need in remaining.items() if need == value)
            sites.append(match)
            del remaining[match]
        errors = certify_ranks(graph, state, ranks, sites, k)
        assert errors == [], errors
    return topk, allsite, direct


def test_negative_energy_recuperation_and_clipping():
    graph = _graph(
        10,
        2,
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (8, -50)), Arc(1, 1, 2, (8,))],
        [(2, 7)],
    )
    _, _, direct = _assert_against_oracles(graph, k=1)
    assert direct[0][7] == 10


def test_equal_thresholds_for_distinct_sites():
    graph = _graph(
        20,
        2,
        [("o", 0), ("a", 1), ("b", 1)],
        [Arc(0, 0, 1, (4,)), Arc(1, 0, 2, (4,))],
        [(1, 11), (2, 22)],
    )
    topk, _, direct = _assert_against_oracles(graph, k=2)
    assert direct[0][11] == direct[0][22] == 6
    ranks = [lab.need_wh for lab in topk.labels(0)]
    assert ranks == [6, 6]


def test_multiple_connectors_same_site_count_once():
    graph = _graph(
        20,
        2,
        [("o", 0), ("c1", 1), ("c2", 1), ("far", 2)],
        [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (5,)), Arc(2, 0, 3, (1,))],
        [(1, 7), (2, 7), (3, 9)],
    )
    topk, allsite, direct = _assert_against_oracles(graph, k=2)
    assert set(direct[0]) == {7, 9}
    assert direct[0][7] == 5  # cheaper connector: start 5, sample 3
    labels = topk.labels(0)
    assert [lab.site for lab in labels]  # identities may tie-break
    assert sorted(lab.need_wh for lab in labels) == [3, 5]
    assert set(allsite.rows[0]) == {7, 9}


def test_unreachable_site_and_missing_rank_are_infinity():
    graph = _graph(
        10,
        2,
        [("o", 0), ("near", 1), ("far", 1)],
        [Arc(0, 0, 1, (1,)), Arc(1, 0, 2, (50,))],
        [(1, 3), (2, 8)],
    )
    topk, _, direct = _assert_against_oracles(graph, k=2)
    assert 8 not in direct[0]
    ranks = _index_ranks(topk, 0, 2)
    assert ranks[0] == 3
    assert ranks[1] is INF


def test_eligible_state_with_outgoing_arcs_still_counts():
    graph = _graph(
        12,
        2,
        [("o", 0), ("site", 1), ("later", 2)],
        [Arc(0, 0, 1, (2,)), Arc(1, 1, 2, (1,))],
        [(1, 4), (2, 5)],
    )
    _assert_against_oracles(graph, k=2)


def test_road_and_site_insertion_deletion_repair_matches_rebuild():
    graph = _graph(
        20,
        2,
        [("o", 0), ("a", 1), ("b", 1), ("c", 2)],
        [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (6,)), Arc(2, 1, 3, (2,))],
        [(1, 1), (2, 2), (3, 3)],
    )
    repaired = Index(graph, 2, all_sites=False)
    mutations = [
        Batch(upsert=(Arc(1, 0, 2, (2,)),)),
        Batch(delete=(0,)),
        Batch(terminals=((1, 1, False), (3, 4, True))),
        Batch(upsert=(Arc(3, 0, 3, (1,)),), terminals=((2, 2, False),)),
        Batch(),
        Batch(upsert=(Arc(0, 0, 1, (3,)),), terminals=((1, 1, True), (2, 2, True))),
    ]
    for batch in mutations:
        repaired.apply(batch, rebuild=False)
        rebuilt = Index(graph, 2, all_sites=False)
        allsite = Index(graph, 2, all_sites=True)
        direct = full_direct(graph)
        for state in range(len(graph.states)):
            expected = _ranked(direct[state].values(), 2)
            assert _index_ranks(repaired, state, 2) == expected
            assert _index_ranks(rebuilt, state, 2) == expected
            assert _index_ranks(allsite, state, 2) == expected


def test_incremental_graph_updates_match_complete_reconstruction():
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 2)]
    arcs = [Arc(0, 0, 1, (2,)), Arc(1, 0, 2, (4,)), Arc(2, 1, 3, (1,)), Arc(3, 2, 4, (1,))]
    terminals = [(3, 10), (4, 11)]
    live = _graph(16, 2, states, arcs, terminals)
    repaired = Index(live, 2)
    sequence = [
        Batch(upsert=(Arc(1, 0, 2, (1,)),)),
        Batch(delete=(2,)),
        Batch(terminals=((3, 10, False), (4, 12, True))),
        Batch(upsert=(Arc(2, 1, 3, (5,)),)),
    ]
    for batch in sequence:
        repaired.apply(batch)
        fresh = Graph(
            live.grid,
            live.states,
            [movement.arc for movement in live.arcs.values()],
            [(i, site) for i, sites in enumerate(live.terminals) for site in sites],
        )
        rebuilt = Index(fresh, 2)
        for state in range(len(live.states)):
            assert [lab.need_wh for lab in repaired.labels(state)] == [
                lab.need_wh for lab in rebuilt.labels(state)
            ]


def test_cache_eviction_and_reconciliation_sequence():
    cache = SourceLRU(max_entries=2)
    origins = ["a"]
    answers = {
        "A": {"a": [3, 8]},
        "B": {"a": [4, 9]},
        "C": {"a": [5, 10]},
    }
    materialized = None
    requested_log = []

    def request(key):
        nonlocal materialized
        requested_log.append(key)
        hit = cache.peek_all(key, origins)
        if hit is not None:
            return hit, True, materialized
        cache.store(key, answers[key])
        materialized = key
        return {o: list(answers[key][o]) for o in origins}, False, materialized

    out, hit, mat = request("A")
    assert not hit and mat == "A" and out["a"] == [3, 8]
    out, hit, mat = request("B")
    assert not hit and mat == "B"
    out, hit, mat = request("A")
    # Hit returns the stored A vector and leaves the solver at last materialized B? 
    # This unit test uses a simplified cache-only sequence: a hit does not change
    # the recorded materialized key.
    assert hit and mat == "B" and out["a"] == [3, 8]
    out, hit, mat = request("C")  # capacity 2: evicts B, A remains
    assert not hit and mat == "C"
    out, hit, mat = request("B")
    assert not hit and mat == "B" and out["a"] == [4, 9]
    assert cache.evictions >= 1
    # A copied vector must not mutate the stored answer.
    stored = cache.peek_all("B", origins)
    stored["a"][0] = 999
    again = cache.peek_all("B", origins)
    assert again["a"] == [4, 9]


def test_randomized_mutations_repair_equals_allsite_and_direct():
    rng = random.Random(20261225)
    graph = _graph(
        14,
        2,
        [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 2)],
        [Arc(0, 0, 1, (2, -1)), Arc(1, 0, 2, (3,)), Arc(2, 1, 3, (1, 2)), Arc(3, 2, 4, (-2, 4))],
        [(3, 1), (4, 2)],
    )
    repaired = Index(graph, 2)
    for step in range(24):
        kind = rng.randrange(4)
        if kind == 0:
            arc = rng.choice(list(graph.arcs.values())).arc
            samples = tuple(rng.randint(-3, 5) for _ in range(rng.randint(1, 3)))
            batch = Batch(upsert=(Arc(arc.id, arc.source, arc.target, samples),))
        elif kind == 1 and graph.arcs:
            batch = Batch(delete=(rng.choice(list(graph.arcs)),))
        elif kind == 2:
            state = rng.randrange(len(graph.states))
            site = rng.choice([1, 2, 3])
            enabled = site not in graph.terminals[state]
            batch = Batch(terminals=((state, site, enabled),))
        else:
            batch = Batch()
        repaired.apply(batch)
        _assert_against_oracles(graph, k=2)
        rebuilt = Index(graph, 2)
        for state in range(len(graph.states)):
            assert [lab.need_wh for lab in repaired.labels(state)] == [
                lab.need_wh for lab in rebuilt.labels(state)
            ]


def test_forward_sample_helper_matches_certificate_propagation():
    graph = _graph(
        10,
        2,
        [("o", 0), ("s", 1)],
        [Arc(0, 0, 1, (5, -5))],
        [(1, 7)],
    )
    assert apply_samples((5, -5), 6, 10, 2) is None
    assert apply_samples((5, -5), 7, 10, 2) == 7
    sites = propagate_max_charge(graph, 0, 7)["sites"]
    assert 7 in sites
    assert 7 not in propagate_max_charge(graph, 0, 6)["sites"]
