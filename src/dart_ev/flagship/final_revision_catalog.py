"""Catalog figures and tables for the final scientific revision.

Reads deposited revision measurements. Does not rerun experiments.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from dart_ev.flagship.manuscript_gallery import (
    C_FIRST,
    C_NORMAL,
    C_RUSH,
    C_SECOND,
    GRID,
    INK,
    MM,
    REF,
    W2,
    panel,
    style,
)

ROOT = Path(__file__).resolve().parents[3]
REV = ROOT / "results" / "flagship" / "final_revision"
CATALOG = ROOT / "results"

NEW_MAIN = (
    "F11_second_site_gap",
    "F12_gap_reversals",
    "F13_realization_common_charge",
    "F14_energy_accessibility",
    "F16_systematic_reversals",
)
NEW_SUPP = ("F15_rounding_penalties",)
ANALYSIS = REV / "analysis"
C_PERSIST = "#D55E00"
C_OCCAS = "#E69F00"
C_ABSENT = "#0072B2"


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path, header, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(["" if row.get(c) is None else row.get(c) for c in header])


def _write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def _save(fig, folder, name):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.pdf", bbox_inches="tight", pad_inches=0.03,
                metadata={"CreationDate": None, "ModDate": None})
    svg_path = folder / f"{name}.svg"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.03, metadata={"Date": None})
    svg_path.write_bytes(svg_path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
    fig.savefig(folder / f"{name}.png", dpi=600, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def _jitter(n, seed):
    rng = np.random.default_rng(seed)
    return rng.uniform(-0.12, 0.12, size=n)


def fig_f11(source):
    pairs = _read_csv(REV / "gaps" / "original_pairs.csv")
    fig, axes = plt.subplots(1, 2, figsize=(W2, 72 * MM), sharey=True)
    source_rows = []
    for ax, condition, color, letter in (
        (axes[0], "normal", C_NORMAL, "a"),
        (axes[1], "rush_hour", C_RUSH, "b"),
    ):
        gaps = [float(row["gap_wh"]) for row in pairs if row["condition"] == condition]
        ax.boxplot(
            [gaps], positions=[0], widths=0.35, showfliers=False,
            medianprops={"color": INK, "linewidth": 1.0},
            whiskerprops={"color": INK, "linewidth": 0.7},
            capprops={"color": INK, "linewidth": 0.7},
            boxprops={"color": INK, "linewidth": 0.7},
        )
        ax.scatter(_jitter(len(gaps), 11 if condition == "normal" else 12), gaps,
                   s=16, color=color, zorder=3, linewidths=0)
        ax.set_xticks([0])
        ax.set_xticklabels(["Normal" if condition == "normal" else "Rush hour"])
        ax.set_xlim(-0.6, 0.6)
        ax.set_xlabel("")
        panel(ax, letter)
        for row in pairs:
            if row["condition"] == condition:
                source_rows.append({
                    "origin": row["origin"], "condition": condition,
                    "gap_wh": row["gap_wh"], "reversal": row["reversal"],
                })
    axes[0].set_ylabel("Additional energy for a second site (Wh)")
    fig.tight_layout()
    _save(fig, CATALOG / "figures/main", "F11_second_site_gap")
    _write_csv(source / "F11_second_site_gap.csv",
               ["origin", "condition", "gap_wh", "reversal"], source_rows)


def _plot_gap_panel(ax, rows, filled):
    for condition, color, marker in (("normal", C_NORMAL, "o"), ("rush_hour", C_RUSH, "s")):
        subset = [row for row in rows if row["condition"] == condition]
        if filled:
            ax.scatter(
                [float(row["gap_wh"]) for row in subset],
                [float(row["error_gap_wh"]) for row in subset],
                s=22, color=color, marker=marker, linewidths=0,
                label="Normal" if condition == "normal" else "Rush hour",
            )
        else:
            ax.scatter(
                [float(row["gap_wh"]) for row in subset],
                [float(row["error_gap_wh"]) for row in subset],
                s=14, facecolors="none", edgecolors=color, marker=marker, linewidths=0.6, alpha=0.55,
                label="Normal" if condition == "normal" else "Rush hour",
            )
    xs = [float(row["gap_wh"]) for row in rows]
    ys = [float(row["error_gap_wh"]) for row in rows]
    if xs:
        limit = max(max(xs), max(ys), 1.0) * 1.02
        grid = np.linspace(0, limit, 50)
        ax.plot(grid, grid, color=REF, linewidth=0.8, linestyle="--")
    reversals = [row for row in rows if str(row["reversal"]) == "True"]
    if reversals:
        ax.scatter(
            [float(row["gap_wh"]) for row in reversals],
            [float(row["error_gap_wh"]) for row in reversals],
            s=36, facecolors="none", edgecolors=INK, linewidths=0.9, zorder=4,
        )
    ax.set_xlabel("Model energy gap (Wh)")
    ax.set_ylabel("Simulated error difference (Wh)")


def fig_f12(source):
    pairs = _read_csv(REV / "gaps" / "reversal_vs_gap.csv")
    source_rows = []
    original = []
    for row in pairs:
        rec = {
            "origin": row["origin"],
            "condition": row["condition"],
            "gap_wh": row["gap_wh"],
            "error_gap_wh": row["error_gap_wh"],
            "reversal": row["reversal"],
            "realization": "original",
        }
        original.append(rec)
        source_rows.append(rec)
    pair_path = REV / "traffic" / "pair_rows.csv"
    new_pairs = []
    if pair_path.is_file():
        for row in _read_csv(pair_path):
            if row.get("complete_pair") != "True":
                continue
            rec = {
                "origin": row["origin"],
                "condition": row["condition"],
                "gap_wh": row["gap_wh"],
                "error_gap_wh": float(row["error1_wh"]) - float(row["error2_wh"]),
                "reversal": row.get("reversal"),
                "realization": row["realization"],
            }
            new_pairs.append(rec)
            source_rows.append(rec)
    if new_pairs:
        fig, axes = plt.subplots(1, 2, figsize=(W2, 78 * MM), sharey=True)
        _plot_gap_panel(axes[0], original, True)
        _plot_gap_panel(axes[1], new_pairs, False)
        panel(axes[0], "a")
        panel(axes[1], "b")
        axes[0].legend(frameon=False, loc="upper left")
    else:
        fig, ax = plt.subplots(figsize=(W2, 78 * MM))
        _plot_gap_panel(ax, original, True)
        ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    _save(fig, CATALOG / "figures/main", "F12_gap_reversals")
    _write_csv(source / "F12_gap_reversals.csv",
               ["origin", "condition", "gap_wh", "error_gap_wh", "reversal", "realization"], source_rows)


def fig_f13(source):
    props_path = ANALYSIS / "traffic_realization_proportions.csv"
    traffic_path = ANALYSIS / "traffic_summary.json"
    if not props_path.is_file() or not traffic_path.is_file():
        raise SystemExit("traffic analysis outputs are missing")
    rows = _read_csv(props_path)
    traffic = _read_json(traffic_path)
    fig, axes = plt.subplots(1, 2, figsize=(W2, 74 * MM), sharey=True)
    source_rows = []
    originals = {
        "normal": 100.0 * traffic["original_direct50"]["normal"]["proportion"],
        "rush_hour": 100.0 * traffic["original_direct50"]["rush_hour"]["proportion"],
    }
    for ax, condition, color, letter in (
        (axes[0], "normal", C_NORMAL, "a"),
        (axes[1], "rush_hour", C_RUSH, "b"),
    ):
        x = np.arange(len(rows))
        y = [100.0 * float(row[f"{condition}_proportion"]) for row in rows]
        ax.scatter(
            x, y, s=28, color=color, zorder=3, linewidths=0,
            label="Normal additional realization" if condition == "normal" else "Rush-hour additional realization",
        )
        ax.axhline(originals[condition], color=INK, linestyle="--", linewidth=0.9,
                   label="Original held-out realization")
        ax.set_xticks(x)
        ax.set_xticklabels([row["realization"] for row in rows])
        ax.set_xlabel("Traffic realization")
        ax.set_ylim(0, 100)
        ax.set_yticks([0, 25, 50, 75, 100])
        panel(ax, letter)
        source_rows.append({
            "realization": "original",
            "condition": condition,
            "both_pass_percent": originals[condition],
            "kind": "original_held_out_reference",
        })
        for row, value in zip(rows, y):
            source_rows.append({
                "realization": row["realization"],
                "condition": condition,
                "both_pass_percent": value,
                "n_both": row[f"{condition}_both"],
                "n_complete": row[f"{condition}_complete"],
                "kind": "additional_realization",
            })
    axes[0].set_ylabel("Joint success at Q2 + 50 Wh (%)")
    handles = []
    labels = []
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            if label not in labels:
                handles.append(handle)
                labels.append(label)
    fig.legend(handles, labels, frameon=False, loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, CATALOG / "figures/main", "F13_realization_common_charge")
    _write_csv(source / "F13_realization_common_charge.csv",
               ["realization", "condition", "both_pass_percent", "n_both", "n_complete", "kind"],
               source_rows)


def fig_f14(source):
    counts = _read_csv(REV / "accessibility" / "counts.csv")
    fig, axes = plt.subplots(
        2, 2, figsize=(W2, 112 * MM), sharey="row",
        gridspec_kw={"width_ratios": [3.2, 1.0], "hspace": 0.42, "wspace": 0.22},
        layout="constrained",
    )
    source_rows = []
    styles = {1: ("o", "-"), 2: ("s", "--"), 5: ("^", ":")}
    colors = {1: C_FIRST, 2: C_SECOND, 5: C_RUSH}
    low_charges = [1742.0, 1800.0, 1900.0, 2000.0]
    full_charge = 26800.0
    for step in (1, 2, 5):
        subset = [row for row in counts if int(row["step_s"]) == step]
        by_charge = {float(row["charge_wh"]): row for row in subset}
        one_low = [int(by_charge[charge]["n_at_least_one"]) for charge in low_charges]
        two_low = [int(by_charge[charge]["n_at_least_two"]) for charge in low_charges]
        marker, ls = styles[step]
        axes[0, 0].plot(low_charges, one_low, marker=marker, linestyle=ls, color=colors[step], label=f"{step} s")
        axes[1, 0].plot(low_charges, two_low, marker=marker, linestyle=ls, color=colors[step], label=f"{step} s")
        axes[0, 1].plot([0], [int(by_charge[full_charge]["n_at_least_one"])],
                        marker=marker, linestyle="none", color=colors[step], label=f"{step} s")
        axes[1, 1].plot([0], [int(by_charge[full_charge]["n_at_least_two"])],
                        marker=marker, linestyle="none", color=colors[step], label=f"{step} s")
        source_rows.extend(subset)
    specs = (
        (axes[0, 0], "a", "Cases with at least one site", True),
        (axes[0, 1], "b", "", False),
        (axes[1, 0], "c", "Cases with at least two sites", True),
        (axes[1, 1], "d", "", False),
    )
    for ax, letter, ylabel, low_range in specs:
        if ylabel:
            ax.set_ylabel(ylabel)
        if low_range:
            ax.set_xlabel("Departure energy (Wh)")
            ax.set_xlim(1720, 2020)
            ax.set_xticks(low_charges)
            ax.set_xticklabels(["1742", "1800", "1900", "2000"])
        else:
            ax.set_xlabel("Full battery")
            ax.set_xlim(-0.6, 0.6)
            ax.set_xticks([0])
            ax.set_xticklabels(["26800"])
        panel(ax, letter)
    axes[0, 0].legend(frameon=False, loc="upper left")
    _save(fig, CATALOG / "figures/main", "F14_energy_accessibility")
    _write_csv(source / "F14_energy_accessibility.csv", list(source_rows[0]), source_rows)


def fig_f15(source):
    rows = _read_csv(REV / "rounding" / "witness_rounding.csv")
    lost = _read_csv(REV / "rounding" / "lost_rank_rounding.csv")
    fig, axes = plt.subplots(1, 2, figsize=(W2, 74 * MM))
    source_rows = []
    panels = [
        ("primary_300s", 1, "1 s"),
        ("primary_300s", 5, "5 s"),
        ("new_600s", 5, "600 s / 5 s"),
    ]
    data = []
    labels = []
    for panel_name, step, label in panels:
        subset = [row for row in rows if row["panel"] == panel_name and int(row["step_s"]) == step]
        data.append([float(row["movement_penalty_s"]) for row in subset])
        labels.append(label)
        for row in subset:
            source_rows.append({
                "panel": row["panel"], "origin": row["origin"], "condition": row["condition"],
                "step_s": row["step_s"], "rank": row["rank"],
                "movement_penalty_s": row["movement_penalty_s"],
                "grouped_penalty_s": row["grouped_penalty_s"],
                "total_round_penalty_s": row["total_round_penalty_s"],
                "kind": "retained_witness",
            })
    axes[0].boxplot(data, tick_labels=labels, showfliers=False,
                    medianprops={"color": INK}, boxprops={"color": INK},
                    whiskerprops={"color": INK}, capprops={"color": INK})
    axes[0].set_ylabel("Accumulated rounding penalty (s)")
    axes[0].set_xlabel("Planning panel")
    panel(axes[0], "a")

    ordered = sorted(lost, key=lambda row: float(row["movement_penalty_s"]))
    for row in ordered:
        color = C_FIRST if int(row["rank"]) == 1 else C_SECOND
        axes[1].plot(
            [0, 1],
            [float(row["movement_penalty_s"]), float(row["grouped_penalty_s"])],
            color=color, linewidth=0.7, alpha=0.75, zorder=2,
        )
        axes[1].scatter([0], [float(row["movement_penalty_s"])], s=16, color=color, zorder=3, linewidths=0)
        axes[1].scatter([1], [float(row["grouped_penalty_s"])], s=16, color=color, zorder=3, linewidths=0)
    axes[1].scatter([], [], s=16, color=C_FIRST, label="Lost first rank")
    axes[1].scatter([], [], s=16, color=C_SECOND, label="Lost second rank")
    axes[1].set_xticks([0, 1])
    axes[1].set_xticklabels(["Movement-level", "Grouped"])
    axes[1].set_xlim(-0.25, 1.25)
    axes[1].set_ylabel("Rounding penalty (s)")
    axes[1].legend(frameon=False, loc="upper right")
    panel(axes[1], "b")
    for row in lost:
        source_rows.append({
            "panel": row["panel"], "origin": row["origin"], "condition": row["condition"],
            "step_s": row["step_s"], "rank": row["rank"],
            "movement_penalty_s": row["movement_penalty_s"],
            "grouped_penalty_s": row["grouped_penalty_s"],
            "total_round_penalty_s": row["total_round_penalty_s"],
            "kind": "lost_rank_fixed_route",
        })
    fig.tight_layout()
    _save(fig, CATALOG / "figures/supplementary", "F15_rounding_penalties")
    _write_csv(source / "F15_rounding_penalties.csv",
               ["panel", "origin", "condition", "step_s", "rank",
                "movement_penalty_s", "grouped_penalty_s", "total_round_penalty_s", "kind"],
               source_rows)


def fig_f16(source):
    focus = _read_csv(ANALYSIS / "reversal_focus_pairs.csv")
    diag = [row for row in _read_csv(ANALYSIS / "reversal_diagnostics.csv")
            if row["focus_ordering"] == "True" and row["condition"] == "rush_hour"]
    focus = sorted(focus, key=lambda row: float(row["gap_wh"]))
    fig, axes = plt.subplots(1, 2, figsize=(W2, 78 * MM))
    source_rows = []
    colors = []
    for row in focus:
        n_rev = int(row["n_reversals"])
        if n_rev == 10:
            colors.append(C_PERSIST)
        elif n_rev == 0:
            colors.append(C_ABSENT)
        else:
            colors.append(C_OCCAS)
    for row in diag:
        axes[0].scatter(float(row["gap_wh"]), float(row["error_diff_wh"]),
                        s=12, color=REF, alpha=0.35, linewidths=0, zorder=1)
        source_rows.append({
            "panel": "a_realization",
            "origin": row["origin"],
            "realization": row["realization"],
            "gap_wh": row["gap_wh"],
            "error_diff_wh": row["error_diff_wh"],
            "delta_wh": row["delta_wh"],
            "n_reversals": "",
        })
    from matplotlib.lines import Line2D
    axes[0].scatter(
        [float(row["gap_wh"]) for row in focus],
        [float(row["median_error_diff_wh"]) for row in focus],
        s=32, c=colors, zorder=3, linewidths=0,
    )
    xs = [float(row["gap_wh"]) for row in focus] + [float(row["median_error_diff_wh"]) for row in focus]
    limit = max(xs + [1.0]) * 1.08
    grid = np.linspace(0, limit, 50)
    axes[0].plot(grid, grid, color=REF, linewidth=0.8, linestyle="--")
    axes[0].set_xlim(0, limit)
    axes[0].set_xlabel("Model energy gap (Wh)")
    axes[0].set_ylabel("Median signed error difference (Wh)")
    panel(axes[0], "a")
    for row in focus:
        source_rows.append({
            "panel": "a_median",
            "origin": row["origin"],
            "realization": "median",
            "gap_wh": row["gap_wh"],
            "error_diff_wh": row["median_error_diff_wh"],
            "delta_wh": row["median_delta_wh"],
            "n_reversals": row["n_reversals"],
        })

    positions = np.arange(len(focus))
    box_data = []
    for i, row in enumerate(focus):
        subset = [item for item in diag if item["origin"] == row["origin"]]
        values = [float(item["delta_wh"]) for item in subset]
        box_data.append(values)
        axes[1].scatter(np.full(len(values), i) + _jitter(len(values), 20 + i), values,
                        s=14, color=colors[i], linewidths=0, zorder=3)
        for item in subset:
            source_rows.append({
                "panel": "b",
                "origin": item["origin"],
                "realization": item["realization"],
                "gap_wh": item["gap_wh"],
                "error_diff_wh": item["error_diff_wh"],
                "delta_wh": item["delta_wh"],
                "n_reversals": row["n_reversals"],
            })
    axes[1].boxplot(
        box_data, positions=positions, widths=0.45, showfliers=False,
        medianprops={"color": INK, "linewidth": 1.0},
        whiskerprops={"color": INK, "linewidth": 0.7},
        capprops={"color": INK, "linewidth": 0.7},
        boxprops={"color": INK, "linewidth": 0.7},
    )
    axes[1].axhline(0, color=REF, linewidth=0.8, linestyle="--")
    axes[1].set_xticks(positions)
    axes[1].set_xticklabels([f"{float(row['gap_wh']):.1f}" for row in focus])
    axes[1].set_xlabel("Model energy gap (Wh)")
    axes[1].set_ylabel("Reversal margin Δt (Wh)")
    panel(axes[1], "b")
    legend_handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=C_PERSIST, markersize=6, label="10/10 reversals"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=C_OCCAS, markersize=6, label="1/10 reversal"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=C_ABSENT, markersize=6, label="0/10 reversals"),
    ]
    fig.legend(handles=legend_handles, frameon=False, loc="lower center", ncol=3,
               bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, CATALOG / "figures/main", "F16_systematic_reversals")
    _write_csv(source / "F16_systematic_reversals.csv",
               ["panel", "origin", "realization", "gap_wh", "error_diff_wh", "delta_wh", "n_reversals"],
               source_rows)


def _md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in header) + " |")
    return "\n".join(lines)


def _fmt(value, digits=1):
    if value is None or value == "":
        return ""
    return f"{float(value):.{digits}f}"


def write_tables():
    gap_sum = _read_csv(REV / "gaps" / "original_summaries.csv")
    res_sum = _read_csv(REV / "gaps" / "resolution_summaries.csv")
    margins = _read_json(REV / "margins" / "summary.json")
    access = _read_csv(REV / "accessibility" / "counts.csv")
    rounding = _read_csv(REV / "rounding" / "summaries.csv")
    lost = _read_json(REV / "rounding" / "summary.json")["lost_rank_fixed_route"]
    correctness = REV / "correctness" / "summary.json"
    tables = {}

    t10_rows = []
    for row in gap_sum:
        if not str(row["panel"]).startswith("original_600s_"):
            continue
        t10_rows.append({
            "Panel": row["panel"],
            "Observations": row["n_observations"],
            "Complete pairs": row["n_complete_pairs"],
            "Missing second": row["n_missing_second"],
            "Min (Wh)": _fmt(row["min"]),
            "Q1 (Wh)": _fmt(row["q1"]),
            "Median (Wh)": _fmt(row["median"]),
            "Q3 (Wh)": _fmt(row["q3"]),
            "Max (Wh)": _fmt(row["max"]),
            "Mean (Wh)": _fmt(row["mean"]),
            "IQR (Wh)": _fmt(row["iqr"]),
            "Gap ≤ 50 Wh": row["n_gap_le_50"],
        })
    tables["T10_second_site_gap"] = {
        "caption": "Additional departure energy required for a second distinct charging site.",
        "note": (
            "Gaps are model thresholds Q2 − Q1. Original 600 s values are a reanalysis of deposited pairs. "
            "The later traffic realizations reuse the sealed forecast thresholds, so the second-site gap "
            "distribution is unchanged and is not independent evidence. Quartiles use the inclusive method."
        ),
        "header": list(t10_rows[0]),
        "rows": t10_rows,
    }

    t11_rows = []
    for row in res_sum:
        t11_rows.append({
            "Panel": row["origin_panel"],
            "Condition": row["condition"],
            "Step (s)": row["step_s"],
            "Complete pairs": row["n_complete_pairs"],
            "Missing second": row["n_missing_second"],
            "Median gap (Wh)": _fmt(row["median"]) if row["median"] not in ("", None) else "",
            "Gap ≤ 50 Wh": row["n_gap_le_50"],
        })
    tables["T11_gap_resolution"] = {
        "caption": "Available-case second-site energy gaps at 300 s by planning step.",
        "note": "Missing second ranks remain in the observation denominator and are excluded from the gap distribution.",
        "header": list(t11_rows[0]),
        "rows": t11_rows,
    }

    t12_rows = []
    for margin, counts in margins["predicted_counts"].items():
        t12_rows.append({
            "Added margin (Wh)": margin,
            "Both": counts["both"],
            "Only first": counts["only_first"],
            "Only second": counts["only_second"],
            "Neither": counts["neither"],
        })
    tables["T12_common_charge_margins"] = {
        "caption": "Predicted joint feasibility of 43 complete pairs from archived simulated requirements.",
        "note": (
            f"The minimum additional margin has median {_fmt(margins['m_min']['median'])} Wh. "
            f"Direct +50 Wh classifications agreed with the predicted class on {margins['n_direct50_agree_predicted']} of 43 pairs. "
            "Deadline failures on the direct +50 Wh checks: "
            f"{margins['n_direct50_deadline_fail_either']}."
        ),
        "header": list(t12_rows[0]),
        "rows": t12_rows,
    }

    t13_rows = []
    for row in access:
        t13_rows.append({
            "Step (s)": row["step_s"],
            "Departure energy (Wh)": _fmt(row["charge_wh"], 0),
            "At least one site": row["n_at_least_one"],
            "At least two sites": row["n_at_least_two"],
            "Deadline-excluded sites": row["n_deadline_excluded_sites"],
            "Energy-excluded sites": row["n_energy_excluded_sites"],
        })
    tables["T13_energy_accessibility"] = {
        "caption": "Combined accessibility of 64 origin-condition cases at selected departure energies.",
        "note": "Deadline exclusions count curated sites unreachable within 300 s. Energy exclusions count time-reachable sites whose threshold exceeds the departure energy.",
        "header": list(t13_rows[0]),
        "rows": t13_rows,
    }

    t14_rows = []
    for row in rounding:
        t14_rows.append({
            "Panel": row["panel"],
            "Step (s)": row["step_s"],
            "Witnesses": row["n_witnesses"],
            "Median movement penalty (s)": _fmt(row["median_movement_penalty_s"], 2),
            "Median grouped penalty (s)": _fmt(row["median_grouped_penalty_s"], 2),
            "Median total-round penalty (s)": _fmt(row["median_total_round_penalty_s"], 2),
            "Median movement slack (s)": _fmt(row["median_movement_slack_s"], 1),
        })
    tables["ST07_rounding"] = {
        "caption": "Fixed-route rounding penalties on retained witnesses.",
        "note": (
            f"On 31 ranks lost from 1 s to 5 s, grouped rounding restored deadline feasibility on "
            f"{lost['n_grouped_rescues']} fixed 1 s routes. Graph-level aggregation was not applied."
        ),
        "header": list(t14_rows[0]),
        "rows": t14_rows,
    }

    if correctness.is_file():
        corr = _read_json(correctness)
        tables["T14_correctness"] = {
            "caption": "Independent correctness validation of the matched temporal-resolution benchmark.",
            "note": "Each configuration reconstructs the current graph and certifies thresholds by raw-sample forward propagation. Validation was outside the performance clock.",
            "header": ["Expected", "Checked", "Passed", "Mismatches", "Resource limits", "Status"],
            "rows": [{
                "Expected": corr["n_expected"],
                "Checked": corr["n_checks"],
                "Passed": corr["n_ok"],
                "Mismatches": corr["n_mismatch"],
                "Resource limits": corr["n_resource_limit"],
                "Status": corr["status"],
            }],
        }

    traffic_sum = REV / "traffic" / "summary.json"
    if traffic_sum.is_file():
        traffic = _read_json(traffic_sum)
        real_rows = _read_csv(REV / "traffic" / "realization_summaries.csv")
        t15_rows = []
        for row in real_rows:
            t15_rows.append({
                "Realization": row["realization"],
                "Condition": row["condition"],
                "MAE rank 1 (Wh)": _fmt(row["mae_rank1_wh"]),
                "MAE rank 2 (Wh)": _fmt(row["mae_rank2_wh"]),
                "Median signed rank 1 (Wh)": _fmt(row["median_signed_rank1_wh"]),
                "Median signed rank 2 (Wh)": _fmt(row["median_signed_rank2_wh"]),
                "Reserve violations": row["n_reserve_violation_screen"],
                "Reversals": row["n_reversals"],
                "Direct both-pass": row["n_direct_both"],
                "Complete pairs": row["n_complete_pairs"],
            })
        tables["T15_traffic_realizations"] = {
            "caption": "Realization-level held-out simulation summaries.",
            "note": (
                f"{traffic['n_completed']} realizations were completed. Routes that share a realization "
                "are not treated as independent replications. Estimated requirements and direct +50 Wh outcomes are stored separately."
            ),
            "header": list(t15_rows[0]),
            "rows": t15_rows,
        }

    if (ANALYSIS / "reversal_focus_pairs.csv").is_file():
        focus = sorted(_read_csv(ANALYSIS / "reversal_focus_pairs.csv"), key=lambda row: float(row["gap_wh"]))
        t16_rows = []
        for row in focus:
            t16_rows.append({
                "Origin": row["origin"],
                "Gap (Wh)": _fmt(row["gap_wh"]),
                "Median e1 (Wh)": _fmt(row["median_error1_wh"]),
                "Median e2 (Wh)": _fmt(row["median_error2_wh"]),
                "Median e1−e2 (Wh)": _fmt(row["median_error_diff_wh"]),
                "Min Δ (Wh)": _fmt(row["min_delta_wh"]),
                "Median Δ (Wh)": _fmt(row["median_delta_wh"]),
                "Max Δ (Wh)": _fmt(row["max_delta_wh"]),
                "Reversals": f"{row['n_reversals']}/10",
                "Direct both": row["direct_both"],
                "Underest. r1": row["n_underestimated_rank1"],
                "Underest. r2": row["n_underestimated_rank2"],
            })
        tables["T16_ranking_reversals"] = {
            "caption": "Ranking-reversal diagnostics for the six rush-hour pairs with predicted order Massira Corner then Afriquia Panoramique.",
            "note": (
                "Signed errors are simulated required energy minus the sealed model threshold. "
                "A reversal occurs when Δt = E1,t − E2,t > 0. All 41 reversals among 430 complete pair-realizations belong to these pairs. "
                "Values are computed from unrounded observations and rounded here for presentation."
            ),
            "header": list(t16_rows[0]),
            "rows": t16_rows,
        }

        traffic = _read_json(ANALYSIS / "traffic_summary.json")
        unmatched = traffic["unmatched"]
        matched = traffic["matched"]
        t17_rows = [
            {
                "Analysis": "Original held-out draw",
                "Normal (%)": _fmt(100 * traffic["original_direct50"]["normal"]["proportion"], 2),
                "Rush hour (%)": _fmt(100 * traffic["original_direct50"]["rush_hour"]["proportion"], 2),
                "Difference (pp)": _fmt(100 * traffic["original_rush_minus_normal"], 2),
                "95% interval (pp)": "—",
                "Unit": "complete pairs",
            },
            {
                "Analysis": "Ten additional realizations",
                "Normal (%)": _fmt(100 * unmatched["mean_normal"], 2),
                "Rush hour (%)": _fmt(100 * unmatched["mean_rush"], 2),
                "Difference (pp)": _fmt(100 * unmatched["difference"], 2),
                "95% interval (pp)": f"{_fmt(100 * unmatched['ci95_low'], 2)} to {_fmt(100 * unmatched['ci95_high'], 2)}",
                "Unit": "traffic realization",
            },
            {
                "Analysis": "Matched 21 origins",
                "Normal (%)": _fmt(100 * matched["mean_normal"], 2),
                "Rush hour (%)": _fmt(100 * matched["mean_rush"], 2),
                "Difference (pp)": _fmt(100 * matched["difference"], 2),
                "95% interval (pp)": f"{_fmt(100 * matched['ci95_low'], 2)} to {_fmt(100 * matched['ci95_high'], 2)}",
                "Unit": "traffic realization",
            },
        ]
        tables["T17_traffic_condition_comparison"] = {
            "caption": "Direct common-charge joint success at Q2 + 50 Wh by traffic condition.",
            "note": (
                f"The original held-out draw is kept separate. Realization-level differences use an independent two-sample percentile bootstrap with {unmatched['reps']} resamples and seed {unmatched['seed']}. "
                "The 430 pair-realizations are not treated as independent experiments. Both bootstrap intervals include zero."
            ),
            "header": list(t17_rows[0]),
            "rows": t17_rows,
        }

        margins = _read_csv(ANALYSIS / "margin_sensitivity.csv")
        t18_rows = []
        for row in margins:
            t18_rows.append({
                "Margin (Wh)": row["margin_wh"],
                "Condition": "Normal" if row["condition"] == "normal" else "Rush hour",
                "Outcome": "Direct" if row["outcome"] == "directly_simulated" else "Estimated",
                "Original (%)": _fmt(100 * float(row["original_proportion"]), 2),
                "Mean of realizations (%)": _fmt(100 * float(row["mean_realization_proportion"]), 2),
                "Min (%)": _fmt(100 * float(row["min_realization_proportion"]), 2),
                "Max (%)": _fmt(100 * float(row["max_realization_proportion"]), 2),
            })
        tables["T18_margin_sensitivity"] = {
            "caption": "Realization-level common-charge joint success at added margins of 0, 25, 50, 100 and 150 Wh.",
            "note": "Margins other than the direct +50 Wh checks are analytical estimates from simulated screening requirements. Direct and estimated +50 Wh outcomes are reported separately.",
            "header": list(t18_rows[0]),
            "rows": t18_rows,
        }

        routes = [row for row in _read_csv(ANALYSIS / "route_characteristics.csv") if row["focus_ordering"] == "True"]
        routes = sorted(routes, key=lambda row: float(row["gap_wh"]))
        st08_rows = []
        for row in routes:
            st08_rows.append({
                "Origin": row["origin"],
                "Gap (Wh)": _fmt(row["gap_wh"]),
                "Length r1 (m)": _fmt(row["route_length_rank1_m"], 1),
                "Length r2 (m)": _fmt(row["route_length_rank2_m"], 1),
                "Edges r1": row["n_edges_rank1"],
                "Edges r2": row["n_edges_rank2"],
                "Shared edges": row["n_shared_edges"],
                "Pred. t1 (s)": _fmt(row["predicted_arrival_rank1_s"], 0),
                "Pred. t2 (s)": _fmt(row["predicted_arrival_rank2_s"], 0),
                "Med. sim. t1 (s)": _fmt(row["median_new_arrival_rank1_s"], 1),
                "Med. sim. t2 (s)": _fmt(row["median_new_arrival_rank2_s"], 1),
                "Med. e1 (Wh)": _fmt(row["median_new_error1_wh"]),
                "Med. e2 (Wh)": _fmt(row["median_new_error2_wh"]),
                "Reversals": row["n_new_reversals"],
            })
        tables["ST08_route_characteristics"] = {
            "caption": "Sealed-route characteristics for the six rush-hour pairs with the investigated destination ordering.",
            "note": (
                "All six first-ranked routes share 16 consecutive terminal road segments ending at Massira Corner. "
                "All six second-ranked routes share 12 consecutive terminal segments ending at Afriquia Panoramique. "
                "Within-pair shared-edge counts are smaller. Trajectory summaries use screen-wave tripinfo and battery exports. "
                "Shared corridors do not by themselves identify a causal mechanism."
            ),
            "header": list(st08_rows[0]),
            "rows": st08_rows,
        }

        rounding = _read_json(ANALYSIS / "rounding_summary.json")
        st09_rows = [{
            "Lost ranks": rounding["n_lost_ranks"],
            "Lost first": rounding["n_lost_first"],
            "Lost second": rounding["n_lost_second"],
            "Median movement (s)": _fmt(rounding["movement_penalty"]["median"], 4),
            "Median grouped (s)": _fmt(rounding["grouped_penalty"]["median"], 4),
            "Median reduction (%)": _fmt(rounding["median_reduction_from_unrounded_medians_pct"], 2),
            "Median paired reduction (s)": _fmt(rounding["paired_reduction_s"]["median"], 1),
            "Paired reduction IQR (s)": _fmt(rounding["paired_reduction_s"]["iqr"], 1),
            "Grouped deadline": f"{rounding['n_grouped_deadline_feasible']}/31",
        }]
        tables["ST09_rounding_paired"] = {
            "caption": "Paired fixed-route rounding penalties on ranks lost from 1 s to 5 s.",
            "note": rounding["limitation"] + " The percentage reduction uses the unrounded medians.",
            "header": list(st09_rows[0]),
            "rows": st09_rows,
        }

    main_dir = CATALOG / "tables" / "main"
    supp_dir = CATALOG / "tables" / "supplementary"
    for key, spec in tables.items():
        folder = supp_dir if key.startswith("ST") else main_dir
        _write_csv(folder / f"{key}.csv", spec["header"], spec["rows"])
        _write_text(folder / f"{key}.md",
                    f"# {key.replace('_', ' ')}\n\n{spec['caption']}\n\n{_md_table(spec['header'], spec['rows'])}\n\n*{spec['note']}*\n")
    return tables


def _load_md_table(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    body = [line for line in lines if line.strip()]
    caption = body[1]
    note = ""
    table_lines = []
    for line in body[2:]:
        if line.startswith("|"):
            table_lines.append(line)
        elif line.startswith("*") and line.endswith("*"):
            note = line.strip("*")
    header = [cell.strip() for cell in table_lines[0].strip("|").split("|")]
    rows = []
    for line in table_lines[2:]:
        values = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(dict(zip(header, values)))
    return {"caption": caption, "note": note, "header": header, "rows": rows}


def write_combined_docx(revision_tables):
    from dart_ev.flagship.manuscript_gallery import write_docx

    tables = {}
    for folder in (CATALOG / "tables" / "main", CATALOG / "tables" / "supplementary"):
        for path in sorted(folder.glob("*.md")):
            key = path.stem
            if key in revision_tables:
                continue
            tables[key] = _load_md_table(path)
    tables.update(revision_tables)
    write_docx(CATALOG / "tables" / "Manuscript_Tables.docx", tables)
    return tables


def write_captions_append(tables=None):
    captions = {
        "F11": "Distribution of additional model energy required for a second distinct charging site on the original 600 s panel. Points are complete origin-condition pairs. Panel (a) is normal traffic. Panel (b) is rush hour.",
        "F12": "Model energy gap against the difference of simulated first-minus-second prediction errors. The dashed line is the ranking-reversal boundary. Panel (a) is the original held-out realization. Open rings mark reversals. Panel (b) shows the ten later independent realizations; those routes share a realization and are not independent experimental units.",
        "F13": "Direct common-charge joint success at the second-site threshold plus 50 Wh. Panel (a) is normal traffic. Panel (b) is rush hour. Points are the ten additional realizations. The dashed line is the original held-out realization.",
        "F14": "Accessibility as a function of departure energy and planning resolution on 64 origin-condition cases at a 300 s deadline. Panels (a) and (c) use a linear energy axis over 1,742–2,000 Wh. Panels (b) and (d) show the full-battery reference at 26,800 Wh separately.",
        "F15": "Fixed-route rounding diagnostic. Panel (a) shows accumulated movement-level penalties on retained witnesses. Panel (b) pairs movement-level and grouped penalties on ranks that are finite at 1 s and lost at 5 s. Energy samples and destinations are frozen.",
        "F16": "Systematic ranking reversals on rush-hour pairs whose predicted order is Massira Corner then Afriquia Panoramique. Panel (a) plots model energy gap against the signed error difference; the dashed line is the reversal boundary. Faint points are individual realizations and filled points are pair medians. Panel (b) shows reversal margins ordered by increasing model gap. The dashed line is zero.",
    }
    path = CATALOG / "CAPTIONS.md"
    text = path.read_text(encoding="utf-8")
    for key, caption in captions.items():
        marker = f"## Figure {key}"
        block = f"{marker}\n\n{caption}\n"
        if marker in text:
            start = text.index(marker)
            rest = text[start + len(marker):]
            nxt = rest.find("\n## ")
            end = start + len(marker) + (nxt if nxt >= 0 else len(rest))
            text = text[:start] + block + "\n" + ("" if nxt < 0 else rest[nxt + 1:])
        else:
            text = text.rstrip() + "\n\n" + block + "\n"
    if tables:
        for key, spec in tables.items():
            marker = f"## Table {key.split('_')[0]}"
            block = f"{marker}\n\n{spec['caption']}\n\n{spec['note']}\n"
            if marker in text:
                start = text.index(marker)
                rest = text[start + len(marker):]
                nxt = rest.find("\n## ")
                text = text[:start] + block + "\n" + ("" if nxt < 0 else rest[nxt + 1:])
            else:
                text = text.rstrip() + "\n\n" + block + "\n"
    _write_text(path, text if text.endswith("\n") else text + "\n")


def build(include_traffic=True):
    style()
    source = CATALOG / "source_data"
    source.mkdir(parents=True, exist_ok=True)
    fig_f11(source)
    fig_f12(source)
    if include_traffic and (REV / "traffic" / "realization_summaries.csv").is_file():
        fig_f13(source)
    fig_f14(source)
    fig_f15(source)
    if (ANALYSIS / "reversal_focus_pairs.csv").is_file():
        fig_f16(source)
    tables = write_tables()
    write_combined_docx(tables)
    write_captions_append(tables)
    return tables


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-traffic", action="store_true")
    args = parser.parse_args(argv)
    build(include_traffic=not args.no_traffic)
    print("wrote revision catalog assets")


if __name__ == "__main__":
    main()
