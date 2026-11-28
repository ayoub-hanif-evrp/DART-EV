import pytest

from dart_ev.stage5_1.p4_analysis import decision, design, freshness_bound, interval, joined_panel, observation, paired_effect


def route(key, site, prediction, duration=None, *, status="valid"):
    actual = {"status": status}
    if status == "valid":
        actual.update(request_to_arrival_s=duration, duration_s=duration)
    return {"route": key, "execution_id": key, "site_id": site, "path_hash": key,
            "prediction": {"H-A": prediction, "H-T": prediction, "C-A": prediction, "C-T": prediction, "F0": prediction},
            **observation(actual, 1800)}


def sample_plan(n):
    draws = [{"id": f"draw-{i}"} for i in range(n)]
    return {"config": {"draws": draws, "loss_horizon_s": 1800},
            "routes": [{"key": "q", "origin": "o", "site_id": "s", "path_hash": "hash"}],
            "planned_core": [{"run": f"{draw['id']}_{arm}_q", "route": "q", "draw": draw["id"], "arm": arm}
                             for draw in draws for arm in ("R", "U")]}


@pytest.mark.parametrize("size", [3, 16, 20])
def test_dynamic_df_bootstrap_and_manifest(size):
    draws, origins, _, jobs = design(sample_plan(size))
    result = interval({draw: index for index, draw in enumerate(draws)}, draws, repetitions=100)
    assert len(jobs) == size * 2 and origins == ["o"]
    assert result["degrees_of_freedom"] == size - 1
    assert result["bootstrap_draws_per_resample"] == size
    assert result["t95_s"][0] < result["mean_s"] < result["t95_s"][1]


def test_missing_draw_keeps_frozen_cohort_and_withholds_full_interval():
    result = interval({"one": 0, "two": 6}, ["one", "two", "three"], repetitions=100)
    assert result["draw_values_s"]["three"] is None and result["point_draws"] == 2
    assert result["t95_s"] is None and result["bootstrap95_s"] is None
    assert result["available_draws_only_t95_s"] is not None and result["degrees_of_freedom"] == 1


def test_sealed_roles_reject_duplicate_and_wrong_join():
    plan = sample_plan(3)
    forecasts = [{"key": j["run"], "route": j["route"], "draw": j["draw"], "arm": j["arm"],
                  "origin": "o", "site_id": "s", "path_hash": "hash"} for j in plan["planned_core"]]
    with pytest.raises(ValueError, match="duplicate"):
        joined_panel(plan, [*forecasts, forecasts[0]], [])
    with pytest.raises(ValueError, match="wrong draw"):
        joined_panel(plan, [dict(forecasts[0], path_hash="other"), *forecasts[1:]], [])
    with pytest.raises(ValueError, match="duplicate"):
        design({**plan, "planned_core": [*plan["planned_core"], plan["planned_core"][0]]})
    outcome = {"execution_id": "x", "path_hash": "hash", "status": "invalid"}
    with pytest.raises(ValueError, match="duplicate"):
        joined_panel(plan, forecasts, [{**p, "outcome": outcome, "execution_id": "x"} for p in forecasts[:2]])


def test_invalid_unknown_oracle_but_known_selected_pair():
    rows = [route("a", "first", 1, 300), route("b", "second", 2, 400), route("c", "third", 3, status="invalid")]
    result = decision(rows, 1800)
    assert result["oracle_s"] == [300, 400]
    assert result["methods"]["C-A"]["regret_s"] is None
    assert result["methods"]["C-A"]["regret_bounds_s"] == [0, 100]
    contrast = paired_effect(result, result)
    assert contrast["regret_s"] is None and contrast["selected_loss_s"] == 0
    assert contrast["bounds_s"] == [0, 0]


def test_same_unknown_route_occurs_once_in_selected_difference():
    rows = [route("a", "one", 1, status="invalid"), route("b", "two", 2, 80), route("c", "three", 3, 40)]
    rows[1]["prediction"]["C-A"] = 4
    assert freshness_bound(decision(rows, 1800), "A") == (0, 40)


def test_marginal_deadlines_censor_and_exact_arrival_are_different():
    confirmed = route("a", "one", 2, 1800)
    censored = route("b", "two", 3, status="censored")
    missing = route("c", "three", 4, status="invalid")
    assert decision([confirmed], 1800, k=1)["methods"]["F0"]["deadline"]["1800"]["actual_request"] is True
    result = decision([confirmed, censored], 1800)
    assert result["complete_oracle"] and result["oracle_s"] == [1800,1800]
    clocks = result["methods"]["F0"]["deadline"]["1800"]
    assert clocks["actual_request"] is False and clocks["actual_in_motion"] is None
    assert decision([confirmed, missing], 1800)["methods"]["F0"]["deadline"]["1800"]["actual_request"] is None


def test_lex_changes_only_the_tie_and_one_site_does_not_need_two_sites():
    rows = [route("a", "site1", 100, 60), route("b", "site2", 100, 50), route("c", "site3", 90, 40)]
    classic = decision(rows, 1800)["methods"]["H-A"]
    alternative = decision(rows, 1800, lex=True)["methods"]["H-A"]
    assert classic["routes"] == ["a", "b"] and classic["minimax_ties"] == 3
    assert alternative["routes"] == ["a", "c"] and classic["predicted_max_s"] == alternative["predicted_max_s"]
    assert classic["regret_s"] >= 0 and alternative["regret_s"] >= 0
    assert decision(rows[:1], 1800) is None and decision(rows[:1], 1800, k=1)["oracle_s"] == [60,60]
