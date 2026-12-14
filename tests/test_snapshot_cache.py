"""STEP 04B: bounded semantic snapshot cache."""

from dart_ev.comparators.snapshot_cache import (
    BoundedSnapshotCache,
    request_digest,
    semantic_graph_digest,
)
from dart_ev.incremental import Arc, Batch
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.reference import full_direct


def test_hit_miss_and_digest_changes():
    graph = demo_graph()
    cache = BoundedSnapshotCache(max_entries=4)
    rows1, _ = cache.query_thresholds(graph, 0, 2)
    assert cache.costs.misses == 1
    rows2, _ = cache.query_thresholds(graph, 0, 2)
    assert cache.costs.hits == 1
    assert rows1 == rows2
    demand = DemandDrivenBackward(graph, 2)
    expected = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in demand.labels(0)]
    assert rows1 == expected


def test_semantic_edit_changes_digest_and_misses():
    graph = demo_graph()
    cache = BoundedSnapshotCache(max_entries=8)
    d0 = semantic_graph_digest(graph)
    cache.query_thresholds(graph, 0, 2)
    graph.apply(Batch(delete=(0,)))
    d1 = semantic_graph_digest(graph)
    assert d0 != d1
    cache.query_thresholds(graph, 0, 2)
    assert cache.costs.misses == 2
    direct = full_direct(graph)[0]
    rows, _ = cache.query_thresholds(graph, 0, 2)
    for row in rows:
        assert direct[row["site"]] == row["threshold_wh"]


def test_aba_content_hits_across_revision_counter():
    """A→B→A with identical content must hit despite rising graph.revision."""
    from dart_ev.incremental import Arc

    graph = demo_graph()
    cache = BoundedSnapshotCache(max_entries=8)
    d_a = semantic_graph_digest(graph)
    rev0 = graph.revision
    rows_a, _ = cache.query_thresholds(graph, 0, 2)
    assert cache.costs.misses == 1 and cache.costs.hits == 0
    # B: different samples
    graph.apply(Batch(upsert=(Arc(0, 0, 1, (9, -1)),)))
    assert graph.revision > rev0
    assert semantic_graph_digest(graph) != d_a
    cache.query_thresholds(graph, 0, 2)
    assert cache.costs.misses == 2
    # A again: restore original samples; revision advanced but content = A
    graph.apply(Batch(upsert=(Arc(0, 0, 1, (4, -2)),)))
    assert semantic_graph_digest(graph) == d_a
    rows_again, _ = cache.query_thresholds(graph, 0, 2)
    assert rows_again == rows_a
    assert cache.costs.hits == 1
    # Fresh exact check
    demand = DemandDrivenBackward(graph, 2)
    expected = [{"site": lab.site, "threshold_wh": lab.need_wh} for lab in demand.labels(0)]
    assert rows_again == expected


def test_identical_looking_forecast_not_same_without_full_digest():
    """Same topology shape with different samples must not share a snapshot."""
    g1 = demo_graph()
    g2 = demo_graph()
    g2.apply(Batch(upsert=(Arc(0, 0, 1, (9, -2)),)))  # same endpoints, different samples
    assert request_digest(g1, 0, 2, witnesses=False) != request_digest(g2, 0, 2, witnesses=False)


def test_lru_eviction_budget():
    graph = demo_graph()
    cache = BoundedSnapshotCache(max_entries=2)
    # Distinct keys via k
    cache.query_thresholds(graph, 0, 1)
    cache.query_thresholds(graph, 0, 2)
    assert len(cache._store) == 2
    cache.query_thresholds(graph, 0, 1)  # hit, moves to end
    # Force third key by mutating then restoring via new miss with witnesses flag
    cache.query_thresholds(graph, 0, 1, witnesses=True)
    assert len(cache._store) == 2
    assert cache.costs.eviction_count >= 1


def test_no_future_revision_prefill():
    graph = demo_graph()
    cache = BoundedSnapshotCache(max_entries=4)
    cache.query_thresholds(graph, 0, 2)
    entries_before = len(cache._store)
    # Apply a future edit without querying — cache must not grow with speculative fills.
    graph.apply(Batch(delete=(3,)))
    assert len(cache._store) == entries_before


def test_memo_checked_before_payload_and_batch_shares_backend():
    graph = demo_graph()
    d1 = semantic_graph_digest(graph)
    d2 = semantic_graph_digest(graph)
    assert d1 == d2
    assert getattr(graph, "_semantic_digest_memo")[0] == graph.revision
    cache = BoundedSnapshotCache(max_entries=16)
    out = cache.query_batch(graph, {"a": 0, "b": 0}, 2)
    assert out["a"] == out["b"]
    # Same source key in one batch: one shared miss compute, no duplicate work
    assert cache.costs.misses == 1
    assert cache.costs.hits == 0
    out2 = cache.query_batch(graph, {"a": 0}, 2)
    assert cache.costs.hits == 1
    assert out2["a"] == out["a"]


def test_append_isolates_invalidates_digest_memo():
    from dart_ev.realism.online import OnlineGraph
    from dart_ev.incremental import Grid

    g = OnlineGraph(Grid(0, 2, 1, 10, 1), [("o", 0), ("a", 1)], [], [])
    d0 = semantic_graph_digest(g)
    rev0 = g.revision
    g.append_isolates([("b", 2)])
    assert g.revision > rev0
    d1 = semantic_graph_digest(g)
    assert d0 != d1
