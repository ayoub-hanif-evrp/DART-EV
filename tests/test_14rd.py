"""STEP 14R-D: scalable evidence verification vs exhaustive oracle."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter_ns

from dart_ev.certified import CertifiedRequest, SolveMode, solve
from dart_ev.certified.certificate_checker import (
    VERIFICATION_EVIDENCE,
    VERIFICATION_ORACLE,
    check_certificate,
    check_result,
    oracle_crosscheck_certificate,
)
from dart_ev.certified.certificate_format import build_certificate, mutate_certificate
from dart_ev.incremental import Arc, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.reference import full_direct


ROOT = Path(__file__).resolve().parents[1]


def test_evidence_mode_does_not_call_full_direct(monkeypatch):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    cert = build_certificate(graph, req, result)

    calls = {"n": 0}

    def boom(*_a, **_k):
        calls["n"] += 1
        raise AssertionError("full_direct must not run in evidence mode")

    monkeypatch.setattr(
        "dart_ev.certified.certificate_checker.full_direct", boom
    )
    report = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
    assert report.accepted, report.errors
    assert report.used_full_direct is False
    assert calls["n"] == 0


def test_oracle_mode_uses_full_direct(monkeypatch):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    calls = {"n": 0}
    real = full_direct

    def wrapped(g):
        calls["n"] += 1
        return real(g)

    monkeypatch.setattr(
        "dart_ev.certified.certificate_checker.full_direct", wrapped
    )
    report = oracle_crosscheck_certificate(graph, cert)
    assert report.accepted, report.errors
    assert report.used_full_direct is True
    assert calls["n"] == 1
    assert report.oracle_ms >= 0


def test_evidence_and_oracle_agree_on_honest_and_tampered():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    e = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
    o = check_certificate(graph, cert, verification=VERIFICATION_ORACLE)
    assert e.accepted and o.accepted

    bad = mutate_certificate(cert, ("claim", "ranks", 0, "lower"), 0)
    bad = mutate_certificate(bad, ("claim", "ranks", 0, "upper"), 0)
    assert not check_certificate(graph, bad, verification=VERIFICATION_EVIDENCE).accepted
    assert not check_certificate(graph, bad, verification=VERIFICATION_ORACLE).accepted


def test_resource_limit_accepted_without_full_direct(monkeypatch):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT, max_expansions=1)
    result = solve(graph, req)
    assert result.status == "RESOURCE_LIMIT"

    def boom(*_a, **_k):
        raise AssertionError("full_direct")

    monkeypatch.setattr(
        "dart_ev.certified.certificate_checker.full_direct", boom
    )
    report = check_result(graph, req, result, verification=VERIFICATION_EVIDENCE)
    assert report.accepted, report.errors


def test_known_charge_evidence_without_full_direct(monkeypatch):
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.KNOWN_CHARGE,
        starting_charge=graph.grid.capacity_wh, j=1,
    )
    result = solve(graph, req)
    cert = build_certificate(graph, req, result)

    def boom(*_a, **_k):
        raise AssertionError("full_direct")

    monkeypatch.setattr(
        "dart_ev.certified.certificate_checker.full_direct", boom
    )
    assert check_certificate(graph, cert).accepted

    # False feasible rejected from independent U_j evidence
    bad = mutate_certificate(cert, ("claim", "status"), "CERTIFIED_FEASIBLE")
    bad = mutate_certificate(
        bad, ("claim", "known_charge"),
        {"status": "CERTIFIED_FEASIBLE", "battery_wh": graph.grid.reserve_wh, "j": 2},
    )
    # Also force mode/status fields used by checker
    bad = mutate_certificate(bad, ("claim", "mode"), "known_charge")
    report = check_certificate(graph, bad)
    assert not report.accepted


def test_proof_doc_mentions_evidence_mode():
    text = (ROOT / "proofs" / "certificate_checker.md").read_text(encoding="utf-8")
    assert "evidence" in text.lower()
    assert "full_direct" in text
    assert "sublinear" in text.lower()


def test_costs_separated_smoke(tmp_path=None):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    t0 = perf_counter_ns()
    result = solve(graph, req)
    solve_ms = (perf_counter_ns() - t0) / 1e6
    t1 = perf_counter_ns()
    cert = build_certificate(graph, req, result)
    serialize_ms = (perf_counter_ns() - t1) / 1e6
    ev = check_certificate(graph, cert, verification=VERIFICATION_EVIDENCE)
    ora = check_certificate(graph, cert, verification=VERIFICATION_ORACLE)
    assert ev.accepted and ora.accepted
    assert ev.used_full_direct is False
    assert ora.used_full_direct is True
    assert solve_ms >= 0 and serialize_ms >= 0
    assert ev.checker_ms >= 0 and ora.oracle_ms >= 0
