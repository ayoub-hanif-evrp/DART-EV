"""Frozen secondary summaries on the same confirmatory route executions."""

from __future__ import annotations

import itertools
import math
from collections import Counter, defaultdict
from statistics import mean, median, quantiles

from .p3_r1_analysis import DEADLINES, METHODS
from .p4_analysis import ENVIRONMENTS, interval, summarize_cases

CONCENTRATION_ORIGIN = "1499539057"
APPROACHES = {"short": ("q09", "q11"), "long": ("q03", "q05")}


def describe(values):
    data = list(values)
    if not data:
        return {"n": 0}
    cuts = quantiles(data, n=20, method="inclusive") if len(data) >= 2 else data * 19
    return {"n": len(data), "mean": mean(data), "median": median(data), "min": min(data), "max": max(data),
            "p90": cuts[17], "p95": cuts[18]}


def result_sign(values):
    count = Counter("win" if value > 0 else "loss" if value < 0 else "tie" for value in values)
    return {name: count[name] for name in ("win", "tie", "loss")}


def baseline_comparisons(primary, draws, origins):
    result = {}
    pairs = [(base, current) for base in ("H-A", "H-T", "F0") for current in ("C-A", "C-T")]
    pairs += [("F0", hist) for hist in ("H-A", "H-T")]
    for arm in ENVIRONMENTS:
        for base, current in pairs:
            values = {}
            for (draw, origin), cell in primary.items():
                record = cell["arms"][arm]
                if record and record["complete_oracle"]:
                    values[draw, origin] = record["methods"][base]["regret_s"] - record["methods"][current]["regret_s"]
            by_origin = {o: describe(v for (d, origin), v in values.items() if origin == o) for o in origins}
            by_draw = {d: mean(v for (draw, o), v in values.items() if draw == d)
                       for d in draws if any(draw == d for draw, _ in values)}
            restricted = {d: mean(v for (draw, o), v in values.items() if draw == d and o != CONCENTRATION_ORIGIN)
                          for d in draws if any(draw == d and o != CONCENTRATION_ORIGIN for draw, o in values)}
            total = sum(values.values())
            contribution = sum(value for (d, o), value in values.items() if o == CONCENTRATION_ORIGIN)
            result[f"{arm}:{current}_vs_{base}"] = {"effect_s": interval(by_draw, draws), "case_effects": [
                {"draw": d, "origin": o, "advantage_s": v} for (d, o), v in values.items()],
                "draw_wins_ties_losses": result_sign(by_draw.values()), "case_wins_ties_losses": result_sign(values.values()),
                "complete_cases": len(values), "planned_cases": len(primary), "by_origin": by_origin,
                "origin_1499539057_share_of_net_case_sum": contribution / total if total else None,
                "exclude_origin_1499539057_diagnostic_s": interval(restricted, draws)}
    return result


def rule_sensitivity(primary, alternative):
    changes = Counter()
    records = []
    for key, cell in primary.items():
        for arm in ENVIRONMENTS:
            a, b = cell["arms"][arm], alternative[key]["arms"][arm]
            if a is None or b is None:
                continue
            for method in METHODS:
                classic, lex = a["methods"][method], b["methods"][method]
                changes["decisions"] += 1
                changes["multiple_minimax_optima"] += classic["minimax_ties"] > 1
                changes["hash_pair_has_higher_minimum"] += classic["predicted_min_s"] > classic["best_tied_min_s"]
                changes["route_pair_changes"] += classic["routes"] != lex["routes"]
                changes["site_pair_changes"] += classic["sites"] != lex["sites"]
                differences = {str(d): [classic["deadline"][str(d)]["actual_request"], lex["deadline"][str(d)]["actual_request"]]
                               for d in DEADLINES}
                changes["known_request_deadline_changes"] += sum(a is not None and b is not None and a != b for a, b in differences.values())
                records.append({"draw": key[0], "origin": key[1], "arm": arm, "method": method,
                                "primary_routes": classic["routes"], "lexicographic_routes": lex["routes"],
                                "primary_sites": classic["sites"], "lexicographic_sites": lex["sites"],
                                "regret_lexicographic_minus_primary_s": lex["regret_s"] - classic["regret_s"]
                                if classic["regret_s"] is not None and lex["regret_s"] is not None else None,
                                "deadline_request": differences})
    return {"counts": dict(changes), "rows": records}


def prediction_metrics(rows, draws, origins):
    def metric(values):
        errors = list(values)
        if not errors:
            return {"n": 0}
        absolute = describe(abs(e) for e in errors)
        return {"n": len(errors), "mae_s": absolute["mean"], "median_ae_s": absolute["median"],
                "p90_ae_s": absolute["p90"], "p95_ae_s": absolute["p95"], "max_ae_s": absolute["max"],
                "rmse_s": math.sqrt(mean(e**2 for e in errors)), "bias_s": mean(errors),
                "under": sum(e < 0 for e in errors), "over": sum(e > 0 for e in errors), "ties": sum(e == 0 for e in errors)}

    summaries, draw_effects = {}, {}
    for arm in ENVIRONMENTS:
        for method in METHODS:
            by_cell = {}
            pooled, support = [], []
            ranks = Counter()
            for draw, origin in itertools.product(draws, origins):
                cell = rows[draw, origin, arm]
                other_arm = "U" if arm == "R" else "R"
                matched = {r["route"] for r in rows[draw, origin, other_arm] if r["status"] == "valid"}
                selected = [r for r in cell if r["status"] == "valid" and r["route"] in matched]
                errors = [r["prediction_s"][method] - r["actual"]["duration_s"] for r in selected]
                for a, b in itertools.combinations(selected, 2):
                    pred = a["prediction_s"][method] - b["prediction_s"][method]
                    obs = a["actual"]["duration_s"] - b["actual"]["duration_s"]
                    ranks["strict_reversed" if pred*obs < 0 else "tied_either" if pred*obs == 0 else "concordant"] += 1
                pooled.extend(errors)
                support.extend(r["support"][method] for r in cell)
                by_cell[f"{draw}:{origin}"] = {"planned": len(cell), **metric(errors)}
            for name in ("mae_s", "bias_s", "rmse_s", "median_ae_s", "p90_ae_s", "p95_ae_s"):
                weights = {d: [by_cell[f"{d}:{o}"][name] for o in origins if by_cell[f"{d}:{o}"]["n"]] for d in draws}
                draw_effects[arm, method, name] = {d: mean(v) for d, v in weights.items() if v}
            summaries[f"{arm}:{method}"] = {"equal_origin_and_draw_metrics": {
                name: mean(values.values()) if values else None for (a, m, name), values in draw_effects.items() if a == arm and m == method},
                "pooled_descriptive": metric(pooled), "rank_counts": dict(ranks), "per_cell": by_cell,
                "fallback_m": sum(r["fallback_m"] for r in support), "floor_route_edge_instances": sum(r["speed_floor_edges"] for r in support),
                "planned_external_m": sum(r["static"]["external_distance_m"] for (d, o, a), cell in rows.items() if a == arm for r in cell),
                "common_support_m": sum(r["all_core_supported_m"] for (d, o, a), cell in rows.items() if a == arm for r in cell)}
    interactions = {}
    for draw in draws:
        keys = [(a, m, "mae_s") for a in ENVIRONMENTS for m in METHODS[:4]]
        if all(draw in draw_effects[key] for key in keys):
            value = lambda a, m: draw_effects[a, m, "mae_s"][draw]
            interactions[draw] = mean(value("U", "H-"+p)-value("U", "C-"+p)-value("R", "H-"+p)+value("R", "C-"+p) for p in ("A", "T"))
    return {"factorial": summaries, "mae_interaction_s": interval(interactions, draws)}


def deadline_curves(panel):
    table = defaultdict(Counter)
    for cell in panel.values():
        for arm, result in cell["arms"].items():
            if result is None:
                continue
            for method, choice in result["methods"].items():
                for clock, status in choice["deadline"].items():
                    totals = table[f"{arm}:{method}:{clock}"]
                    totals["feasible"] += 1
                    for field in ("actual_request", "actual_in_motion"):
                        key = "unknown" if status[field] is None else "success" if status[field] else "failure"
                        totals[f"{field}:{key}"] += 1
                    actual = status["actual_in_motion"]
                    if actual is not None:
                        totals[f"motion_confusion:{int(status['prediction_in_motion'])}:{int(actual)}"] += 1
    return {key: dict(totals) for key, totals in table.items()}


def corridor_access(rows, draws):
    lookup = {(r["draw"], r["arm"], r["route"]): r for cell in rows.values() for r in cell}
    groups = {}
    for approach, routes in APPROACHES.items():
        measured = []
        for draw, route in itertools.product(draws, routes):
            pair = {}
            for arm in ENVIRONMENTS:
                row = lookup.get((draw, arm, route))
                if not row or row["status"] != "valid" or not row["metadata"]:
                    continue
                sections = row["metadata"]["physical_corridor_segments"]
                if not sections or any(s["duration_s"] is None or s["entry_s"] is None for s in sections):
                    continue
                elapsed = sum(s["duration_s"] for s in sections)
                pair[arm] = {"sections": sections, "duration_s": elapsed,
                             "information_age_at_entry_s": min(s["entry_s"] for s in sections) - 1440,
                             "corridor_predictions_s": row["corridor_prediction_s"],
                             "corridor_errors_s": {m: row["corridor_prediction_s"][m]-elapsed for m in METHODS},
                             "route_errors_s": {m: row["prediction_s"][m]-row["actual"]["duration_s"] for m in METHODS}}
            if len(pair) == 2:
                measured.append({"draw": draw, "route": route, "arms": pair, "experienced_U_minus_R_s": pair["U"]["duration_s"]-pair["R"]["duration_s"],
                                 "forecast_U_minus_R_s": {m: pair["U"]["corridor_predictions_s"][m]-pair["R"]["corridor_predictions_s"][m] for m in METHODS}})
        effects = {draw: mean(r["experienced_U_minus_R_s"] for r in measured if r["draw"] == draw)
                   for draw in draws if any(r["draw"] == draw for r in measured)}
        groups[approach] = {"planned_paired_routes": len(draws)*len(routes), "observed_pairs": len(measured), "rows": measured,
                            "experienced_interaction_s": interval(effects, draws), "draw_signs": result_sign(effects.values())}
    return groups


def geometry_comparison(rows):
    cells = {}
    for arm in ENVIRONMENTS:
        valid = [r for (d, o, a), routes in rows.items() if a == arm for r in routes if r["status"] == "valid" and r["metadata"]]
        cells[arm] = {"measured_routes": len(valid),
                      "planned_internal_s": describe(r["static"]["common_internal_allowance_s"] for r in valid),
                      "actual_internal_s": describe(r["metadata"]["internal_dwell_s"] for r in valid if r["metadata"]["internal_dwell_s"] is not None),
                      "planned_full_minus_realized_m": describe(r["static"]["external_distance_m"]+r["static"]["included_internal_distance_m"]
                                                               -r["actual"]["route_length_m"] for r in valid),
                      "external_only_clock_mae_s": {m: describe(abs(r["prediction_s"][m]-r["static"]["common_internal_allowance_s"]
                          -(r["actual"]["duration_s"]-r["metadata"]["internal_dwell_s"])) for r in valid
                          if r["metadata"]["internal_dwell_s"] is not None) for m in METHODS},
                      "energy_feasible_on_measured_routes": {str(soc): {
                        "external_only": sum(r["static"]["external_only_critical_soc"] <= soc for r in valid),
                        "planned_connectors": sum(r["static"]["primary_critical_soc"] <= soc for r in valid),
                        "realized_distance_surrogate": sum(0.05+(0.117249*r["actual"]["route_length_m"]/1000)/26.8 <= soc for r in valid),
                      } for soc in (0.08,0.10,0.15,0.30)}}
    return cells


def secondary(draws, origins, rows, panels):
    primary = panels["primary"]
    origin_detail = []
    for (draw, origin, arm), route_rows in rows.items():
        if origin != CONCENTRATION_ORIGIN:
            continue
        case = primary[draw, origin]["arms"][arm]
        ranks = {m: {r["route"]: n for n, r in enumerate(sorted(route_rows, key=lambda x: (x["prediction_s"][m], x["site_id"], x["path_hash"])), 1)}
                 for m in METHODS}
        valid = sorted((r for r in route_rows if r["status"] == "valid"), key=lambda x: (x["actual"]["duration_s"], x["site_id"], x["path_hash"]))
        physical = {r["route"]: n for n, r in enumerate(valid, 1)}
        for r in route_rows:
            origin_detail.append({"draw": draw, "arm": arm, "route": r["route"], "site": r["site_id"],
                                  "prediction_s": r["prediction_s"], "support": r["support"], "common_support_m": r["all_core_supported_m"],
                                  "rank_by_method": {m: ranks[m][r["route"]] for m in METHODS}, "experienced_rank": physical.get(r["route"]),
                                  "selected_by": [m for m, v in case["methods"].items() if r["route"] in v["routes"]] if case else [],
                                  "planned_connector_s": r["static"]["common_internal_allowance_s"],
                                  "actual_internal_s": r["metadata"]["internal_dwell_s"] if r["metadata"] else None,
                                  "experienced_request_s": r["actual"].get("request_to_arrival_s") if r["actual"] else None,
                                  "experienced_motion_s": r["actual"].get("duration_s") if r["actual"] else None})
    exposure = {r["origin"]: r["static"]["exposure"] for cell in rows.values() for r in cell}
    return {"regret_comparisons": baseline_comparisons(primary, draws, origins),
            "origin_rank_diagnostics": origin_detail, "lexicographic": rule_sensitivity(primary, panels["lexicographic"]),
            "same_route_errors": prediction_metrics(rows, draws, origins), "corridor_exposure": corridor_access(rows, draws),
            "geometry_and_energy": geometry_comparison(rows),
            "deadline_curves": {name: deadline_curves(panel) for name, panel in panels.items()},
            "leave_one_origin_out": {origin: summarize_cases({k: v for k, v in primary.items() if k[1] != origin}, draws,
                                        [o for o in origins if o != origin], 0.90)["primary_interval"]["mean_s"] for origin in origins},
            "exposure_strata": {group: summarize_cases({k: v for k, v in primary.items() if exposure[k[1]] == group},
                                    draws, [o for o in origins if exposure[o] == group], 0.90) for group in set(exposure.values())}}
