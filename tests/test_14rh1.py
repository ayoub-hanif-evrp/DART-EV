"""STEP 14R-H1 tests: accounting repairs, runner, holdout bans, auth."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from dart_ev.certified.confirmatory_runner import (
    enumerate_jobs,
    execute_cell,
    load_config,
    run_smoke_dev,
    summarize_enumeration,
    verify_original_v2_preserved,
    write_dry_run_manifest,
)
from dart_ev.certified.confirmatory_v2 import approval_is_valid
from dart_ev.certified.dynamic_repair import DynamicCertifiedSession
from dart_ev.certified.revised_pilot import _LifecycleDriver, make_synthetic_graph
from dart_ev.certified.scalability_graphs import make_band_graph
from dart_ev.incremental import Batch


ROOT = Path(__file__).resolve().parents[1]


def test_original_v2_checksum_preserved():
    assert verify_original_v2_preserved()["ok"] is True


def test_approval_rejects_negation():
    assert approval_is_valid("Approve confirmatory-v2-amendment-01 execution")
    assert not approval_is_valid("Do not Approve confirmatory-v2-amendment-01 execution")
    assert not approval_is_valid("Defer confirmatory-v2 execution")
    assert not approval_is_valid("Approve confirmatory-v2 execution never")
    assert not approval_is_valid(None)


def test_oracle_does_not_reinvoke_method():
    graph = make_synthetic_graph(
        16001,
        layers_choices=[3],
        width_choices=[2],
        capacity_choices=[20],
        reserve_max=2,
    )
    d = _LifecycleDriver("demand-driven", graph, 1, 0, [1])
    calls = {"n": 0}
    real = d._query_one

    def wrapped(src):
        calls["n"] += 1
        return real(src)

    d._query_one = wrapped
    d.query_batch(2, 0.5)
    # Timed queries invoke once per source; oracle must not add calls.
    assert calls["n"] == 2


def test_dynamic_diagnostics_disclose_no_bound_retention():
    graph = make_synthetic_graph(
        16002,
        layers_choices=[3],
        width_choices=[2],
        capacity_choices=[20],
        reserve_max=2,
    )
    from dart_ev.certified import CertifiedRequest, SolveMode
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    sess = DynamicCertifiedSession(graph, req, reuse=True)
    r0 = sess.certify()
    assert r0.diagnostics["dynamic"]["bound_tables_retained"] is False
    # Force a revision if possible.
    if graph.arcs:
        aid = min(graph.arcs)
        old = graph.arcs[aid].arc
        from dart_ev.incremental import Arc
        batch = Batch(upsert=(Arc(old.id, old.source, old.target, (1, -1)),))
        sess.apply_revision(batch)
        r1 = sess.certify()
        assert r1.diagnostics["dynamic"]["bound_tables_retained"] is False
        assert r1.diagnostics["dynamic"]["reuse_kind"] == "seed_expanded_fresh_bounds"


def test_scalability_band_sizes():
    g, meta = make_band_graph(16001, "S100")
    assert meta["n_states"] >= 100
    assert len(g.states) == meta["n_states"]


def test_dry_run_enumeration_and_smoke():
    cfg = load_config()
    assert cfg["campaign_id"] == "confirmatory-v2-amendment-01"
    cells = enumerate_jobs(cfg)
    summary = summarize_enumeration(cells)
    assert summary["n_method_invocations"] > 0
    out = ROOT / "results" / "v2" / "confirmatory" / "confirmatory-v2-amendment-01"
    man = write_dry_run_manifest(cfg, out)
    assert man["summary"]["n_method_invocations"] == summary["n_method_invocations"]
    # Holdout seed execution blocked
    holdout = next(c for c in cells if 15000 <= c.seed <= 15999)
    with pytest.raises(PermissionError):
        execute_cell(cfg, holdout, allow_holdout=False)
    smoke = run_smoke_dev()
    assert smoke["holdouts_executed"] is False
    assert smoke["confirmatory_launched"] is False
    assert smoke["n_smoke_executed"] >= 1
    assert smoke["original_v2_preserved"]["ok"] is True


def test_artifacts_exist():
    assert (ROOT / "docs" / "research_v2" / "H1_AUDIT_FINDINGS.md").is_file()
    assert (ROOT / "docs" / "research_v2" / "CAMPAIGN_PROTOCOL_v2_amendment_01.md").is_file()
    assert (ROOT / "configs" / "confirmatory_campaign_v2_amendment_01.yaml").is_file()
