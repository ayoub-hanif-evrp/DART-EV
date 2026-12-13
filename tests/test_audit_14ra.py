"""STEP 14R-A: adversarial audit regressions."""

import copy

import pytest

from dart_ev.certified import CertifiedRequest, SolveMode, solve
from dart_ev.certified.certificate_checker import check_certificate
from dart_ev.certified.certificate_format import build_certificate, mutate_certificate
from dart_ev.certified.dynamic_repair import DynamicCertifiedSession
from dart_ev.certified.identity import compute_model_digest, compute_request_digest
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.timing_contract import conventional_median
from dart_ev.incremental import Arc, Batch, Graph, Grid


def test_topology_digest_distinguishes_different_arcs():
    g1 = Graph(
        Grid(0, 2, 1, 10, 1),
        [("o", 0), ("a", 1), ("b", 2)],
        [Arc(0, 0, 1, (3,)), Arc(1, 1, 2, (2,))],
        [(2, 7)],
    )
    g2 = Graph(
        Grid(0, 2, 1, 10, 1),
        [("o", 0), ("a", 1), ("b", 2)],
        [Arc(0, 0, 1, (9,)), Arc(1, 1, 2, (2,))],
        [(2, 7)],
    )
    d1, d2 = compute_model_digest(g1), compute_model_digest(g2)
    assert d1 != d2


def test_request_digest_binds_resource_caps():
    graph = Graph(Grid(0, 1, 1, 8, 1), [("o", 0), ("s", 1)], [Arc(0, 0, 1, (2,))], [(1, 1)])
    model_d = GraphReferenceModel(graph).digest()
    r1 = CertifiedRequest(source=0, k=1, max_expansions=4)
    r2 = CertifiedRequest(source=0, k=1, max_expansions=8)
    assert compute_request_digest(r1, model_d) != compute_request_digest(r2, model_d)


def test_rejects_infinite_lower_with_finite_reference():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    cert = mutate_certificate(cert, ("claim", "ranks", 0, "lower"), None)
    cert = mutate_certificate(cert, ("claim", "ranks", 0, "upper"), 7)
    report = check_certificate(graph, cert)
    assert not report.accepted
    assert any(
        "infinite" in e.lower()
        or "omitted lower" in e.lower()
        or "disagree" in e.lower()
        for e in report.errors
    ), report.errors
    # Oracle mode also rejects via R* sandwich
    oracle = check_certificate(graph, cert, verification="oracle")
    assert not oracle.accepted
    assert oracle.used_full_direct


def test_rejects_duplicate_rank_index():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    ranks = copy.deepcopy(cert["claim"]["ranks"])
    ranks[1]["rank"] = 1
    cert = mutate_certificate(cert, ("claim", "ranks"), ranks)
    assert not check_certificate(graph, cert).accepted


def test_rejects_known_charge_battery_mismatch():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.KNOWN_CHARGE, starting_charge=12, j=1,
    )
    cert = build_certificate(graph, req, solve(graph, req))
    cert["claim"]["known_charge"]["battery_wh"] = 5
    report = check_certificate(graph, cert)
    assert not report.accepted


def test_rejects_missing_witness_for_exact_finite_upper():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    cert = mutate_certificate(cert, ("claim", "witnesses"), [])
    report = check_certificate(graph, cert)
    assert not report.accepted
    assert any("witness" in e for e in report.errors)


def test_stale_certificate_rejected_after_topology_change():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    graph.apply(Batch(upsert=(Arc(0, 0, 1, (50,)),)))
    assert not check_certificate(graph, cert).accepted


def test_dynamic_session_on_graph_revision_not_manual_cache_clear():
    graph = Graph(
        Grid(0, 2, 1, 20, 2),
        [("o", 0), ("m", 1), ("s", 2)],
        [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
        [(2, 9)],
    )
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    session = DynamicCertifiedSession(graph, req, reuse=True)
    session.certify()
    dirty, _, _ = graph.apply(Batch(upsert=(Arc(0, 0, 1, (5,)),)))
    session.on_graph_revision(dirty)
    assert session._stale is True
    assert session._cached_revision is None
    after = session.certify()
    assert after.model_revision == graph.revision
    assert check_certificate(graph, build_certificate(graph, req, after)).accepted


def test_conventional_median_even_length():
    assert conventional_median([1, 2]) == 1.5
    assert conventional_median([1, 2, 3]) == 2