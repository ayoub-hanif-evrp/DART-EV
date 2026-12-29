"""Figures, tables, and findings for the final scientific validation campaign."""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "final_scientific_validation"
FIG = OUT / "figures"
TAB = OUT / "tables"
RESERVE = 1340.0
CAPACITY = 26800.0
CHARGE_65 = 0.065 * CAPACITY

INK = "#222222"
BLUE = "#0072B2"
ORANGE = "#D55E00"
GREEN = "#009E73"
GREY = "#666666"


def style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7,
        "axes.labelsize": 7,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "legend.fontsize": 6.2,
        "axes.linewidth": 0.6,
        "axes.edgecolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": "#e6e6e6",
        "grid.linewidth": 0.4,
        "pdf.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.03,
    })


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png", dpi=600)
    plt.close(fig)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_csv(name, header, rows):
    TAB.mkdir(parents=True, exist_ok=True)
    path = TAB / name
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def stair_share(rows, rank, charge_wh):
    if not rows:
        return 0.0
    hit = 0
    for row in rows:
        ranks = row.get("ranks") or []
        if len(ranks) >= rank and ranks[rank - 1]["threshold_wh"] <= charge_wh:
            hit += 1
    return hit / len(rows)


def staircase(rows, rank):
    thresholds = sorted(
        row["ranks"][rank - 1]["threshold_wh"]
        for row in rows
        if len(row.get("ranks") or []) >= rank
    )
    xs = [RESERVE]
    ys = [stair_share(rows, rank, RESERVE)]
    for value in thresholds:
        xs.append(value)
        ys.append(stair_share(rows, rank, value))
    xs.append(2200.0)
    ys.append(ys[-1])
    return [x / 1000.0 for x in xs], ys


def figure_1(block_rows, frozen_rows):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True)
    panels = (
        (axes[0], block_rows, "(a) Earlier 32 block-origin positions"),
        (axes[1], frozen_rows, "(b) Eight distance-stratified origins"),
    )
    for ax, rows, title in panels:
        ax.axvspan(RESERVE / 1000.0, 1.80, color="#f2f2f2", zorder=0)
        for condition, ls in (("normal", "-"), ("rush_hour", (0, (1.4, 1.1)))):
            items = [row for row in rows if row["condition"] == condition and row.get("horizon_s") == 300]
            time_share = sum(1 for row in items if row["n_time_only"] >= 1) / len(items)
            ax.axhline(time_share, color=GREY, lw=0.6, ls=ls, zorder=1)
            for rank, color in ((1, BLUE), (2, ORANGE)):
                xs, ys = staircase(items, rank)
                ax.step(xs, ys, where="post", color=color, ls=ls, lw=1.15)
        ax.set_xlim(RESERVE / 1000.0, 2.20)
        ax.set_ylim(-0.03, 1.05)
        ax.set_xlabel("Initial battery charge (kWh)")
        ax.set_title(title, loc="left", fontsize=7)
        ax.axvline(CHARGE_65 / 1000.0, color=GREEN, lw=0.6, ls=":")
    axes[0].set_ylabel("Share with at least j sites")
    fig.legend(handles=[
        Line2D([], [], color=BLUE, lw=1.15, label="Energy rank 1"),
        Line2D([], [], color=ORANGE, lw=1.15, label="Energy rank 2"),
        Line2D([], [], color=GREY, lw=0.7, label="Time-only, at least one site"),
        Line2D([], [], color=INK, lw=1.15, label="Normal"),
        Line2D([], [], color=INK, lw=1.0, ls=(0, (1.4, 1.1)), label="Rush hour"),
        Line2D([], [], color=GREEN, lw=0.7, ls=":", label="6.5% charge, 1.742 kWh"),
    ], loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.08))
    fig.tight_layout()
    save(fig, "Fig1_energy_constrained_accessibility")


def figure_2(b_rows, c_rows, d_rows):
    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.85), gridspec_kw={"width_ratios": [0.85, 1.25, 1.05]})
    ax = axes[0]
    steps = []
    for step in (2, 5):
        lost = 0
        compared = 0
        for row in b_rows:
            if row.get("panel") != "time_step" or row.get("step_s") != 1:
                continue
            other = next(
                item for item in b_rows
                if item.get("panel") == "time_step" and item["origin"] == row["origin"]
                and item["condition"] == row["condition"] and item["step_s"] == step
            )
            compared += 1
            if len(other["ranks"]) < len(row["ranks"]):
                lost += 1
        steps.append((step, lost, compared))
    ax.bar([str(step) for step, _lost, _n in steps], [lost for _s, lost, _n in steps],
           color=[BLUE, ORANGE], width=0.62)
    ax.set_xlabel("Time step (s)")
    ax.set_ylabel("Origin-condition pairs losing a rank")
    ax.set_title("(a) Ranks lost relative to 1 s", loc="left", fontsize=7)
    ax.set_ylim(0, 8)

    ax = axes[1]
    nominal = {(row["origin"], row["condition"]): row for row in c_rows if row["variant"] == "nominal"}
    labels = []
    medians = []
    maxima = []
    order = [
        "load_plus_100kg", "load_plus_200kg", "aux_400w", "aux_1600w",
        "regen_0_50", "regen_0_80", "forecast_time_x1_10",
    ]
    short = {
        "load_plus_100kg": "+100 kg",
        "load_plus_200kg": "+200 kg",
        "aux_400w": "400 W",
        "aux_1600w": "1600 W",
        "regen_0_50": "Regen 0.50",
        "regen_0_80": "Regen 0.80",
        "forecast_time_x1_10": "Time x1.10",
    }
    for name in order:
        diffs = []
        for row in c_rows:
            if row["variant"] != name:
                continue
            base = nominal[(row["origin"], row["condition"])]
            for left, right in zip(row["ranks"], base["ranks"]):
                diffs.append(abs(left["threshold_wh"] - right["threshold_wh"]))
        labels.append(short[name])
        medians.append(statistics.median(diffs) if diffs else 0.0)
        maxima.append(max(diffs) if diffs else 0.0)
    ypos = list(range(len(labels)))
    ax.barh(ypos, maxima, color="#d9d9d9", height=0.62, label="Maximum")
    ax.barh(ypos, medians, color=BLUE, height=0.36, label="Median")
    ax.set_yticks(ypos, labels)
    ax.set_xlabel("Absolute threshold change (Wh)")
    ax.set_title("(b) Vehicle and forecast sensitivity", loc="left", fontsize=7)
    ax.legend(loc="lower right", frameon=False)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)

    ax = axes[2]
    counts = {(pred, obs): 0 for pred in (False, True) for obs in (False, True)}
    for row in d_rows:
        if row["status"] == "valid":
            counts[(bool(row["predicted_feasible"]), bool(row["observed_feasible"]))] += 1
    cells = (
        (0, 0, counts[(False, False)], "Agree"),
        (1, 0, counts[(True, False)], "False feasible"),
        (0, 1, counts[(False, True)], "False infeasible"),
        (1, 1, counts[(True, True)], "Agree"),
    )
    for x, y, count, label in cells:
        color = "#dceaf4" if label == "Agree" else "#f6d7c3"
        ax.add_patch(plt.Rectangle((x - 0.42, y - 0.42), 0.84, 0.84, facecolor=color, edgecolor="#bbbbbb", lw=0.6))
        ax.text(x, y + 0.08, str(count), ha="center", va="center", fontsize=11, color=INK)
        ax.text(x, y - 0.18, label, ha="center", va="center", fontsize=5.6, color=GREY)
    ax.set_xticks([0, 1], ["Predicted\ninfeasible", "Predicted\nfeasible"])
    ax.set_yticks([0, 1], ["Observed\ninfeasible", "Observed\nfeasible"])
    ax.set_xlim(-0.55, 1.55)
    ax.set_ylim(-0.55, 1.55)
    ax.set_title("(c) SUMO route checks, 32 trips", loc="left", fontsize=7)
    ax.grid(False)
    fig.tight_layout()
    save(fig, "Fig2_sensitivity_and_validation")


def build():
    style()
    a_rows = read_jsonl(OUT / "experiment_a" / "rows.jsonl")
    b_rows = read_jsonl(OUT / "experiment_b" / "rows.jsonl")
    c_rows = read_jsonl(OUT / "experiment_c" / "rows.jsonl")
    d = json.loads((OUT / "experiment_d" / "outcomes.json").read_text(encoding="utf-8"))
    e = json.loads((OUT / "experiment_e" / "summary.json").read_text(encoding="utf-8"))
    block = [row for row in a_rows if row["panel"] == "block_positions"]
    frozen = [row for row in a_rows if row["panel"] == "frozen_origins" and row.get("status") == "ok"]
    figure_1(block, [row for row in frozen if row["horizon_s"] == 300])
    figure_2(b_rows, c_rows, d["rows"])

    charge_rows = []
    for panel, rows in (("block_positions", block), ("frozen_300", [r for r in frozen if r["horizon_s"] == 300])):
        for condition in ("normal", "rush_hour"):
            items = [row for row in rows if row["condition"] == condition]
            for charge in (1340, 1500, 1600, 1700, 1742, 1800, 2000, 26800):
                charge_rows.append([
                    panel, condition, charge,
                    sum(1 for row in items if row["n_time_only"] >= 1),
                    sum(1 for row in items if stair_share([row], 1, charge) == 1),
                    sum(1 for row in items if stair_share([row], 2, charge) == 1),
                    len(items),
                ])
    write_csv(
        "accessibility_by_charge.csv",
        ["panel", "condition", "charge_wh", "time_only_ge1", "energy_j1", "energy_j2", "n"],
        charge_rows,
    )

    complete_rows = []
    for row in a_rows:
        if row.get("status") not in (None, "ok") or "n_time_only" not in row:
            continue
        thresholds = row.get("site_thresholds") or []
        complete_rows.append([
            row["panel"], row.get("origin"), row.get("condition"), row.get("horizon_s"),
            row["n_time_only"], row["n_energy_feasible"],
            " ".join(str(site) for site in row.get("time_only_sites") or []),
            " ".join(str(site) for site in row.get("energy_feasible_sites") or []),
            " ".join(str(site) for site in row.get("excluded_by_energy") or []),
            " ".join(f"{item['site']}:{item['threshold_wh']:.1f}" for item in thresholds),
        ])
    write_csv(
        "complete_site_sets.csv",
        ["panel", "origin", "condition", "horizon_s", "n_time_only", "n_energy_feasible",
         "time_only_sites", "energy_feasible_sites", "excluded_by_energy", "site_thresholds_wh"],
        complete_rows,
    )

    b_table = []
    index = {(row["origin"], row["condition"], row["step_s"]): row for row in b_rows if row["panel"] == "time_step"}
    for (origin, condition, step), row in sorted(index.items()):
        ref = index[(origin, condition, 1)]
        b_table.append([
            origin, condition, step, row["status"], row["states"], row["arcs"],
            round(row["build_ms"], 3), len(row["ranks"]), len(ref["ranks"]),
            None if not row["ranks"] else round(row["ranks"][0]["threshold_wh"], 3),
            None if not ref["ranks"] else round(ref["ranks"][0]["threshold_wh"], 3),
        ])
    write_csv(
        "discretization.csv",
        ["origin", "condition", "step_s", "status", "states", "arcs", "build_ms",
         "n_ranks", "n_ranks_1s", "rank1_wh", "rank1_wh_1s"],
        b_table,
    )

    d_table = []
    for row in d["rows"]:
        d_table.append([
            row["id"], row["rank"], row["horizon_s"], row["charge_wh"], row["threshold_wh"],
            row["predicted_feasible"], row["observed_feasible"], row["predicted_arrival_s"],
            row["simulated_arrival_s"], row["minimum_wh"], row["reserve_ok"], row["deadline_ok"],
        ])
    write_csv(
        "sumo_boundary.csv",
        ["id", "rank", "horizon_s", "charge_wh", "threshold_wh", "predicted_feasible",
         "observed_feasible", "predicted_arrival_s", "simulated_arrival_s", "minimum_wh",
         "reserve_ok", "deadline_ok"],
        d_table,
    )
    write_csv(
        "intas_lifecycle.csv",
        ["n_origins", "method", "n", "median_lifecycle_ms", "min_lifecycle_ms", "max_lifecycle_ms"],
        [[g["n_origins"], g["method"], g["n"], g["median_lifecycle_ms"], g["min_lifecycle_ms"], g["max_lifecycle_ms"]]
         for g in e["groups"]],
    )
    print("figures and tables written")


if __name__ == "__main__":
    build()
