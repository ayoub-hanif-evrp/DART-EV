#!/usr/bin/env python3
"""Reconstruct every issued factorial and sensitivity forecast from raw causal records."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from pathlib import Path

from stage5_1_p3_r1_review import frozen_window
from stage5_1_p5_archive import require, save
from stage5_1_p5_raw import bind_file, keyed, load

METHODS = ("H-A", "H-T", "C-A", "C-T", "F0")


def observed_cost(primitive, edge, fields, length, speed, limits):
    sources = []
    for aggregates, traversals in fields:
        if primitive == "A":
            rows = aggregates.get(edge, ())
            weight = sum(seconds for seconds, _ in rows)
            if weight >= limits["aggregate_min_vehicle_seconds_per_edge_window"]:
                sources.append((weight, sum(seconds*v for seconds, v in rows)))
        else:
            rows = traversals.get(edge, ())
            if len(rows) >= limits["traversal_min_complete_traversals_per_edge_window"]:
                sources.append((len(rows), sum(rows)))
    if not sources:
        return length/speed, 0, False, 0
    weight, total = (sum(group) for group in zip(*sources, strict=True))
    value = total/weight
    floor = Decimal(str(limits["aggregate_speed_floor_mps"]))
    return (length/max(value, floor) if primitive == "A" else value, len(sources), primitive == "A" and value < floor, weight)


def audit(root):
    base = root/"results/stage5_1"
    raw, training = (base/"raw"/name for name in ("p4-confirmatory-v1", "p2-design-v1/training"))
    index = load(base/"p4/full_archive_index.json")["members"]
    plan = load(bind_file(raw/"plan.json", "plan.json", index))
    prediction = load(bind_file(raw/"predictions.json", "predictions.json", index))
    issue = load(bind_file(raw/"predictions_issued.json", "predictions_issued.json", index))
    require(issue["sha256"] == index["predictions.json"]["sha256"], "forecast hash is not the issued one")
    cutoff, width = prediction["cutoff_s"], prediction["width_s"]
    require((cutoff, width) == (plan["config"]["cutoff_s"], plan["config"]["observation_window_s"]), "wrong information cutoff")
    history = []
    for explicit in plan["training"]:
        folder = explicit["run"]
        name = f"inputs/{folder.split('_')[0]}.rou.xml"
        for filename in ("edge_data.xml", "events.jsonl", "samples.json", "vehroute.xml", "run.sumocfg", "manifest.json"):
            bind_file(training/folder/filename, f"historical/{folder}/{filename}", index)
        generated = bind_file(training/name, "historical/"+name, index)
        manifest = load(training/folder/"manifest.json")
        require(index["historical/"+name]["sha256"] == explicit["demand_sha256"]
                and index[f"historical/{folder}/manifest.json"]["sha256"] == explicit["manifest_sha256"]
                and index[f"historical/{folder}/edge_data.xml"]["sha256"] == explicit["edge_data_sha256"]
                and manifest["effective_seed"] == explicit["effective_seed"] and explicit["cutoff_s"] == cutoff,
                "pinned historical no-probe record differs")
        history.append(frozen_window(training/folder, generated, cutoff, width))
    geometry = {e: (Decimal(str(g["length_m"])), Decimal(str(g["speed_mps"]))) for e, g in plan["edge_geometry"].items()}
    limits = plan["estimators"]

    def field(primitive, sources):
        return {edge: observed_cost(primitive, edge, sources, *geo, limits) for edge, geo in geometry.items()}

    historical = {"H-A": field("A", history), "H-T": field("T", history), "F0": field("A", ())}
    single = {"H-A": field("A", history[:1]), "H-T": field("T", history[:1])}
    sources = {(a["draw"], a["arm"]): a for a in prediction["input_audits"]}
    routes = keyed(plan["routes"], "key")
    forecasts = keyed(prediction["predictions"], "key")
    plan_ids = {j["run"] for j in plan["planned_core"]}
    require(forecasts.keys() == plan_ids, "issued forecast key set differs from locked core")
    errors, seen = Counter(), set()
    compared, differences = Counter(), []

    def check(key, field_name, expected, actual):
        compared[field_name] += 1
        discrepancy = abs(expected-actual)
        errors[field_name] = max(errors[field_name], discrepancy)
        if discrepancy > 1e-8:
            differences.append({"run": key, "field": field_name, "original": actual, "reconstructed": expected})

    for job in plan["planned_runs"]:
        if job["horizon_s"] != cutoff:
            continue
        folder = raw/"runs"/job["run"]
        trace = sources[job["draw"], job["arm"]]
        for name in ("events.jsonl", "edge_data.xml", "vehroute.xml", "samples.json"):
            key = f"runs/{job['run']}/{name}"
            bind_file(folder/name, key, index)
            if name in trace["causal_xml_sha256"]:
                require(index[key]["sha256"] == trace["causal_xml_sha256"][name], "wrong causal observation hash")
        demand = bind_file(raw/job["demand"], job["demand"], index)
        fresh = frozen_window(folder, demand, cutoff, width)
        fields = {**historical, "C-A": field("A", [fresh]), "C-T": field("T", [fresh])}
        for ident, route in routes.items():
            key = f"{job['draw']}_{job['arm']}_{ident}"
            row = forecasts[key]
            require(key not in seen and (row["path_hash"], row["site_id"], row["origin"]) == (route["path_hash"],route["site_id"],route["origin"]),
                    "forecast path, destination or origin identity mismatch")
            seen.add(key)
            edges = route["edges"]
            allowance = Decimal(str(route["common_internal_allowance_s"]))
            support = [e for e in edges if all(fields[m][e][1] for m in METHODS[:-1])]
            require(len(support) == row["all_core_supported_edges"], "wrong common edge support")
            check(key, "common_support_m", float(sum(geometry[e][0] for e in support)), row["all_core_supported_m"])
            for method in METHODS:
                table = fields[method]
                costs = [table[e] for e in edges]
                fallback = [e for e in edges if not table[e][1]]
                stated = row["support"][method]
                require(len(fallback) == stated["fallback_edges"] and sum(c[2] for c in costs) == stated["speed_floor_edges"]
                        and dict(Counter(str(c[1]) for c in costs)) == stated["source_draw_count_histogram"],
                        f"incorrect support counts: {key} {method}")
                check(key, "fallback_length_m", float(sum(geometry[e][0] for e in fallback)), stated["fallback_m"])
                check(key, "observed_weight", float(sum(c[3] for c in costs)), stated["observed_weight"])
                check(key, "factorial_cost_s", float(sum(c[0] for c in costs)+allowance), row["prediction_s"][method])
                prior = single.get(method, table)
                check(key, "single_history_cost_s", float(sum(prior[e][0] for e in edges)+allowance), row["sensitivities"]["historical_one_draw"][method])
                fallback_values = [historical["H-T"][e][0] if e in fallback and method != "F0" else table[e][0] for e in edges]
                check(key, "common_fallback_cost_s", float(sum(fallback_values)+allowance), row["sensitivities"]["common_H_T_fallback"][method])
                if row["corridor_prediction_s"] is not None:
                    elapsed = sum(table[e][0] for e in edges if e in plan["event_edges"])+Decimal(str(route["exposed_internal_allowance_s"]))
                    check(key, "corridor_cost_s", float(elapsed), row["corridor_prediction_s"][method])
        if len(seen) % 280 == 0:
            print(len(seen), "route forecasts independently reconstructed", flush=True)
    require(seen == plan_ids and len(sources) == len(seen)//len(routes), "forecast audit did not cover all sources and routes")
    out = base/"p5"
    save(out/"forecast_discrepancies.json", differences)
    save(out/"forecast_audit.json", {"status": "PASS" if not differences else "MATERIAL_REVIEW_REQUIRED",
         "issue_sha256": issue["sha256"], "routes": len(seen), "methods": list(METHODS), "fields_checked": dict(compared),
         "historical_sources": len(history), "current_sources": len(sources), "max_abs_differences": dict(errors),
         "tolerance": 1e-8, "discrepancies": len(differences)})
    require(not differences, "forecast discrepancies were preserved for review")


if __name__ == "__main__":
    audit(Path.cwd())
