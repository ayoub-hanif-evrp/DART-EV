"""Analysis, figures and writing-agent handoff for the reviewer follow-up."""

from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.flagship.reviewer_followup import (
    CAPACITY_WH,
    CFG,
    CHARGE_MARKS,
    MARGINS,
    OUT,
    RESERVE_WH,
    VALIDATION_ORIGINS,
    _read_json,
    _read_jsonl,
    _write_csv,
)

ROOT = Path(__file__).resolve().parents[3]


def _median(values):
    values = [v for v in values if v is not None]
    return None if not values else statistics.median(values)


def _mean(values):
    values = [v for v in values if v is not None]
    return None if not values else statistics.mean(values)


def _rmse(values):
    values = [v for v in values if v is not None]
    return None if not values else math.sqrt(statistics.mean(v * v for v in values))


def _quantile(values, q):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    pos = (len(values) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return values[lo]
    return values[lo] * (hi - pos) + values[hi] * (pos - lo)


def analyze_new_sumo():
    sealed = _read_json(CFG / "sumo_cases_sealed.json")
    screen = _read_json(OUT / "sumo_new_screen.json")["rows"]
    estimates = {row["case"]: row for row in _read_json(OUT / "sumo_new_estimates.json")["rows"]}
    bracket = _read_json(OUT / "sumo_new_bracket.json")["rows"]
    screen_by = {row["case"]: row for row in screen}
    bracket_by = defaultdict(dict)
    for row in bracket:
        side = "below" if str(row["id"]).endswith("-below") else "above"
        bracket_by[row["case"]][side] = row

    case_rows = []
    for case in sealed["cases"]:
        screen_row = screen_by.get(case["id"])
        estimate = estimates.get(case["id"], {})
        below = bracket_by[case["id"]].get("below")
        above = bracket_by[case["id"]].get("above")
        required = estimate.get("required_entry_wh")
        error = None if required is None or case.get("threshold_wh") is None else required - case["threshold_wh"]
        bracket_status = "not_estimated"
        if estimate.get("status") == "estimated":
            if below and above and below.get("status") == "valid" and above.get("status") == "valid":
                if below.get("observed_feasible") is False and above.get("observed_feasible") is True:
                    bracket_status = "confirmed_1wh"
                elif below.get("observed_feasible") is True:
                    bracket_status = "below_still_feasible"
                elif above.get("observed_feasible") is False:
                    bracket_status = "above_still_infeasible"
                else:
                    bracket_status = "unresolved"
            else:
                bracket_status = "incomplete_bracket"
        case_rows.append({
            "case": case["id"],
            "origin": case["origin"],
            "condition": case["condition"],
            "rank": case["rank"],
            "stratum": case.get("stratum"),
            "status": case["status"],
            "threshold_wh": case.get("threshold_wh"),
            "screen_charge_wh": None if not screen_row else screen_row.get("charge_wh"),
            "screen_status": None if not screen_row else screen_row.get("status"),
            "screen_minimum_wh": None if not screen_row else screen_row.get("minimum_wh"),
            "screen_elapsed_s": None if not screen_row else screen_row.get("simulated_arrival_s"),
            "screen_observed_feasible": None if not screen_row else screen_row.get("observed_feasible"),
            "screen_prefix_matched": None if not screen_row else screen_row.get("prefix_matched"),
            "required_entry_wh": required,
            "signed_error_wh": error,
            "bracket_status": bracket_status,
            "below_observed_feasible": None if not below else below.get("observed_feasible"),
            "above_observed_feasible": None if not above else above.get("observed_feasible"),
            "n_time_only": case.get("n_time_only"),
            "edges": None if not case.get("edges") else " ".join(case["edges"]),
        })

    estimated = [row for row in case_rows if row["signed_error_wh"] is not None]
    errors = [row["signed_error_wh"] for row in estimated]
    summary = {
        "label": "newly_measured",
        "n_cases": len(case_rows),
        "n_sealed": sum(1 for row in case_rows if row["status"] == "sealed"),
        "n_no_witness": sum(1 for row in case_rows if row["status"] == "no_witness"),
        "n_estimated": len(estimated),
        "mae_wh": None if not errors else statistics.mean(abs(v) for v in errors),
        "rmse_wh": _rmse(errors),
        "median_error_wh": _median(errors),
        "max_error_wh": None if not errors else max(errors),
        "min_error_wh": None if not errors else min(errors),
        "p90_error_wh": _quantile(errors, 0.90),
        "by_rank": {},
        "margins": [],
        "bracket_status": {},
    }
    for rank in (1, 2):
        subset = [row["signed_error_wh"] for row in estimated if row["rank"] == rank]
        summary["by_rank"][str(rank)] = {
            "n": len(subset),
            "mae_wh": None if not subset else statistics.mean(abs(v) for v in subset),
            "median_error_wh": _median(subset),
            "max_error_wh": None if not subset else max(subset),
        }
    for status in sorted({row["bracket_status"] for row in case_rows}):
        summary["bracket_status"][status] = sum(1 for row in case_rows if row["bracket_status"] == status)

    for margin in MARGINS:
        direct_false = 0
        direct_n = 0
        derived_false = 0
        derived_n = 0
        uncertain = 0
        for row in case_rows:
            if row["status"] != "sealed" or row["threshold_wh"] is None:
                continue
            charge = row["threshold_wh"] + margin
            if not (RESERVE_WH <= charge <= CAPACITY_WH):
                continue
            if margin == 50 and row["screen_observed_feasible"] is not None:
                direct_n += 1
                if row["screen_observed_feasible"] is False:
                    direct_false += 1
            if row["required_entry_wh"] is not None:
                derived_n += 1
                if charge + 1e-9 < row["required_entry_wh"]:
                    derived_false += 1
                if abs(charge - row["required_entry_wh"]) <= 1.0:
                    uncertain += 1
        summary["margins"].append({
            "margin_wh": margin,
            "direct_false_feasible": direct_false,
            "direct_n": direct_n,
            "derived_false_feasible": derived_false,
            "derived_n": derived_n,
            "near_boundary_n": uncertain,
        })

    write_lf_json(OUT / "sumo_new_summary.json", summary)
    _write_csv(OUT / "tables" / "sumo_new_cases.csv", case_rows, list(case_rows[0]))
    return summary, case_rows


def analyze_grids():
    rows = _read_jsonl(OUT / "grids" / "rows.jsonl")
    long_rows = _read_jsonl(OUT / "grids" / "new_origins_600s.jsonl")
    reproduction = _read_json(OUT / "grids" / "reproduction_5s.json")
    a_rows = [row for row in _read_jsonl(
        ROOT / "results/flagship/final_scientific_validation/experiment_a/rows.jsonl"
    ) if row.get("panel") == "block_positions"]

    def finite(record, rank):
        ranks = record.get("ranks") or []
        return len(ranks) >= rank

    availability = []
    for panel in ("primary", "new_stratified"):
        for step in (1, 2, 5):
            for condition in ("normal", "rush_hour"):
                subset = [row for row in rows if row.get("panel") == panel and row.get("step_s") == step
                          and row.get("condition") == condition]
                ok = [row for row in subset if row.get("status") == "ok"]
                availability.append({
                    "panel": panel,
                    "step_s": step,
                    "condition": condition,
                    "n": len(subset),
                    "ok": len(ok),
                    "resource_limit": sum(1 for row in subset if row.get("status") == "resource_limit"),
                    "rank1": sum(1 for row in ok if finite(row, 1)),
                    "rank2": sum(1 for row in ok if finite(row, 2)),
                    "median_build_ms": _median(row.get("build_ms") for row in ok),
                    "median_states": _median(row.get("states") for row in ok),
                    "median_arcs": _median(row.get("arcs") for row in ok),
                    "median_peak_rss_mib": _median(row.get("peak_rss_mib") for row in ok),
                    "peak_rss_comparable_across_resolutions": False,
                })

    index = {(row["panel"], row["origin"], row["condition"], row["step_s"]): row
             for row in rows if row.get("status") == "ok"}
    paired = []
    transitions = []
    for panel in ("primary", "new_stratified"):
        origins = sorted({row["origin"] for row in rows if row.get("panel") == panel})
        for origin in origins:
            for step in (1, 2, 5):
                normal = index.get((panel, origin, "normal", step))
                rush = index.get((panel, origin, "rush_hour", step))
                if not normal or not rush:
                    continue
                for rank in (1, 2):
                    n_ok = finite(normal, rank)
                    r_ok = finite(rush, rank)
                    delta = None
                    site_switch = None
                    if n_ok and r_ok:
                        delta = rush["ranks"][rank - 1]["threshold_wh"] - normal["ranks"][rank - 1]["threshold_wh"]
                        site_switch = rush["ranks"][rank - 1]["site"] != normal["ranks"][rank - 1]["site"]
                    paired.append({
                        "panel": panel, "origin": origin, "step_s": step, "rank": rank,
                        "normal_available": n_ok, "rush_available": r_ok,
                        "rush_minus_normal_wh": delta, "site_switch": site_switch,
                    })
            fine = index.get((panel, origin, "normal", 1))
            # transitions vs 1 s reference, both conditions
            for condition in ("normal", "rush_hour"):
                ref = index.get((panel, origin, condition, 1))
                for step in (2, 5):
                    other = index.get((panel, origin, condition, step))
                    if not ref or not other:
                        continue
                    for rank in (1, 2):
                        lost = finite(ref, rank) and not finite(other, rank)
                        gained = (not finite(ref, rank)) and finite(other, rank)
                        delta = None
                        site_switch = None
                        if finite(ref, rank) and finite(other, rank):
                            delta = other["ranks"][rank - 1]["threshold_wh"] - ref["ranks"][rank - 1]["threshold_wh"]
                            site_switch = other["ranks"][rank - 1]["site"] != ref["ranks"][rank - 1]["site"]
                        rec = {
                            "panel": panel, "origin": origin, "condition": condition,
                            "rank": rank, "coarse_step_s": step,
                            "lost": lost, "gained": gained,
                            "delta_wh": delta, "site_switch": site_switch,
                        }
                        if lost and ref.get("ranks"):
                            rec["finer_edges"] = ref["ranks"][rank - 1]["edges"]
                            rec["finer_arrival_pos_m"] = ref["ranks"][rank - 1]["arrival_pos_m"]
                            rec["finer_movements"] = max(0, len(ref["ranks"][rank - 1]["edges"]) - 1)
                        transitions.append(rec)

    decisions = []
    for step in (1, 2, 5):
        primary = [row for row in rows if row.get("panel") == "primary" and row.get("step_s") == step
                   and row.get("status") == "ok"]
        by = {(row["origin"], row["condition"]): row for row in primary}
        for mark in CHARGE_MARKS:
            weighted = {"normal": 0, "rush_hour": 0}
            equal = {"normal": 0, "rush_hour": 0}
            n_pos = 0
            for archived in a_rows:
                rec = by.get((archived["origin"], archived["condition"]))
                if rec is None:
                    continue
                n_pos += 1
                ok = bool(rec["ranks"]) and rec["ranks"][0]["threshold_wh"] <= mark
                if ok:
                    weighted[archived["condition"]] += 1
            for origin in VALIDATION_ORIGINS:
                for condition in ("normal", "rush_hour"):
                    rec = by.get((origin, condition))
                    if rec and rec["ranks"] and rec["ranks"][0]["threshold_wh"] <= mark:
                        equal[condition] += 1
            decisions.append({
                "step_s": step, "charge_wh": mark,
                "weighted_normal": weighted["normal"], "weighted_rush": weighted["rush_hour"],
                "weighted_n": 32,
                "equal_normal": equal["normal"], "equal_rush": equal["rush_hour"],
                "equal_n": 8,
            })

    long_rank2 = {
        "n": len(long_rows),
        "ok": sum(1 for row in long_rows if row.get("status") == "ok"),
        "rank2": sum(1 for row in long_rows if row.get("status") == "ok" and len(row.get("ranks") or []) >= 2),
        "rank1": sum(1 for row in long_rows if row.get("status") == "ok" and row.get("ranks")),
    }
    payload = {
        "label": "newly_measured",
        "reproduction_5s": {"matches": reproduction["matches"], "n": reproduction["n"]},
        "availability": availability,
        "long_horizon_new_origins": long_rank2,
        "paired_n": len(paired),
        "lost_ranks": sum(1 for row in transitions if row["lost"]),
        "gained_ranks": sum(1 for row in transitions if row["gained"]),
        "peak_rss_note": (
            "Grid rows record the process peak working set after sequential builds. "
            "Those values accumulate across builds in one process and are not comparable "
            "per-resolution memory measurements. Isolated workers were not used."
        ),
    }
    write_lf_json(OUT / "grids" / "summary.json", payload)
    _write_csv(OUT / "tables" / "grid_availability.csv", availability, list(availability[0]))
    _write_csv(OUT / "tables" / "grid_paired_rush_minus_normal.csv", paired, list(paired[0]) if paired else ["panel"])
    _write_csv(OUT / "tables" / "grid_transitions.csv", transitions, list(transitions[0]) if transitions else ["panel"])
    _write_csv(OUT / "tables" / "grid_decisions.csv", decisions, list(decisions[0]))
    return payload


def analyze_timing():
    demand = [row for row in _read_jsonl(OUT / "demand" / "rows.jsonl") if row.get("status") == "ok"]
    forward = [row for row in _read_jsonl(OUT / "forward" / "rows.jsonl") if row.get("status") == "ok"]

    def ratios(rows, methods, volumes, rival):
        out = []
        blocks = sorted({row["block_id"] for row in rows})
        for volume in volumes:
            block_rows = []
            repair_wins = 0
            values = []
            for block in blocks:
                med = {}
                for method in methods:
                    vals = [row["lifecycle_ms"] / 1000.0 for row in rows
                            if row["block_id"] == block and row["n_queried"] == volume and row["method"] == method]
                    med[method] = _median(vals)
                ratio = None if not med.get("index-topk") else med[rival] / med["index-topk"]
                if ratio is not None:
                    values.append(ratio)
                    if med["index-topk"] < med[rival]:
                        repair_wins += 1
                block_rows.append({"block": block, **{f"{m}_s": med.get(m) for m in methods}, "ratio": ratio})
            out.append({
                "n_queried": volume,
                "rival": rival,
                "median_ratio": _median(values),
                "min_ratio": None if not values else min(values),
                "max_ratio": None if not values else max(values),
                "repair_wins": repair_wins,
                "n_blocks": len(values),
                "blocks": block_rows,
            })
        return out

    demand_summary = {
        "label": "newly_measured",
        "timing_contract": "cold_ms includes graph construction, index or baseline initialization, and the initial query",
        "n_ok": len(demand),
        "maintained_over_repair": ratios(demand, ("index-topk", "demand-maintained", "selective-demand"),
                                         (1, 2, 4, 8, 16, 32), "demand-maintained"),
        "selective_over_repair": ratios(demand, ("index-topk", "demand-maintained", "selective-demand"),
                                        (1, 2, 4, 8, 16, 32), "selective-demand"),
    }
    forward_summary = {
        "label": "newly_measured",
        "timing_contract": "cold_ms includes graph construction, index or baseline initialization, and the initial query",
        "n_ok": len(forward),
        "optimized_over_repair": ratios(forward, ("index-topk", "demand-maintained", "forward-optimized"),
                                        (1, 4), "forward-optimized"),
        "maintained_over_repair": ratios(forward, ("index-topk", "demand-maintained", "forward-optimized"),
                                         (1, 4), "demand-maintained"),
    }
    write_lf_json(OUT / "demand" / "analysis.json", demand_summary)
    write_lf_json(OUT / "forward" / "analysis.json", forward_summary)
    ratio_rows = []
    for item in demand_summary["maintained_over_repair"]:
        for block in item["blocks"]:
            ratio_rows.append({
                "n_queried": item["n_queried"],
                "block": block["block"],
                "repair_s": block["index-topk_s"],
                "maintained_s": block["demand-maintained_s"],
                "selective_s": block["selective-demand_s"],
                "maintained_over_repair": None if not block["index-topk_s"] else block["demand-maintained_s"] / block["index-topk_s"],
                "selective_over_repair": None if not block["index-topk_s"] else block["selective-demand_s"] / block["index-topk_s"],
            })
    _write_csv(OUT / "tables" / "demand_ratios.csv", ratio_rows, list(ratio_rows[0]) if ratio_rows else ["n_queried"])
    return demand_summary, forward_summary


def make_figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    colors = {"rank1": "#0072B2", "rank2": "#D55E00", "normal": "#0072B2", "rush": "#D55E00",
              "b00": "#0072B2", "b01": "#E69F00", "b02": "#009E73", "b03": "#CC79A7"}

    cases = list(csv.DictReader((OUT / "tables" / "sumo_new_cases.csv").open(encoding="utf-8")))
    summary = _read_json(OUT / "sumo_new_summary.json")
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.2))
    for rank, marker in ((1, "o"), (2, "s")):
        ys = [float(row["signed_error_wh"]) for row in cases
              if row["signed_error_wh"] not in ("", "None") and int(row["rank"]) == rank]
        order = sorted(range(len(ys)), key=lambda i: ys[i])
        xs = [0.0] * len(ys)
        for pos, idx in enumerate(order):
            xs[idx] = rank + ((pos % 9) - 4) * 0.035
        axes[0].scatter(xs, ys, s=18, marker=marker, color=colors[f"rank{rank}"],
                        label=f"rank {rank}", zorder=3, alpha=0.85)
    axes[0].axhline(0.0, color="#333333", linewidth=0.8)
    axes[0].set_xticks([1, 2])
    axes[0].set_xlim(0.55, 2.45)
    axes[0].set_xlabel("Rank")
    axes[0].set_ylabel("Simulator minus model (Wh)")
    axes[0].legend(frameon=False, fontsize=8)
    margins = summary["margins"]
    axes[1].plot([row["margin_wh"] for row in margins],
                 [0 if not row["derived_n"] else row["derived_false_feasible"] / row["derived_n"] for row in margins],
                 marker="o", color="#0072B2", label="threshold-derived")
    direct = [row for row in margins if row["direct_n"]]
    if direct:
        axes[1].scatter([row["margin_wh"] for row in direct],
                        [row["direct_false_feasible"] / row["direct_n"] for row in direct],
                        marker="D", color="#D55E00", label="+50 Wh observed", zorder=3)
    axes[1].set_xlabel("Added charge (Wh)")
    axes[1].set_ylabel("False-feasible fraction")
    axes[1].set_ylim(-0.02, 1.02)
    axes[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    source1 = []
    for row in cases:
        if row["signed_error_wh"] not in ("", "None"):
            source1.append({"panel": "error", "rank": row["rank"], "value": row["signed_error_wh"],
                            "margin_wh": "", "kind": "estimated"})
    for row in margins:
        source1.append({"panel": "margin", "rank": "", "value": row["derived_false_feasible"],
                        "margin_wh": row["margin_wh"], "kind": f"derived_n={row['derived_n']}"})
    _write_csv(fig_dir / "FigR1_source.csv", source1, ["panel", "rank", "value", "margin_wh", "kind"])
    fig.savefig(fig_dir / "FigR1_route_error.pdf")
    fig.savefig(fig_dir / "FigR1_route_error.png", dpi=600)
    plt.close(fig)

    availability = list(csv.DictReader((OUT / "tables" / "grid_availability.csv").open(encoding="utf-8")))
    decisions = list(csv.DictReader((OUT / "tables" / "grid_decisions.csv").open(encoding="utf-8")))
    fig, axes = plt.subplots(2, 2, figsize=(7.1, 5.6))
    panel_style = {
        ("primary", "normal"): ("-", "o", colors["normal"], -0.08),
        ("primary", "rush_hour"): ("-", "s", colors["rush"], -0.03),
        ("new_stratified", "normal"): ("--", "^", colors["normal"], 0.03),
        ("new_stratified", "rush_hour"): ("--", "D", colors["rush"], 0.08),
    }
    for ax, rank_key, ylabel in (
        (axes[0, 0], "rank1", "Finite first rank"),
        (axes[0, 1], "rank2", "Finite second rank"),
    ):
        for (panel, condition), (style, marker, color, dodge) in panel_style.items():
            xs, ys = [], []
            for step in (1, 2, 5):
                row = next(item for item in availability
                           if item["panel"] == panel and item["condition"] == condition and int(item["step_s"]) == step)
                xs.append(step + dodge)
                ys.append(int(row[rank_key]) / max(1, int(row["ok"])))
            ax.plot(xs, ys, style, marker=marker, color=color, markersize=5,
                    label=f"{panel.replace('_', ' ')} {condition.replace('_', ' ')}")
        ax.set_xlabel("Time step (s)")
        ax.set_ylabel(ylabel)
        ax.set_xticks([1, 2, 5])
        ax.set_ylim(-0.02, 1.02)
        ax.legend(frameon=False, fontsize=6)
    mark_1742 = [row for row in decisions if float(row["charge_wh"]) == 1742.0]
    for condition, marker, color, dodge in (
        ("normal", "o", colors["normal"], -0.06),
        ("rush_hour", "s", colors["rush"], 0.06),
    ):
        key = "equal_normal" if condition == "normal" else "equal_rush"
        axes[1, 0].plot([int(row["step_s"]) + dodge for row in mark_1742],
                        [int(row[key]) / 8 for row in mark_1742],
                        marker=marker, color=color, label=condition.replace("_", " "))
    axes[1, 0].set_xlabel("Time step (s)")
    axes[1, 0].set_ylabel("Equal-origin fraction at 1,742 Wh")
    axes[1, 0].set_xticks([1, 2, 5])
    axes[1, 0].set_ylim(-0.02, 1.08)
    axes[1, 0].legend(frameon=False, fontsize=7)
    grid_style = {1: ("-", "o", "#0072B2", -8), 2: ("--", "s", "#E69F00", 0), 5: (":", "D", "#009E73", 8)}
    for step, (style, marker, color, dodge) in grid_style.items():
        rows = [row for row in decisions if int(row["step_s"]) == step]
        axes[1, 1].plot([float(row["charge_wh"]) + dodge for row in rows],
                        [int(row["equal_rush"]) / 8 for row in rows],
                        linestyle=style, marker=marker, color=color, label=f"{step} s rush")
    rows5 = [row for row in decisions if int(row["step_s"]) == 5]
    axes[1, 1].plot([float(row["charge_wh"]) + 8 for row in rows5],
                    [int(row["equal_normal"]) / 8 for row in rows5],
                    linestyle=":", marker="D", color="#333333", label="5 s normal")
    axes[1, 1].set_xlabel("Starting charge (Wh)")
    axes[1, 1].set_ylabel("Equal-origin feasible fraction")
    axes[1, 1].legend(frameon=False, fontsize=6)
    fig.tight_layout()
    _write_csv(fig_dir / "FigR2_source.csv", availability + decisions,
               sorted({key for row in availability + decisions for key in row}))
    fig.savefig(fig_dir / "FigR2_time_grids.pdf")
    fig.savefig(fig_dir / "FigR2_time_grids.png", dpi=600)
    plt.close(fig)

    ratios = list(csv.DictReader((OUT / "tables" / "demand_ratios.csv").open(encoding="utf-8")))
    fig, ax = plt.subplots(figsize=(3.5, 3.2))
    markers = {"rx-b00": "o", "rx-b01": "s", "rx-b02": "D", "rx-b03": "^"}
    for block, marker in markers.items():
        rows = [row for row in ratios if row["block"] == block]
        ax.plot([int(row["n_queried"]) for row in rows],
                [float(row["maintained_over_repair"]) for row in rows],
                marker=marker, color=colors[block[-3:]], label=block)
    ax.axhline(1.0, color="#333333", linewidth=0.8)
    ax.set_xscale("log", base=2)
    ax.set_xticks([1, 2, 4, 8, 16, 32])
    ax.set_xticklabels(["1", "2", "4", "8", "16", "32"])
    ax.set_xlabel("Queried origins")
    ax.set_ylabel("Maintained demand / repair")
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    _write_csv(fig_dir / "FigR3_source.csv", ratios, list(ratios[0]))
    fig.savefig(fig_dir / "FigR3_demand_ratios.pdf")
    fig.savefig(fig_dir / "FigR3_demand_ratios.png", dpi=600)
    plt.close(fig)
    print("figures written")


def main():
    analyze_new_sumo()
    analyze_grids()
    analyze_timing()
    make_figures()


if __name__ == "__main__":
    main()
