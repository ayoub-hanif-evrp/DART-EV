"""Full-site accessibility must not inherit top-k label truncation."""

from dart_ev.flagship.final_scientific_experiments import (
    complete_site_labels,
    verify_complete_site_set,
)
from dart_ev.flagship.independent_certificate import ProbeCache
from dart_ev.incremental import Arc, Graph, Grid, Index


def _three_site_graph():
    # Three terminals with distinct starting-charge thresholds: 5, 7 and 10.
    # Reserve is 2, and each arc consumes a positive sample.
    grid = Grid(0, 1, 1, 40, 2)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 1)]
    arcs = [Arc(0, 0, 1, (3,)), Arc(1, 0, 2, (5,)), Arc(2, 0, 3, (8,))]
    terminals = [(1, 0), (2, 1), (3, 2)]
    return Graph(grid, states, arcs, terminals)


def test_all_site_index_keeps_three_sites_when_k_is_two():
    graph = _three_site_graph()
    index = Index(graph, 2, all_sites=True)
    truncated = index.labels(0)
    complete = complete_site_labels(index, 0)
    oracle = ProbeCache(graph).sites_at(0, graph.grid.capacity_wh)

    assert len(truncated) == 2
    assert [lab.site for lab in truncated] == [0, 1]
    assert [lab.site for lab in complete] == [0, 1, 2]
    assert [lab.need_wh for lab in complete] == [5, 7, 10]
    assert set(oracle) == {0, 1, 2}
    assert verify_complete_site_set(graph, 0, complete) == []


def test_topk_labels_are_not_a_complete_accessibility_set():
    graph = _three_site_graph()
    index = Index(graph, 2, all_sites=True)
    truncated_sites = {lab.site for lab in index.labels(0)}
    oracle = set(ProbeCache(graph).sites_at(0, graph.grid.capacity_wh))
    assert truncated_sites != oracle
    assert 2 in oracle and 2 not in truncated_sites
