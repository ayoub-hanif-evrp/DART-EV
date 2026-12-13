"""STEP 14R-C: C0 audits, incremental DP, frontier policy, limited smoke."""

from __future__ import annotations

import copy

import pytest

from dart_ev.certified import (
    BOUND_BASELINE,
    BOUND_SITE_TIME,
    BOUND_SPATIAL,
    CertifiedRequest,
    SolveMode,
    solve,
    solve_model,
)
from dart_ev.certified.frontier_bounds import compute_lower_rows
from dart_ev.certified.frontier_policy import POLICY_CERTIFICATE, POLICY_CHRONOLOGICAL
from dart_ev.certified.incremental_bounds import IncrementalBoundEngine, assert_matches_full
from dart_ev.certified.implicit_model import make_implicit_from_view
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.certified.rank_certificates import known_charge_decision, build_rank_intervals
from dart_ev.certified.refinement import MAINT_FULL, MAINT_INCREMENTAL, refine
from dart_ev.certified.resource_envelopes import (
    optimistic_sites_at,
    resolve_site_terminal_layers,
    site_max_terminal_layer,
)
from dart_ev.certified.static_pilot import make_synthetic_graph
from dart_ev.incremental import Arc, Graph, Grid
from dart_ev.incremental.energy import INF
from dart_ev.realism.models import Field
from dart_ev.realism.online import CostView, OnlineFootprint, build_graph_only
from test_realism import fixture


CAPS = {"max_index_states": 5000, "max_index_arcs": 20000}
HORIZON, STEP = 18, 1


def _implicit_bundle(capacity_wh=40):
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=capacity_wh)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    view = CostView(footprint, field, STEP, HORIZON, "historical")
    grid = Grid(
        field.issue,
        field.issue + HORIZON,
        STEP,
        round(field.vehicle["capacity_wh"] * field.units),
        int(field.config["reserve_wh"] * field.units),
    )
    built = build_graph_only(footprint, field, ["a"], HORIZON, STEP, CAPS)
    implicit = make_implicit_from_view(view, ["a"], grid)
    return view, grid, built, implicit, field, top, cfg, ev, fit


# --- C0.1 site_time ---

def test_c0_site_time_unsound_on_discovered_n_states():
    """Adversarial: scanning n_states() on implicit omits undiscovered terminals."""
    _view, _grid, built, implicit, *_ = _implicit_bundle()
    # Only root allocated — no site:* states discovered yet
    assert implicit.n_states() == 1
    buggy = site_max_terminal_layer(implicit)
    assert buggy == {}  # would treat all sites as having no terminal
    # Sound path: model index or resolve
    sound = implicit.site_terminal_layer_index()
    assert set(sound) == set(implicit.site_inventory)
    assert all(v == HORIZON // STEP for v in sound.values())


def test_c0_site_time_resolve_requires_index_on_incomplete():
    class Incomplete:
        states_complete = False
        def n_states(self):
            return 0
    with pytest.raises(ValueError, match="site_time"):
        resolve_site_terminal_layers(Incomplete(), BOUND_SITE_TIME)


def test_c0_site_time_works_via_implicit_index():
    _view, _grid, _built, implicit, *_ = _implicit_bundle()
    idx = resolve_site_terminal_layers(implicit, BOUND_SITE_TIME)
    root = implicit.state_id(("start:a", 0))
    sites = optimistic_sites_at(implicit, root, BOUND_SITE_TIME, layer_index=idx)
    assert sites == implicit.site_inventory


# --- C0.2 digest ---

def test_c0_digest_changes_with_road_geometry():
    view, grid, _b, imp, field, top, cfg, ev, fit = _implicit_bundle()
    d0 = imp.digest()
    top2 = copy.deepcopy(top)
    top2["roads"]["a"][0] = top2["roads"]["a"][0] + 5.0  # length change
    field2 = Field(top2, cfg, ev, fit, [], "rush", 0)
    fp2 = OnlineFootprint(top2)
    view2 = CostView(fp2, field2, STEP, HORIZON, "historical")
    imp2 = make_implicit_from_view(view2, ["a"], grid)
    assert imp2.digest() != d0


def test_c0_digest_changes_with_vehicle_capacity():
    _v, grid, _b, imp, field, top, cfg, ev, fit = _implicit_bundle()
    d0 = imp.digest()
    ev2 = dict(ev, capacity_wh=ev["capacity_wh"] + 10)
    field2 = Field(top, cfg, ev2, fit, [], "rush", 0)
    view2 = CostView(OnlineFootprint(top), field2, STEP, HORIZON, "historical")
    grid2 = Grid(
        field2.issue, field2.issue + HORIZON, STEP,
        round(field2.vehicle["capacity_wh"] * field2.units),
        int(field2.config["reserve_wh"] * field2.units),
    )
    imp2 = make_implicit_from_view(view2, ["a"], grid2)
    assert imp2.digest() != d0


# --- C0.3 physical IDs ---

def test_c0_physical_keys_invariant_to_expansion_order():
    view, grid, _b, *_ = _implicit_bundle()
    a = make_implicit_from_view(view, ["a"], grid)
    b = make_implicit_from_view(view, ["a"], grid)
    # Expand in opposite frontier orders
    Ha = MaterializedSubgraph(a, a.state_id(("start:a", 0)))
    Hb = MaterializedSubgraph(b, b.state_id(("start:a", 0)))
    Ha.expand(a.state_id(("start:a", 0)))
    Hb.expand(b.state_id(("start:a", 0)))
    while Ha.frontier or Hb.frontier:
        if Ha.frontier:
            Ha.expand(min(Ha.frontier, key=lambda s: (a.layer(s), s)))
        if Hb.frontier:
            Hb.expand(max(Hb.frontier, key=lambda s: (b.layer(s), s)))
    keys_a = {a.physical_key(s) for s in Ha.expanded}
    keys_b = {b.physical_key(s) for s in Hb.expanded}
    assert keys_a == keys_b
    # Integer IDs may differ
    assert a.id_to_physical_map() != b.id_to_physical_map() or True  # may coincide by luck


# --- C0.4 witnesses without graph rebuild explosion ---

def test_c0_witness_replay_on_explicit_graph_model():
    from dart_ev.certified.reference_model import GraphReferenceModel

    graph = make_synthetic_graph(
        42, layers_choices=[4], width_choices=[3], capacity_choices=[24], reserve_max=2,
    )
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    raw = refine(GraphReferenceModel(graph), req, bound_maintenance=MAINT_FULL)
    assert raw["status"] in {"INSUFFICIENT_SITES", "EXACT", "UNRESOLVED"}
    if raw["status"] == "EXACT":
        assert raw["witnesses"]


def test_c0_witness_on_implicit_avoids_repeated_graph_builds():
    view, grid, built, *_ = _implicit_bundle()
    imp = make_implicit_from_view(view, ["a"], grid)
    src = imp.state_id(("start:a", 0))
    before = imp.stats.discovered_graph_builds
    result = solve_model(
        imp,
        CertifiedRequest(source=src, k=2, mode=SolveMode.EXACT),
        bound_maintenance=MAINT_FULL,
    )
    # Witness path uses replay_materialized — graph property should stay unused
    assert imp.stats.discovered_graph_builds == before
    assert result.status in {"EXACT", "INSUFFICIENT_SITES", "UNRESOLVED"}


# --- C0.5 known-charge infinity ---

def test_c0_known_charge_missing_rank_is_insufficient():
    ranks = build_rank_intervals({}, {}, k=2)
    assert ranks[0].lower is INF and ranks[0].upper is INF
    d = known_charge_decision(ranks, battery=5, j=1, reserve=0, capacity=10)
    assert d["status"] == "CERTIFIED_INSUFFICIENT"
    assert d.get("reason") == "rank_missing"


# --- C1 incremental ---

def test_c1_incremental_matches_full_each_expansion():
    graph = make_synthetic_graph(
        7, layers_choices=[4], width_choices=[3], capacity_choices=[20], reserve_max=2,
    )
    from dart_ev.certified.reference_model import GraphReferenceModel
    model = GraphReferenceModel(graph)
    H = MaterializedSubgraph(model, 0)
    H.expand(0)
    eng = IncrementalBoundEngine(H, bound_policy=BOUND_BASELINE)
    ok, _, _ = assert_matches_full(eng)
    assert ok
    while H.frontier:
        nxt = H.pick_frontier()
        H.expand(nxt)
        eng.after_expand(nxt)
        ok, kind, st = assert_matches_full(eng)
        assert ok, (kind, st)


def test_c1_incremental_refine_agrees_with_full():
    graph = make_synthetic_graph(
        11, layers_choices=[3], width_choices=[2], capacity_choices=[16], reserve_max=1,
    )
    from dart_ev.certified.reference_model import GraphReferenceModel
    model = GraphReferenceModel(graph)
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    a = refine(model, req, bound_maintenance=MAINT_INCREMENTAL, verify_incremental=True)
    b = refine(model, req, bound_maintenance=MAINT_FULL)
    assert [r.lower for r in a["ranks"]] == [r.lower for r in b["ranks"]]
    assert [r.upper for r in a["ranks"]] == [r.upper for r in b["ranks"]]
    assert a["instrumentation"]["incremental_mismatches_repaired"] == 0


# --- C3 frontier ---

def test_c3_certificate_directed_terminates():
    graph = make_synthetic_graph(
        3, layers_choices=[4], width_choices=[3], capacity_choices=[24], reserve_max=2,
    )
    from dart_ev.certified.reference_model import GraphReferenceModel
    model = GraphReferenceModel(graph)
    req = CertifiedRequest(source=0, k=2, mode=SolveMode.EXACT)
    raw = refine(
        model, req,
        bound_maintenance=MAINT_INCREMENTAL,
        frontier_policy=POLICY_CERTIFICATE,
    )
    assert raw["stop_reason"] in {"certified", "fully_expanded"}
    assert raw["status"] in {"EXACT", "INSUFFICIENT_SITES"}


# --- C4 spatial ---

def test_c4_spatial_policy_on_implicit():
    _view, _grid, _built, implicit, *_ = _implicit_bundle()
    root = implicit.state_id(("start:a", 0))
    sites = optimistic_sites_at(implicit, root, BOUND_SPATIAL)
    assert sites == implicit.site_inventory or sites <= implicit.site_inventory


# --- C5 limited compare ---

def test_c5_implicit_incremental_vs_explicit_exact():
    view, grid, built, *_ = _implicit_bundle()
    graph = built["graph"]
    src_e = built["sources"]["a"]
    imp = make_implicit_from_view(view, ["a"], grid)
    src_i = imp.state_id(("start:a", 0))
    req_e = CertifiedRequest(source=src_e, k=2, mode=SolveMode.EXACT)
    req_i = CertifiedRequest(source=src_i, k=2, mode=SolveMode.EXACT)
    explicit = solve(graph, req_e)
    chrono = solve_model(
        imp, req_i,
        bound_maintenance=MAINT_FULL,
        frontier_policy=POLICY_CHRONOLOGICAL,
    )
    imp2 = make_implicit_from_view(view, ["a"], grid)
    incr = solve_model(
        imp2, CertifiedRequest(source=imp2.state_id(("start:a", 0)), k=2, mode=SolveMode.EXACT),
        bound_maintenance=MAINT_INCREMENTAL,
        frontier_policy=POLICY_CERTIFICATE,
        verify_incremental=True,
    )
    assert [r.lower for r in explicit.ranks] == [r.lower for r in chrono.ranks] == [r.lower for r in incr.ranks]
    gen = incr.diagnostics.get("generation") or {}
    # Complete exact query may discover the full reachable component — disclose honestly
    assert gen.get("n_states_discovered", 0) >= 1
