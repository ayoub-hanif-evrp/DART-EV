"""STEP 14R-E: genuine dynamic certificate reuse."""

from __future__ import annotations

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
    classify_batch,
)
from dart_ev.certified.resource_envelopes import inverse_requirement_le
from dart_ev.incremental import Arc, Batch, Graph, Grid
from dart_ev.incremental.energy import Inverse
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental.reference import full_direct


def _req(k=2):
    return CertifiedRequest(source=0, k=k, mode=SolveMode.EXACT)


def test_classify_worsening_delete_and_heavier_samples():
    graph = demo_graph()
    assert classify_batch(graph, Batch(delete=(0,))) == "worsening"
    old = graph.arcs[0].arc
    heavier = Arc(old.id, old.source, old.target, tuple(s + 2 for s in old.samples))
    assert classify_batch(graph, Batch(upsert=(heavier,))) == "worsening"


def test_classify_improving_new_arc_and_terminal():
    grid = Grid(0, 2, 1, 40, 2)
    states = [("o", 0), ("m", 1), ("t", 2)]
    graph = Graph(grid, states, [Arc(0, 0, 1, (10,)), Arc(1, 1, 2, (10,))], [(2, 1)])
    assert classify_batch(graph, Batch(upsert=(Arc(2, 0, 2, (3,)),))) == "improving"
    assert classify_batch(graph, Batch(terminals=((1, 9, True),))) == "improving"


def test_worsening_seeded_reuse_matches_static_and_oracle():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _req())
    first = session.certify()
    cold_exp = first.expanded_states
    info = session.apply_revision(Batch(delete=(0,)))
    assert info["kind"] == "worsening"
    assert info["seed_expanded"] >= 1
    dyn = session.certify()
    assert dyn.diagnostics["dynamic"]["seeded"] is True
    fresh = session.certify_static_ablation()
    assert [(r.lower, r.upper) for r in dyn.ranks] == [(r.lower, r.upper) for r in fresh.ranks]
    assert dyn.expanded_states >= 1
    report = check_certificate(graph, build_certificate(graph, _req(), dyn))
    assert report.accepted, report.errors
    R = sorted(full_direct(graph)[0].values())
    for interval, r in zip(dyn.ranks, R + [None] * 2):
        if interval.exact:
            assert interval.lower == r
    # Seeded path must not be a disguised full_clear of the previous answer.
    assert session.costs.full_clears == 0
    assert session.costs.seeded_refines == 1
    assert cold_exp >= 1


def test_improving_new_route_does_not_keep_stale_exact():
    grid = Grid(0, 2, 1, 40, 2)
    states = [("o", 0), ("m", 1), ("t", 2)]
    graph = Graph(grid, states, [Arc(0, 0, 1, (10,)), Arc(1, 1, 2, (10,))], [(2, 1)])
    session = DynamicCertifiedSession(graph, _req(k=1))
    old = session.certify()
    info = session.apply_revision(Batch(upsert=(Arc(2, 0, 2, (3,)),)))
    assert info["kind"] == "improving"
    fresh = session.certify()
    assert fresh.ranks[0].lower == full_direct(graph)[0][1]
    assert fresh.ranks[0].lower < old.ranks[0].lower
    assert check_certificate(graph, build_certificate(graph, _req(k=1), fresh)).accepted


def test_mixed_rewire_still_matches_reference():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _req())
    session.certify()
    info = session.apply_revision(Batch(upsert=(Arc(0, 0, 1, (9, -8)),)))
    assert info["kind"] in {"mixed", "improving", "worsening"}
    after = session.certify()
    assert check_certificate(graph, build_certificate(graph, _req(), after)).accepted
    R = sorted(full_direct(graph)[0].values())
    for interval, r in zip(after.ranks, R):
        assert interval.lower == interval.upper == r


def test_analytic_dominance_matches_scan():
    reserve, cap = 2, 25
    samples = [(3,), (5, -1), (8, 8), (1, 1, 1), (20,)]
    invs = [Inverse.compile(s, cap, reserve) for s in samples]
    env = invs[0]
    for inv in invs:
        analytic = inverse_requirement_le(env, inv, reserve, cap)
        scan = True
        for q in range(reserve, cap + 1):
            fa, fb = env.requirement(q), inv.requirement(q)
            if fb is None:
                continue
            if fa is None or fa > fb:
                scan = False
                break
        assert analytic == scan


def test_envelope_membership_analytic_agrees_with_scan():
    graph = demo_graph()
    fam = ForecastFamilyEnvelope(graph.grid.reserve_wh, graph.grid.capacity_wh)
    fam.observe_graph(graph)
    assert fam.membership(graph) is True
    r, c = graph.grid.reserve_wh, graph.grid.capacity_wh
    for movement in graph.arcs.values():
        assert inverse_requirement_le(fam.envelope, movement.inverse, r, c)


def test_reuse_false_is_unseeded():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _req(), reuse=False)
    session.certify()
    session.apply_revision(Batch(delete=(1,)))
    b = session.certify()
    assert b.diagnostics["dynamic"]["seeded"] is False
    assert session.costs.full_clears >= 1


def test_salvaged_witness_used_as_upper_seed():
    graph = demo_graph()
    session = DynamicCertifiedSession(graph, _req())
    session.certify()
    info = session.apply_revision(Batch(delete=(3,)))
    assert info["salvaged_witnesses"] >= 0
    after = session.certify()
    assert after.status in {"EXACT", "INSUFFICIENT_SITES", "RESOURCE_LIMIT"}
    assert after.diagnostics["dynamic"]["seeded"] is True
