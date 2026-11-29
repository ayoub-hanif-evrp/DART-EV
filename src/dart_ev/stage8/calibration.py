"""Group cross-fitted historical demand residuals and transparent median shrinkage."""

from __future__ import annotations

from collections import defaultdict
from functools import cache
from statistics import median

from dart_ev.stage7.common import require
from dart_ev.stage7.models import energy_fit, peak_forecast, route_times
from dart_ev.stage7.workflow import historical
from dart_ev.stage8.inputs import DEV_ARMS, indexed, plan_keys


def out_of_fold(geometry, routes, training, bank, fitted, config7):
    draws = training["draws"]
    truth = indexed(training["labels"], plan_keys(draws, DEV_ARMS, routes))
    clocks = config7["experiment"]
    zero_current = dict.fromkeys(geometry["geometry"], (0, 0, 0, 0))
    hyper = fitted["hyper"]
    vehicle = config7["vehicle"]

    @cache
    def historical_forecasts(draw_index, outer_index):
        draw = draws[draw_index]
        excluded = (
            (draw["draw"],)
            if outer_index is None
            else (draw["draw"], draws[outer_index]["draw"])
        )
        profile = historical(geometry, bank, draw, clocks["cutoff_s"], exclude=excluded)
        # H-TD is independent of the current observation. This avoids raw data and fresh simulation.
        return route_times(
            routes,
            geometry["geometry"],
            zero_current,
            profile,
            clocks["request_s"],
            clocks["cutoff_s"],
            fixed=hyper["fixed"],
            entry=hyper["entry"],
        )

    result = []
    legacy_by_draw = defaultdict(list)
    source = "H-TD/E-HT"
    for draw_id, pair in zip(
        fitted["residual_draw_ids"][source], fitted["residuals"][source], strict=True
    ):
        legacy_by_draw[draw_id].append(pair)
    for i, held in enumerate(draws):
        records = []
        for j, donor in enumerate(draws):
            if i == j:
                continue
            forecast = historical_forecasts(j, i)
            for arm in DEV_ARMS:
                for route in routes:
                    observed = truth[donor["draw"], arm, route["route"]]
                    if observed["status"] == "valid":
                        records.append(
                            {
                                "draw": donor["draw"],
                                "route": route,
                                "prediction": forecast[route["route"]],
                                "peak_wh": observed["physical"]["peak_wh"],
                            }
                        )
        coefficients = energy_fit(records, method="H-TD", feature_level="historical")
        forecast = historical_forecasts(i, None)
        pairs = []
        for arm in DEV_ARMS:
            for route in routes:
                name = route["route"]
                observed = truth[held["draw"], arm, name]
                if observed["status"] != "valid":
                    continue
                physical = observed["physical"]
                duration = forecast[name]["times"]["H-TD"]
                energy = peak_forecast(
                    "historical", route, duration, coefficients, vehicle
                )
                distance = peak_forecast("E-D", route, 0, [], vehicle)
                pairs.append(
                    [
                        physical["request_to_arrival_s"] - duration,
                        physical["peak_wh"] - energy,
                    ]
                )
                result.append(
                    {
                        "draw": held["draw"],
                        "arm": arm,
                        "route": name,
                        "forecast_wh": energy,
                        "distance_wh": distance,
                        "observed_wh": physical["peak_wh"],
                        "oof_motion_s": duration,
                        "request_time_residual_s": pairs[-1][0],
                        "E-HT": pairs[-1][1],
                        "E-D": physical["peak_wh"] - distance,
                    }
                )
        # Compare the multiset within each draw, without using the old anonymous order as a route join.
        require(
            len(pairs) == len(legacy_by_draw[held["draw"]])
            and all(
                abs(a - b) < 1e-8
                for left, right in zip(
                    sorted(pairs), sorted(legacy_by_draw[held["draw"]]), strict=True
                )
                for a, b in zip(left, right, strict=True)
            ),
            f"legacy OOF residual mismatch for {held['draw']}",
        )
    return result


def fit_corrections(residuals):
    require(
        len({(r["draw"], r["arm"], r["route"]) for r in residuals}) == len(residuals),
        "duplicate training residual",
    )
    output = {}
    for estimator in ("E-HT", "E-D"):
        draw_vals = defaultdict(list)
        route_draw = defaultdict(list)
        for row in residuals:
            draw_vals[row["draw"]].append(row[estimator])
            route_draw[row["route"], row["draw"]].append(row[estimator])
        # Each draw has total weight one in the global empirical residual distribution.
        samples = sorted(
            (value, 1 / len(values))
            for values in draw_vals.values()
            for value in values
        )
        midpoint = len(draw_vals) / 2
        weight = 0.0
        for i, (value, contribution) in enumerate(samples):
            weight += contribution
            if weight >= midpoint - 1e-12:
                center = (
                    (value + samples[i + 1][0]) / 2
                    if abs(weight - midpoint) < 1e-12
                    else value
                )
                break
        routes = defaultdict(list)
        for (route, _), values in sorted(route_draw.items()):
            routes[route].append(median(values))
        output[estimator] = {
            "global_wh": center,
            "donor_draws": len(draw_vals),
            "routes": {
                r: {"median_wh": median(v), "n": len(v)} for r, v in routes.items()
            },
        }
    return output


def correction(fit, route, correction_type, k, minimum):
    if correction_type == "raw":
        return 0.0
    center = fit["global_wh"]
    donor = fit["routes"].get(route)
    if correction_type == "global" or donor is None or donor["n"] < minimum:
        return center
    return center + donor["n"] / (donor["n"] + k) * (donor["median_wh"] - center)


def guard(energy, adjust, margin):
    require(margin >= 0.0, "negative reserve margin")
    return max(0.0, max(0.0, energy + adjust) + margin)
