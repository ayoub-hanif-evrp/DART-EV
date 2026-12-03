"""Work-budgeted adaptive repair: both branches exact (Prompt §4)."""

from dart_ev.incremental import Arc, Batch, Graph, Grid, Index
from dart_ev.incremental.adaptive import apply_adaptive
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.verification import label_rows


def test_adaptive_repair_branch_matches_rebuild():
    index = Index(demo_graph(), 2)
    oracle = Index(demo_graph(), 2)
    batch = Batch(upsert=(Arc(0, 0, 1, (-4,)),), delete=(2,))
    stats, info = apply_adaptive(index, batch, work_budget=10_000)
    oracle.apply(batch, rebuild=True)
    assert info["mode"] == "repair"
    assert stats.recomputed >= 1
    assert label_rows(index) == label_rows(oracle)


def test_adaptive_fallback_branch_matches_rebuild():
    index = Index(demo_graph(), 2)
    oracle = Index(demo_graph(), 2)
    batch = Batch(upsert=(Arc(0, 0, 1, (-4,)),), delete=(2,))
    stats, info = apply_adaptive(index, batch, work_budget=0)
    oracle.apply(batch, rebuild=True)
    assert info["mode"] == "rebuild_after_repair"
    assert info["wasted_recomputed"] >= 1
    assert label_rows(index) == label_rows(oracle)
    # Witnesses resolve through rebuilt rows, not partially repaired ones.
    for state in range(len(index.graph.states)):
        for label in index.labels(state):
            index.witness(state, label.site)


def test_adaptive_noop_and_terminal_edits():
    index = Index(demo_graph(), 2)
    oracle = Index(demo_graph(), 2)
    stats, info = apply_adaptive(index, Batch(), work_budget=0)
    assert info["mode"] == "noop" and stats.recomputed == 0
    batch = Batch(terminals=((2, 0, False),))
    apply_adaptive(index, batch, work_budget=0)
    oracle.apply(batch, rebuild=True)
    assert label_rows(index) == label_rows(oracle)
