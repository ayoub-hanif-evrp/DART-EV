"""Stage 2 causal interval semantics: completed end <= as_of."""
import math

from dart_ev.traffic.costs import EdgeCostModel, ForecastSnapshot


def test_interval_900_960_not_usable_before_end(tiny_graph):
    bins = {
        900: {"e1": {"traveltime": 50.0, "sampledSeconds": 10.0, "begin": 900, "end": 960}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    tt900, imp900 = model._causal_tt("e1", 900)
    tt959, imp959 = model._causal_tt("e1", 959)
    tt960, imp960 = model._causal_tt("e1", 960)
    # Before end → free-flow fallback (imputed)
    assert imp900 and imp959
    assert not math.isclose(tt900, 50.0) or imp900
    # At end → available
    assert math.isclose(tt960, 50.0)
    assert not imp960


def test_causal_snapshot_frozen_no_lookahead(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        60: {"e1": {"traveltime": 999.0, "sampledSeconds": 10.0, "end": 120}},
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60},
            "e2": {"traveltime": 20.0, "sampledSeconds": 10.0, "end": 60}},
        120: {"e2": {"traveltime": 1.0, "sampledSeconds": 10.0, "end": 180}},
    }
    # Rebuild cleanly
    bins = {
        0: {
            "e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60},
            "e2": {"traveltime": 20.0, "sampledSeconds": 10.0, "end": 60},
        },
        120: {
            "e2": {"traveltime": 1.0, "sampledSeconds": 10.0, "end": 180},
        },
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    # Depart at 60: only intervals with end<=60 available → bin 0
    trav = model.traverse(["e1", "e2"], 60, mode="causal")
    assert trav.status == "ok"
    assert math.isclose(trav.legs[0].travel_time_s, 100.0)
    # Second leg still uses frozen snapshot (not bin 120 even if arrival > 120)
    assert math.isclose(trav.legs[1].travel_time_s, 20.0)


def test_realized_uses_containing_interval_not_nearest_future(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        120: {"e1": {"traveltime": 40.0, "sampledSeconds": 10.0, "end": 180}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    # At t=70: no containing interval; last completed end<=70 is bin 0
    tt, imp, _, _ = model._realized_tt("e1", 70)
    assert math.isclose(tt, 100.0)
    assert imp  # age fallback flagged
    # At t=150: containing [120,180)
    tt2, imp2, _, _ = model._realized_tt("e1", 150)
    assert math.isclose(tt2, 40.0)
    assert not imp2


def test_future_perturbation_invariance(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    snap = model.build_snapshot(60)
    trav1 = model.traverse(["e1"], 60, mode="causal", snapshot=snap)
    # Add future bin and rebuild model — snapshot object unchanged
    bins2 = dict(bins)
    bins2[900] = {"e1": {"traveltime": 1.0, "sampledSeconds": 10.0, "end": 960}}
    model2 = EdgeCostModel(tiny_graph, scenario_bins=bins2, bin_seconds=60)
    trav2 = model2.traverse(["e1"], 60, mode="causal", snapshot=snap)
    assert trav1.legs[0].travel_time_s == trav2.legs[0].travel_time_s


def test_snapshot_as_of_and_allowed_intervals(tiny_graph):
    bins = {
        0: {"e1": {"traveltime": 100.0, "sampledSeconds": 10.0, "end": 60}},
        60: {"e1": {"traveltime": 110.0, "sampledSeconds": 10.0, "end": 120}},
    }
    model = EdgeCostModel(tiny_graph, scenario_bins=bins, bin_seconds=60)
    snap = model.build_snapshot(100)
    assert isinstance(snap, ForecastSnapshot)
    assert snap.as_of == 100
    assert (0, 60) in snap.allowed_interval_ids
    assert (60, 120) not in snap.allowed_interval_ids
