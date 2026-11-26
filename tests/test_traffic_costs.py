import math

from dart_ev.traffic.costs import EdgeCostModel


def test_causal_no_future_bins(tiny_graph, tiny_cost_model):
    """At t=100 only bin 0 is completed (end=60); must not use bin 900."""
    trav = tiny_cost_model.traverse(["e1"], 100, mode="causal")
    assert trav.legs[0].travel_time_s == 120.0


def test_future_bin_not_used_at_departure(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        500: {"e1": {"traveltime": 999.0, "sampledSeconds": 10.0, "end": 560}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    # At t=50, bin 0 not yet complete (end=60) → free-flow imputed
    tt, imputed = model._causal_tt("e1", 50)
    assert imputed
    # At t=600, bin 500 complete
    tt_late, imp_late = model._causal_tt("e1", 600)
    assert math.isclose(tt_late, 999.0)
    assert not imp_late


def test_retrospective_containing_interval(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        500: {"e1": {"traveltime": 40.0, "sampledSeconds": 10.0, "end": 560}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    tt, _ = model._retrospective_tt("e1", 520)
    assert math.isclose(tt, 40.0)
