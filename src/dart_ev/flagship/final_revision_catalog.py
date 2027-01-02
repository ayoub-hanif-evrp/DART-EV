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
)
NEW_SUPP = ("F15_rounding_penalties",)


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
    summary_path = REV / "traffic" / "realization_summaries.csv"
    if not summary_path.is_file():
        raise SystemExit("traffic realization summaries are missing")
    rows = _read_csv(summary_path)
    fig, axes = plt.subplots(1, 2, figsize=(W2, 72 * MM), sharey=True)
    source_rows = []
    for ax, condition, color, letter in (
        (axes[0], "normal", C_NORMAL, "a"),
        (axes[1], "rush_hour", C_RUSH, "b"),
    ):
        subset = [row for row in rows if row["condition"] == condition]
        x = np.arange(len(subset))
        both = [int(row["n_direct_both"]) for row in subset]
        complete = [int(row["n_complete_pairs"]) for row in subset]
        ax.bar(x, complete, color=GRID, width=0.7, label="Complete pairs")
        ax.bar(x, both, color=color, width=0.7, label="Direct both-pass at +50 Wh")
        ax.set_xticks(x)
        ax.set_xticklabels([row["realization"] for row in subset], rotation=0)
        ax.set_xlabel("Traffic realization")
        ax.set_ylim(0, 26)
        panel(ax, letter)
        for row in subset:
            source_rows.append(row)
    axes[0].set_ylabel("Pairs")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="lower center", ncol=2,
               bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, CATALOG / "figures/main", "F13_realization_common_charge")
    header = list(source_rows[0]) if source_rows else ["realization"]
    _write_csv(source / "F13_realization_common_charge.csv", header, source_rows)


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

    lost_move = [float(row["movement_penalty_s"]) for row in lost]
    lost_group = [float(row["grouped_penalty_s"]) for row in lost]
    axes[1].scatter(lost_move, lost_group, s=18, color=C_RUSH, linewidths=0)
    limit = max(lost_move + lost_group + [1])
    axes[1].plot([0, limit], [0, limit], color=REF, linewidth=0.8, linestyle="--")
    axes[1].set_xlabel("Movement-level penalty on lost ranks (s)")
    axes[1].set_ylabel("Grouped penalty on lost ranks (s)")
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
        "F13": "Direct common-charge outcomes at the second-site threshold plus 50 Wh across independent traffic realizations. Bars show complete pairs and pairs in which both prescribed routes pass. Each bar is one realization.",
        "F14": "Accessibility as a function of departure energy and planning resolution on 64 origin-condition cases at a 300 s deadline. Panels (a) and (c) use a linear energy axis over 1,742–2,000 Wh. Panels (b) and (d) show the full-battery reference at 26,800 Wh separately.",
        "F15": "Fixed-route rounding diagnostic. Panel (a) shows accumulated movement-level penalties on retained witnesses. Panel (b) compares movement-level and grouped penalties on ranks that are finite at 1 s and lost at 5 s. Energy samples and destinations are frozen.",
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
