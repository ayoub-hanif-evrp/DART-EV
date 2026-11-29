"""Separate Stage 8 choice, threshold, statistic and raw execution verification."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from itertools import combinations, pairwise
from math import fsum, inf, isclose, sqrt
from statistics import median

import numpy as np
from scipy.stats import t
from stage7_verify import (
    SCHEMES,
    battery,
    check_costs,
    historical_link,
    member,
    physical_snapshot,
    raw_events,
    reconstruct_view,
    same_view,
    tree,
)

from dart_ev.stage7.common import ROOT, read, require, save, sha
from dart_ev.stage8.inputs import OLD, OUT, canonical_sha
from dart_ev.stage8.seal import RAW, require_lock


def av(values):
    array = list(values)
    return fsum(array) / len(array)


def close(a, b, message="numerical disagreement"):
    require(isclose(a, b, abs_tol=1e-8, rel_tol=1e-12), f"{message}: {a} vs {b}")


def ident(row):
    return row["draw"], row["arm"], row["route"]


def audit_fit(fit, legacy):
    residuals = read(OUT / "oof_residuals.json")
    inherited = read(OLD / "training.json")
    labels = {
        ident(row): row["physical"]["peak_wh"]
        for row in inherited["labels"]
        if row["status"] == "valid"
    }
    require(
        len(labels) == len(residuals)
        and set(labels) == {ident(row) for row in residuals},
        "OOF identity differs",
    )
    donors = defaultdict(list)
    old_pairs = defaultdict(list)
    for row in residuals:
        close(row["E-HT"], labels[ident(row)] - row["forecast_wh"])
        close(row["E-D"], labels[ident(row)] - row["distance_wh"])
        donors[row["draw"]].append((row["request_time_residual_s"], row["E-HT"]))
    for donor, pair in zip(
        legacy["residual_draw_ids"]["H-TD/E-HT"],
        legacy["residuals"]["H-TD/E-HT"],
        strict=True,
    ):
        old_pairs[donor].append(tuple(pair))
    require(donors.keys() == old_pairs.keys(), "legacy OOF draws differ")
    for donor, pairs in donors.items():
        for actual, expected in zip(
            sorted(pairs), sorted(old_pairs[donor]), strict=True
        ):
            for a, b in zip(actual, expected, strict=True):
                close(a, b, "legacy OOF")
    for method in ("E-D", "E-HT"):
        per_route = defaultdict(lambda: defaultdict(list))
        distribution = []
        for row in residuals:
            per_route[row["route"]][row["draw"]].append(row[method])
            distribution.append((row[method], Fraction(1, len(donors[row["draw"]]))))
        distribution.sort()
        target = Fraction(len(donors), 2)
        cumulative = Fraction(0)
        for j, (number, weight) in enumerate(distribution):
            cumulative += weight
            if cumulative >= target:
                answer = (
                    (number + distribution[j + 1][0]) / 2
                    if cumulative == target
                    else number
                )
                break
        close(answer, fit[method]["global_wh"], "weighted median")
        require(
            fit[method]["routes"].keys() == per_route.keys(), "route donor set differs"
        )
        for name, by_draw in per_route.items():
            require(
                len(by_draw) == fit[method]["routes"][name]["n"], "donor count differs"
            )
            close(
                median([median(x) for x in by_draw.values()]),
                fit[method]["routes"][name]["median_wh"],
            )
    return len(residuals)


def observed(label, budget, horizon):
    if label is None:
        return ("abstained", False, False, (horizon, horizon), None)
    status = label["status"]
    if status == "censored":
        return (status, False, None, (horizon, horizon), None)
    if status != "valid":
        return (status, None, None, (0, horizon), None)
    physics = label["physical"]
    bad = physics["peak_wh"] > budget
    seconds = physics["request_to_arrival_s"]
    okay = not bad and seconds <= horizon
    return (
        status,
        okay,
        bad,
        (seconds, seconds) if okay else (horizon, horizon),
        seconds if okay else None,
    )


def choices(rows, labels, forecasts, geom, rules, fit, old, boot, vehicle, horizon):
    routes = {r["route"]: r for r in geom["routes"]}
    sources = {ident(row): row for row in forecasts}
    truth = {ident(row): row for row in labels}
    require(
        len(sources) == len(forecasts) == len(truth) == len(labels)
        and sources.keys() == truth.keys(),
        "audit join identity differs",
    )
    menu = defaultdict(list)
    for draw, arm, route in sorted(sources):
        menu[draw, arm, routes[route]["origin"]].append(route)
    uniqueness = {}
    for record in rows:
        d, a, o, s, p = (record[k] for k in ("draw", "arm", "origin", "soc", "policy"))
        name = d, a, o, s, p
        require(name not in uniqueness, "duplicate audit outcome key")
        uniqueness[name] = record
        pool = menu[d, a, o]
        budget = vehicle["capacity_wh"] * (s - vehicle["reserve_soc"])
        known = {route: observed(truth[d, a, route], budget, horizon) for route in pool}
        safe = sorted((v[4], route) for route, v in known.items() if v[1] is True)
        oracle = safe[0][1] if safe else None
        ranked = []
        if p == "oracle-known":
            first, second = oracle, None
        else:
            rule = rules[p]
            for route in pool:
                f = sources[d, a, route]
                if rule["family"] == "legacy":
                    traffic, energy, strategy = SCHEMES[p]
                    elapsed, estimate = f["times"][traffic], f["energy_wh"][energy]
                    historic = old["historical_route"]
                    if strategy == "empirical" and route in historic:
                        scenario = historic[route]
                    else:
                        residual = old["residuals"][traffic + "/" + energy]
                        tail = [item[1] for item in residual]
                        if strategy == "shuffle":
                            tail = boot.permutation(tail).tolist()
                            boot = np.random.default_rng(739105)
                        scenario = [
                            (elapsed + x, estimate + y)
                            for (x, _), y in zip(residual, tail, strict=True)
                        ]
                    failed = [e > budget for _, e in scenario]
                    qualifies = sum(failed) <= (0.10 + 1e-12) * len(failed)
                    score = round(
                        av(
                            horizon if fail else min(horizon, max(0, v[0]))
                            for fail, v in zip(failed, scenario, strict=True)
                        ),
                        10,
                    )
                else:
                    estimator = rule["energy"]
                    center = 0.0
                    if rule["adjustment"] != "raw":
                        fit_row = fit[estimator]
                        donor = fit_row["routes"].get(route, {"n": 0})
                        center = fit_row["global_wh"]
                        if rule["adjustment"] == "adaptive" and donor["n"] >= 3:
                            center = (
                                rule["k"] * center + donor["n"] * donor["median_wh"]
                            ) / (rule["k"] + donor["n"])
                    qualifies = (
                        max(0, center + f["energy_wh"][estimator]) + rule["margin_wh"]
                        <= budget
                    )
                    score = f["times"][rule["time"]]
                if qualifies:
                    ranked.append((score, route))
            route_order = [route for _, route in sorted(ranked)]
            first = route_order[0] if route_order else None
            second = next(
                (
                    r
                    for r in route_order[1:]
                    if routes[r]["site"] != routes[first]["site"]
                ),
                None,
            )
            require(
                record["eligible_routes"] == len(route_order),
                "eligible-route count differs",
            )
        expected = observed(truth[d, a, first] if first else None, budget, horizon)
        status, good, bad, bounds, time = expected
        require(
            (first, second, status, good, bad, list(bounds), time)
            == tuple(
                record[k]
                for k in (
                    "route",
                    "second",
                    "status",
                    "safe_arrival",
                    "reserve_violation",
                    "bounds",
                    "safe_time_s",
                )
            ),
            f"choice or physical outcome differs at {name}",
        )
        require(
            (
                record["oracle_route"],
                record["reachable"],
                record["complete"],
                record["known_sites"],
            )
            == (
                oracle,
                bool(safe),
                all(v[1] is not None for v in known.values()),
                len({routes[r]["site"] for _, r in safe}),
            ),
            "independent site or oracle reachability differs",
        )
        observed_second = observed(
            truth[d, a, second] if second else None, budget, horizon
        )[1]
        require(
            observed_second == record["second_safe"],
            "second choice safe status differs",
        )
        short = (
            max(0, truth[d, a, first]["physical"]["peak_wh"] - budget)
            if status == "valid"
            else None
        )
        require(short == record["shortfall_wh"], "reserve shortfall differs")
    total = len(menu) * (len(rules) + 1) * len({r["soc"] for r in rows})
    require(len(rows) == total, "decision panel is incomplete")
    return uniqueness


def assert_release(hold, geometry, labels):
    issue = read(OUT / "fresh_issue.json")
    begin = read(RAW / "started.json")
    seed = {row["draw"]: row["behavior_seed"] for row in hold["draws"]}
    require(
        begin["issue"] == issue
        and datetime.fromisoformat(hold["utc"])
        <= datetime.fromisoformat(issue["utc"])
        <= datetime.fromisoformat(begin["utc"]),
        "seal and simulator release chronology differs",
    )
    for name, expected in issue["files"].items():
        require(canonical_sha(OUT / name) == expected, "issued result hash differs")
    drafts = read(OUT / "fresh_forecasts.json")
    properties = {r["route"]: r for r in geometry["routes"]}
    controls = {row["draw"]: row for row in read(OUT / "fresh_controls.json")}
    selected = {min(seed), max(seed)}
    sample = {
        ident(r): r for r in labels if r["draw"] in selected or r["status"] != "valid"
    }
    valid = [r for r in labels if r["status"] == "valid"]
    ev = hold["simulator"]["vehicle"]
    budgets = [
        ev["capacity_wh"] * (s - ev["reserve_soc"])
        for s in hold["settings"]["soc_band"]
    ]
    subset = sorted(
        valid, key=lambda r: min(abs(r["physical"]["peak_wh"] - b) for b in budgets)
    )[:8]
    sample.update((ident(r), r) for r in subset)
    for row in labels:
        if row["status"] == "missing":
            require(row["attempts"] <= 3, "technical retries exceeded")
            continue
        require(
            datetime.fromisoformat(row["started_utc"])
            >= datetime.fromisoformat(begin["utc"]),
            "probe preceded outcome release",
        )
    bank = read(OLD / "history_bank.json")
    fitted = read(OLD / "fitted.json")
    cfg = hold["simulator"]
    tcut = cfg["experiment"]["cutoff_s"]
    for draw in selected:
        path = RAW / draw / "U2/stopped"
        m = read(path / "manifest.json")
        require(
            m["identity"] == controls[draw]["stopped"]
            and m["spec"]["seed"] == seed[draw]
            and m["spec"]["end"] == tcut,
            "stopped control identity differs",
        )
        raw, _ = reconstruct_view(
            path, m, geometry["geometry"], tcut, cfg["experiment"]["profile_bin_s"]
        )
        protected = read(path / "forecast-view.json")
        require(
            protected["horizon_s"] == tcut and same_view(raw, protected["current"]),
            "causal reconstruction differs",
        )
        info = next(r for r in hold["draws"] if r["draw"] == draw)
        donors = [row for row in bank if row["archetype"] == info["archetype"]]
        hist = {edge: historical_link(donors, edge) for edge in geometry["geometry"]}
        for f in drafts:
            if f["draw"] == draw:
                require(
                    f["view_sha256"] == sha(path / "forecast-view.json"),
                    "causal forecast view SHA differs",
                )
                check_costs(
                    f,
                    properties[f["route"]],
                    geometry["geometry"],
                    raw,
                    hist,
                    fitted,
                    cfg,
                )
    raw_count = 0
    for row in sample.values():
        path = ROOT / row["directory"]
        if row["status"] == "missing":
            require(
                len(list(path.glob("attempt-*"))) == row["attempts"],
                "missing-attempt ledger differs",
            )
            continue
        manifest = read(path / "manifest.json")
        require(
            manifest["identity"] == row["identity"]
            and manifest["spec"]["seed"] == seed[row["draw"]]
            and manifest["spec"]["edges"] == properties[row["route"]]["edges"]
            and all(
                sha(path / name) == value for name, value in manifest["files"].items()
            ),
            "raw probe identity differs",
        )
        control_path = path.parent / "full"
        ctl = read(control_path / "manifest.json")
        request = cfg["experiment"]["request_s"]
        field = f"state-{request}.xml.gz"
        require(
            ctl["identity"] == controls[row["draw"]]["full"]
            and physical_snapshot(tree(member(path, manifest, field)))
            == physical_snapshot(tree(member(control_path, ctl, field))),
            "raw request state differs",
        )
        events = raw_events(path, manifest)
        prefix = {
            k: [record for record in series if record[0] <= request]
            for k, series in events.items()
        }
        require(
            prefix == raw_events(control_path, ctl), "raw request event prefix differs"
        )
        if row["status"] in ("valid", "censored"):
            battery(path)
        else:
            require(
                any(
                    ident == "s7-probe"
                    for kind in ("teleport_start", "teleport_end")
                    for _, ident in events[kind]
                ),
                "invalid probe event evidence absent",
            )
        raw_count += 1
    return {
        "controls": len(selected),
        "forecasts": len(selected) * 24,
        "probes": raw_count,
    }


def area_audit(data, truth, geometry, settings, vehicle, horizon):
    lower, upper = settings["soc_range"]
    paths = {r["route"]: r for r in geometry["routes"]}
    menus = defaultdict(list)
    for row in truth:
        entry = paths[row["route"]]
        menus[row["draw"], row["arm"], entry["origin"]].append((entry["site"], row))
    integration = defaultdict(list)
    sealed = {}
    for row in data["thresholds"]:
        k = row["draw"], row["arm"], row["origin"]
        known, possible = defaultdict(list), defaultdict(list)
        for site, run in menus[k]:
            if (
                run["status"] == "valid"
                and run["physical"]["request_to_arrival_s"] <= horizon
            ):
                x = (
                    vehicle["reserve_soc"]
                    + run["physical"]["peak_wh"] / vehicle["capacity_wh"]
                )
                known[site].append(x)
                possible[site].append(x)
            if run["status"] in ("missing", "invalid"):
                possible[site].append(vehicle["reserve_soc"])
        n = row["sites"]
        answers = {}
        for name, sites in (("lo", known), ("hi", possible)):
            candidates = [
                max(item) for item in combinations([min(v) for v in sites.values()], n)
            ]
            threshold = min(candidates, default=inf)
            expect = row["threshold_hi" if name == "lo" else "threshold_lo"]
            require(
                (None if threshold == inf else threshold) == expect,
                "independent site order statistic differs",
            )
            cuts = sorted(
                {lower, upper, *[x for x in [threshold] if lower < x < upper]}
            )
            area = (
                100
                * sum(
                    right - left
                    for left, right in pairwise(cuts)
                    if (right + left) / 2 >= threshold
                )
                / (upper - lower)
            )
            close(area, row[f"area_{name}"], "site area")
            answers[name] = area
        integration[k[:2] + (n,)].append(answers)
        sealed[k + (n,)] = row
    require(
        len(sealed) == len(data["thresholds"]) == 2 * len(menus),
        "threshold membership differs",
    )
    for row in data["draw_areas"]:
        for arm in ("R", "U2"):
            for bound in ("lo", "hi"):
                close(
                    row[f"{arm}_{bound}"],
                    av(s[bound] for s in integration[row["draw"], arm, row["sites"]]),
                )
        close(row["diff_lo"], row["U2_lo"] - row["R_hi"])
        close(row["diff_hi"], row["U2_hi"] - row["R_lo"])
    for row in data["curves"]:
        for arm in ("R", "U2"):
            for tag, field in (("lo", "threshold_hi"), ("hi", "threshold_lo")):
                reach = [
                    r[field] is not None and r[field] <= row["soc"]
                    for r in data["thresholds"]
                    if r["sites"] == row["sites"] and r["arm"] == arm
                ]
                close(100 * av(reach), row[f"{arm}_{tag}"], "continuous CDF")
    checks = np.linspace(lower, upper, 20001, endpoint=False) + (upper - lower) / 40002
    for row in data["prediction_errors"]:
        actual, pred = row["actual_soc"], row["predicted_soc"]
        events = sorted(
            {lower, upper, *[v for v in (actual, pred) if lower < v < upper]}
        )
        counts = [0.0, 0.0]
        for a, b in pairwise(events):
            x = (a + b) / 2
            if pred <= x < actual:
                counts[0] += b - a
            if actual <= x < pred:
                counts[1] += b - a
        for val, field in zip(
            counts, ("false_feasible", "false_infeasible"), strict=True
        ):
            close(row[field], 100 * val / (upper - lower), "predictor area")
        require(
            abs(
                row["false_feasible"]
                - 100 * np.mean((checks >= pred) & (checks < actual))
            )
            < 0.011
            and abs(
                row["false_infeasible"]
                - 100 * np.mean((checks >= actual) & (checks < pred))
            )
            < 0.011,
            "dense grid differs",
        )
    return len(sealed), len(data["prediction_errors"])


def audit_stats(panel, rows, hold):
    band = hold["settings"]["soc_band"]
    selected = hold["chosen"]
    compact = {
        (r["draw"], r["origin"], r["soc"], r["policy"]): r
        for r in rows
        if r["soc"] in band and r["arm"] == "U2"
    }
    for method, result in panel["comparisons"].items():
        identity = [(d, o, s) for d, o, s, p in compact if p == selected]
        shares = defaultdict(lambda: defaultdict(list))
        for d, o, s in identity:
            baseline, candidate = (compact[d, o, s, p] for p in (method, selected))
            for field, stat, first, other in (
                ("safe_arrival", "dS", candidate, baseline),
                ("reserve_violation", "dV", baseline, candidate),
            ):
                bounds = (
                    int(first[field] is True) - int(other[field] is not False),
                    int(first[field] is not False) - int(other[field] is True),
                )
                for end, amount in zip(("lo", "hi"), bounds, strict=True):
                    shares[d][stat + "_" + end].append(
                        100 * amount if baseline["route"] != candidate["route"] else 0.0
                    )
        assert len(result["draws"]) == len(shares)
        for draw in result["draws"]:
            for key, vals in shares[draw["draw"]].items():
                close(av(vals), draw[key], "paired draw rates")
        for key in ("dS_lo", "dS_hi", "dV_lo", "dV_hi"):
            values = [av(shares[d][key]) for d in sorted(shares)]
            mu, n = av(values), len(values)
            se = sqrt(fsum((x - mu) ** 2 for x in values) / (n * (n - 1)))
            official = result[key]
            close(official["mean"], mu, "paired mean")
            close(
                official["lo"], mu - t.isf(0.025, n - 1) * se, "paired lower interval"
            )
            close(
                official["hi"], mu + t.isf(0.025, n - 1) * se, "paired upper interval"
            )
            close(
                official["one_sided_lo"],
                mu - t.isf(0.05, n - 1) * se,
                "paired one-sided interval",
            )
            r = np.random.default_rng(hold["settings"]["bootstrap_seed"])
            indices = r.integers(
                0, n, size=(hold["settings"]["bootstrap_repetitions"], n)
            )
            means = np.asarray(values)[indices].sum(axis=1) / n
            for observed, wanted in zip(
                np.quantile(means, [0.025, 0.975]), official["bootstrap"], strict=True
            ):
                close(observed, wanted, "whole-draw bootstrap")
    for r in panel["rates"]:
        actual = [
            v
            for v in rows
            if v["policy"] == r["method"] and v["arm"] == r["arm"] and v["soc"] in band
        ]
        require(
            (
                len(actual),
                sum(v["safe_arrival"] is True for v in actual),
                sum(v["reserve_violation"] is True for v in actual),
                sum(v["route"] is None for v in actual),
            )
            == (r["n"], r["safe"], r["violations"], r["abstentions"]),
            "policy totals differ",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compact-only", action="store_true")
    options = parser.parse_args()
    hold = require_lock()
    fit = read(OUT / "corrections.json")
    old = read(OLD / "fitted.json")
    geom = read(OLD / "geometry-panel-v1.json")
    vehicle, horizon = (
        hold["simulator"]["vehicle"],
        hold["simulator"]["experiment"]["loss_horizon_s"],
    )
    config = hold["settings"]
    gate = read(OUT / "development_gate.json")
    forecast_seed = np.random.default_rng(739105)
    counts = {"oof_rows": audit_fit(fit, old)}
    stages = [
        (
            "development",
            "validation_decisions.json",
            "validation_forecasts.json",
            "validation.json",
            OLD,
        ),
        ("retro", "retro_decisions.json", "predictions.json", "outcomes.json", OLD),
    ]
    if hold["go"]:
        stages.append(
            (
                "fresh",
                "fresh_decisions.json",
                "fresh_forecasts.json",
                "fresh_outcomes.json",
                OUT,
            )
        )
    estimates = read(OUT / "analysis.json")
    for phase, decisions, forecasts, labels, folder in stages:
        listed = read(folder / labels)
        if phase == "development":
            listed = listed["labels"]
        rows = read(OUT / decisions)
        rules = (
            hold["methods"]
            if phase != "development"
            else {n: gate["methods"][n] for n in gate["operating_points"]}
        )
        checked = choices(
            rows,
            listed,
            read(folder / forecasts),
            geom,
            rules,
            fit,
            old,
            forecast_seed,
            vehicle,
            horizon,
        )
        counts[f"{phase}_decisions"] = len(checked)
        if phase != "development":
            audit_stats(estimates[phase], rows, hold)
        if phase == "retro":
            counts["site_thresholds"], counts["threshold_errors"] = area_audit(
                read(OUT / "critical_soc.json"), listed, geom, config, vehicle, horizon
            )
        if phase == "fresh":
            seeds = {
                row[field]
                for row in hold["draws"]
                for field in ("demand_seed", "behavior_seed")
            }
            fresh_plan = {tuple(r) for r in hold["plan"]}
            require(
                len(seeds) == 2 * len(hold["draws"])
                and not seeds.intersection(hold["verified_prior_seed_values"])
                and fresh_plan == {ident(r) for r in listed},
                "fresh seed or planned outcome membership differs",
            )
            issued = read(OUT / "fresh_choices.json")
            require(
                len(issued)
                == len(checked) - sum(key[-1] == "oracle-known" for key in checked),
                "preissue decision count differs",
            )
            for proposed in issued:
                key = tuple(
                    proposed[k] for k in ("draw", "arm", "origin", "soc", "policy")
                )
                require(
                    all(
                        checked[key][n] == proposed[n]
                        for n in ("route", "second", "eligible_routes")
                    ),
                    "selected route differed from causal issuance",
                )
            if not options.compact_only:
                counts["raw"] = assert_release(hold, geom, listed)
    result = {"status": "PASS", "lock_id": hold["lock_id"], **counts}
    save(OUT / ("audit-compact.json" if options.compact_only else "audit.json"), result)
    print(result, flush=True)


if __name__ == "__main__":
    main()
