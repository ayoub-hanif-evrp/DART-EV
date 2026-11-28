#!/usr/bin/env python3
"""Independent confirmatory decision, deadline and draw arithmetic."""

from __future__ import annotations

import itertools
import math
import random
from collections import Counter, defaultdict
from statistics import mean, stdev

from scipy.stats import t

METHODS = ("H-A", "H-T", "C-A", "C-T", "F0")


def verify(plan, forecasts, outcomes, panels, reported):
    """Reconstruct choices from physical costs and site order statistics."""
    routes = {row["key"]: row for row in plan["routes"]}
    forecast = {row["key"]: row for row in forecasts}
    actual = {row["key"]: row["outcome"] for row in outcomes}
    if len(forecast) != len(forecasts) or len(actual) != len(outcomes):
        raise ValueError("independent audit encountered duplicate routes")
    physical = defaultdict(list)
    for job in plan["planned_core"]:
        key = job["run"]
        r, p = routes[job["route"]], forecast[key]
        real = actual.get(key)
        if (p["origin"], p["path_hash"], p["draw"], p["arm"], p["site_id"]) != (r["origin"], r["path_hash"], job["draw"], job["arm"], r["site_id"]):
            raise ValueError("independent exact join differs from plan")
        if r["primary_critical_soc"] <= 0.30 + 1e-9:
            physical[job["draw"], r["origin"], job["arm"]].append((r, p, real))
    horizon = plan["config"]["loss_horizon_s"]
    verified = {}
    for setting, k, tie_min in (("primary", 2, False), ("lexicographic", 2, True), ("single_site", 1, False)):
        weight_by_draw = defaultdict(list)
        known_selected = 0
        count = Counter()
        for (draw, origin), arms in panels[setting].items():
            components = {}
            selected_losses = {}
            structural = True
            for arm, result in arms["arms"].items():
                cell = physical[draw, origin, arm]
                sites = sorted({r["site_id"] for r, _, _ in cell})
                if len(sites) < k:
                    if result is not None:
                        raise ValueError("structurally impossible decision scored")
                    structural = False
                    continue
                count[f"{arm}_feasible"] += 1
                lower, upper = {s: [] for s in sites}, {s: [] for s in sites}
                losses = {}
                for r, _, real in cell:
                    if real and real["status"] in ("valid", "censored"):
                        v = min(horizon, real["request_to_arrival_s"]) if real["status"] == "valid" else horizon
                        endpoints = (v, v)
                    else:
                        endpoints = (0, horizon)
                    losses[r["key"]] = endpoints
                    lower[r["site_id"]].append(endpoints[0])
                    upper[r["site_id"]].append(endpoints[1])
                oracle = [sorted(min(options) for options in table.values())[k-1] for table in (lower, upper)]
                complete = all(lo == hi for lo, hi in losses.values())
                if result["oracle_s"] != oracle or result["complete_oracle"] != complete:
                    raise ValueError("independent site-order oracle differs")
                count[f"{arm}_complete"] += complete
                for method in METHODS:
                    def sort_key(choices):
                        predictions = [pred["prediction_s"][method] for _, pred, _ in choices]
                        ids = sorted((r["site_id"], r["path_hash"]) for r, _, _ in choices)
                        return (max(predictions), min(predictions) if tie_min else 0, ids)

                    alternatives = itertools.product(*(tuple(row for row in cell if row[0]["site_id"] == site) for site in sites))
                    # Select by running through full per-site assignments and selecting each k-site subset.
                    picked = min((x for assignment in alternatives for x in itertools.combinations(assignment, k)), key=sort_key)
                    route_keys = sorted(r["key"] for r, _, _ in picked)
                    selected = [max(losses[key][side] for key in route_keys) for side in (0, 1)]
                    comparison = result["methods"][method]
                    if comparison["routes"] != route_keys or comparison["selected_loss_s"] != selected:
                        raise ValueError("independent chosen routes or selected loss differs")
                    actual_ids = sorted(real["execution_id"] if real is not None else f"missing:{pred['key']}" for _, pred, real in picked)
                    if comparison["selected"] != actual_ids:
                        raise ValueError("independent role-to-execution join differs")
                    if selected[0] == selected[1]:
                        selected_losses[arm, method] = selected[0]
                    if complete:
                        regret = selected[0] - oracle[0]
                        if regret < 0 or regret != comparison["regret_s"]:
                            raise ValueError("independent regret differs or is negative")
                        components[arm, method] = regret
                    for deadline, record in comparison["deadline"].items():
                        horizon_d = int(deadline)
                        individual = [None if real is None or real["status"] == "invalid"
                                      else real["status"] == "valid" and real["request_to_arrival_s"] <= horizon_d for _, _, real in picked]
                        success = False if False in individual else None if None in individual else True
                        if success != record["actual_request"]:
                            raise ValueError("independent deadline classification differs")
                        count["deadlines"] += 1
                    count["policy_choices"] += 1
            if not structural:
                continue
            paired = arms["paired"]
            core_keys = {(a, m) for a in ("R", "U") for m in METHODS[:4]}

            def difference(table):
                return sum(table[a, m] * (1 if (a == "U") == m.startswith("H") else -1) for a, m in sorted(core_keys)) / 2

            if core_keys <= selected_losses.keys():
                known_selected += 1
                if not math.isclose(difference(selected_losses), paired["selected_loss_s"], abs_tol=1e-9):
                    raise ValueError("independent selected-loss cancellation differs")
            if core_keys <= components.keys():
                point = difference(components)
                if not math.isclose(point, paired["regret_s"], abs_tol=1e-9):
                    raise ValueError("independent case interaction differs")
                weight_by_draw[draw].append(point)
        planned = [row["id"] for row in plan["config"]["draws"]]
        values = {draw: mean(weight_by_draw[draw]) if weight_by_draw[draw] else None for draw in planned}
        expected = reported[setting]["primary_interval"]
        if values != expected["draw_values_s"] or known_selected != reported[setting]["known_selected_cases"]:
            raise ValueError("independent draw means or selected coverage differ")
        if sum(len(v) for v in weight_by_draw.values()) != reported[setting]["complete_oracle_cases"]:
            raise ValueError("independent complete-case count differs")
        proper = list(v for v in values.values() if v is not None)
        n = len(proper)
        if n == len(planned) and n > 1:
            half = t.ppf(0.975, n-1) * stdev(proper) / math.sqrt(n)
            ci = (mean(proper)-half, mean(proper)+half)
            if any(abs(a-b)>1e-10 for a, b in zip(ci, expected["t95_s"], strict=True)):
                raise ValueError("independent t interval differs")
            rng = random.Random(expected["bootstrap_seed"])
            weights = {i: value for i, value in enumerate(proper)}
            boot = []
            for _ in range(expected["bootstrap_repetitions"]):
                indices = [int(rng.random()*n) for _ in range(n)]
                # Duplicates are deliberate cluster multiplicities.
                boot.append(mean(weights[i] for i in indices))
            boot.sort()
            selected = (boot[max(0, int(len(boot)*0.025)-1)], boot[int(len(boot)*0.975)-1])
            if any(abs(a-b)>1e-10 for a, b in zip(selected, expected["bootstrap95_s"], strict=True)):
                raise ValueError("independent multiplicity bootstrap differs")
        verified[setting] = {"draws": values, "checked": dict(count), "known_selected_cases": known_selected}
    return {"status": "INDEPENDENT_NUMERICAL_AGREEMENT", "settings": verified}
