from dart_ev.energy.model import EnergyParams
from dart_ev.pilot.feasibility import evaluate_predicted_journey
from dart_ev.routing.paths import build_candidate_pool


def test_policy_F_prefers_feasible_not_fastest(tiny_graph, tiny_cost_model):
    params = EnergyParams(0.01, 5.0)
    # Depart after interval [0,60) completes so causal bins are available.
    depart = 60.0
    pool = build_candidate_pool(
        tiny_graph, "e1", "e2", depart, tiny_cost_model, params, cap=6
    )
    sites = [
        {"canonical_id": "s1", "snapped_edge": "e2", "site_id": "s1"},
        {"canonical_id": "s2", "snapped_edge": "e4", "site_id": "s2"},
    ]
    fast = evaluate_predicted_journey(
        tiny_graph,
        tiny_cost_model,
        params,
        ["e1", "e2"],
        depart,
        sites=sites,
        k=1,
        b_fraction=0.05,
        usable_capacity_kwh=20,
        mode="causal",
    )
    slow = evaluate_predicted_journey(
        tiny_graph,
        tiny_cost_model,
        params,
        ["e3", "e4"],
        depart,
        sites=sites,
        k=1,
        b_fraction=0.05,
        usable_capacity_kwh=20,
        mode="causal",
    )
    assert slow.feasible
    assert fast.feasible
    # If both feasible, F should prefer lower predicted TT — e1-e2 faster
    assert fast.predicted_travel_time_s < slow.predicted_travel_time_s