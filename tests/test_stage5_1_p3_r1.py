from dart_ev.stage5_1.p3_r1_analysis import contrast, decision, loss_bounds
from dart_ev.stage5_1.p3_r1_observations import costs


def test_r1_fields_pool_only_supported_draws_and_floor_zero_speed():
    plan = {
        "edge_geometry": {"observed": {"length_m": 50, "speed_mps": 10}, "missing": {"length_m": 30, "speed_mps": 6}},
        "estimators": {"aggregate_speed_floor_mps": 0.5},
    }
    first = {"A": {"observed": [30, 0]}, "T": {"observed": [3, 24]}}
    second = {"A": {}, "T": {"observed": [5, 40]}}
    aggregate = costs(plan, [first, second], "H-A")
    assert aggregate["observed"] == {"cost_s": 100.0, "source_draws": 1, "support": 30.0, "speed_floor": True}
    assert aggregate["missing"]["cost_s"] == 5
    assert costs(plan, [first, second], "H-T")["observed"]["source_draws"] == 2


def test_r1_selected_choice_can_be_observed_without_the_oracle():
    costs_by_route = [("route1", "site1", (10, 10), 20, 40), ("route2", "site2", (20, 20), 10, 10),
                      ("route3", "site3", (30, 30), 40, 20), ("route4", "site4", (0, 1800), 100, 100)]
    rows = [{"execution_id": route, "site_id": site, "path_hash": route, "loss_s": loss,
             "outcome_status": "valid" if loss[0] == loss[1] else "invalid", "kind": "free_flow", "bypasses_corridor": False,
             "prediction": {"H-A": old, "H-T": old, "C-A": new, "C-T": new, "F0": old}}
            for route, site, loss, old, new in costs_by_route]
    recurring = decision(rows, 1800)
    assert recurring["complete_oracle"] is False
    assert recurring["methods"]["H-A"]["selected_interval_s"] == (20, 20)
    assert recurring["methods"]["C-A"]["selected_interval_s"] == (30, 30)
    paired = contrast({"R": recurring, "U": recurring}, 1800)
    assert paired["point_selected_s"] == 0
    assert paired["regret_interaction_s"] is None
    assert paired["interval_s"] == (0, 0)
    assert loss_bounds({"status": "censored"}, 1800) == (1800, 1800)
