"""Manifest-driven confirmatory inference and prespecified decision diagnostics."""

from __future__ import annotations

import itertools
import math
import random
from collections import Counter, defaultdict
from statistics import mean, stdev

from scipy.stats import t

from .evidence import number
from .p3_r1_analysis import DEADLINES, METHODS
from .p3_selected_loss import checked_interval

ENVIRONMENTS = ("R", "U")
PRIMITIVES = ("A", "T")
SOC_LEVELS = (0.30, 0.08, 0.10, 0.15)


def indexed(rows, key):
    values = {}
    for row in rows:
        identity = row[key]
        if not identity or identity in values:
            raise ValueError(f"missing or duplicate {key}: {identity}")
        values[identity] = row
    return values


def design(plan):
    draws = list(indexed(plan["config"]["draws"], "id"))
    routes = indexed(plan["routes"], "key")
    origins = list(dict.fromkeys(row["origin"] for row in routes.values()))
    jobs = indexed(plan["planned_core"], "run")
    roles = [(item["draw"], item["arm"], item["route"]) for item in jobs.values()]
    if len(set(roles)) != len(roles) or set(roles) != set(itertools.product(draws, ENVIRONMENTS, routes)):
        raise ValueError("manifest does not map exactly one run to every planned route and arm")
    if len({(r["origin"], r["site_id"], r["path_hash"]) for r in routes.values()}) != len(routes):
        raise ValueError("duplicate physical route in the frozen menu")
    return draws, origins, routes, jobs


def interval(draw_points, planned_draws, *, bootstrap_seed=524001, repetitions=10_000):
    if len(planned_draws) != len(set(planned_draws)) or set(draw_points) - set(planned_draws):
        raise ValueError("wrong draw registry in inference")
    observed = {draw: draw_points.get(draw) for draw in planned_draws}
    present = [number(value) for value in observed.values() if value is not None]
    count = len(present)
    avg = mean(present) if present else None
    spread = stdev(present) if count >= 2 else None
    df = count - 1 if count >= 2 else None
    half = t.ppf(0.975, df) * spread / math.sqrt(count) if df is not None else None
    bounds = [avg - half, avg + half] if half is not None else None
    complete = count == len(planned_draws)
    boot = None
    if complete and count >= 2:
        rng = random.Random(bootstrap_seed)
        sampled = sorted(mean(rng.choices(present, k=count)) for _ in range(repetitions))
        boot = [sampled[max(0, int(repetitions * 0.025) - 1)], sampled[int(repetitions * 0.975) - 1]]
    return {"draw_values_s": observed, "planned_draws": len(planned_draws), "point_draws": count, "mean_s": avg,
            "sd_s": spread, "degrees_of_freedom": df, "t95_s": bounds if complete else None,
            "available_draws_only_t95_s": bounds if not complete else None, "bootstrap95_s": boot,
            "bootstrap_repetitions": repetitions, "bootstrap_draws_per_resample": count if boot is not None else None,
            "bootstrap_seed": bootstrap_seed, "all_draws_present": complete}


def observation(outcome, horizon):
    if outcome is None:
        return {"status": "missing", "loss_s": [0.0, float(horizon)], "actual": None}
    status = outcome["status"]
    if status == "invalid":
        loss = [0.0, float(horizon)]
    elif status == "censored":
        loss = [float(horizon), float(horizon)]
    elif status == "valid":
        actual = number(outcome["request_to_arrival_s"])
        moving = number(outcome["duration_s"])
        if not 0 <= moving <= actual:
            raise ValueError("physically verified clocks disagree")
        loss = [min(actual, horizon)] * 2
    else:
        raise ValueError(f"unclassified outcome: {status}")
    return {"status": status, "loss_s": loss, "actual": outcome}


def deadline(routes, seconds, method):
    valid = [r for r in routes if r["status"] == "valid"]
    known_failure = any(r["status"] == "censored" or r["loss_s"][0] > seconds for r in routes)
    fully_known = len(valid) == len(routes)
    request = all(r["actual"]["request_to_arrival_s"] <= seconds for r in valid) if fully_known else (False if known_failure else None)
    # A censor at the request horizon does not prove an in-motion failure after a delayed insertion.
    motion = all(r["actual"]["duration_s"] <= seconds for r in valid) if fully_known else (
        False if any(r["actual"]["duration_s"] > seconds for r in valid) else None)
    return {"prediction_in_motion": max(r["prediction"][method] for r in routes) <= seconds,
            "actual_in_motion": motion, "actual_request": request}


def decision(rows, horizon, *, k=2, lex=False):
    if k not in (1, 2):
        raise ValueError("only the registered one- and two-site decisions are supported")
    indexed(rows, "execution_id")
    pairs = [pair for pair in itertools.combinations(rows, k) if len({r["site_id"] for r in pair}) == k]
    if not pairs:
        return None
    losses = {r["execution_id"]: checked_interval(r["loss_s"], horizon) for r in rows}
    known_oracle = all(lo == hi for lo, hi in losses.values())

    def range_for(pair):
        return [max(losses[r["execution_id"]][side] for r in pair) for side in (0, 1)]

    oracle = [min(range_for(pair)[side] for pair in pairs) for side in (0, 1)]
    result = {"route_count": len(rows), "site_count": len({r["site_id"] for r in rows}), "choice_count": len(pairs),
              "oracle_s": oracle, "complete_oracle": known_oracle, "losses": losses, "methods": {}}
    for method in METHODS:
        def cost(pair):
            values = [number(r["prediction"][method]) for r in pair]
            if min(values) < 0:
                raise ValueError("negative prediction score")
            return max(values), min(values)

        def order(pair):
            high, low = cost(pair)
            ids = tuple(sorted((r["site_id"], r["path_hash"]) for r in pair))
            return (high, low, ids) if lex else (high, ids)

        chosen = min(pairs, key=order)
        high, low = cost(chosen)
        tied = [cost(pair)[1] for pair in pairs if cost(pair)[0] == high]
        loss = range_for(chosen)
        regret = loss[0] - oracle[0] if known_oracle else None
        if regret is not None and regret < 0:
            raise ValueError("negative regret violates the common feasible oracle")
        uncapped = None
        if all(r["status"] == "valid" for r in rows):
            uncapped = max(r["actual"]["request_to_arrival_s"] for r in chosen) - min(
                max(r["actual"]["request_to_arrival_s"] for r in alternative) for alternative in pairs)
        result["methods"][method] = {
            "selected": sorted((r["execution_id"] for r in chosen)), "routes": sorted(r["route"] for r in chosen),
            "sites": sorted(r["site_id"] for r in chosen), "predicted_max_s": high, "predicted_min_s": low,
            "minimax_ties": len(tied), "best_tied_min_s": min(tied), "selected_loss_s": loss, "regret_s": regret,
            "uncapped_regret_s": uncapped, "regret_bounds_s": [max(0, loss[0]-oracle[1]), max(0, loss[1]-oracle[0])],
            "deadline": {str(d): deadline(chosen, d, method) for d in DEADLINES},
        }
    return result


def freshness_bound(case, primitive):
    h, c = [set(case["methods"][f"{prefix}-{primitive}"]["selected"]) for prefix in ("H", "C")]
    shared = h & c

    def peak(ids, side):
        return max((case["losses"][key][side] for key in ids), default=0.0)

    common = [peak(shared, side) for side in (0, 1)]
    # The same physical route loss enters both maxima whenever the choices share it.
    return (min(max(peak(h-c, 0), x) - max(peak(c-h, 1), x) for x in common),
            max(max(peak(h-c, 1), x) - max(peak(c-h, 0), x) for x in common))


def paired_effect(recurring, disrupted):
    if recurring is None or disrupted is None:
        return None
    arms = {"R": recurring, "U": disrupted}
    by_arm = {(a, p): freshness_bound(row, p) for a, row in arms.items() for p in PRIMITIVES}
    bounds = [mean(by_arm["U", p][side] - by_arm["R", p][1-side] for p in PRIMITIVES) for side in (0, 1)]
    selected_known = all(row["methods"][m]["selected_loss_s"][0] == row["methods"][m]["selected_loss_s"][1]
                         for row in arms.values() for m in METHODS[:4])
    complete = all(row["complete_oracle"] for row in arms.values())
    point, selected, components = None, None, {}
    if selected_known:
        def selected_difference(arm, primitive):
            methods = arms[arm]["methods"]
            return methods[f"H-{primitive}"]["selected_loss_s"][0] - methods[f"C-{primitive}"]["selected_loss_s"][0]

        selected = mean(selected_difference("U", p) - selected_difference("R", p) for p in PRIMITIVES)
    if complete:
        for p in PRIMITIVES:
            components[p] = (disrupted["methods"][f"H-{p}"]["regret_s"] - disrupted["methods"][f"C-{p}"]["regret_s"]
                             - recurring["methods"][f"H-{p}"]["regret_s"] + recurring["methods"][f"C-{p}"]["regret_s"])
        point = mean(components.values())
        if abs(point - selected) > 1e-9 or any(abs(value-point) > 1e-9 for value in bounds):
            raise ValueError("regret and selected-loss interactions disagree")
    return {"regret_s": point, "selected_loss_s": selected, "bounds_s": bounds, "by_primitive_s": components}


def joined_panel(plan, forecasts, outcomes):
    draws, origins, routes, jobs = design(plan)
    prediction = indexed(forecasts, "key")
    outcome = indexed(outcomes, "key")
    if set(prediction) != jobs.keys() or set(outcome) - jobs.keys():
        raise ValueError("forecasts or outcomes do not describe the sealed manifest")
    indexed([row for row in outcomes if row.get("outcome") is not None], "execution_id")
    cells = defaultdict(list)
    for name, job in jobs.items():
        p, raw, route = prediction[name], outcome.get(name), routes[job["route"]]
        signature = (job["draw"], job["arm"], job["route"], route["origin"], route["site_id"], route["path_hash"])
        for row in (p, raw):
            if row is not None and tuple(row[field] for field in ("draw", "arm", "route", "origin", "site_id", "path_hash")) != signature:
                raise ValueError(f"wrong draw, arm, route, origin, site or path join: {name}")
        actual = raw["outcome"] if raw is not None else None
        if actual is not None and (actual["path_hash"] != route["path_hash"] or raw["execution_id"] != actual["execution_id"]):
            raise ValueError(f"wrong physical execution identity: {name}")
        row = {**p, **observation(actual, plan["config"]["loss_horizon_s"]),
               "execution_id": actual["execution_id"] if actual is not None else f"missing:{name}",
               "metadata": raw.get("observed_exposure") if raw else None, "static": route}
        cells[job["draw"], route["origin"], job["arm"]].append(row)
    return draws, origins, cells


def settings():
    return [
        ("primary", 0.30, 2, False, "primary_critical_soc", None),
        ("lexicographic", 0.30, 2, True, "primary_critical_soc", None),
        ("single_site", 0.30, 1, False, "primary_critical_soc", None),
        *((f"soc{int(soc*100)}", soc, 2, False, "primary_critical_soc", None) for soc in SOC_LEVELS[1:]),
        *((f"external_soc{int(soc*100)}", soc, 2, False, "external_only_critical_soc", None) for soc in SOC_LEVELS),
        *((name, 0.30, 2, False, "primary_critical_soc", name) for name in ("common_H_T_fallback", "historical_one_draw")),
    ]


def summarize_cases(cases, draws, origins, minimum_coverage):
    count = Counter()
    values = defaultdict(list)
    for (draw, origin), arms in cases.items():
        for arm, result in arms["arms"].items():
            if result is not None:
                count[f"{arm}_feasible"] += 1
                count[f"{arm}_complete"] += result["complete_oracle"]
        if arms["paired"] is not None:
            values[draw].append(arms["paired"])
    available = [row for records in values.values() for row in records]
    paired_complete = sum(row["regret_s"] is not None for row in available)
    selected_complete = sum(row["selected_loss_s"] is not None for row in available)
    by_draw = {}
    for draw in draws:
        rows = values[draw]
        point = [row["regret_s"] for row in rows if row["regret_s"] is not None]
        selected = [row["selected_loss_s"] for row in rows if row["selected_loss_s"] is not None]
        by_draw[draw] = {"planned_feasible": len(rows), "complete_oracle": len(point), "known_selected": len(selected),
                         "regret_s": mean(point) if point else None, "selected_s": mean(selected) if selected else None,
                         "bounds_s": [mean(row["bounds_s"][k] for row in rows) for k in (0, 1)] if rows else None}
    arm_cover = {arm: count[f"{arm}_complete"] / count[f"{arm}_feasible"] if count[f"{arm}_feasible"] else None
                 for arm in ENVIRONMENTS}
    passed = bool(available and paired_complete / len(available) >= minimum_coverage
                  and all(value is not None and value >= minimum_coverage for value in arm_cover.values()))
    primary = interval({d: row["regret_s"] for d, row in by_draw.items()}, draws)
    known = [x["bounds_s"] for x in by_draw.values() if x["bounds_s"] is not None]
    primitive_values = {}
    for label in (*PRIMITIVES, "T_minus_A"):
        values_by_draw = {}
        for draw, records in values.items():
            complete = [row["by_primitive_s"] for row in records if row["regret_s"] is not None]
            if complete:
                values_by_draw[draw] = mean(row["T"]-row["A"] if label == "T_minus_A" else row[label] for row in complete)
        primitive_values[label] = interval(values_by_draw, draws)
    return {"planned_cases": len(draws)*len(origins), "feasible_paired_cases": len(available),
            "complete_oracle_cases": paired_complete, "known_selected_cases": selected_complete,
            "arm_counts": dict(count), "arm_coverage": arm_cover, "minimum_coverage_passed": passed,
            "by_draw": by_draw, "primary_interval": primary,
            "primitive_interactions": primitive_values,
            "selected_only_interval": interval({d: row["selected_s"] for d, row in by_draw.items()}, draws),
            "all_feasible_bounds_s": [mean(row[k] for row in known) for k in (0, 1)] if known else None,
            "full_grid_draws": [d for d, row in by_draw.items() if row["complete_oracle"] == len(origins)],
            "status": "COMPLETE_POINT_INFERENCE" if passed and primary["all_draws_present"] else "LIMITED_EVIDENCE"}


def evaluate(plan, forecasts, outcomes, minimum_coverage=0.90):
    draws, origins, rows = joined_panel(plan, forecasts, outcomes)
    horizon = plan["config"]["loss_horizon_s"]
    panels = {}
    for name, soc, k, lex, geometry, field in settings():
        panel = {}
        for draw, origin in itertools.product(draws, origins):
            arms = {}
            for arm in ENVIRONMENTS:
                candidates = [{**row, "prediction": row["prediction_s"] if field is None else row["sensitivities"][field]}
                              for row in rows[draw, origin, arm] if row["static"][geometry] <= soc + 1e-9]
                arms[arm] = decision(candidates, horizon, k=k, lex=lex)
            panel[draw, origin] = {"arms": arms, "paired": paired_effect(arms["R"], arms["U"])}
        panels[name] = panel
    return draws, origins, rows, panels, {name: summarize_cases(panel, draws, origins, minimum_coverage)
                                       for name, panel in panels.items()}
