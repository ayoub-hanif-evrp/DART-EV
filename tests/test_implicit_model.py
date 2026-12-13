"""STEP 14R-B: ImplicitFineGridModel ≡ explicit CostView.expand graph."""

from __future__ import annotations

from dart_ev.certified import CertifiedRequest, SolveMode, solve, solve_model
from dart_ev.certified.implicit_model import (
    equivalence_report,
    make_implicit_from_view,
)
from dart_ev.certified.lazy_expansion import MaterializedSubgraph
from dart_ev.incremental import Grid
from dart_ev.realism.models import Field
from dart_ev.realism.online import CostView, OnlineFootprint, build_graph_only
from test_realism import fixture

CAPS = {"max_index_states": 5000, "max_index_arcs": 20000}
HORIZON, STEP = 18, 1


def _setup(capacity_wh=40):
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
    return view, grid, built


def test_implicit_successor_terminal_equivalence():
    view, grid, built = _setup()
    implicit = make_implicit_from_view(view, ["a"], grid)
    report = equivalence_report(implicit, built["graph"], "a")
    assert report["equivalent"], report
    assert report["n_implicit_movements_evaluated"] == report["n_explicit_arcs"]
    assert report["n_implicit_discovered"] == report["n_explicit_states"]


def test_partial_expand_avoids_full_graph_construction():
    view, grid, built = _setup()
    implicit = make_implicit_from_view(view, ["a"], grid)
    source = implicit.state_id(("start:a", 0))
    H = MaterializedSubgraph(implicit, source)
    H.expand(source)
    # Only root evaluated so far — not the full reachable fine graph.
    assert len(implicit._evaluated) == 1
    assert implicit.n_states() < built["graph"].n_states() if hasattr(built["graph"], "n_states") else len(built["graph"].states)
    assert implicit.n_states() < len(built["graph"].states)
    assert implicit.stats.movements_evaluated < len(built["graph"].arcs)
    # Discovered-only graph must not invent the rest of G*.
    partial = implicit.graph
    assert len(partial.states) == implicit.n_states()
    assert len(partial.arcs) == implicit.stats.movements_evaluated


def test_implicit_solve_matches_explicit_exact_ranks():
    view, grid, built = _setup()
    graph = built["graph"]
    source_key = ("start:a", 0)
    exp_source = next(
        i for i, (loc, layer) in enumerate(graph.states)
        if (loc, layer) == source_key
    )
    implicit = make_implicit_from_view(view, ["a"], grid)
    imp_source = implicit.state_id(source_key)
    req_e = CertifiedRequest(source=exp_source, k=2, mode=SolveMode.EXACT)
    req_i = CertifiedRequest(source=imp_source, k=2, mode=SolveMode.EXACT)
    explicit = solve(graph, req_e)
    implicit_res = solve_model(implicit, req_i)
    assert explicit.status == implicit_res.status
    assert [r.lower for r in explicit.ranks] == [r.lower for r in implicit_res.ranks]
    assert [r.upper for r in explicit.ranks] == [r.upper for r in implicit_res.ranks]
    gen = implicit_res.diagnostics.get("generation") or {}
    assert gen.get("n_movements_evaluated", 0) > 0
    # Exact certification may expand most of the reachable component; still no
    # pre-built full graph was required to start.
    assert "n_states_discovered" in gen


def test_graph_reference_model_still_works():
    """Regression: GraphReferenceModel path unchanged."""
    _view, _grid, built = _setup()
    graph = built["graph"]
    source = built["sources"]["a"]
    result = solve(graph, CertifiedRequest(source=source, k=1, mode=SolveMode.EXACT))
    assert result.status in {"EXACT", "INSUFFICIENT_SITES"}
