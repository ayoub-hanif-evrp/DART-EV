from dart_ev.energy.model import EnergyParams
from dart_ev.routing.paths import build_candidate_pool
from dart_ev.routing.replay import replay_journey


def test_candidate_pool_cap(tiny_graph, tiny_cost_model):
    params = EnergyParams(0.1, 0.1)
    pool = build_candidate_pool(
        tiny_graph, "e1", "e2", 0, tiny_cost_model, params, cap=6
    )
    assert len(pool) <= 6
    assert len(pool) >= 1


def test_no_admissible_when_no_sites(tiny_graph, tiny_cost_model):
    params = EnergyParams(0.2, 0.0)
    rep = replay_journey(
        tiny_graph,
        tiny_cost_model,
        params,
        ["e3", "e4"],
        0.0,
        sites=[],
        k=1,
        b_fraction=0.5,
        usable_capacity_kwh=5.0,
        mode="causal",
    )
    assert not rep.site_records or rep.Ak_kwh == float("inf")