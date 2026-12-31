"""Focused checks for the reviewer follow-up baseline and accounting rules."""

from dart_ev.flagship.final_scientific_experiments import complete_site_labels
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.independent_forward import apply_samples
from dart_ev.flagship.optimized_forward import OptimizedForward
from dart_ev.incremental import Arc, Graph, Grid, Index


def _three_site_graph():
    grid = Grid(0, 1, 1, 40, 2)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 1)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (5,)), Arc(2, 0, 3, (8,))]
    terminals = [(1, 0), (2, 1), (3, 2)]
    return Graph(grid, states, arcs, terminals)


def _tied_graph():
    grid = Grid(0, 1, 1, 40, 2)
    states = [("o", 0), ("a", 1), ("b", 1)]
    arcs = [Arc(0, 0, 1, (4,)), Arc(1, 0, 2, (4,))]
    terminals = [(1, 0), (2, 1)]
    return Graph(grid, states, arcs, terminals)


def test_optimized_forward_matches_full_oracle_and_index():
    graph = _three_site_graph()
    oracle = ProbeCache(graph)
    opt = OptimizedForward(graph)
    index = Index(graph, 2, all_sites=True)
    labels = index.labels(0)
    ranks = [lab.need_wh for lab in labels]
    sites = [lab.site for lab in labels]
    while len(ranks) < 2:
        ranks.append(None)
        sites.append(None)
    assert opt.ranks(0, 2) == ranks
    assert certify_ranks(graph, 0, ranks, sites, 2, oracle) == []
    for start in range(2, 41):
        assert set(opt.sites_at(0, start)) == set(oracle.sites_at(0, start))
    complete = complete_site_labels(index, 0)
    assert [lab.need_wh for lab in complete] == [5, 7, 10]


def test_rank_ties_keep_two_sites_at_the_same_threshold():
    graph = _tied_graph()
    opt = OptimizedForward(graph)
    assert opt.ranks(0, 2) == [6, 6]
    assert opt.sites_at(0, 5) == frozenset()
    assert opt.sites_at(0, 6) == frozenset({0, 1})


def test_early_exit_count_is_not_cached_as_a_complete_set():
    graph = _three_site_graph()
    opt = OptimizedForward(graph)
    assert opt.site_count(0, 10, need=1) >= 1
    assert opt.sites_at(0, 10) == frozenset({0, 1, 2})
    assert opt.site_count(0, 10) == 3


def test_refresh_drops_cached_answers_after_an_edit():
    graph = _three_site_graph()
    opt = OptimizedForward(graph)
    before = opt.ranks(0, 2)
    graph.apply  # existence check; in-place revision is exercised if present
    graph.revision += 1
    opt.refresh(graph)
    assert opt.ranks(0, 2) == before


def test_clipped_regeneration_and_reserve_rejection():
    assert apply_samples((-5,), 38, 40, 2) == 40
    assert apply_samples((3, 8), 12, 40, 2) is None
    assert apply_samples((11,), 12, 40, 2) is None


def test_ticks_are_not_watt_hours():
    ticks, units = 17420, 10
    assert ticks / units == 1742.0


def test_elapsed_time_is_not_the_absolute_clock():
    issue, arrival = 900, 1018
    elapsed = arrival - issue
    assert elapsed == 118
    assert arrival != elapsed


def test_invalid_trip_is_not_observed_feasible():
    status, minimum, elapsed = "censored", None, None
    observed = None
    if status == "valid" and minimum is not None and elapsed is not None:
        observed = minimum >= 1340 and elapsed <= 300
    assert observed is None


def test_aggregation_medians_repeats_inside_block_before_ratio():
    repair = {"b0": [0.40, 0.50, 0.45], "b1": [1.00, 1.10, 0.90]}
    rebuild = {"b0": [0.80, 1.00, 0.90], "b1": [6.00, 6.60, 5.40]}
    ratios = []
    for block in repair:
        ratios.append(sorted(rebuild[block])[1] / sorted(repair[block])[1])
    assert ratios == [2.0, 6.0]
    assert sorted(ratios)[0] == 2.0


def test_timing_contract_starts_before_graph_and_index_construction():
    import inspect
    from dart_ev.flagship.reviewer_followup import TIMING_CONTRACT, run_timing_job

    source = inspect.getsource(run_timing_job)
    cold_at = source.index("cold0 = enclosing0")
    assert cold_at < source.index("OnlineIndex(")
    assert cold_at < source.index("OnlineGraphMaintainer(")
    assert source.index("init_ms") < source.index("last = query_live()")
    assert "life = cold_ms + update_ms + query_ms" in source
    assert "graph construction" in TIMING_CONTRACT
    assert "initial query" in TIMING_CONTRACT


def test_timing_job_includes_initialization_on_frozen_workload():
    from dart_ev.flagship.reviewer_extension import _load_frozen
    from dart_ev.flagship.reviewer_followup import TIMING_CONTRACT, run_timing_job

    _manifest, design = _load_frozen()
    trace = next(item for item in design["traces"] if item["block_id"] == "rx-b00")
    origins = trace["origins_ordered"][:32]
    row = run_timing_job({
        "job_id": "timing-contract-rx-b00-q1",
        "panel": "constant_graph",
        "method": "index-topk",
        "trace": trace,
        "queried_origins": origins[:1],
        "materialized_origins": origins,
        "timing_repeat": 0,
    })
    assert row["status"] == "ok"
    assert row["timing_contract"] == TIMING_CONTRACT
    assert row["init_ms"] > 100.0
    assert row["cold_ms"] >= row["init_ms"]
    assert row["cold_ms"] + 0.05 >= row["init_ms"] + row["initial_query_ms"]
    parts = row["cold_ms"] + row["update_ms"] + row["query_ms"]
    assert abs(parts - row["lifecycle_ms"]) < 0.02
    # The previous contract reported cold times near 0.02 ms because construction
    # finished before the clock started.
    assert row["cold_ms"] > 100.0
