"""Exact continuous reserve accessibility on the exposed Stage 7 panel."""

from __future__ import annotations

from collections import defaultdict
from math import inf, isclose
from statistics import mean

from dart_ev.stage7.common import read, require, save
from dart_ev.stage8.calibration import correction
from dart_ev.stage8.development import primary
from dart_ev.stage8.inputs import (
    OLD,
    OUT,
    canonical_sha,
    indexed,
    plan_keys,
    validate_forecasts,
)
from dart_ev.stage8.policy import adjudicate, issue, with_oracle
from dart_ev.stage8.seal import require_lock
from dart_ev.stage8.statistics import compare, groups, limits, summary


def accessible_length(threshold, lower, upper):
    return max(0, upper - max(lower, threshold))


def errors(actual, predicted, lower, upper):
    return (
        max(0, min(upper, actual) - max(lower, predicted)),
        max(0, min(upper, predicted) - max(lower, actual)),
    )


def site_thresholds(outcomes, ceiling, battery, reserve):
    lower = defaultdict(lambda: inf)
    upper = defaultdict(lambda: inf)
    for site, label in outcomes:
        if label["status"] == "valid":
            sample = label["physical"]
            if sample["request_to_arrival_s"] <= ceiling:
                threshold = reserve + sample["peak_wh"] / battery
                lower[site] = min(lower[site], threshold)
                upper[site] = min(upper[site], threshold)
        elif label["status"] in {"invalid", "missing"}:
            lower[site] = min(lower[site], reserve)
    optimistic, pessimistic = (
        sorted([*dictionary.values(), inf, inf])[:2] for dictionary in (lower, upper)
    )
    return [[a, b] for a, b in zip(optimistic, pessimistic, strict=True)]


def continuous(truth, forecasts, geometry, settings, vehicle, horizon, fit):
    catalog = {r["route"]: r for r in geometry["routes"]}
    span = settings["soc_range"]
    width = span[1] - span[0]
    routed = groups(
        truth.items(), lambda item: item[0][:2] + (catalog[item[0][2]]["origin"],)
    )
    capacity, reserve = vehicle["capacity_wh"], vehicle["reserve_soc"]
    thresholds = []
    for (draw, arm, origin), options in sorted(routed.items()):
        sites = site_thresholds(
            [(catalog[k[2]]["site"], v) for k, v in options], horizon, capacity, reserve
        )
        for order, (lo, hi) in enumerate(sites, 1):
            thresholds.append(
                {
                    "draw": draw,
                    "arm": arm,
                    "origin": origin,
                    "sites": order,
                    "threshold_lo": lo if lo < inf else None,
                    "threshold_hi": hi if hi < inf else None,
                    "area_lo": 100 * accessible_length(hi, *span) / width,
                    "area_hi": 100 * accessible_length(lo, *span) / width,
                }
            )
    by_draw = groups(thresholds, lambda row: (row["draw"], row["arm"], row["sites"]))
    ids = sorted({key[0] for key in by_draw})
    draws, curves = [], []
    for order in (1, 2):
        order_rows = [r for r in thresholds if r["sites"] == order]
        breaks = sorted(
            set(span)
            | {
                x
                for r in order_rows
                for x in (r["threshold_lo"], r["threshold_hi"])
                if x is not None and span[0] <= x <= span[1]
            }
        )

        def fraction(subset, endpoint, charge):
            key = "threshold_hi" if endpoint == "lo" else "threshold_lo"
            return 100 * mean(r[key] is not None and r[key] <= charge for r in subset)

        for draw in ids:
            row = {"draw": draw, "sites": order}
            for arm in ("R", "U2"):
                for end in ("lo", "hi"):
                    row[f"{arm}_{end}"] = mean(
                        r[f"area_{end}"] for r in by_draw[draw, arm, order]
                    )
            row.update(
                {
                    "diff_lo": row["U2_lo"] - row["R_hi"],
                    "diff_hi": row["U2_hi"] - row["R_lo"],
                }
            )
            draws.append(row)
        for x in breaks:
            panel = {
                f"{arm}_{end}": [
                    fraction(by_draw[draw, arm, order], end, x) for draw in ids
                ]
                for arm in ("R", "U2")
                for end in ("lo", "hi")
            }
            row = {
                "sites": order,
                "soc": x,
                **{key: mean(values) for key, values in panel.items()},
            }
            for end, other in (("lo", "hi"), ("hi", "lo")):
                result = limits(
                    [
                        a - b
                        for a, b in zip(
                            panel[f"U2_{end}"], panel[f"R_{other}"], strict=True
                        )
                    ]
                )
                row[f"diff_{end}"] = result["mean"]
                row[f"t95_{end}"] = result[end]
            curves.append(row)
    energy = []
    shifts = []
    corridor = set(geometry["corridors"]["U2"]["edges"])
    for (draw, arm, route), label in sorted(truth.items()):
        if label["status"] != "valid":
            continue
        physical = label["physical"]
        actual = reserve + physical["peak_wh"] / capacity
        forecast = forecasts[draw, arm, route]
        for name, method, mode, k in (
            ("Distance", "E-D", "raw", None),
            ("Bias-corrected distance", "E-D", "global", None),
            ("Historical point", "E-HT", "raw", None),
            ("Entry point", "E-entry", "raw", None),
            ("Global correction", "E-HT", "global", None),
            ("Adaptive k=4", "E-HT", "adaptive", 4),
            ("Adaptive k=12", "E-HT", "adaptive", 12),
        ):
            adjust = correction(
                fit.get(method, {}), route, mode, k, settings["minimum_donors"]
            )
            predicted = (
                reserve + max(0, forecast["energy_wh"][method] + adjust) / capacity
            )
            wrong_safe, wrong_unsafe = errors(actual, predicted, *span)
            energy.append(
                {
                    "draw": draw,
                    "arm": arm,
                    "route": route,
                    "origin": catalog[route]["origin"],
                    "model": name,
                    "actual_soc": actual,
                    "predicted_soc": predicted,
                    "mae_pp": 100 * abs(actual - predicted),
                    "bias_pp": 100 * (predicted - actual),
                    "false_feasible": 100 * wrong_safe / width,
                    "false_infeasible": 100 * wrong_unsafe / width,
                    "correction_wh": adjust,
                }
            )
        matched = truth.get((draw, "R", route))
        if arm == "U2" and matched and matched["status"] == "valid":
            other = reserve + matched["physical"]["peak_wh"] / capacity
            levels = [
                soc for soc in settings["soc_band"] if (actual <= soc) != (other <= soc)
            ]
            if levels:
                shifts.append(
                    {
                        "draw": draw,
                        "route": route,
                        "origin": catalog[route]["origin"],
                        "flip_soc": levels,
                        "direct": bool(set(catalog[route]["edges"]) & corridor),
                        "R_critical_soc": other,
                        "U2_critical_soc": actual,
                        "peak_change_wh": capacity * (actual - other),
                    }
                )
    return {
        "thresholds": thresholds,
        "curves": curves,
        "draw_areas": draws,
        "prediction_errors": energy,
        "route_flips": shifts,
    }


def stage7_facts(lock, decisions, truth, forecasts, continuous_data, draws):
    settings = lock["settings"]
    subset = [r for r in primary(decisions, settings) if r["arm"] == "U2"]
    absolute = {
        n: summary(rows) for n, rows in groups(subset, lambda r: r["policy"]).items()
    }
    archetypes = {r["draw"]: r["archetype"] for r in draws}
    effect = compare(subset, "CT-distance", "proposed", settings, archetypes)
    known_route = [
        r for r in truth.values() if r["status"] == "valid" and r["arm"] == "U2"
    ]
    errors_pair = {}
    for name in ("E-D", "E-HT", "E-entry", "HA", "H+C-entry"):
        values = []
        for obs in known_route:
            forecast = forecasts[obs["draw"], obs["arm"], obs["route"]]
            if name.startswith("E-"):
                error = forecast["energy_wh"][name] - obs["physical"]["peak_wh"]
            else:
                error = forecast["times"][name] - obs["physical"]["motion_s"]
            values.append(abs(error))
        errors_pair[name] = mean(values)
    t03 = read(OLD / "tables/T03_energy_feasibility.json")
    for source in t03:
        charge = source["SOC"]
        arm = source["Arm"]
        ranked = [row for row in continuous_data["thresholds"] if row["arm"] == arm]
        first = [row for row in ranked if row["sites"] == 1]
        known = mean(
            r["threshold_hi"] is not None and r["threshold_hi"] <= charge + 1e-14
            for r in first
        )
        require(
            isclose(known, source["Known reachable share"], abs_tol=1e-12),
            "Stage 7 T03 first-site reach differs",
        )
        catalog = {r["origin"] for r in first}
        site_count = []
        geometry = read(OLD / "geometry-panel-v1.json")
        by_id = {r["route"]: r for r in geometry["routes"]}
        available = defaultdict(set)
        for (draw, env, route), status in truth.items():
            if env != arm:
                continue
            route_info = by_id[route]
            menu = available[draw, route_info["origin"]]
            ev = lock["simulator"]["vehicle"]
            if (
                status["status"] == "valid"
                and status["physical"]["request_to_arrival_s"] <= 1800
                and (
                    status["physical"]["peak_wh"]
                    <= ev["capacity_wh"] * (charge - ev["reserve_soc"])
                )
            ):
                menu.add(route_info["site"])
        site_count.extend(len(available[d, o]) for d in archetypes for o in catalog)
        require(
            isclose(
                mean(site_count), source["Mean known feasible sites"], abs_tol=1e-12
            ),
            "Stage 7 T03 site count differs",
        )
    for name, expected in (
        ("CT-distance", (242, 38, 80)),
        ("HT-distance", (246, 34, 80)),
        ("entry-distance", (246, 34, 80)),
        ("proposed", (160, 0, 200)),
        ("entry-point", (235, 8, 117)),
    ):
        require(
            tuple(absolute[name][col] for col in ("safe", "violations", "abstentions"))
            == expected,
            f"Stage 7 reference rates differ for {name}",
        )
    require(
        len(truth) == 960
        and sum(r["status"] == "valid" for r in truth.values()) == 954,
        "Stage 7 replay counts differ",
    )
    flips = continuous_data["route_flips"]
    direct = [r for r in flips if r["direct"]]
    paired = sum(
        arm == "U2"
        and label["status"] == "valid"
        and truth[draw, "R", route]["status"] == "valid"
        for (draw, arm, route), label in truth.items()
    )
    require(
        (len(flips), len(direct), paired) == (22, 5, 475),
        "Stage 7 matched route flips differ",
    )
    choices = {
        name: [
            (r["route"], r["second"])
            for r in sorted(group, key=lambda s: (s["draw"], s["origin"], s["soc"]))
        ]
        for name, group in groups(subset, lambda r: r["policy"]).items()
    }
    require(
        all(
            choices["proposed"] == choices[name]
            for name in ("historical-risk", "fixed-risk", "shuffled-pairs")
        ),
        "Stage 7 hard-guard decisions differ",
    )
    selected = (
        "CT-distance",
        "HT-distance",
        "entry-distance",
        "proposed",
        "entry-point",
        "oracle-known",
    )
    return {
        "rows": len(truth),
        "valid": 954,
        "draws": len(draws),
        "routes": 24,
        "origins": 6,
        "primary_loss_effect": effect["dLoss_lo"],
        "method_summaries": {name: absolute[name] for name in selected},
        "U2_forecast_mae": errors_pair,
        "matched_valid": paired,
        "deduplicated_flips": len(flips),
        "direct_flips": len(direct),
        "direct_draws": len({r["draw"] for r in direct}),
        "direct_origins": len({r["origin"] for r in direct}),
        "stage7_guard_decisions_equal": True,
    }


def retrospect():
    lock = require_lock()
    settings, experiment = lock["settings"], lock["simulator"]["experiment"]
    vehicle, horizon = lock["simulator"]["vehicle"], experiment["loss_horizon_s"]
    for name in ("predictions.json", "outcomes.json"):
        require(
            canonical_sha(OLD / name) == lock["stage7"][name],
            f"exposed Stage 7 file differs: {name}",
        )
    geo, fitted, old_lock, forecasts, labels = (
        read(OLD / name)
        for name in (
            "geometry-panel-v1.json",
            "fitted.json",
            "lock.json",
            "predictions.json",
            "outcomes.json",
        )
    )
    draws = old_lock["test"]
    planned = plan_keys(draws, ("R", "U2"), geo["routes"])
    lookup = validate_forecasts(forecasts, planned)
    truth = indexed(labels, planned)
    fit = read(OUT / "corrections.json")
    choices = issue(
        lookup,
        geo["routes"],
        lock["methods"],
        fit,
        fitted,
        experiment["soc_grid"],
        settings,
        vehicle,
        horizon,
    )
    decisions = adjudicate(with_oracle(choices), labels, planned, geo, vehicle, horizon)
    data = continuous(truth, lookup, geo, settings, vehicle, horizon, fit)
    facts = stage7_facts(lock, decisions, truth, lookup, data, draws)
    save(OUT / "stage7_recomputed.json", facts)
    save(OUT / "critical_soc.json", data)
    save(OUT / "retro_decisions.json", decisions)
    print("Recomputed Stage 7 references and 22 unique feasibility flips", flush=True)
