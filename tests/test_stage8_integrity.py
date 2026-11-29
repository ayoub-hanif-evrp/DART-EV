from math import inf

import pytest

from dart_ev.stage7.models import causal_view
from dart_ev.stage8.calibration import correction, fit_corrections, guard
from dart_ev.stage8.inputs import indexed, validate_cohorts, validate_forecasts
from dart_ev.stage8.policy import adjudicate, issue, with_oracle
from dart_ev.stage8.retrospective import accessible_length, errors, site_thresholds
from dart_ev.stage8.seal import unused_draws
from dart_ev.stage8.statistics import differences, summary


def test_draw_weight_and_unseen_route():
    residuals = [
        {"draw": "a", "route": str(i), "arm": "R", "E-HT": 0, "E-D": 0}
        for i in range(5)
    ]
    residuals.append({"draw": "b", "route": "one", "arm": "U1", "E-HT": 50, "E-D": 50})
    result = fit_corrections(residuals)["E-HT"]
    assert result["global_wh"] == 25
    assert correction(result, "held-out", "adaptive", 4, 3) == 25
    assert correction(result, "one", "adaptive", 4, 3) == 25
    assert (
        correction(
            {"global_wh": 0, "routes": {"x": {"n": 4, "median_wh": 60}}},
            "x",
            "adaptive",
            4,
            3,
        )
        == 30
    )
    assert guard(-10, 0, 25) == 25
    with pytest.raises(ValueError, match="negative"):
        guard(35, 0, -1)


def test_exact_budget_ties_and_second_site():
    routes = [
        {"route": r, "origin": "o", "site": site}
        for r, site in [("a", "s1"), ("b", "s1"), ("c", "s2")]
    ]
    rows = {
        ("d", "R", r["route"]): {
            "route": r["route"],
            "times": {"HT": 12},
            "energy_wh": {"E-D": 1},
        }
        for r in routes
    }
    method = {
        "family": "point",
        "time": "HT",
        "energy": "E-D",
        "adjustment": "raw",
        "k": None,
        "margin_wh": 0,
    }
    choice = issue(
        rows,
        routes,
        {"x": method},
        {},
        {},
        [0.125],
        {"minimum_donors": 3},
        {"reserve_soc": 0, "capacity_wh": 8},
        1800,
    )[0]
    assert (choice["route"], choice["second"], choice["eligible_routes"]) == (
        "a",
        "c",
        3,
    )


def test_duplicate_and_future_join_guard():
    entry = {"draw": "d", "arm": "R", "route": "a"}
    with pytest.raises(ValueError, match="identity"):
        indexed([entry, entry], {("d", "R", "a")})
    with pytest.raises(ValueError, match="identity"):
        indexed([entry], {("new", "R", "a")})
    with pytest.raises(ValueError, match="unregistered"):
        validate_forecasts([entry | {"future": 1}], {("d", "R", "a")})
    with pytest.raises(ValueError, match="stopped"):
        causal_view({"horizon_s": 1500, "cutoff_s": 1440, "current": {}}, 1440, set())


def test_development_rejects_exposed_draw_and_duplicate_seed():
    train = [
        {
            "draw": f"t{i}",
            "split": "training",
            "archetype": "normal",
            "demand_seed": i,
            "behavior_seed": i + 100,
        }
        for i in range(12)
    ]
    val = [
        {
            "draw": f"v{i}",
            "split": "validation",
            "archetype": "normal",
            "demand_seed": i + 200,
            "behavior_seed": i + 300,
        }
        for i in range(8)
    ]
    validate_cohorts(train, val, train)
    with pytest.raises(ValueError, match="non-development"):
        validate_cohorts(train, [val[0] | {"split": "test"}, *val[1:]], train)
    with pytest.raises(ValueError, match="seeds overlap"):
        validate_cohorts(train, [val[0] | {"demand_seed": 0}, *val[1:]], train)
    assigned = unused_draws(12, 810000, {810001})
    assert (
        assigned[0]["demand_seed"] == 811000 and assigned[-1]["behavior_seed"] == 811023
    )


def test_censor_and_unknown_site_bounds_and_exact_area():
    valid = {
        "status": "valid",
        "physical": {"peak_wh": 1000, "request_to_arrival_s": 12},
    }
    sides = site_thresholds(
        [("A", valid), ("B", {"status": "censored"}), ("C", {"status": "invalid"})],
        1800,
        10000,
        0.05,
    )
    assert sides[0] == [0.05, 0.15 + 2e-17] and sides[1] == [0.15 + 2e-17, inf]
    assert accessible_length(inf, 0.06, 0.15) == 0
    assert accessible_length(0.09, 0.06, 0.15) == pytest.approx(0.06)
    assert errors(0.10, 0.08, 0.06, 0.15) == pytest.approx((0.02, 0))
    assert errors(0.10, 0.13, 0.06, 0.15) == pytest.approx((0, 0.03))


def test_conditional_denominators_and_sign_of_pair():
    case = {
        "draw": "d",
        "arm": "U2",
        "origin": "o",
        "soc": 0.1,
        "second": None,
        "eligible_routes": 1,
    }
    raw = {"draw": "d", "arm": "U2"}
    labels = [
        raw
        | {
            "route": "bad",
            "status": "valid",
            "physical": {"peak_wh": 6, "request_to_arrival_s": 25},
        },
        raw | {"route": "cens", "status": "censored"},
        raw | {"route": "unk", "status": "invalid"},
    ]
    routes = [{"route": r["route"], "origin": "o", "site": "s"} for r in labels]
    choices = [
        case | {"policy": p, "route": r}
        for p, r in [("base", "bad"), ("new", None), ("c", "cens"), ("u", "unk")]
    ]
    actual = adjudicate(
        with_oracle(choices),
        labels,
        {("d", "U2", r["route"]) for r in labels},
        {"routes": routes},
        {"capacity_wh": 100, "reserve_soc": 0.05},
        1800,
    )
    rates = summary(actual[:4])
    assert rates["V_chosen_known"] == 100 and rates["V_chosen_lo"] == pytest.approx(
        100 / 3
    )
    assert rates["V_chosen_hi"] == 100 and rates["V_lo"] == 25 and rates["V_hi"] == 75
    pairs = differences(actual, "base", "new")
    assert pairs[0]["dS_lo"] == 0 and pairs[0]["dV_lo"] == 100
