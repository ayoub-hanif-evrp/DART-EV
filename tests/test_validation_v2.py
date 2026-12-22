"""validation_v2 verification, certificates, cache, and tamper checks."""

from __future__ import annotations

import inspect
import json
import random
from pathlib import Path

import pytest

from dart_ev.flagship import independent_certificate as cert
from dart_ev.flagship.direct_cache import SourceLRU, simulate_source_lru
from dart_ev.flagship.independent_forward import enumerate_site_thresholds
from dart_ev.flagship.journal_render import fixture_repair_example
from dart_ev.flagship.v2_audit import (
    V1_CFG,
    V1_RUN,
    _read_json,
    _read_rows,
    _v1_methods_for_trace,
    _v1_revisions,
    audit_v1_offline,
    verify_campaign_rows,
)
from dart_ev.incremental import Arc, Batch, Graph, Grid, Index

ROOT = Path(__file__).resolve().parents[1]


def test_certificate_module_has_no_inverse_imports():
    src = inspect.getsource(cert)
    assert "from dart_ev.incremental.energy" not in src
    assert "from dart_ev.incremental.forward_search" not in src
    assert "from dart_ev.incremental.index" not in src
    assert "DemandDrivenBackward" not in src
    assert "Index(" not in src


def _fixture_after():
    grid = Grid(0, 4, 1, 20, 2)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (4,)), Arc(2, 1, 3, (2,)), Arc(3, 2, 4, (1,))]
    graph = Graph(grid, states, arcs, [(3, 0), (4, 1)])
    index = Index(graph, 2)
    index.apply(Batch(upsert=(Arc(2, 1, 3, (6,)), Arc(4, 1, 4, (5,)))))
    return graph, index


def test_certificate_matches_exhaustive_fixture():
    graph, index = _fixture_after()
    labels = index.labels(0)
    ranks = [lab.need_wh for lab in labels]
    sites = [lab.site for lab in labels]
    assert cert.certify_ranks(graph, 0, ranks, sites, 2) == []
    assert enumerate_site_thresholds(graph, 0) == {1: 7, 0: 11}
    example = fixture_repair_example()
    assert example["witness"]["arc_ids"]


def test_certificate_more_than_k_sites_and_missing_rank():
    grid = Grid(0, 3, 1, 20, 1)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 1), ("d", 1)]
    arcs = [Arc(0, 0, 1, (2,)), Arc(1, 0, 2, (3,)), Arc(2, 0, 3, (4,)), Arc(3, 0, 4, (8,))]
    graph = Graph(grid, states, arcs, [(1, 0), (2, 1), (3, 2), (4, 3)])
    index = Index(graph, 2)
    labels = index.labels(0)
    ranks = [lab.need_wh for lab in labels]
    sites = [lab.site for lab in labels]
    assert len(enumerate_site_thresholds(graph, 0)) > 2
    assert cert.certify_ranks(graph, 0, ranks, sites, 2) == []
    one = Graph(Grid(0, 2, 1, 16, 1), [("o", 0), ("t", 1)], [Arc(0, 0, 1, (2,))], [(1, 0)])
    assert cert.certify_ranks(one, 0, [3, None], [0, None], 2) == []


def test_randomized_certificate_against_enumeration():
    rng = random.Random(20261223)
    for inst in range(40):
        n_term = rng.randint(3, 5)
        states = [("o", 0)] + [(f"t{i}", 1) for i in range(n_term)]
        arcs = [Arc(i, 0, 1 + i, (rng.randint(-1, 6),)) for i in range(n_term)]
        terminals = [(1 + i, i) for i in range(n_term)]
        graph = Graph(Grid(0, 2, 1, 16, 1), states, arcs, terminals)
        index = Index(graph, 2)
        for _ in range(2):
            labels = index.labels(0)
            ranks = [lab.need_wh for lab in labels] + [None] * (2 - len(labels))
            sites = [lab.site for lab in labels] + [None] * (2 - len(labels))
            errors = cert.certify_ranks(graph, 0, ranks[:2], sites[:2], 2)
            assert errors == [], {"inst": inst, "errors": errors, "sites": enumerate_site_thresholds(graph, 0)}
            victim = rng.choice(arcs)
            new = Arc(victim.id, victim.source, victim.target, (rng.randint(1, 7),))
            index.apply(Batch(upsert=(new,)))
            arcs = [new if a.id == victim.id else a for a in arcs]


def test_v1_offline_audit_regression():
    report = audit_v1_offline()
    assert report["status"] == "PASS", report["errors"]
    assert report["effectiveness"]["median_effective"] == 38.5
    assert report["effectiveness"]["n_ge_50"] == 8
    assert report["effectiveness"]["answer_changes_sum"] == 510
    assert report["primary"]["wins"] == 15


def _verify(rows):
    manifest = _read_json(V1_CFG / "manifest.json")
    traces = _read_json(V1_CFG / "traces.json")["traces"]
    return verify_campaign_rows(
        rows, jobs=manifest["jobs"], traces=traces,
        methods_for_trace=_v1_methods_for_trace, expected_revisions=_v1_revisions,
    )


def test_verifier_fails_closed_on_tampering():
    rows = _read_rows(V1_RUN / "rows.jsonl")
    assert _verify(rows)["status"] == "VERIFIED"
    assert _verify(rows[:-1])["status"] == "FAILED"
    assert _verify(rows + [rows[0]])["status"] == "FAILED"
    truncated = json.loads(json.dumps(rows))
    truncated[0]["phase_digests"] = truncated[0]["phase_digests"][:-1]
    assert _verify(truncated)["status"] == "FAILED"
    swapped = json.loads(json.dumps(rows))
    origin = next(iter(swapped[0]["thresholds_final"]))
    swapped[0]["thresholds_final"][origin] = [0, 0]
    assert _verify(swapped)["status"] == "FAILED"
    digest = json.loads(json.dumps(rows))
    digest[0]["phase_digests"][3] = "0" * 64
    assert _verify(digest)["status"] == "FAILED"
    missing_comp = [r for r in rows if not (r["trace_id"] == "val1-primary-00" and r["method"] == "snapshot-cache")]
    assert _verify(missing_comp)["status"] == "FAILED"


def test_lru_constant_time_and_capacity_simulation():
    cache = SourceLRU(2)
    cache.store("a", {"o1": [1], "o2": [2]})
    assert cache.peek_all("a", ["o1", "o2"]) is not None
    cache.store("b", {"o1": [3]})
    assert cache.entries == 2
    sim = simulate_source_lru(["a", "b", "a", "c", "a"], ["o1", "o2"], 4)
    assert sim["simulated"] is True
    assert sim["batch_misses"] >= 1


def test_render_refuses_missing_summary(tmp_path, monkeypatch):
    from dart_ev.flagship import journal_render_v2 as rend
    monkeypatch.setattr(rend, "ROOT", tmp_path)
    with pytest.raises(RuntimeError, match="missing prospective summary"):
        rend.render(run_id="no_such_run")
