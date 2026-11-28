"""Factorial route predictions and bounded decisions for the sealed P3-R1 panel."""

from __future__ import annotations

import itertools
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, quantiles, stdev

from scipy.stats import chi2, t

from .diagnostics import _frames, _read, background_metrics, cutoff_edge_hash
from .evidence import file_hash, fingerprint, write_json
from .outcomes import bounded_regret, join_roles
from .p3_r1_observations import costs, observe, probe_geometry
from .p3_selected_loss import loss_interval, selected_interaction, verify_complete_interaction
from .simulator import PROBE_ID

METHODS = ("H-A", "H-T", "C-A", "C-T", "F0")
DEADLINES = (300, 600, 900, 1200, 1800)


def predictions(raw, training, plan):
    cutoff = plan["config"]["cutoff_s"]
    geometry = plan["edge_geometry"]
    history = [observe(training / row["run"], training / "inputs" / f"{row['run'].split('_')[0]}.rou.xml", plan)
               for row in plan["training"]]
    historic = {key: costs(plan, history, key) for key in METHODS[:2]}
    historical_one = {key: costs(plan, history[:1], key) for key in METHODS[:2]}
    result, audits = [], []
    for item in plan["planned_runs"]:
        if item["horizon_s"] != cutoff:
            continue
        observed = observe(raw / "runs" / item["run"], raw / item["demand"], plan)
        fields = {**historic, **{key: costs(plan, [observed], key) for key in METHODS[2:4]}, "F0": costs(plan, [], "F0")}
        audits.append({"draw": item["draw"], "arm": item["arm"], **observed["record_counts"],
                       "rejections": observed["geometry_and_clock_rejections"],
                       "causal_xml_sha256": {name: file_hash(raw / "runs" / item["run"] / name)
                                             for name in ("edge_data.xml", "vehroute.xml", "events.jsonl")}})
        for route in plan["routes"]:
            edges = route["edges"]
            allowance = route["common_internal_allowance_s"]
            current = {key: [field[edge] for edge in edges] for key, field in fields.items()}
            support = {}
            for method, values in current.items():
                missed = [edge for edge, value in zip(edges, values, strict=True) if not value["source_draws"]]
                support[method] = {
                    "fallback_edges": len(missed), "fallback_m": math.fsum(geometry[e]["length_m"] for e in missed),
                    "fallback_free_flow_s": math.fsum(geometry[e]["length_m"] / geometry[e]["speed_mps"] for e in missed),
                    "speed_floor_edges": sum(row["speed_floor"] for row in values),
                    "source_draw_count_histogram": dict(Counter(row["source_draws"] for row in values)),
                    "observed_weight": math.fsum(row["support"] for row in values),
                    "cutoff_latency_s": plan["config"]["information_latency_s"] if method != "F0" else None,
                }
            common = [e for e in edges if all(fields[method][e]["source_draws"] for method in METHODS[:4])]
            all_methods = {key: math.fsum(row["cost_s"] for row in vals) + allowance for key, vals in current.items()}
            sensitivities = {"historical_one_draw": {**all_methods, **{
                key: math.fsum(field[e]["cost_s"] for e in edges) + allowance for key, field in historical_one.items()
            }}, "common_H_T_fallback": {**all_methods, **{
                key: math.fsum(fields[key][e]["cost_s"] if fields[key][e]["source_draws"]
                               else fields["H-T"][e]["cost_s"] for e in edges) + allowance for key in METHODS[:4]
            }}}
            result.append({"key": f"{item['draw']}_{item['arm']}_{route['key']}", "draw": item["draw"],
                           "arm": item["arm"], "route": route["key"], "origin": route["origin"],
                           "site_id": route["site_id"], "path_hash": route["path_hash"], "prediction_s": all_methods,
                           "support": support, "n_edges": len(edges), "all_core_supported_edges": len(common),
                           "all_core_supported_m": math.fsum(geometry[e]["length_m"] for e in common),
                           "corridor_prediction_s": {method: math.fsum(fields[method][e]["cost_s"] for e in edges
                                                            if e in plan["event_edges"]) + route["exposed_internal_allowance_s"]
                                                     for method in METHODS} if route["corridor_overlap_m"] > 0 else None,
                           "sensitivities": sensitivities})
    return {"cutoff_s": cutoff, "width_s": plan["config"]["observation_window_s"], "predictions": result,
            "input_audits": audits, "training_draws": [{"run": identity["run"], **obs["record_counts"],
                "rejections": obs["geometry_and_clock_rejections"]} for identity, obs in zip(plan["training"], history, strict=True)]}


def loss_bounds(outcome, horizon):
    if not outcome or outcome["status"] == "invalid":
        return 0.0, float(horizon)
    if outcome["status"] == "censored":
        return float(horizon), float(horizon)
    loss = min(outcome["request_to_arrival_s"], horizon)
    return loss, loss


def decision(rows, horizon, methods=METHODS):
    choices = [pair for pair in itertools.combinations(rows, 2) if pair[0]["site_id"] != pair[1]["site_id"]]
    if not choices:
        return None
    bounds = {row["execution_id"]: tuple(row["loss_s"]) for row in rows}
    identifiers = lambda pair: tuple(sorted((r["site_id"], r["path_hash"]) for r in pair))
    oracle_bounds = [min(loss_interval(list(pair), bounds, horizon)[side] for pair in choices) for side in (0, 1)]
    all_known = all(lo == hi for lo, hi in bounds.values())
    info = {"losses": bounds, "oracle_interval_s": oracle_bounds, "complete_oracle": all_known,
            "feasible_route_count": len(rows), "feasible_site_count": len({r["site_id"] for r in rows}),
            "choices": len(choices), "methods": {}}
    for method in methods:
        pair = sorted(min(choices, key=lambda pair: (max(r["prediction"][method] for r in pair), identifiers(pair))),
                      key=lambda r: (r["prediction"][method], r["site_id"], r["path_hash"]))
        pair_loss = loss_interval(pair, bounds, horizon)
        regret = pair_loss[0] - oracle_bounds[0] if all_known else None
        if all_known:
            check = bounded_regret([{**r, "prediction_s": r["prediction"][method], "restricted_loss_s": r["loss_s"][0]}
                                    for r in rows], 2)
            if min(regret, 0) < -1e-9 or abs(check["regret_s"] - regret) > 1e-9:
                raise ValueError("independent bounded oracle enumeration disagrees")
        info[method] = [{"execution_id": r["execution_id"], "path_hash": r["path_hash"], "site_id": r["site_id"]}
                        for r in pair]
        info["methods"][method] = {
            "predicted_pair_s": max(r["prediction"][method] for r in pair), "selected_pair": info[method],
            "selection_uses_bypass": any(r["bypasses_corridor"] for r in pair),
            "selection_uses_geometry_alternative": any(r["kind"] == "geometry_alternative" for r in pair),
            "selected_interval_s": pair_loss, "regret_s": regret,
            "regret_interval_s": [max(0, pair_loss[0] - oracle_bounds[1]), max(0, pair_loss[1] - oracle_bounds[0])],
            "deadlines": {str(d): {
                "success": all(r["outcome_status"] == "valid" and r["loss_s"][0] <= d for r in pair),
                "known": any(r["outcome_status"] == "censored" or r["loss_s"][0] > d for r in pair)
                or all(r["outcome_status"] in ("valid", "censored") for r in pair),
            } for d in DEADLINES},
        }
    return info


def contrast(pair, horizon):
    bounds = selected_interaction(pair, horizon)
    complete = all(env["complete_oracle"] for env in pair.values())
    point_known = all(env["methods"][m]["selected_interval_s"][0] == env["methods"][m]["selected_interval_s"][1]
                      for env in pair.values() for m in METHODS[:4])
    result = {"interval_s": bounds, "point_selected_s": bounds[0] if point_known else None,
              "complete_oracle": complete, "regret_interaction_s": None}
    if complete:
        terms = {f"{primitive}-{env}": pair[env]["methods"][f"H-{primitive}"]["regret_s"]
                 - pair[env]["methods"][f"C-{primitive}"]["regret_s"]
                 for primitive in ("A", "T") for env in ("R", "U")}
        delta = mean(terms[f"{p}-U"] - terms[f"{p}-R"] for p in ("A", "T"))
        result.update({"regret_interaction_s": delta, "environment_freshness_s": terms,
                       "independent_selected_loss_s": verify_complete_interaction(pair, delta, horizon)})
    return result


def mean_or_none(values):
    data = [value for value in values if value is not None]
    return mean(data) if data else None


def summary_by_group(paired, key, env):
    rows = [row for row in paired if row[key] and (env is None or row["exposure"] == env)]
    by_draw = defaultdict(list)
    for row in rows:
        by_draw[row["draw"]].append(row[key])
    draws = {draw: {"planned_feasible": len(records), "known_selected": sum(x["point_selected_s"] is not None for x in records),
                    "complete_oracle": sum(x["complete_oracle"] for x in records),
                    "delta_s": mean_or_none(x["regret_interaction_s"] for x in records),
                    "selected_choice_s": mean_or_none(x["point_selected_s"] for x in records),
                    "all_feasible_bounds_s": [mean(x["interval_s"][side] for x in records) for side in (0, 1)]}
             for draw, records in by_draw.items()}
    return {"draws": draws, "planned_feasible": len(rows), "complete_oracle": sum(x["complete_oracle"] for x in draws.values()),
            "known_selected": sum(x["known_selected"] for x in draws.values()),
            "mean_s": mean_or_none(row["delta_s"] for row in draws.values()),
            "mean_selected_choice_s": mean_or_none(row["selected_choice_s"] for row in draws.values()),
            "bounds_s": [mean_or_none(r["all_feasible_bounds_s"][side] for r in draws.values()) for side in (0, 1)]}


def precision(primary, coverage_ok, run_budget):
    values = [row["delta_s"] for row in primary["draws"].values() if row["delta_s"] is not None]
    sd = stdev(values) if len(values) == 3 else None
    upper = sd * math.sqrt(2 / chi2.ppf(0.10, 2)) if sd else None
    half = t.ppf(0.975, 2) * sd / math.sqrt(3) if sd else None
    bounds = [mean(values) - half, mean(values) + half] if half is not None else None
    bootstrap = None
    if sd:
        rng = random.Random(524001)
        empirical = sorted(mean(rng.choices(values, k=3)) for _ in range(10_000))
        bootstrap = [empirical[249], empirical[9749]]
    allocations = []
    for n in (10, 12, 16, 20):
        factor = t.ppf(0.975, n - 1) / math.sqrt(n)
        routes = n * 56
        time = (routes * run_budget["core"]["mean_runtime_s"] + 4*n * run_budget["controls"]["mean_runtime_s"]) / 14400
        storage = (routes * run_budget["core"]["mean_raw_bytes"] + 4*n * run_budget["controls"]["mean_raw_bytes"]) / 1e9
        allocations.append({"draws": n, "core": routes, "controls": 4*n, "half_width_factor": factor,
                            "at_pilot_sd_s": factor * sd if sd is not None else None,
                            "at_upper_sd_s": factor * upper if upper is not None else None,
                            "design_grid_s": {str(s): factor * s for s in (30, 60, 90, 120)},
                            "projected_worker_hours_wall": time, "projected_raw_gb": storage,
                            "inside_provisional_resource_envelope": time <= 8 and storage <= 55})
    feasible = [x for x in allocations if x["inside_provisional_resource_envelope"]]
    return {"draw_sd_s": sd, "gaussian_upper_90pct_sd_s": upper, "small_sample_95pct_t_interval_s": bounds,
            "draw_bootstrap_95pct_percentile_s": bootstrap, "allocations": allocations,
            "recommended_provisional_draws": max((x["draws"] for x in feasible), default=None),
            "eligible_for_precision_lock": bool(values and sd and upper and coverage_ok and feasible
                and min(x["at_upper_sd_s"] for x in feasible) <= 60),
            "note": "Zero empirical SD and incomplete draws do not establish precision. Gaussian t and chi-square planning assumptions are unvalidated with three draws."}


def unaffected_events(frames, start, end):
    return [{key: item[key] if key == "t" else [vid for vid in item[key] if vid != PROBE_ID] for key in item}
            for item in frames if start < item["t"] <= end]


def mechanism(raw, plan, status, core):
    outcomes = []
    grouped = defaultdict(dict)
    for row in plan["planned_diagnostics"]:
        grouped[row["draw"], row["arm"], row["diagnostic_route"], row["variant"]][row["route"] is not None] = row
    t0, end = plan["config"]["decision_s"], plan["config"]["decision_s"] + plan["config"]["loss_horizon_s"]
    expectation = ["verified_control", "valid", "censored", "invalid"]
    for (draw, arm, route, variant), pair in grouped.items():
        r, p = [raw / "runs" / pair[key]["run"] for key in (False, True)]
        if any(status.get(path.name, {}).get("status") not in expectation for path in (r, p)):
            outcomes.append({"draw": draw, "arm": arm, "route": route, "variant": variant, "status": "incomplete"})
            continue
        base, probe = [_read(path, "samples.json") for path in (r, p)]
        frames = [_frames(path) for path in (r, p)]
        exact = (base["states"][str(t0)] == probe["states"][str(t0)] and frames[0][:t0] == frames[1][:t0]
                 and cutoff_edge_hash(r, 1440, 300) == cutoff_edge_hash(p, 1440, 300))
        if not exact:
            raise ValueError("diagnostic comparison lacks a common predecision state")
        local = [pulse["edges"] for view in (base, probe) for pulse in view["local_diagnostic_steps"]]
        nearby_ids = {vid for rows in local for ids, _, _ in rows.values() for vid in ids} - {PROBE_ID}
        seconds = [unaffected_events(f, t0, end) for f in frames]
        first, local_t, other_t, affected = None, None, None, set()
        for left, right in zip(*seconds, strict=True):
            ids = {vid for col in left.keys() - {"t"} for vid in set(left[col]) ^ set(right[col])}
            affected.update(ids)
            if ids:
                first = left["t"] if first is None else first
            if ids & nearby_ids and local_t is None:
                local_t = left["t"]
            if ids - nearby_ids and other_t is None:
                other_t = left["t"]
        (r_metrics, r_log), (p_metrics, p_log) = [background_metrics(path, t0, end) for path in (r, p)]
        shared = p_log.keys() & r_log.keys()
        local_diff, leader_observations, halt_delta = None, 0, []
        for a, b in zip(base["local_diagnostic_steps"], probe["local_diagnostic_steps"], strict=True):
            if b["probe_leader"] and b["probe_leader"][0]:
                leader_observations += 1
            different = False
            for edge in a["edges"]:
                a_ids, a_halt, _ = a["edges"][edge]
                b_ids, b_halt, _ = b["edges"][edge]
                different |= a_ids != [vid for vid in b_ids if vid != PROBE_ID]
                halt_delta.append(b_halt - a_halt)
            if different and local_diff is None:
                local_diff = a["t"]
        repeated = None
        if variant == "standard":
            core_run = f"{draw}_{arm}_{route}"
            record = core[core_run]["outcome"]
            duplicate = status[p.name]["outcome"]
            repeated = ({k: v for k, v in record.items() if k != "execution_id"}
                        == {k: v for k, v in duplicate.items() if k != "execution_id"}
                        and _frames(raw / "runs" / core_run) == frames[1])
        outcomes.append({"draw": draw, "arm": arm, "route": route, "variant": variant, "status": "matched",
                         "core_probe_repeat_exact": repeated, "first_background_event_difference_s": first,
                         "first_event_difference_for_near_route_witness_id_s": local_t,
                         "first_event_difference_for_other_ids_s": other_t, "early_near_route_occupancy_difference_s": local_diff,
                         "witnessed_changed_background_ids": sorted(affected), "leader_observation_steps": leader_observations,
                         "early_near_route_halting_vehicle_s_difference_including_probe": sum(halt_delta),
                         "control": r_metrics, "probe": p_metrics, "probe_physical_status": status[p.name]["status"],
                         "arrival_difference": p_metrics["arrivals"] - r_metrics["arrivals"],
                         "shared_complete_vehicles": len(shared),
                         "median_paired_duration_change_s": median(p_log[x] - r_log[x] for x in shared) if shared else None})
    return outcomes


def process_stats(records):
    wall = [obj["wall_s"] for obj in records.values() if "wall_s" in obj]
    sizes = [obj["raw_bytes"] for obj in records.values() if "raw_bytes" in obj]
    return {"accounting": dict(Counter(obj["status"] for obj in records.values())), "processes_with_manifests": len(wall),
            "mean_runtime_s": mean(wall) if wall else 0, "median_runtime_s": median(wall) if wall else None,
            "p90_runtime_s": quantiles(wall, n=10, method="inclusive")[-1] if len(wall) > 1 else None,
            "mean_raw_bytes": mean(sizes) if sizes else 0, "median_raw_bytes": median(sizes) if sizes else None,
            "p90_raw_bytes": quantiles(sizes, n=10, method="inclusive")[-1] if len(sizes) > 1 else None}


def ranking_and_geometry(cells, by_cell, plan):
    methods = defaultdict(list)
    items = {"choice_agreement_H_C": Counter(), "joint_known_choices": Counter(), "deadline_pair_counts": defaultdict(Counter)}
    for (draw, arm, origin), rows in by_cell.items():
        primary = cells[draw, origin]["soc30_primary", arm]
        if not primary:
            continue
        for primitive in ("A", "T"):
            old, new = ({r["execution_id"] for r in primary[f"{fresh}-{primitive}"]} for fresh in ("H", "C"))
            items["choice_agreement_H_C"][f"{arm}-{primitive}"] += old == new
            items["joint_known_choices"][f"{arm}-{primitive}"] += 1
        for method in METHODS:
            analysis = primary["methods"][method]
            selected_ids = {r["execution_id"] for r in analysis["selected_pair"]}
            valid = [r for r in rows if r["outcome_status"] == "valid"]
            predicted = sorted(valid, key=lambda r: (r["prediction_s"][method], r["site_id"], r["path_hash"]))
            experienced = sorted(valid, key=lambda r: (r["outcome"]["duration_s"], r["site_id"], r["path_hash"]))
            ordinal = {r["execution_id"]: i for i, r in enumerate(experienced)}
            ranks = [ordinal[r["execution_id"]] for r in predicted]
            methods[f"{arm}-{method}"].append({"origin": origin, "draw": draw, "regret_s": analysis["regret_s"],
                      "selected_sites": sorted(r["site_id"] for r in analysis["selected_pair"]),
                      "bypass": analysis["selection_uses_bypass"], "selected_routes": sorted(selected_ids),
                      "pairwise_route_rank_reversals": sum(a > b for a, b in itertools.combinations(ranks, 2)),
                      "valid_rank_pairs": len(ranks) * (len(ranks) - 1) // 2})
            for deadline, classification in analysis["deadlines"].items():
                counts = items["deadline_pair_counts"][f"{arm}-{method}-{deadline}"]
                counts["planned"] += 1
                counts["known"] += classification["known"]
                counts["success"] += classification["success"]
    all_routes = [r for rows in by_cell.values() for r in rows]
    geometry = {}
    for soc in (0.08, 0.10, 0.15, 0.30):
        witnessed = [r for r in all_routes if r["geometry_soc"]["realized"] is not None]
        geometry[str(soc)] = {"routes_with_valid_realized_geometry": len(witnessed),
                              "eligible_by_geometry": {key: sum(r["geometry_soc"][key] <= soc + 1e-9 for r in witnessed)
                                                       for key in ("primary", "external_only", "realized")}}
    return {**items, "method_cells": methods, "geometry_sensitivity_of_valid_records": geometry,
            "mean_actual_internal_s": mean_or_none(r["observed_exposure"]["internal_dwell_s"] for r in all_routes
                                                 if r["observed_exposure"] is not None),
            "mean_plan_minus_actual_distance_m": mean_or_none(r["planned_external_distance_m"] + r["planned_internal_distance_m"]
                - r["outcome"]["route_length_m"] for r in all_routes if r["outcome_status"] == "valid")}


def analyze(root: Path, raw: Path, output: Path, training: Path, plan):
    def load(directory, name):
        path = directory / f"{name}.json"
        return json.loads(path.read_bytes()) if path.exists() else {}

    revised = load(output, "manipulation_check")
    if revised.get("status") != "PASS_MANIPULATION":
        raise ValueError("no conditional probe analysis is authorized after a failed manipulation gate")
    cfg = plan["config"]
    t0, horizon = cfg["decision_s"], cfg["loss_horizon_s"]
    control, core, diag = (load(raw, f"{name}_execution_status") for name in ("control", "core", "diagnostic"))
    declared = {row["run"]: row for row in plan["planned_core"]}
    route_keys = {row["key"]: row for row in plan["routes"]}
    prediction_path = output / "factorial_predictions.json"
    forecast = json.loads(prediction_path.read_bytes())
    if file_hash(prediction_path) != load(raw, "predictions_issued_before_probes")["sha256"]:
        raise ValueError("pre-probe causal predictions changed after issuance")
    by_cell, baselines, physical, observed = defaultdict(list), {}, {}, []
    for forecast_row in forecast["predictions"]:
        name = forecast_row["key"]
        item = declared[name]
        route = route_keys[item["route"]]
        key = item["draw"], item["arm"]
        if key not in baselines:
            comparator = raw / "runs" / f"{item['draw']}_{item['arm']}_{cfg['continuing_end_s']}"
            baselines[key] = (_read(comparator, "samples.json")["states"][str(t0)], _frames(comparator)[:t0],
                              cutoff_edge_hash(comparator, cfg["cutoff_s"], cfg["observation_window_s"]))
        finished = core.get(name, {})
        original_outcome = finished.get("outcome")
        outcome = original_outcome
        evidence = {"process_status": finished.get("status", "not_run"), "predecision_match": None}
        if outcome is not None:
            directory = raw / "runs" / name
            samples = _read(directory, "samples.json")
            observed_state = (samples["states"][str(t0)], _frames(directory)[:t0],
                              cutoff_edge_hash(directory, cfg["cutoff_s"], cfg["observation_window_s"]))
            evidence["predecision_match"] = baselines[key] == observed_state
            evidence["predecision_sha256"] = fingerprint(observed_state)
            if not evidence["predecision_match"]:
                outcome = {**outcome, "status": "invalid", "reason": "unmatched_predecision_state"}
            if file_hash(directory / "manifest.json") != finished["manifest_sha256"]:
                raise ValueError("core manifest was changed since execution")
            geometry = probe_geometry(directory, route, outcome, plan)
        else:
            geometry = None
        execution_id = outcome["execution_id"] if outcome else "unexecuted:" + name
        row = {**forecast_row, "execution_id": execution_id, "kind": route["kind"], "exposure": route["exposure"],
               "bypasses_corridor": route["bypasses_corridor"],
               "loss_s": loss_bounds(outcome, horizon), "outcome_status": outcome["status"] if outcome else "missing",
               "outcome": outcome, "observed_exposure": geometry, "evidence": evidence, "geometry_soc": {
                   "primary": route["primary_critical_soc"], "external_only": route["external_only_critical_soc"],
                   "realized": plan["vehicle"]["reserve_soc"] + plan["vehicle"]["alpha_kwh_per_km"]
                   * outcome["route_length_m"] / (1000 * plan["vehicle"]["usable_capacity_kwh"])
                   if outcome and outcome["status"] == "valid" else None},
               "planned_external_distance_m": route["external_distance_m"],
               "planned_internal_distance_m": route["included_internal_distance_m"],
               "planned_connector_allowance_s": route["common_internal_allowance_s"]}
        by_cell[(*key, route["origin"])].append(row)
        physical[execution_id] = {"execution_id": execution_id, "path_hash": route["path_hash"],
                                  "status": row["outcome_status"], "run_key": name}
        if row["outcome_status"] == "valid":
            duration = outcome["duration_s"]
            row["errors_s"] = {m: forecast_row["prediction_s"][m] - duration for m in METHODS}
            row["errors_without_internal_s"] = {m: err - route["common_internal_allowance_s"] + geometry["internal_dwell_s"]
                                                for m, err in row["errors_s"].items()}
            if row["corridor_prediction_s"] is not None and geometry["physical_corridor_segments"]:
                seconds = math.fsum(x["duration_s"] for x in geometry["physical_corridor_segments"])
                row["corridor_errors_s"] = {m: predicted - seconds for m, predicted in row["corridor_prediction_s"].items()}
            observed.append(row)
    if len(physical) != len(declared) or len(declared) != 168:
        raise ValueError("physical identities or frozen probe accounting mismatch")
    settings = [(f"soc{int(soc * 100)}", soc, mode, "prediction_s") for soc in (0.30, 0.08, 0.10, 0.15)
                for mode in ("primary", "external_only")]
    settings += [("soc30", 0.30, "primary", key) for key in ("common_H_T_fallback", "historical_one_draw")]
    cells, roles = defaultdict(dict), []
    for setting, soc, mode, prediction_key in settings:
        description = f"{setting}_{mode}" if prediction_key == "prediction_s" else prediction_key
        for (draw, arm, origin), routes in by_cell.items():
            eligible = [{**row, "prediction": row["prediction_s"] if prediction_key == "prediction_s"
                         else row["sensitivities"][prediction_key]} for row in routes if row["geometry_soc"][mode] <= soc + 1e-9]
            cell = decision(eligible, horizon)
            if cell:
                for method in METHODS:
                    for role, choice in zip(("primary", "secondary"), cell[method], strict=True):
                        roles.append({**choice, "case_id": f"{description}:{draw}:{arm}:{origin}", "policy": method, "k": 2, "role": role})
            cells[(draw, origin)][description, arm] = cell
    join_roles(roles, list(physical.values()))
    primary_key = "soc30_primary"
    paired = []
    for (draw, origin), envs in cells.items():
        row = {"draw": draw, "origin": origin, "exposure": by_cell[draw, "R", origin][0]["exposure"]}
        for desc, arm in envs:
            if arm == "R":
                match = {a: envs[desc, a] for a in ("R", "U")}
                row[desc] = contrast(match, horizon) if all(match.values()) else None
        paired.append(row)
    primary = summary_by_group(paired, primary_key, None)
    groups = {group: summary_by_group(paired, primary_key, group) for group in ("exposed", "unexposed")}
    sensitivities = {desc: summary_by_group(paired, desc, None) for desc in paired[0] if desc not in ("draw", "origin", "exposure", primary_key)}
    coverage_by_arm = {a: sum(bool(envs[primary_key, a] and envs[primary_key, a]["complete_oracle"]) for envs in cells.values()) / 15
                       for a in ("R", "U")}
    cover = primary["complete_oracle"] >= 0.90 * 15 and min(coverage_by_arm.values()) >= 0.90
    errors, binned_errors = [], []
    for (draw, arm, origin), routes in by_cell.items():
        present = [r for r in routes if "errors_s" in r]
        errors.append({"draw": draw, "arm": arm, "origin": origin, "exposure": routes[0]["exposure"],
                       "valid": len(present), "planned": len(routes), "mae_s": {m: mean_or_none(abs(r["errors_s"][m]) for r in present) for m in METHODS}})
        for method in METHODS:
            for deadline in DEADLINES:
                binned_errors.append({"draw": draw, "arm": arm, "origin": origin, "method": method, "deadline_s": deadline,
                    "known_comparable_routes": len(present), "predicted_in_motion_success": sum(r["prediction_s"][method] <= deadline for r in present),
                    "actual_in_motion_success": sum(r["outcome"]["duration_s"] <= deadline for r in present),
                    "actual_request_success": sum(r["outcome"]["request_to_arrival_s"] <= deadline for r in present)})
    draw_mae = {}
    for draw in [item["id"] for item in cfg["draws"]]:
        # Require the same route to be physically valid in both R and U.
        ma = defaultdict(list)
        for key in route_keys:
            rp, up = (next(r for r in by_cell[draw, a, route_keys[key]["origin"]] if r["route"] == key) for a in ("R", "U"))
            if "errors_s" not in rp or "errors_s" not in up:
                continue
            for row in (rp, up):
                for m in METHODS:
                    ma[row["arm"], row["origin"], m].append(abs(row["errors_s"][m]))
        draw_mae[draw] = {a: {m: mean_or_none(mean(values) for (arm, _, method), values in ma.items() if arm == a and method == m)
                              for m in METHODS} for a in ("R", "U")}
    mae_interactions = {}
    for draw, arms in draw_mae.items():
        if all(arms[a][m] is not None for a in ("R", "U") for m in METHODS[:4]):
            mae_interactions[draw] = mean((arms["U"][f"H-{p}"] - arms["U"][f"C-{p}"])
                                         - (arms["R"][f"H-{p}"] - arms["R"][f"C-{p}"]) for p in ("A", "T"))
    # The control scheduler's per-run accounting adds raw storage to its execution metadata.
    run_budget = {"controls": process_stats(control), "core": process_stats(core), "diagnostics": process_stats(diag)}
    p = precision(primary, cover, run_budget)
    diagnostics = mechanism(raw, plan, diag, core)
    case_outputs = [{"draw": draw, "origin": origin,
                     "cases": {f"{desc}_{arm}": cell for (desc, arm), cell in envs.items()}} for (draw, origin), envs in cells.items()]
    output_groups = {
        "execution_outcomes.json": {"entries": [row for rows in by_cell.values() for row in rows], "role_assignments": roles},
        "paired_decisions.json": {"cases": case_outputs, "contrasts": paired},
        "mechanism_diagnostics.json": diagnostics,
        "deadline_curves.json": binned_errors,
        "choice_diversity_and_geometry.json": ranking_and_geometry(cells, by_cell, plan),
    }
    for name, value in output_groups.items():
        write_json(output / name, value)
    periods = [row for row in observed if row["observed_exposure"]["physical_corridor_segments"]]
    exposure_by_arm = {a: {"complete_exposed_probes": sum(row["arm"] == a for row in periods),
                          "entry_lag_s": [segment["decision_to_entry_s"] for row in periods if row["arm"] == a
                                          for segment in row["observed_exposure"]["physical_corridor_segments"]],
                          "experienced_corridor_s": [segment["duration_s"] for row in periods if row["arm"] == a
                                                     for segment in row["observed_exposure"]["physical_corridor_segments"]]}
                       for a in ("R", "U")}
    full_pairs = all(row["evidence"]["predecision_match"] is True for rows in by_cell.values() for row in rows)
    result = {"status": "P3_R1_ANALYZED_AWAITING_REVIEW" if cover and full_pairs else "P3_R1_LIMITED_EVIDENCE",
              "primary": primary, "exposure_groups": groups, "sensitivities": sensitivities,
              "primary_oracle_coverage_by_arm": coverage_by_arm, "primary_coverage_gate": cover,
              "all_predecision_pairs_match": full_pairs, "cases": len(paired),
              "implementation_preprobe_prediction_sha256": file_hash(prediction_path), "same_route_mae_by_draw": draw_mae,
              "same_route_mae_interactions_s": mae_interactions,
              "cell_errors": errors, "exposure_by_arm": exposure_by_arm, "diagnostic_complete": sum(x["status"] == "matched" for x in diagnostics),
              "budget": run_budget, "old_attempt_resources": load(root / "results/stage5_1/raw/p3-disruption-v1", "control_resource_use"),
              "new_attempt_resources": {name: load(raw, f"{name}_resource_use") for name in ("control", "core", "diagnostic")},
              "precision": p, "leave_one_origin_out": {origin: summary_by_group([x for x in paired if x["origin"] != origin], primary_key, None)["mean_s"]
                                                         for origin in {x["origin"] for x in paired}},
              "leave_one_draw_out": {draw: summary_by_group([x for x in paired if x["draw"] != draw], primary_key, None)["mean_s"]
                                      for draw in primary["draws"]}, "p4_status": "UNAUTHORIZED_NOT_RUN"}
    write_json(output / "pilot_summary.json", result)
    print(result["status"], primary["draws"], "recommended", p["recommended_provisional_draws"], flush=True)
