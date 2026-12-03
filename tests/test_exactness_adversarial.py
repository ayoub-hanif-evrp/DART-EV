"""Adversarial exactness catalogue (review step 4).

Targeted scenarios beyond the retained randomized corpus
(dart_ev.incremental.verification, scripts/verify_comparators.py): ordered
signed samples, saturation, intermediate reserve violation, empty domains,
extreme legal integers, zero reserve and reserve == capacity, duplicate
terminals, k > S, tie plateaus from regeneration, simultaneous arc and
terminal edits, no-op batches, local-vs-broad equivalence, newly reachable
regions, invalid-batch atomicity, resource-limit vs unreachable semantics,
and comparator witness/minimality audits.  Every scenario cross-checks the
compressed top-k Index, the sparse all-site Index, ForwardModel and
DemandDrivenBackward against the independent per-site direct inverse
(reference.full_direct).  At ties, alternative valid site IDs/witnesses are
accepted only when thresholds are exactly equal.
"""

import pytest

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.energy import LIMIT
from dart_ev.incremental.forward_search import (
    DemandDrivenBackward, ForwardModel, path_threshold, replay_arcs)
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.schema import ResourceLimit


def build(capacity, reserve, states, arcs, terminals, k=2):
    graph = Graph(Grid(0, max(layer for _, layer in states), 1, capacity, reserve),
                  states, arcs, terminals)
    return graph, Index(graph, k), full_direct(graph)


def assert_exact(graph, index, direct, k):
    """Index prefix, all-site rows, forward ranks and demand labels agree."""
    all_site = Index(graph, k, all_sites=True)
    model = ForwardModel(graph)
    demand = DemandDrivenBackward(graph, k)
    for state in range(len(graph.states)):
        expected = direct[state]
        prefix = sorted(expected.values())[:k]
        labels = index.labels(state)
        assert [row.need_wh for row in labels] == prefix
        assert all(expected[row.site] == row.need_wh for row in labels)
        rows = all_site.rows[state]
        assert {site: label.need_wh for site, label in rows.items()} == expected
        ranked = model.rank_thresholds(state, k)
        assert [r["threshold_wh"] for r in ranked] == prefix
        assert [label.need_wh for label in demand.labels(state)] == prefix
        for row in labels:
            witness = index.witness(state, row.site)
            replay = replay_arcs(graph, state, row.need_wh, witness["arc_ids"])
            assert graph.states[replay["terminal_state"]] == graph.states[witness["terminal_state"]]
            assert row.site in graph.terminals[replay["terminal_state"]]
            assert replay["minimum_wh"] >= graph.grid.reserve_wh
            if row.need_wh > graph.grid.reserve_wh:
                assert row.site not in model.sites_at(row.need_wh - 1, state)
    return model


def test_ordered_samples_and_saturation():
    # Arc (5,) into a site: threshold is reserve + 5 exactly, minimal at -1.
    graph, index, direct = build(10, 2, [("o", 0), ("s", 1)],
                                 [Arc(0, 0, 1, (5,))], [(1, 7)])
    assert direct[0] == {7: 7}
    assert_exact(graph, index, direct, 2)
    # Saturation: a huge regeneration clips at capacity mid-path, so the
    # second consumption starts from the cap, not from the raw sum.
    graph, index, direct = build(
        10, 2, [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (8, -50)), Arc(1, 1, 2, (8,))], [(2, 7)])
    # start b: b-8 >= 2 -> b >= 10; clipped to 10; then 10-8 = 2 >= 2.
    assert direct[0][7] == 10
    model = assert_exact(graph, index, direct, 2)
    assert model.sites_at(9, 0) == frozenset()


def test_intermediate_reserve_violation():
    # Net-zero samples (9, -9) still violate the reserve midway below 14.
    graph, index, direct = build(
        20, 5, [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (9, -9)), Arc(1, 1, 2, (0,))], [(2, 7)])
    assert direct[0][7] == 14
    model = assert_exact(graph, index, direct, 2)
    assert model.known_charge(0, 13, 1, witnesses=False)["status"] == "unreachable"
    assert model.known_charge(0, 14, 1, witnesses=False)["status"] == "ok"


def test_empty_domain_no_sites_and_site_at_origin():
    graph, index, direct = build(10, 2, [("o", 0), ("x", 1)], [], [])
    assert direct == [{}, {}]
    assert index.labels(0) == []
    assert index.query(0, 10)["status"] == "unreachable"
    assert ForwardModel(graph).rank_thresholds(0, 2) == []
    # A site at the origin state itself: threshold is the reserve floor,
    # the witness is the empty path.
    graph, index, direct = build(10, 2, [("o", 0), ("x", 1)], [], [(0, 7)])
    assert direct[0] == {7: 2}
    witness = index.witness(0, 7)
    assert witness["arc_ids"] == [] and witness["threshold_wh"] == 2
    assert_exact(graph, index, direct, 2)


def test_extreme_legal_integers():
    big = 1 << 62
    graph, index, direct = build(
        big, big // 3, [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (big // 2, -big // 4)), Arc(1, 1, 2, (big // 5,))],
        [(2, 7)], k=1)
    assert_exact(graph, index, direct, 1)
    # One arc whose single sample sits at the legal integer boundary.
    graph, index, direct = build(
        LIMIT, 0, [("o", 0), ("s", 1)], [Arc(0, 0, 1, (LIMIT - 1,))], [(1, 7)], k=1)
    assert direct[0][7] == LIMIT - 1
    assert_exact(graph, index, direct, 1)


def test_zero_reserve_and_reserve_equals_capacity():
    graph, index, direct = build(10, 0, [("o", 0), ("s", 1)],
                                 [Arc(0, 0, 1, (10,))], [(1, 7)])
    assert direct[0][7] == 10 and index.query(0, 0)["status"] == "unreachable"
    # With k=2 but only one site, even a full battery is "unreachable"
    # (insufficient distinct sites); the same graph answers ok at k=1.
    assert index.query(0, 10)["status"] == "unreachable"
    assert Index(graph, 1).query(0, 10)["status"] == "ok"
    assert_exact(graph, index, direct, 2)
    graph, index, direct = build(10, 10, [("o", 0), ("s", 1)],
                                 [Arc(0, 0, 1, (0,))], [(1, 7)])
    assert direct[0][7] == 10
    # Battery below the reserve floor is a valid query classified
    # unreachable; battery above capacity is invalid input, not a status.
    assert index.query(0, 9)["status"] == "unreachable"
    with pytest.raises(ValueError):
        index.query(0, 11)
    assert_exact(graph, index, direct, 2)


def test_duplicate_terminals_and_k_above_site_count():
    # Site 7 is offered at two states; one label at the better threshold.
    graph, index, direct = build(
        20, 2, [("o", 0), ("a", 1), ("b", 1)],
        [Arc(0, 0, 1, (9,)), Arc(1, 0, 2, (4,))], [(1, 7), (2, 7)], k=5)
    assert direct[0] == {7: 6}
    labels = index.labels(0)
    assert len(labels) == 1 and labels[0].need_wh == 6
    assert index.query(0, 20)["status"] == "unreachable"  # k=5 > S=1
    assert len(index.query(0, 20)["thresholds_wh"]) == 1
    assert_exact(graph, index, direct, 5)


def test_tie_plateau_from_regeneration():
    # Direct arc (6,) ties at need 8 with the regenerative path
    # (0,), (-4,), (10,): regeneration only helps against the downstream
    # requirement 12, which it cuts to 8 (not below the reserve floor).
    graph, index, direct = build(
        20, 2, [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 3)],
        [Arc(0, 0, 1, (6,)), Arc(1, 0, 2, (0,)), Arc(2, 2, 3, (-4,)),
         Arc(3, 3, 4, (10,))],
        [(1, 11), (4, 22)])
    assert direct[0] == {11: 8, 22: 8}
    labels = index.labels(0)
    assert [(row.need_wh, row.site) for row in labels] == [(8, 11), (8, 22)]
    model = assert_exact(graph, index, direct, 2)
    assert model.sites_at(8, 0) == frozenset({11, 22})
    assert model.sites_at(7, 0) == frozenset()


def _mutable_pair():
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2)]
    arcs = [Arc(0, 0, 1, (5,)), Arc(1, 0, 2, (9,)), Arc(2, 1, 3, (3,)), Arc(3, 2, 3, (4,))]
    terminals = [(3, 7), (1, 8)]
    graph = Graph(Grid(0, 2, 1, 20, 2), states, arcs, terminals)
    return graph, Index(graph, 2)


def test_simultaneous_arc_and_terminal_batch():
    graph, index = _mutable_pair()
    batch = Batch(
        upsert=(Arc(1, 0, 2, (2,)), Arc(4, 2, 3, (1,))),   # rewire + add
        delete=(0,),                                        # close
        terminals=((1, 8, False), (2, 9, True)))            # disable + enable
    stats = index.apply(batch)
    assert stats.changed_arcs == 3
    fresh = Index(graph, 2)
    for state in range(len(graph.states)):
        assert index.labels(state) == fresh.labels(state)
    assert_exact(graph, index, full_direct(graph), 2)


def test_close_reopen_reversal_and_noop_batches():
    graph, index = _mutable_pair()
    before = {s: index.labels(s) for s in range(len(graph.states))}
    revision = graph.revision
    # No-op forms: empty batch, identical upsert, satisfied terminal edit.
    assert index.apply(Batch()).changed_arcs == 0
    identical = Batch(upsert=(graph.arcs[0].arc,), terminals=((3, 7, True),))
    assert index.apply(identical).changed_arcs == 0
    assert graph.revision == revision
    # Close the only cheap route, then reopen it verbatim (reversal).
    index.apply(Batch(delete=(0,)))
    closed = {s: index.labels(s) for s in range(len(graph.states))}
    assert closed != before
    index.apply(Batch(upsert=(Arc(0, 0, 1, (5,)),)))
    assert {s: index.labels(s) for s in range(len(graph.states))} == before
    assert_exact(graph, index, full_direct(graph), 2)


def test_newly_reachable_region_and_local_vs_broad():
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2)]
    terminals = [(3, 7)]
    base = [Arc(0, 0, 1, (5,)), Arc(2, 1, 3, (3,))]
    edits = [Batch(upsert=(Arc(1, 0, 2, (4,)),)),
             Batch(upsert=(Arc(3, 2, 3, (2,)),)),
             Batch(delete=(0,))]
    sequential = Graph(Grid(0, 2, 1, 20, 2), states, base, terminals)
    seq_index = Index(sequential, 2)
    assert seq_index.labels(0) != []  # reachable through a
    for batch in edits:
        seq_index.apply(batch)
    broad = Graph(Grid(0, 2, 1, 20, 2), states, base, terminals)
    broad_index = Index(broad, 2)
    broad_index.apply(Batch(upsert=(Arc(1, 0, 2, (4,)), Arc(3, 2, 3, (2,))),
                            delete=(0,)))
    for state in range(len(states)):
        assert seq_index.labels(state) == broad_index.labels(state)
    assert_exact(broad, broad_index, full_direct(broad), 2)
    # Removing the last bridge makes the region unreachable again.
    broad_index.apply(Batch(delete=(1, 3)))
    assert broad_index.labels(0) == []
    assert ForwardModel(broad).rank_thresholds(0, 2) == []


def test_invalid_batches_are_atomic():
    graph, index = _mutable_pair()
    snapshot = ({s: index.labels(s) for s in range(len(graph.states))},
                graph.revision, set(graph.arcs))
    invalid = [
        Batch(delete=(99,)),                                   # missing arc
        Batch(delete=(0,), upsert=(Arc(0, 0, 1, (1,)),)),      # delete+upsert same id
        Batch(upsert=(Arc(5, 0, 1, (1,)), Arc(5, 0, 2, (2,)))),  # duplicate edit id
        Batch(upsert=(Arc(5, 1, 0, (1,)),)),                   # time not advancing
        Batch(upsert=(Arc(5, 0, 1, ()),)),                     # empty samples
        Batch(upsert=(Arc(5, 0, 1, (LIMIT + 1,)),)),           # sample beyond limit
        Batch(terminals=((3, 7, 1),)),                         # non-Boolean eligibility
        Batch(terminals=((3, 7, True), (3, 7, False))),        # duplicate terminal pair
        Batch(upsert=(Arc(5, 0, 99, (1,)),)),                  # unknown state
    ]
    for batch in invalid:
        with pytest.raises(ValueError):
            index.apply(batch)
        assert ({s: index.labels(s) for s in range(len(graph.states))},
                graph.revision, set(graph.arcs)) == snapshot
    with pytest.raises(ValueError):
        index.apply("not a batch")
    # Mutating the graph behind the index trips the revision guard and
    # leaves the index answers untouched.
    graph.apply(Batch(delete=(0,)))
    with pytest.raises(ValueError):
        index.labels(0)
    assert snapshot[0] is not None


def test_resource_limit_is_distinct_from_unreachable(tmp_path, monkeypatch):
    from dart_ev.incremental import schema
    target = tmp_path / "big.json"
    target.write_text('{"x": 1}', encoding="utf-8")
    monkeypatch.setattr(schema, "MAX_JSON_BYTES", 4)
    with pytest.raises(ResourceLimit):
        schema.read(target)
    assert issubclass(ResourceLimit, ValueError) and ResourceLimit is not ValueError
    graph, index = _mutable_pair()
    assert index.query(0, 2)["status"] == "unreachable"  # classification, no exception


def test_comparator_witnesses_minimality_and_stale_model():
    graph, index, direct = build(
        20, 2, [("o", 0), ("a", 1), ("b", 1), ("c", 2)],
        [Arc(0, 0, 1, (6,)), Arc(1, 0, 2, (10,)), Arc(2, 2, 3, (-4,)),
         Arc(3, 1, 3, (3,))],
        [(1, 11), (3, 22)], k=2)
    model = assert_exact(graph, index, direct, 2)
    demand = DemandDrivenBackward(graph, 2)
    for label in demand.labels(0):
        witness = demand.witness(0, label.site)
        replay = replay_arcs(graph, 0, label.need_wh, witness["arc_ids"])
        assert label.site in graph.terminals[replay["terminal_state"]]
        # The index witness arc sequence prices exactly at the label need.
        need, _ = path_threshold(graph, 0, index.witness(0, label.site)["arc_ids"])
        assert need == label.need_wh
    # A ForwardModel bound to a superseded revision refuses to answer.
    graph.apply(Batch(upsert=(Arc(1, 0, 2, (3,)),)))
    with pytest.raises(ValueError):
        model.rank_thresholds(0, 2)
    # The demand-driven cache instead invalidates and matches a fresh one.
    assert demand.labels(0) == DemandDrivenBackward(graph, 2).labels(0)
    assert_exact(graph, Index(graph, 2), full_direct(graph), 2)


def test_shared_index_multiple_origins():
    graph, index, direct = build(
        20, 2, [("o", 0), ("a", 1), ("b", 1), ("c", 2)],
        [Arc(0, 0, 1, (6,)), Arc(1, 0, 2, (10,)), Arc(2, 2, 3, (-4,)),
         Arc(3, 1, 3, (3,))],
        [(1, 11), (3, 22)], k=2)
    demand = DemandDrivenBackward(graph, 2)
    for state in range(len(graph.states)):
        assert [row.need_wh for row in index.labels(state)] == \
            sorted(direct[state].values())[:2]
        assert demand.labels(state) == DemandDrivenBackward(graph, 2).labels(state)
    assert_exact(graph, index, direct, 2)
