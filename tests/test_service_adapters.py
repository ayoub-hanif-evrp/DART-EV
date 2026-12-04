"""Equal-service adapter validation (review step 6)."""

from dart_ev.incremental import Arc, Graph, Grid, Index
from dart_ev.incremental.fixtures import tiny
from dart_ev.incremental.reference import full_direct
from dart_ev.realism.benchmark_boundaries import (
    BOUNDARIES, COMPONENTS, CostRecord, boundary_contract, lifecycle_total, paired_ratio)
from dart_ev.realism.menu_replay import generate_menu
from dart_ev.realism.models import Field
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineIndex
from dart_ev.realism.service_adapters import (
    ExactAdapter, MenuAdapter, cross_check_exact, equivalent_thresholds)
from test_realism import fixture


def test_boundary_contract_is_machine_readable():
    contract = boundary_contract()
    assert set(contract["boundaries"]) == set(BOUNDARIES)
    assert set(contract["components"]) == set(COMPONENTS)
    banned = contract["historical_unequal_service"]["cases"][2]["values"]
    assert any("0.32" in v for v in banned) and any("1.7" in v for v in banned)
    assert paired_ratio(200, 100) == 2.0
    assert lifecycle_total(10, 5, [{"revision_processing_ms": 1,
                                    "method_update_or_rebuild_ms": 2,
                                    "revision_queries_ms": 3}]) == 21
    record = CostRecord("shared_preconstructed_graph", "forward", "rank_thresholds", True,
                        {"threshold_evaluation_ms": 1.5}).finalize()
    assert record.total_ms == 1.5 and record.components_ms["mutation_ms"] == 0.0


def test_exact_adapters_agree_on_demo_like_graph():
    graph = Graph(Grid(0, 2, 1, 20, 2),
                  [("o", 0), ("a", 1), ("b", 1), ("c", 2)],
                  [Arc(0, 0, 1, (6,)), Arc(1, 0, 2, (10,)), Arc(2, 2, 3, (-4,)),
                   Arc(3, 1, 3, (3,))],
                  [(1, 11), (3, 22)])
    report = cross_check_exact(graph, 0, 2, batteries=(2, 8, 12, 20))
    assert report["mismatches"] == []
    assert len(report["expected"]) == 2


def test_exact_adapters_on_random_tiny_graphs():
    for seed in range(40):
        rng, grid, states, arcs, terminals, _ = tiny(seed)
        if not states:
            continue
        k = rng.randint(1, 3)
        graph = Graph(grid, states, arcs, terminals)
        source = 0
        report = cross_check_exact(graph, source, k, batteries=(grid.reserve_wh, grid.capacity_wh))
        assert report["mismatches"] == [], (seed, report["mismatches"][:2])


def test_equivalent_thresholds_accepts_tie_swap():
    from dart_ev.realism.service_adapters import valid_topk
    left = [{"site": 1, "threshold_wh": 5}, {"site": 2, "threshold_wh": 5}]
    right = [{"site": 2, "threshold_wh": 5}, {"site": 1, "threshold_wh": 5}]
    assert equivalent_thresholds(left, right)
    assert not equivalent_thresholds(left, [{"site": 1, "threshold_wh": 4},
                                            {"site": 2, "threshold_wh": 5}])
    # k=1 with a two-site tie: either site is a valid top-1 frontier member.
    direct = {0: 1, 1: 1, 2: 9}
    assert valid_topk([{"site": 0, "threshold_wh": 1}], direct, 1)
    assert valid_topk([{"site": 1, "threshold_wh": 1}], direct, 1)
    assert not valid_topk([{"site": 2, "threshold_wh": 1}], direct, 1)


def test_known_and_sweep_match_forward_early_stop():
    graph = Graph(Grid(0, 2, 1, 20, 2),
                  [("o", 0), ("a", 1), ("c", 2)],
                  [Arc(0, 0, 1, (4,)), Arc(1, 1, 2, (3,))],
                  [(2, 7)])
    forward = ExactAdapter("forward", graph, 1)
    index = ExactAdapter("index-topk", graph, 1)
    for battery in (2, 7, 9, 20):
        a = forward.known_battery(0, battery, witnesses=True)
        b = index.known_battery(0, battery, witnesses=True)
        assert a.known["n_reachable_capped"] == b.known["n_reachable_capped"]
        assert a.known["status"] == b.known["status"]
    sweep = forward.battery_sweep(0, (2, 7, 9, 20))
    assert len(sweep.sweep) == 4 and sweep.components_ms["sweep_calls"] == 4


def test_menu_adapter_never_undercuts_exact_on_fixture():
    top, cfg, ev, fit = fixture()
    ev = dict(ev, capacity_wh=40)
    footprint = OnlineFootprint(top)
    field = Field(top, cfg, ev, fit, [], "rush", 0)
    active = OnlineIndex(footprint, field, ["a"], 18, 1,
                         {"max_index_states": 2000, "max_index_arcs": 6000})
    graph, source = active.index.graph, active.sources["a"]
    sites = sorted({s for terms in graph.terminals for s in terms})
    exact = ExactAdapter("index-topk", graph, 2).rank_thresholds(source)
    menu = MenuAdapter(CostView(footprint, field, 1, 18, "historical"),
                       ("start:a", 0), graph, source, sites, limit=3)
    reply = menu.rank_thresholds()
    assert reply.exact is False
    exact_map = {row["site"]: row["threshold_wh"] for row in exact.thresholds}
    for row in reply.thresholds:
        assert row["threshold_wh"] >= exact_map[row["site"]]
    assert generate_menu(graph, source, sites, 3)


def test_all_site_output_truncates_to_k_but_stores_all():
    graph = Graph(Grid(0, 1, 1, 20, 2),
                  [("o", 0), ("a", 1), ("b", 1)],
                  [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (5,))],
                  [(1, 1), (1, 2), (2, 3)])
    topk = ExactAdapter("index-topk", graph, 2)
    allsite = ExactAdapter("index-allsite", graph, 2, all_sites=True)
    assert len(topk.rank_thresholds(0).thresholds) <= 2
    assert len(allsite.rank_thresholds(0).thresholds) <= 2
    # All-site storage retains every site even when the service truncates.
    assert len(allsite._index.rows[0]) >= len(topk._index.rows[0])
    direct = full_direct(graph)[0]
    assert set(allsite._index.rows[0]) == set(direct)
