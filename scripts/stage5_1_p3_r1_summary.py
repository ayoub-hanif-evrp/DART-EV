#!/usr/bin/env python3
"""Derive review tables from the frozen P3-R1 result and simulator event ledgers."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean, median

from stage5_1_p3_review import save
from stage5_1_verify_raw import read

METHODS = ("H-A", "H-T", "C-A", "C-T", "F0")


def stats(values):
    series = [value for value in values if value is not None]
    return {"n": len(series), "median": median(series), "mean": mean(series), "min": min(series), "max": max(series)} if series else {"n": 0}


def all_background(directory, decision, horizon):
    fields = {"departed": set(), "arrived": set(), "teleport_start": set()}
    with (directory / "events.jsonl").open(encoding="utf-8") as stream:
        import json

        for line in stream:
            frame = json.loads(line)
            if decision < frame["t"] <= horizon:
                for field in fields:
                    fields[field].update(vid for vid in frame[field] if vid != "stage5_1_probe")
    return fields


def derive(raw, compact):
    plan = read(raw / "plan.json")
    forecasts = read(compact / "factorial_predictions.json")
    outputs = read(compact / "execution_outcomes.json")["entries"]
    decisions = read(compact / "paired_decisions.json")["cases"]
    groups = read(compact / "choice_diversity_and_geometry.json")
    t0, end = 1500, 3300
    row_data = {row["key"]: row for row in outputs}
    recorded = {row["draw"] + "_" + row["arm"]: all_background(raw / "runs" / row["run"], t0, end)
                for row in plan["planned_runs"] if row["horizon_s"] == 3960}
    background = []
    for item in plan["planned_core"]:
        row = row_data[item["run"]]
        if row["outcome"] is None:
            continue
        current = all_background(raw / "runs" / item["run"], t0, end)
        base = recorded[item["draw"] + "_" + item["arm"]]
        ds = {key: len(current[key]) - len(base[key]) for key in base}
        background.append({"execution": item["run"], "arm": item["arm"], "draw": item["draw"], "origin": row["origin"],
                           "with_exposure": row["observed_exposure"]["planned_exposure_m"] > 0,
                           "delta": ds, "arrival_percent_delta": 100 * ds["arrived"] / len(base["arrived"]),
                           "arrived_only_in_probe_run": len(current["arrived"] - base["arrived"]),
                           "arrived_only_in_control": len(base["arrived"] - current["arrived"])})
    geometry = {}
    for row in outputs:
        if row["outcome_status"] != "valid":
            continue
        geometry.setdefault(row["arm"], []).append(row)
    exposure = [row for row in outputs if row.get("corridor_errors_s")
                and row["observed_exposure"]["planned_exposure_m"] >= 400]
    minimal_overlap = [row for row in outputs if row.get("corridor_errors_s")
                       and row["observed_exposure"]["planned_exposure_m"] < 400]
    exposure_pairs = []
    by_pair = defaultdict(dict)
    for row in exposure:
        by_pair[row["draw"], row["route"]][row["arm"]] = row
    for (draw, route), arms in by_pair.items():
        if not all(arm in arms for arm in ("R", "U")):
            continue
        r, u = (arms[arm] for arm in ("R", "U"))
        r_time, u_time = [sum(segment["duration_s"] for segment in row["observed_exposure"]["physical_corridor_segments"])
                          for row in (r, u)]
        exposure_pairs.append({"draw": draw, "route": route, "origin": u["origin"],
                               "experienced_corridor_U_minus_R_s": u_time - r_time,
                               "whole_route_U_minus_R_s": u["outcome"]["duration_s"] - r["outcome"]["duration_s"],
                               "predicted_corridor_U_minus_R_s": {
                                   m: u["corridor_prediction_s"][m] - r["corridor_prediction_s"][m] for m in METHODS}})
    rank_changes = defaultdict(Counter)
    cells = defaultdict(list)
    for r in outputs:
        cells[r["draw"], r["arm"], r["origin"]].append(r)
    for (_, arm, _), rows in cells.items():
        for left, right in combinations(rows, 2):
            for method in METHODS:
                a = left["prediction_s"][method] - right["prediction_s"][method]
                b = a - left["planned_connector_allowance_s"] + right["planned_connector_allowance_s"]
                rank_changes[f"{arm}-{method}"]["route_pairs"] += 1
                rank_changes[f"{arm}-{method}"]["strict_order_reversal_after_removing_allowance"] += a * b < 0
    methods = {}
    for arm in ("R", "U"):
        for method in METHODS:
            gm = groups["method_cells"][f"{arm}-{method}"]
            selected_sites = Counter(" | ".join(row["selected_sites"]) for row in gm)
            witnesses = [row for row in forecasts["predictions"] if row["arm"] == arm]
            valid = [row for rows in geometry.values() for row in rows if row["arm"] == arm]
            methods[f"{arm}-{method}"] = {
                "mean_regret_s": stats(row["regret_s"] for row in gm), "selected_site_pairs": dict(selected_sites),
                "selected_bypass_cases": sum(row["bypass"] for row in gm),
                "prediction_rank_reversals": sum(row["pairwise_route_rank_reversals"] for row in gm),
                "verified_route_rank_pairs": sum(row["valid_rank_pairs"] for row in gm),
                "route_external_length_fallback_share": (sum(x["support"][method]["fallback_m"] for x in witnesses)
                    / sum(row["planned_external_distance_m"] for row in outputs if row["arm"] == arm)),
                "speed_floor_route_edge_instances": sum(x["support"][method]["speed_floor_edges"] for x in witnesses),
                "mean_error_on_valid_routes_s": stats(row["errors_s"][method] for row in valid),
                "absolute_error_without_internal_s": stats(abs(row["errors_without_internal_s"][method]) for row in valid),
                "deadlines": {cutoff: groups["deadline_pair_counts"][f"{arm}-{method}-{cutoff}"] for cutoff in (300, 600, 900, 1200, 1800)},
            }
    return {
        "factorial_by_environment": methods,
        "entry_and_experienced_exposure": {arm: {
            "route_processes": sum(row["arm"] == arm for row in exposure),
            "seconds_from_decision_to_entry": stats(segment["decision_to_entry_s"] for row in exposure if row["arm"] == arm
                                                  for segment in row["observed_exposure"]["physical_corridor_segments"]),
            "seconds_from_latest_information_cutoff_to_entry": stats(segment["entry_s"] - 1440 for row in exposure if row["arm"] == arm
                                                                      for segment in row["observed_exposure"]["physical_corridor_segments"]),
            "corridor_error_s": {m: stats(row["corridor_errors_s"][m] for row in exposure if row["arm"] == arm) for m in METHODS},
            "halted_vehicle_count_on_traversal_edge": stats(seg["mean_halted_vehicle_count"] for row in exposure if row["arm"] == arm
                                                          for seg in row["observed_exposure"]["physical_corridor_segments"]),
            "cotraffic_vehicle_count_on_traversal_edge": stats(seg["mean_cotraffic_vehicle_count"] for row in exposure if row["arm"] == arm
                                                            for seg in row["observed_exposure"]["physical_corridor_segments"]),
        } for arm in ("R", "U")},
        "exposed_route_pairs": exposure_pairs,
        "minimal_overlap_completed_probes": len(minimal_overlap),
        "post_insertion_background": {"rows": background,
            "arrivals_delta_summary": stats(row["delta"]["arrived"] for row in background),
            "arrivals_percent_delta_summary": stats(row["arrival_percent_delta"] for row in background),
            "background_teleported_vehicle_delta_summary": stats(row["delta"]["teleport_start"] for row in background)},
        "structurally_undefined_two_site_cells": {case: sum(row["cases"][case] is None for row in decisions)
                                                   for case in decisions[0]["cases"]},
        "route_rank_reversals_due_to_connector_allowances": dict(rank_changes),
        "actual_geometry": {arm: {"actual_internal_s": stats(row["observed_exposure"]["internal_dwell_s"] for row in rows),
                                  "planned_internal_s": stats(row["planned_connector_allowance_s"] for row in rows),
                                  "planned_full_minus_actual_m": stats(row["planned_external_distance_m"] + row["planned_internal_distance_m"]
                                      - row["outcome"]["route_length_m"] for row in rows)} for arm, rows in geometry.items()},
    }


def verify_primary_decisions(compact):
    """Verify complete cases using the second-smallest per-site loss as oracle."""
    forecasts = {r["key"]: r for r in read(compact / "factorial_predictions.json")["predictions"]}
    observed = read(compact / "execution_outcomes.json")["entries"]
    cases = read(compact / "paired_decisions.json")["cases"]
    cells, by_draw = defaultdict(list), defaultdict(list)
    for row in observed:
        if row["geometry_soc"]["primary"] <= 0.30 + 1e-9:
            cells[row["draw"], row["origin"], row["arm"]].append(row)
    verified, n_choices = [], 0
    for case in cases:
        results, losses = {}, {}
        for arm in ("R", "U"):
            published = case["cases"][f"soc30_primary_{arm}"]
            if not (published and published["complete_oracle"]):
                break
            candidates = cells[case["draw"], case["origin"], arm]
            # Use verified request-to-arrival times here instead of decision outputs.
            actual = {r["key"]: min(1800, r["outcome"]["arrival_s"] - 1500) if r["outcome_status"] == "valid" else 1800
                      for r in candidates}
            by_site = defaultdict(list)
            for route in candidates:
                by_site[route["site_id"]].append(actual[route["key"]])
            oracle = sorted(min(values) for values in by_site.values())[1]
            if published["oracle_interval_s"] != [oracle, oracle]:
                raise ValueError("per-site oracle differs from published bounded oracle")
            for method in METHODS:
                def order(pair):
                    return (max(forecasts[r["key"]]["prediction_s"][method] for r in pair),
                            tuple(sorted((r["site_id"], r["path_hash"]) for r in pair)))

                selected = min((pair for pair in combinations(candidates, 2) if pair[0]["site_id"] != pair[1]["site_id"]), key=order)
                ids = {row["execution_id"] for row in published["methods"][method]["selected_pair"]}
                loss = max(actual[r["key"]] for r in selected)
                if {r["execution_id"] for r in selected} != ids or loss - oracle != published["methods"][method]["regret_s"]:
                    raise ValueError("independent selected pair or regret differs")
                results[arm, method], losses[arm, method] = loss - oracle, loss
                n_choices += 1
        if len(results) != 2 * len(METHODS):
            continue
        def interaction(values):
            return mean(values["U", "H-" + p] - values["U", "C-" + p] - values["R", "H-" + p]
                        + values["R", "C-" + p] for p in ("A", "T"))

        regret, selected = interaction(results), interaction(losses)
        if regret != selected:
            raise ValueError("independent selected-loss and regret interactions differ")
        by_draw[case["draw"]].append(regret)
        verified.append({"draw": case["draw"], "origin": case["origin"], "regret_interaction_s": regret,
                         "selected_loss_interaction_s": selected})
    draw_points = {draw: mean(values) for draw, values in by_draw.items()}
    summary = read(compact / "pilot_summary.json")
    if draw_points != {draw: row["delta_s"] for draw, row in summary["primary"]["draws"].items() if row["delta_s"] is not None}:
        raise ValueError("independent draw contrasts differ")
    return {"oracle_algorithm": "second-smallest of independently computed best restricted loss at each feasible site",
            "complete_cases": len(verified), "choices_verified": n_choices, "draw_interactions_s": draw_points,
            "maximum_case_regret_vs_selected_discrepancy_s": max((abs(r["regret_interaction_s"] - r["selected_loss_interaction_s"])
                                                                for r in verified), default=None), "cases": verified}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("results/stage5_1/raw/p3-r1-v1"))
    parser.add_argument("--compact", type=Path, default=Path("results/stage5_1/p3_r1"))
    opts = parser.parse_args()
    save(opts.compact / "scientific_review_tables.json", derive(opts.raw, opts.compact))
    save(opts.compact / "independent_decision_audit.json", verify_primary_decisions(opts.compact))
