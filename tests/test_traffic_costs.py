import math

from dart_ev.traffic.costs import EdgeCostModel


def test_causal_no_future_bins(tiny_graph, tiny_cost_model):
    """At t=100 only bin 0 is closed; must not use bin 900 travel time."""
    trav = tiny_cost_model.traverse(["e1"], 100, mode="causal")
    assert trav.legs[0].travel_time_s == 120.0


def test_future_bin_not_used_at_departure(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0}},
        500: {"e1": {"traveltime": 999.0, "sampledSeconds": 10.0}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins)
    tt, _ = model._causal_tt("e1", 50)
    assert tt == 100.0
    tt_late, _ = model._causal_tt("e1", 600)
    assert tt_late == 999.0


def test_retrospective_can_use_future_bins(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0}},
        500: {"e1": {"traveltime": 40.0, "sampledSeconds": 10.0}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins)
    tt, _ = model._retrospective_tt("e1", 520)
    assert math.isclose(tt, 40.0)