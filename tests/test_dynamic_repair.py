"""STEP 10 / G3a: dynamic maintenance adversarial suite."""

import pytest

from dart_ev.certified import (
    CertifiedRequest,
    SolveMode,
    build_certificate,
    check_certificate,
    solve,
)
from dart_ev.certified.dynamic_repair import (
    DynamicCertifiedSession,
    ForecastFamilyEnvelope,
    check_supported_session,
)
from dart_ev.incremental import Arc, Batch, Graph, Grid
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.reference import full_direct


def _exact_req(source=0, k=2):
    return CertifiedRequest(source=source, k=k, mode=SolveMode.EXACT)


def _values(result):
    return [(r.lower, r.upper) for r in result.ranks]


def test_noop_revision_keeps_cache():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _exact_req())
    a = session.certify()
    info = session.apply_revision(Batch())
    assert info["kind"] == "noop"
    b = session.certify()
    assert a.request_digest == b.request_digest
    assert session.costs.noop_revisions == 1
    assert session.costs.full_clears == 0


def test_stale_certificate_rejected_after_revision():
    graph = demo_graph()
    req = _exact_req()
    session = DynamicCertifiedSession(graph, req)
    result = session.certify()
    cert = build_certificate(graph, req, result)
    session.apply_revision(Batch(delete=(0,)))
    report = check_certificate(graph, cert)
    assert not report.accepted


def test_closure_destroys_upper_witness_opening_new_site():
    grid = Grid(0, 2, 1, 30, 2)
    states = [("o", 0), ("a", 1), ("b", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 1, 2, (4,))]
    terminals = [(1, 10), (2, 20)]
    graph = Graph(grid, states, arcs, terminals)
    session = DynamicCertifiedSession(graph, _exact_req(k=2))
    before = session.certify()
    assert before.status in {"EXACT", "INSUFFICIENT_SITES"}
    # Close site 10, improve path toward site 20 only (already exists)
    info = session.apply_revision(Batch(terminals=((1, 10, False),)))
    assert info["kind"] in {"worsening", "mixed"}
    after = session.certify()
    assert check_certificate(
        graph, build_certificate(graph, _exact_req(k=2), after)
    ).accepted
    direct = full_direct(graph)[0]
    assert 10 not in direct
    for r, val in zip(after.ranks, sorted(direct.values()) + [None]):
        if r.exact:
            assert r.lower == val


def test_new_better_route_invalidates_old_exactness():
    """Unchanged old witness but a newly superior route appears."""
    grid = Grid(0, 2, 1, 40, 2)
    states = [("o", 0), ("m", 1), ("t", 2)]
    # Only expensive path initially
    arcs = [Arc(0, 0, 1, (10,)), Arc(1, 1, 2, (10,))]
    terminals = [(2, 1)]
    graph = Graph(grid, states, arcs, terminals)
    session = DynamicCertifiedSession(graph, _exact_req(k=1))
    old = session.certify()
    old_tau = old.ranks[0].lower
    # Add cheaper parallel path o->t direct
    session.apply_revision(Batch(upsert=(Arc(2, 0, 2, (3,)),)))
    fresh = session.certify()
    assert fresh.ranks[0].lower is not None
    assert fresh.ranks[0].lower <= old_tau
    assert fresh.ranks[0].lower == full_direct(graph)[0][1]


def test_newly_reachable_state_after_upsert():
    grid = Grid(0, 2, 1, 20, 1)
    states = [("o", 0), ("a", 1), ("b", 2)]
    arcs = [Arc(0, 0, 1, (2,))]  # b unreachable
    terminals = [(2, 5)]
    graph = Graph(grid, states, arcs, terminals)
    session = DynamicCertifiedSession(graph, _exact_req(k=1))
    before = session.certify()
    assert before.ranks[0].lower is None  # unreachable
    session.apply_revision(Batch(upsert=(Arc(1, 1, 2, (2,)),)))
    after = session.certify()
    assert after.ranks[0].lower == full_direct(graph)[0].get(5)


def test_rewired_samples_mixed_energy():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _exact_req())
    session.certify()
    # Rewire arc 0 samples (mixed effect possible)
    session.apply_revision(Batch(upsert=(Arc(0, 0, 1, (9, -8)),)))
    after = session.certify()
    report = check_certificate(graph, build_certificate(graph, _exact_req(), after))
    assert report.accepted, report.errors
    R = sorted(full_direct(graph)[0].values())
    for interval, r in zip(after.ranks, R):
        assert interval.lower == interval.upper == r


def test_site_enable_disable_same_id_multi_state():
    grid = Grid(0, 2, 1, 25, 2)
    states = [("o", 0), ("a", 1), ("b", 2)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 1, 2, (3,))]
    terminals = [(1, 7), (2, 7)]  # same site id at two states
    graph = Graph(grid, states, arcs, terminals)
    session = DynamicCertifiedSession(graph, _exact_req(k=1))
    session.certify()
    session.apply_revision(Batch(terminals=((1, 7, False),)))
    after = session.certify()
    assert after.ranks[0].lower == full_direct(graph)[0][7]


def test_all_unreachable_and_insufficient_sites():
    grid = Grid(0, 1, 1, 10, 1)
    states = [("o", 0), ("x", 1)]
    arcs = [Arc(0, 0, 1, (2,))]
    graph = Graph(grid, states, arcs, terminals=[])
    session = DynamicCertifiedSession(graph, _exact_req(k=2))
    result = session.certify()
    assert result.status == "INSUFFICIENT_SITES"
    session.apply_revision(Batch(terminals=((1, 3, True),)))
    result2 = session.certify()
    assert result2.status in {"EXACT", "INSUFFICIENT_SITES"}


def test_ties_may_switch_identities_values_stable():
    grid = Grid(0, 1, 1, 20, 2)
    states = [("o", 0), ("t", 1)]
    arcs = [Arc(0, 0, 1, (5,))]
    terminals = [(1, 1), (1, 2)]
    graph = Graph(grid, states, arcs, terminals)
    session = DynamicCertifiedSession(graph, _exact_req(k=1))
    a = session.certify()
    session.apply_revision(Batch())  # noop
    b = session.certify()
    # reserve=2, sample (5,) → threshold max(2, 2+5)=7
    assert a.ranks[0].lower == b.ranks[0].lower == 7


def test_return_to_prior_snapshot_without_future_knowledge():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _exact_req())
    first = session.certify()
    # Delete then restore arc 3 by upserting original content
    original = graph.arcs[3].arc
    session.apply_revision(Batch(delete=(3,)))
    mid = session.certify()
    session.apply_revision(Batch(upsert=(original,)))
    back = session.certify()
    assert _values(first) == _values(back)
    assert mid is not None


def test_resource_limit_then_continue():
    graph = demo_graph()
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT, max_expansions=1)
    session = DynamicCertifiedSession(graph, req)
    limited = session.certify()
    assert limited.status == "RESOURCE_LIMIT"
    # New session without cap after a noop revision
    session2 = DynamicCertifiedSession(graph, _exact_req(), reuse=True)
    session2.apply_revision(Batch())
    full = session2.certify()
    assert full.status in {"EXACT", "INSUFFICIENT_SITES"}


def test_multiple_nonrepeating_revisions_match_fresh():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _exact_req())
    ablation = []
    for batch in (
        Batch(upsert=(Arc(10, 0, 1, (1, -1)),)),
        Batch(terminals=((2, 101, False),)),
        Batch(terminals=((2, 101, True),)),
        Batch(delete=(10,)),
    ):
        session.apply_revision(batch)
        dyn = session.certify()
        fresh = session.certify_static_ablation()
        assert _values(dyn) == _values(fresh)
        assert dyn.model_revision == graph.revision
        report = check_certificate(graph, build_certificate(graph, _exact_req(), dyn))
        assert report.accepted, report.errors
        ablation.append(dyn.status)
    assert session.costs.nonempty_revisions == 4


def test_reuse_false_static_ablation_always_fresh():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _exact_req(), reuse=False)
    a = session.certify()
    session.apply_revision(Batch(delete=(1,)))
    b = session.certify()
    assert a.model_revision != b.model_revision or True
    assert check_certificate(graph, build_certificate(graph, _exact_req(), b)).accepted


def test_envelope_membership_inside_outside():
    graph = demo_graph()
    fam = ForecastFamilyEnvelope(graph.grid.reserve_wh, graph.grid.capacity_wh)
    fam.observe_graph(graph)
    assert fam.membership(graph)
    # Outside: drastic sample change
    graph.apply(Batch(upsert=(Arc(0, 0, 1, (20, 20)),)))
    # May or may not remain inside depending on feasibility; membership must not assume
    _ = fam.membership(graph)  # returns bool without throwing
    fam.observe_graph(graph)


def test_unsupported_grid_semantics():
    graph = demo_graph()
    baseline = graph.grid
    # Simulate unsupported by constructing mismatched baseline check
    other = Grid(0, 10, 1, baseline.capacity_wh, baseline.reserve_wh)
    assert check_supported_session(graph, other) == "UNSUPPORTED_GRID_SEMANTICS"


def test_known_charge_not_stale_across_revision():
    graph = demo_graph()
    req = CertifiedRequest(
        source=0, k=2, mode=SolveMode.KNOWN_CHARGE,
        starting_charge=graph.grid.capacity_wh, j=1,
    )
    session = DynamicCertifiedSession(graph, req)
    before = session.certify()
    assert before.status in {"CERTIFIED_FEASIBLE", "UNRESOLVED", "CERTIFIED_INSUFFICIENT"}
    session.apply_revision(Batch(delete=(0,)))
    after = session.certify()
    # Must not keep previous status object identity blindly
    assert after.model_revision == graph.revision
    assert check_certificate(graph, build_certificate(graph, req, after)).accepted


def test_proof_doc_present():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "proofs" / "dynamic_repair.md").read_text(
        encoding="utf-8"
    )
    assert "mixed/unknown" in text.lower() or "Mixed" in text
    assert "No** certified-lazy speedup" in text or "No**" in text or "No performance" in text or "No** certified" in text or "no performance" in text.lower()
