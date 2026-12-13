"""STEP 14R-D1: certificate soundness repairs and implicit evidence verification."""

from __future__ import annotations

import pytest

from dart_ev.certified import (
    CertifiedRequest,
    ImplicitInputMutationError,
    SolveMode,
    build_certificate,
    check_certificate,
    check_certificate_model,
    solve,
    solve_model,
)
from dart_ev.certified.certificate_format import mutate_certificate
from dart_ev.certified.identity import compute_request_digest
from dart_ev.certified.implicit_model import make_implicit_from_view
from dart_ev.certified.incremental_bounds import IncrementalBoundEngine, assert_matches_full
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.reference_model import GraphReferenceModel
from dart_ev.certified.status_table import KNOWN_STATUSES, STATUS_BY_MODE
from dart_ev.incremental import Arc, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.reference import full_direct


def _two_path_same_site():
    """Expensive short path and cheap long path to the same site."""
    # 0 o L0
    # 1 exp L1  2 term_exp L2 site 5
    # 3 c1 L1  4 c2 L2  5 term_cheap L3 site 5
    states = [("o", 0), ("e1", 1), ("et", 2), ("c1", 1), ("c2", 2), ("ct", 3)]
    arcs = [
        Arc(0, 0, 1, (10,)),
        Arc(1, 1, 2, (10,)),
        Arc(2, 0, 3, (1,)),
        Arc(3, 3, 4, (1,)),
        Arc(4, 4, 5, (1,)),
    ]
    return Graph(Grid(0, 3, 1, 40, 2), states, arcs, [(2, 5), (5, 5)])


def _tied_topk():
    """Two distinct sites, identical thresholds."""
    states = [("o", 0), ("a", 1), ("b", 1)]
    arcs = [Arc(0, 0, 1, (5,)), Arc(1, 0, 2, (5,))]
    return Graph(Grid(0, 1, 1, 20, 2), states, arcs, [(1, 1), (2, 2)])


def test_d11_insufficient_sites_from_resource_limit_rejected():
    """CONFIRMED: missing uppers must not imply INSUFFICIENT_SITES."""
    # Two distinct sites; cap expansions so rank 2 has finite L (frontier) and no U.
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (4,)), Arc(2, 2, 3, (4,))]
    graph = Graph(Grid(0, 2, 1, 30, 2), states, arcs, [(1, 1), (3, 2)])
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT, max_expansions=1)
    result = solve(graph, req)
    assert result.status == "RESOURCE_LIMIT"
    cert = build_certificate(graph, req, result)
    ranks = cert["claim"]["ranks"]
    assert ranks[0]["upper"] is None or ranks[1]["upper"] is None or ranks[1]["lower"] is not None
    honest = check_certificate(graph, cert)
    assert honest.accepted, honest.errors
    bad = mutate_certificate(cert, ("claim", "status"), "INSUFFICIENT_SITES")
    report = check_certificate(graph, bad)
    assert not report.accepted, report.errors
    assert any("INSUFFICIENT" in e or "missing kth" in e or "incompatible" in e for e in report.errors)


def test_d12_tied_thresholds_require_two_witnesses():
    graph = _tied_topk()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    result = solve(graph, req)
    assert result.status == "EXACT"
    assert result.ranks[0].lower == result.ranks[1].lower
    cert = build_certificate(graph, req, result)
    assert check_certificate(graph, cert).accepted
    assert len(cert["claim"]["witnesses"]) >= 2
    dropped = mutate_certificate(cert, ("claim", "witnesses"), cert["claim"]["witnesses"][:1])
    report = check_certificate(graph, dropped)
    assert not report.accepted, report.errors
    assert any("distinct-site" in e or "witness" in e for e in report.errors)


def test_d13_nonminimal_feasible_upper_accepted():
    """Feasible_upper must not require global reachable_forward minimality."""
    graph = _two_path_same_site()
    model = GraphReferenceModel(graph)
    req = CertifiedRequest(source=0, k=1, mode=SolveMode.EXACT)
    H = MaterializedSubgraph(model, 0)
    for sid in (0, 1, 2):  # expensive branch only
        if sid not in H.expanded:
            H.expand(sid)
    from dart_ev.certified.frontier_bounds import compute_lower_rows, per_site_lower_at
    from dart_ev.certified.witness_bounds import compute_upper_rows, per_site_upper_at, reconstruct_witness
    from dart_ev.certified.rank_certificates import build_rank_intervals, result_status

    lower = compute_lower_rows(H)
    upper = compute_upper_rows(H)
    L = per_site_lower_at(lower, 0)
    U = per_site_upper_at(upper, 0)
    ranks = build_rank_intervals(L, U, 1, epsilon_ticks=0)
    wit = reconstruct_witness(H, upper, 0, 5)
    digest = model.digest()
    source_phys = list(model.physical_key(0))
    req_digest = compute_request_digest(req, digest, source_physical_key=source_phys)
    cert = {
        "format": "dart-ev-cert-v1",
        "identity_schema": 2,
        "proof_refs": [],
        "units": req.units,
        "reference_step_s": graph.grid.step_s,
        "model_revision": model.revision,
        "model_digest": digest,
        "request_digest": req_digest,
        "request": {
            "source": 0, "k": 1, "mode": "exact", "epsilon_ticks": 0,
            "starting_charge": None, "j": None, "max_expansions": None,
            "max_seconds": None, "units": req.units, "bound_policy": "baseline",
        },
        "claim": {
            "status": "RESOURCE_LIMIT",
            "mode": "exact",
            "k": 1,
            "ranks": [{
                "rank": 1, "lower": ranks[0].lower, "upper": ranks[0].upper,
                "exact": ranks[0].exact, "tolerance_met": ranks[0].tolerance_met,
            }],
            "witnesses": [{
                "site": 5,
                "threshold_wh": wit["threshold_wh"],
                "arc_ids": wit["arc_ids"],
                "terminal_state": wit["terminal_state"],
                "terminal_physical_key": list(model.physical_key(wit["terminal_state"])),
                "witness_kind": "feasible_upper",
            }],
            "known_charge": None,
            "stop_reason": "max_expansions",
        },
        "materialization": {
            "bound_policy": "baseline",
            "source_physical_key": source_phys,
            "expanded_physical_keys": [list(model.physical_key(s)) for s in (0, 1, 2)],
            "expanded_states": [0, 1, 2],
            "frontier_states": sorted(H.frontier),
        },
    }
    Rstar = sorted(full_direct(graph)[0].values())[0]
    assert wit["threshold_wh"] > Rstar  # not globally optimal
    report = check_certificate(graph, cert)
    assert report.accepted, report.errors
    assert report.forward_searches == 0
    assert result_status  # silence linter; table imported via status module


def test_d14_unknown_status_and_malformed_safe():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    bad = mutate_certificate(cert, ("claim", "status"), "NOT_A_STATUS")
    report = check_certificate(graph, bad)
    assert not report.accepted
    assert check_certificate(graph, None).accepted is False
    assert check_certificate(graph, {"format": "nope"}).accepted is False
    mixed = mutate_certificate(cert, ("claim", "status"), "TOLERANCE_MET")
    assert not check_certificate(graph, mixed).accepted
    lu = mutate_certificate(cert, ("claim", "ranks", 0, "lower"), 99)
    lu = mutate_certificate(lu, ("claim", "ranks", 0, "upper"), 1)
    assert not check_certificate(graph, lu).accepted


def test_d14_status_table_covers_modes():
    assert "EXACT" in KNOWN_STATUSES
    assert "EXACT" in STATUS_BY_MODE["exact"]
    assert "EXACT" not in STATUS_BY_MODE["known_charge"]
    assert "CERTIFIED_FEASIBLE" in STATUS_BY_MODE["known_charge"]


@pytest.mark.parametrize("status_mut", sorted(KNOWN_STATUSES))
def test_d14_mutate_every_status(status_mut):
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    cert = build_certificate(graph, req, solve(graph, req))
    honest_status = cert["claim"]["status"]
    bad = mutate_certificate(cert, ("claim", "status"), status_mut)
    report = check_certificate(graph, bad)
    if status_mut == honest_status:
        assert report.accepted, report.errors
    else:
        assert not report.accepted, (status_mut, report.errors)


def test_d15_implicit_evidence_without_explicit_graph():
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint
    from test_realism import fixture

    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    view = CostView(footprint, field, 1, 18, "historical")
    grid = Grid(
        field.issue, field.issue + 18, 1,
        round(field.vehicle["capacity_wh"] * field.units),
        int(field.config["reserve_wh"] * field.units),
    )
    solver_model = make_implicit_from_view(view, ["a"], grid)
    source = solver_model.state_id(("start:a", 0))
    req = CertifiedRequest(source=source, k=2, mode=SolveMode.EXACT, max_expansions=8)
    result = solve_model(solver_model, req)
    cert = build_certificate(solver_model, req, result)
    # Independently initialized verifier model (new discovery IDs).
    verifier = make_implicit_from_view(view, ["a"], grid)
    report = check_certificate_model(verifier, cert)
    assert report.accepted, report.errors
    assert report.used_full_direct is False


def test_d15_expansion_order_portability():
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint
    from test_realism import fixture

    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    view = CostView(footprint, field, 1, 18, "historical")
    grid = Grid(
        field.issue, field.issue + 18, 1,
        round(field.vehicle["capacity_wh"] * field.units),
        int(field.config["reserve_wh"] * field.units),
    )
    m1 = make_implicit_from_view(view, ["a"], grid)
    req = CertifiedRequest(
        source=m1.state_id(("start:a", 0)), k=1, mode=SolveMode.EXACT, max_expansions=5,
    )
    r1 = solve_model(m1, req, frontier_policy="chronological")
    cert = build_certificate(m1, req, r1)
    m2 = make_implicit_from_view(view, ["a"], grid)
    # Pre-expand in a different order on the verifier.
    s = m2.state_id(("start:a", 0))
    H = MaterializedSubgraph(m2, s)
    H.expand(s)
    for sid in sorted(H.frontier, reverse=True):
        if sid not in H.expanded:
            H.expand(sid)
            break
    report = check_certificate_model(m2, cert)
    assert report.accepted, report.errors


def test_d16_mutation_rejected_and_caches_dropped():
    from dart_ev.incremental import Grid
    from dart_ev.realism.models import Field
    from dart_ev.realism.online import CostView, OnlineFootprint
    from test_realism import fixture

    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    view = CostView(footprint, field, 1, 18, "historical")
    grid = Grid(
        field.issue, field.issue + 18, 1,
        round(field.vehicle["capacity_wh"] * field.units),
        int(field.config["reserve_wh"] * field.units),
    )
    model = make_implicit_from_view(view, ["a"], grid)
    sid = model.state_id(("start:a", 0))
    list(model.successors(sid))
    d1 = model.digest()
    d2 = model.digest()
    assert d1 == d2
    field.vehicle["mass_kg"] = float(field.vehicle.get("mass_kg", 1500)) + 50
    with pytest.raises(ImplicitInputMutationError):
        model.digest()
    assert sid not in model._evaluated
    model.bump_revision()
    d3 = model.digest()
    assert d3 != d1
    list(model.successors(sid))  # regenerated under new identity


def test_d17_signature_stopping_matches_full():
    graph = demo_graph()
    model = GraphReferenceModel(graph)
    H = MaterializedSubgraph(model, 0)
    eng = IncrementalBoundEngine(H, signature_stopping=True)
    while H.frontier:
        s = H.pick_frontier()
        H.expand(s)
        eng.after_expand(s)
        ok, kind, st = assert_matches_full(eng)
        assert ok, (kind, st)
    # Closure ablation also matches.
    H2 = MaterializedSubgraph(model, 0)
    eng2 = IncrementalBoundEngine(H2, signature_stopping=False)
    while H2.frontier:
        s = H2.pick_frontier()
        H2.expand(s)
        eng2.after_expand(s)
        ok, kind, st = assert_matches_full(eng2)
        assert ok, (kind, st)


def test_d18_complexity_doc():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "proofs" / "scalable_verification.md").read_text(
        encoding="utf-8"
    )
    assert "sublinear" in text.lower()
    assert "not claimed" in text.lower() or "do not claim" in text.lower()
    assert "witness replay" in text.lower()
    assert "full verification" in text.lower()
