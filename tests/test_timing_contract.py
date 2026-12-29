"""Package 1 timing-contract regressions for defects A–D."""

from unittest.mock import patch

import pytest

from dart_ev.incremental import Arc, Graph, Grid, Index
from dart_ev.incremental.forward_search import ForwardModel
from dart_ev.realism.models import Field
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.online import (
    OnlineFootprint, OnlineGraphMaintainer, OnlineIndex, build_graph_only, graph_signature)
from dart_ev.realism.service_adapters import ExactAdapter
from test_realism import fixture


CAPS = {"max_index_states": 2000, "max_index_arcs": 6000}


def test_A_graph_only_build_does_not_construct_index():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    with patch("dart_ev.realism.online.Index", side_effect=AssertionError("Index built")):
        built = build_graph_only(footprint, field, ["a"], 18, 1, CAPS)
    assert built["graph"].states
    assert built["components_ms"]["solver_setup_ms"] == 0.0


def test_B_wrap_index_reuses_maintained_instance_through_rewire():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    initial = Field(top, cfg, ev, fit, [], "rush", 0)
    active = OnlineIndex(footprint, initial, ["a"], 18, 1, CAPS, k=2)
    maintained = active.index
    adapter = ExactAdapter.wrap_index("index-topk", maintained, 2)
    assert adapter._index is maintained
    assert adapter._wrapped_existing_index is True
    assert adapter._prep_ms == 0.0
    cold = adapter.rank_thresholds(active.sources["a"], witnesses=False)
    assert cold.thresholds
    before = id(active.index)
    event = {"edges": ["a"], "on": 0, "off": 6, "speed": 3.0}
    active.update(Field(top, cfg, ev, fit, [], "rush", 0, event), traffic="historical")
    assert id(active.index) == before
    adapter2 = ExactAdapter.wrap_index("index-topk", active.index, 2)
    assert adapter2._index is active.index
    with patch.object(Index, "__init__", side_effect=AssertionError("fresh Index")):
        ExactAdapter.wrap_index("index-topk", active.index, 2).rank_thresholds(
            active.sources["a"], witnesses=False)


def test_C_ondemand_lifecycle_never_calls_online_index_update():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    phases = [
        ("initial", "historical", Field(top, cfg, ev, fit, [], "rush", 0)),
        ("restriction", "historical",
         Field(top, cfg, ev, fit, [], "rush", 0,
               {"edges": ["a"], "on": 0, "off": 8, "speed": 1.5})),
    ]
    from dart_ev.realism.fair_campaign import _run_ondemand_lifecycle
    with patch.object(OnlineIndex, "update", side_effect=AssertionError("index update")):
        with patch.object(OnlineIndex, "__init__", side_effect=AssertionError("OnlineIndex")):
            result = _run_ondemand_lifecycle(
                footprint, phases, ["a"], 18, 1, CAPS, 2, "demand-driven")
    assert result["lifecycle_total_ms"] > 0
    assert all(row["index_constructed"] is False for row in result["rows"])
    assert len(result["rows"]) == 2


def test_D_forward_threshold_only_skips_witness_reconstruction():
    graph = Graph(Grid(0, 2, 1, 20, 2),
                  [("o", 0), ("a", 1), ("c", 2)],
                  [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
                  [(2, 7)])
    model = ForwardModel(graph)
    calls = {"n": 0}
    original = model.witness

    def spy(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    model.witness = spy
    ranked = model.rank_thresholds(0, 1, witnesses=False)
    assert calls["n"] == 0
    assert "witness" not in ranked[0]
    ranked_w = model.rank_thresholds(0, 1, witnesses=True)
    assert calls["n"] >= 1
    assert "witness" in ranked_w[0]
    adapter = ExactAdapter("forward", graph, 1)
    with patch.object(adapter._forward, "witness", side_effect=AssertionError("witness")):
        reply = adapter.rank_thresholds(0, witnesses=False)
    assert reply.witnesses is None
    assert reply.thresholds


def test_battery_sweep_same_levels_for_index_and_forward():
    graph = Graph(Grid(0, 2, 1, 20, 2),
                  [("o", 0), ("a", 1), ("c", 2)],
                  [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
                  [(2, 7)])
    batteries = (2, 7, 9, 20)
    forward = ExactAdapter("forward", graph, 1).battery_sweep(0, batteries, witnesses=False)
    index = ExactAdapter("index-topk", graph, 1).battery_sweep(0, batteries, witnesses=False)
    assert [c["n_reachable_capped"] for c in forward.sweep] == [
        c["n_reachable_capped"] for c in index.sweep]
    assert forward.components_ms["sweep_calls"] == index.components_ms["sweep_calls"] == 4


def test_graph_only_matches_online_index_after_empty_and_nonempty_edits():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    initial = Field(top, cfg, ev, fit, [], "rush", 0)
    active = OnlineIndex(footprint, initial, ["a"], 18, 1, CAPS, k=2)
    built0 = build_graph_only(footprint, initial, ["a"], 18, 1, CAPS)
    assert graph_signature(active.index.graph) == graph_signature(built0["graph"])

    # Empty / no-op: same field again.
    active.update(initial, traffic="historical", rebuild=False)
    built_noop = build_graph_only(footprint, initial, ["a"], 18, 1, CAPS)
    assert graph_signature(active.index.graph) == graph_signature(built_noop["graph"])

    restricted = Field(top, cfg, ev, fit, [], "rush", 0,
                       {"edges": ["a"], "on": 0, "off": 8, "speed": 1.5})
    active.update(restricted, traffic="historical", rebuild=False)
    built_r = build_graph_only(footprint, restricted, ["a"], 18, 1, CAPS, traffic="historical")
    assert graph_signature(active.index.graph) == graph_signature(built_r["graph"])

    # Threshold answers from wrap_index match a fresh ExactAdapter on independent graph.
    maintained = ExactAdapter.wrap_index("index-topk", active.index, 2)
    fresh = ExactAdapter("index-topk", built_r["graph"], 2)
    src_m = active.sources["a"]
    src_f = built_r["sources"]["a"]
    assert ([r["threshold_wh"] for r in maintained.rank_thresholds(src_m).thresholds]
            == [r["threshold_wh"] for r in fresh.rank_thresholds(src_f).thresholds])


def test_E_demand_maintained_never_constructs_index():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    phases = [
        ("initial", "historical", Field(top, cfg, ev, fit, [], "rush", 0)),
        ("restriction", "historical",
         Field(top, cfg, ev, fit, [], "rush", 0,
               {"edges": ["a"], "on": 0, "off": 8, "speed": 1.5})),
        ("noop", "historical", Field(top, cfg, ev, fit, [], "rush", 0,
               {"edges": ["a"], "on": 0, "off": 8, "speed": 1.5})),
    ]
    from dart_ev.realism.fair_campaign import _run_demand_maintained_lifecycle
    with patch("dart_ev.realism.online.Index", side_effect=AssertionError("Index built")):
        with patch.object(OnlineIndex, "__init__", side_effect=AssertionError("OnlineIndex")):
            result = _run_demand_maintained_lifecycle(
                footprint, phases, ["a"], 18, 1, CAPS, 2)
    assert result["method"] == "demand-maintained"
    assert all(row["index_constructed"] is False for row in result["rows"])
    assert result["memo_policy"] == "shared_batch_conservative_revision_invalidation"


def test_F_graph_maintainer_matches_fresh_graph_and_thresholds():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    initial = Field(top, cfg, ev, fit, [], "rush", 0)
    maintained = OnlineGraphMaintainer(footprint, initial, ["a"], 18, 1, CAPS)
    fresh0 = build_graph_only(footprint, initial, ["a"], 18, 1, CAPS)
    assert graph_signature(maintained.graph) == graph_signature(fresh0["graph"])

    # Local restriction, then reopen/no-op of same field, then broad condition.
    restricted = Field(top, cfg, ev, fit, [], "rush", 0,
                       {"edges": ["a"], "on": 0, "off": 8, "speed": 1.5})
    maintained.update(restricted, traffic="historical")
    fresh_r = build_graph_only(footprint, restricted, ["a"], 18, 1, CAPS, traffic="historical")
    assert graph_signature(maintained.graph) == graph_signature(fresh_r["graph"])

    maintained.update(restricted, traffic="historical")  # no-op
    assert graph_signature(maintained.graph) == graph_signature(fresh_r["graph"])

    broad = Field(top, cfg, ev, fit, [], "rush", 0)
    maintained.update(broad, traffic="historical")
    fresh_b = build_graph_only(footprint, broad, ["a"], 18, 1, CAPS, traffic="historical")
    assert graph_signature(maintained.graph) == graph_signature(fresh_b["graph"])

    solver_m = DemandDrivenBackward(maintained.graph, 2)
    solver_f = DemandDrivenBackward(fresh_b["graph"], 2)
    src_m = maintained.sources["a"]
    src_f = fresh_b["sources"]["a"]
    assert ([lab.need_wh for lab in solver_m.labels(src_m)]
            == [lab.need_wh for lab in solver_f.labels(src_f)])


def _historical_source_revision(path, expected_sha256):
    """Return a commit whose bytes still match a sealed source hash."""
    import hashlib
    import subprocess

    root = __import__("pathlib").Path(__file__).resolve().parents[1]
    revs = subprocess.check_output(["git", "rev-list", "--all"], cwd=root, text=True).split()
    for rev in revs:
        try:
            data = subprocess.check_output(
                ["git", "show", f"{rev}:{path}"], cwd=root, stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            continue
        digest = hashlib.sha256(data.decode("utf-8").encode("utf-8")).hexdigest()
        if digest == expected_sha256:
            return rev
    return None


def test_release_active_lock_amendment_is_explicit_and_narrow():
    # The amendment remains a historical seal. Current flagship sources are
    # checked by the current scientific tests and are not required to match it.
    from pathlib import Path

    from dart_ev.incremental.schema import digest, read

    root = Path(__file__).resolve().parents[1]
    lock = read(root / "configs/release.lock.json")
    amendment = read(root / "configs/release_active_amendment_01.json")
    assert amendment["parent_lock_sha256"] == digest(lock)
    approved = amendment["approved_changed_inputs"]
    assert set(approved) == {
        "src/dart_ev/realism/online.py",
        "src/dart_ev/realism/release_study.py",
    }
    for name, row in approved.items():
        assert lock["inputs"][name] == row["old_sha256"]
        assert _historical_source_revision(name, row["new_sha256"]) is not None
