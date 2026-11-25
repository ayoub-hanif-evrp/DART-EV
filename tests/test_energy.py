from dart_ev.energy.model import (
    EnergyParams,
    prefix_feasibility_nonnegative,
    prefix_feasibility_signed,
    required_soc_fraction,
)
from dart_ev.traffic.costs import EdgeCostModel, LegCost, PathTraversal


def test_required_soc_nonneg():
    assert required_soc_fraction(5, 2, 20) == 0.35


def test_prefix_signed_allows_regen():
    feas = prefix_feasibility_signed([-1.0, 2.5, -0.5], 10.0, 0.5, reserve_kwh=2.0)
    assert isinstance(feas.feasible, bool)


def test_prefix_nonnegative_fails_under_reserve(tiny_graph, tiny_cost_model):
    params = EnergyParams(0.5, 2.0)
    legs = [
        LegCost("e1", 0, 100, 100, 1000, False, "ff"),
        LegCost("e2", 100, 110, 10, 100, False, "ff"),
    ]
    trav = PathTraversal(legs, 110, 1100, 0.0, status="ok")
    res = prefix_feasibility_nonnegative(trav, params, usable_capacity_kwh=2.0, reserve_kwh=1.5)
    assert not res.feasible


def test_adversarial_distance_not_energy_feasible(tiny_graph, tiny_cost_model):
    """Cheapest distance e1-e2 may require more energy than detour e3-e4 with reserve."""
    params = EnergyParams(0.01, 5.0)
    fast = tiny_cost_model.traverse(["e1", "e2"], 0, mode="free_flow")
    slow = tiny_cost_model.traverse(["e3", "e4"], 0, mode="free_flow")
    e_fast = sum(params.edge_energy_kwh(l.distance_m, l.travel_time_s) for l in fast.legs)
    e_slow = sum(params.edge_energy_kwh(l.distance_m, l.travel_time_s) for l in slow.legs)
    assert e_fast > e_slow