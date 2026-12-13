"""STEP 08: independent certificate checker, mutations, adversarial corpus."""

import copy
import random
from time import perf_counter_ns

import pytest

from dart_ev.certified import CertifiedRequest, SolveMode, solve
from dart_ev.certified.certificate_checker import check_certificate, check_result
from dart_ev.certified.certificate_format import (
    CERTIFICATE_FORMAT,
    build_certificate,
    certificate_from_json,
    certificate_to_json,
    mutate_certificate,
)
from dart_ev.incremental import Arc, Batch, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph


def test_honest_demo_certificate_accepted():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    report = check_result(graph, req, result)
    assert report.accepted, report.errors
    assert report.checker_ms >= 0
    cert = build_certificate(graph, req, result)
    assert cert["format"] == CERTIFICATE_FORMAT
    roundtrip = certificate_from_json(certificate_to_json(cert))
    assert check_certificate(graph, roundtrip).accepted


def test_checker_overhead_measured_separately():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    t0 = perf_counter_ns()
    result = solve(graph, req)
    solve_ms = (perf_counter_ns() - t0) / 1e6
    report = check_result(graph, req, result)
    assert report.accepted
    # Overhead is reported on the check report, not folded into solve timings.
    assert "checker_ms" not in (result.timings_ms or {})
    assert report.checker_ms >= 0
    assert solve_ms >= 0


@pytest.mark.parametrize(
    "path,value,needle",
    [
        (("model_digest",), "deadbeef", "model_digest"),
        (("model_revision",), 999999, "model_revision"),
        (("claim", "status"), "EXACT", "disagree"),  # corrupt ranks + EXACT
        (("claim", "ranks", 0, "lower"), 0, "disagree"),
        (("claim", "ranks", 0, "upper"), 0, "disagree"),
        (("claim", "ranks", 0, "exact"), True, "disagree"),
        (("claim", "witnesses", 0, "threshold_wh"), 3, "witness"),
        (("claim", "witnesses", 0, "site"), 999, "witness"),
        (("materialization", "expanded_states"), [], "expanded"),
    ],
)
def test_mutations_rejected(path, value, needle):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    cert = build_certificate(graph, req, result)
    # Specialize a few mutations that need computed wrongness
    if path == ("claim", "status") and value == "EXACT":
        # Force a false EXACT by corrupting a rank value while keeping status
        cert = mutate_certificate(cert, ("claim", "ranks", 0, "lower"), 0)
        cert = mutate_certificate(cert, ("claim", "ranks", 0, "upper"), 0)
        cert = mutate_certificate(cert, ("claim", "status"), "EXACT")
    elif path == ("claim", "ranks", 0, "exact") and value is True:
        cert = mutate_certificate(cert, ("claim", "ranks", 0, "lower"), 0)
        cert = mutate_certificate(cert, ("claim", "ranks", 0, "upper"), 999)
        cert = mutate_certificate(cert, ("claim", "ranks", 0, "exact"), True)
    elif path == ("claim", "ranks", 0, "lower"):
        # Raise lower above independent rebuild
        true_u = cert["claim"]["ranks"][0]["upper"]
        cert = mutate_certificate(cert, path, true_u + 5 if true_u is not None else 99)
    elif path == ("claim", "ranks", 0, "upper"):
        true_l = cert["claim"]["ranks"][0]["lower"]
        cert = mutate_certificate(cert, path, max(0, (true_l or 1) - 1))
    elif path == ("materialization", "expanded_states"):
        cert = mutate_certificate(cert, path, value)
        cert = mutate_certificate(cert, ("materialization", "expanded_physical_keys"), [])
    else:
        cert = mutate_certificate(cert, path, value)
    report = check_certificate(graph, cert)
    assert not report.accepted, (path, report.errors)
    if needle:
        assert any(needle in e for e in report.errors), report.errors
    # Oracle mode still rejects the same mutations (sandwich when applicable)
    assert not check_certificate(graph, cert, verification="oracle").accepted


def test_false_known_charge_feasible_rejected():
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.KNOWN_CHARGE,
        starting_charge=graph.grid.capacity_wh, j=1,
    )
    result = solve(graph, req)
    cert = build_certificate(graph, req, result)
    # Claim feasible at reserve for j=2 if that is false
    cert = mutate_certificate(cert, ("claim", "status"), "CERTIFIED_FEASIBLE")
    cert = mutate_certificate(
        cert, ("claim", "known_charge"),
        {"status": "CERTIFIED_FEASIBLE", "battery_wh": graph.grid.reserve_wh, "j": 2},
    )
    report = check_certificate(graph, cert)
    assert not report.accepted
    assert any("FEASIBLE" in e or "false" in e for e in report.errors)


def test_stale_revision_after_edit_rejected():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    cert = build_certificate(graph, req, result)
    graph.apply(Batch(delete=(0,)))
    report = check_certificate(graph, cert)
    assert not report.accepted
    assert any("digest" in e or "revision" in e for e in report.errors)


def test_resource_limit_certificate_still_sandwiches():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT, max_expansions=1)
    result = solve(graph, req)
    assert result.status == "RESOURCE_LIMIT"
    report = check_result(graph, req, result)
    assert report.accepted, report.errors


def test_adversarial_random_corpus_no_false_accept():
    rng = random.Random(808)
    accepted = rejected_mutations = 0
    for i in range(30):
        layers = rng.randint(2, 4)
        width = rng.randint(2, 3)
        capacity = rng.choice([12, 20, 28])
        reserve = rng.randint(0, 3)
        states = [(f"n{loc}", t) for t in range(layers) for loc in range(width)]
        index_of = {s: i for i, s in enumerate(states)}
        arcs, aid = [], 0
        for t in range(layers - 1):
            for loc in range(width):
                tgt = (f"n{rng.randrange(width)}", t + rng.randint(1, layers - 1 - t))
                arcs.append(Arc(
                    aid, index_of[(f"n{loc}", t)], index_of[tgt],
                    tuple(rng.randint(-5, 8) for _ in range(rng.randint(1, 3))),
                ))
                aid += 1
        terminals = [
            (index_of[s], rng.randint(0, 3))
            for s in states if rng.random() < 0.3
        ]
        graph = Graph(Grid(0, layers - 1, 1, capacity, reserve), states, arcs, terminals)
        req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
        result = solve(graph, req)
        report = check_result(graph, req, result)
        assert report.accepted, (i, report.errors)
        accepted += 1
        # Mutation: false exact optimality
        cert = build_certificate(graph, req, result)
        bad = mutate_certificate(cert, ("claim", "status"), "EXACT")
        bad = mutate_certificate(bad, ("claim", "ranks", 0, "lower"), 0)
        bad = mutate_certificate(bad, ("claim", "ranks", 0, "upper"), 0)
        bad = mutate_certificate(bad, ("claim", "ranks", 0, "exact"), True)
        if len(cert["claim"]["ranks"]) > 0 and cert["claim"]["ranks"][0]["lower"] not in (0, None):
            assert not check_certificate(graph, bad).accepted
            rejected_mutations += 1
        # Dense ties: many sites same terminal layer
        # (covered implicitly when random terminals collide)
    assert accepted == 30
    assert rejected_mutations >= 1


def test_site_time_policy_certificates():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT, bound_policy="site_time")
    result = solve(graph, req)
    assert check_result(graph, req, result).accepted


def test_proof_doc_present():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "proofs" / "certificate_checker.md").read_text(
        encoding="utf-8"
    )
    assert "Trusted computing base" in text
    assert "not sublinear" in text.lower() or "Not** sublinear" in text or "not** sublinear" in text
