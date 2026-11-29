"""Render the six Stage 8 figures from numerical evidence sources."""

from __future__ import annotations

import csv

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from dart_ev.stage7.common import read, save, sha
from dart_ev.stage8.inputs import OLD, OUT, REPORTS, ROOT

OUT_DIR = OUT / "figures"
DATA = OUT / "figure_data"
BLUE, TEAL, ORANGE, PURPLE = "#195984", "#12796B", "#B64D27", "#744B8C"
INK, GRAY, LIGHT = "#1D2631", "#738392", "#DFE7EC"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.labelcolor": INK,
        "text.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GRAY,
        "axes.titleweight": "semibold",
        "axes.titlepad": 8,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "savefig.facecolor": "white",
    }
)


def source(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def grid(axis, direction="y"):
    axis.grid(axis=direction, color=LIGHT, lw=0.65)
    axis.set_axisbelow(True)


def scope():
    return "fresh U2" if read(OUT / "lock.json")["go"] else "exposed Stage 7"


def number(rows, key):
    return np.array([float(r[key]) for r in rows])


def interval(ax, y, rows, metric, *, low="t95_lo", high="t95_hi", color=BLUE):
    value = number(rows, f"{metric}_lower")
    left = number(rows, f"{metric}_{low}")
    right = number(rows, f"{metric}_{high}")
    ax.errorbar(
        value,
        y,
        xerr=np.vstack((np.maximum(0, value - left), np.maximum(0, right - value))),
        fmt="o",
        ms=4.3,
        capsize=2.5,
        lw=1.1,
        color=color,
    )
    ax.axvline(0, color=GRAY, lw=0.8)
    grid(ax, "x")


def critical():
    rows = source("critical_soc_curves")
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained", sharex=True)
    for j, sites in enumerate(("1", "2")):
        sorted_rows = sorted(
            (r for r in rows if r["sites"] == sites), key=lambda x: float(x["soc"])
        )
        x = 100 * number(sorted_rows, "soc")
        for arm, color in (("R", BLUE), ("U2", ORANGE)):
            lo, hi = (number(sorted_rows, f"{arm}_{bound}") for bound in ("lo", "hi"))
            axes[0, j].step(
                x,
                lo,
                where="post",
                color=color,
                ls="-" if arm == "R" else "--",
                label=arm,
            )
            axes[0, j].fill_between(x, lo, hi, step="post", color=color, alpha=0.15)
        axes[0, j].set(
            title=f"{'AB'[j]}  At least {sites} distinct site{'s' if j else ''}",
            ylim=(0, 102),
            ylabel="Reachable menus (%)",
        )
        d = axes[1, j]
        d.fill_between(
            x,
            number(sorted_rows, "t95_lo"),
            number(sorted_rows, "t95_hi"),
            step="post",
            color=PURPLE,
            alpha=0.13,
            label="Paired 95% interval envelope",
        )
        d.fill_between(
            x,
            number(sorted_rows, "diff_lo"),
            number(sorted_rows, "diff_hi"),
            step="post",
            color=PURPLE,
            alpha=0.32,
            label="Identification bounds",
        )
        d.step(x, number(sorted_rows, "diff_lo"), where="post", color=PURPLE, lw=1.1)
        d.axhline(0, color=GRAY, lw=0.8)
        d.set(
            title=f"{'CD'[j]}  Paired U2 minus R",
            ylabel="Accessibility difference (pp)",
            xlabel="Departure SOC (%)",
            xlim=(6, 15),
        )
        for ax in axes[:, j]:
            grid(ax)
    axes[0, 0].legend(loc="upper left", title="Feasibility bounds shaded", fontsize=8)
    axes[1, 0].legend(loc="best", fontsize=7.9)
    fig.suptitle(
        "Continuous critical-SOC accessibility · exposed Stage 7 · 20 independent paired draws",
        fontsize=13,
    )
    return fig


def predictor_errors():
    rows = [r for r in source("critical_soc_predictors") if r["Arm"] == "U2"]
    order = (
        "Distance",
        "Bias-corrected distance",
        "Historical point",
        "Entry point",
        "Global correction",
        "Adaptive k=4",
        "Adaptive k=12",
    )
    rows = [next(r for r in rows if r["Energy predictor"] == name) for name in order]
    y = np.arange(len(rows))
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.5), layout="constrained", sharey=True)
    for i, (ax, column, heading, color) in enumerate(
        zip(
            axes,
            ("mae_pp", "false_feasible", "false_infeasible"),
            ("Critical-SOC MAE", "False-feasible area", "False-infeasible area"),
            (BLUE, ORANGE, TEAL),
            strict=True,
        )
    ):
        ax.barh(y, number(rows, column), color=color, alpha=0.87, height=0.6)
        ax.set(
            title=f"{'ABC'[i]}  {heading}",
            xlabel="SOC error (pp)" if i == 0 else "Share of 6–15% SOC interval (%)",
        )
        ax.set_yticks(y, order, fontsize=9)
        grid(ax, "x")
    axes[0].invert_yaxis()
    fig.suptitle(
        f"Energy threshold errors · exposed Stage 7 U2 · {rows[0]['Valid routes']} valid replay records across 20 draws",
        fontsize=12.6,
    )
    return fig


def frontier():
    rows = source("validation_frontier")
    ref = next(r for r in rows if r["Role"] == "locked D")
    selected = next(r for r in rows if r["Role"] == "locked policy")
    groups = {
        "fixed": (GRAY, "o"),
        "point": (TEAL, "v"),
        "legacy": (PURPLE, "x"),
        "distance-margin": (BLUE, "s"),
        "distance-global": (ORANGE, "P"),
        "crm-global": (TEAL, "d"),
        "crm-k4": (PURPLE, "^"),
        "crm-k12": (BLUE, "<"),
    }
    fig, (left, right) = plt.subplots(1, 2, figsize=(12.2, 5.1), layout="constrained")
    for name, (color, marker) in groups.items():
        values = [r for r in rows if r["Family"] == name]
        if values:
            left.scatter(
                number(values, "Safe lower (%)"),
                number(values, "Breach upper (%)"),
                color=color,
                marker=marker,
                s=36,
                alpha=0.67,
                label=name,
            )
        if (
            values
            and values[0]["Margin (Wh)"]
            and name not in ("fixed", "point", "legacy")
        ):
            values.sort(key=lambda r: float(r["Margin (Wh)"]))
            right.plot(
                number(values, "Margin (Wh)"),
                number(values, "Acceptance (%)"),
                color=color,
                marker=marker,
                markersize=4,
                lw=1.35,
                alpha=0.9,
                label=name,
            )
    safe = float(ref["Safe lower (%)"])
    violation = float(ref["Breach upper (%)"])
    left.add_patch(
        Rectangle(
            (safe - 5, -0.45),
            100 - safe + 5,
            violation - 3 + 0.45,
            alpha=0.09,
            color=TEAL,
            zorder=0,
        )
    )
    left.axvline(safe - 5, color=TEAL, lw=0.75, ls="--")
    left.axhline(violation - 3, color=TEAL, lw=0.75, ls="--")
    for row, color, shift in ((ref, BLUE, (6, 9)), (selected, ORANGE, (6, -13))):
        x, y = float(row["Safe lower (%)"]), float(row["Breach upper (%)"])
        left.scatter(x, y, s=115, facecolor="none", edgecolor=color, lw=1.6)
        left.annotate(
            row["Method"],
            (x, y),
            xytext=shift,
            textcoords="offset points",
            fontsize=8.2,
            color=color,
        )
    calibrated = [
        r
        for r in rows
        if r["Role"] == "family operating point"
        and r["Family"] in ("distance-margin", "distance-global")
    ]
    for row in calibrated:
        left.scatter(
            float(row["Safe lower (%)"]),
            float(row["Breach upper (%)"]),
            marker="s",
            s=84,
            facecolor="none",
            edgecolor=ORANGE,
            lw=0.8,
        )
    observed_safe = number(rows, "Safe lower (%)")
    left.set(
        title="A  Registered safety–access operating points",
        xlabel="Verified safe access lower (%)",
        ylabel="Reserve breach upper (%)",
        xlim=(max(0, min(observed_safe) - 5), min(100, max(observed_safe) + 10)),
    )
    left.legend(ncol=2, loc="upper left", fontsize=7.3)
    right.set(
        title="B  Acceptance across each margin family",
        xlabel="Added margin (Wh)",
        ylabel="Chosen routes (%)",
        ylim=(0, 103),
    )
    right.legend(loc="lower left", fontsize=7.9, ncol=2)
    for ax in (left, right):
        grid(ax)
    fig.suptitle(
        f"Development frontier · 8 R/U1 draws · {ref['Requests']} primary requests per operating point",
        fontsize=13,
    )
    return fig


def common_methods(lock):
    return list(
        dict.fromkeys(
            [
                lock["reference"],
                "HT-distance",
                lock["chosen"],
                "historical-point",
                "distance-global-0",
                "crm-global-0",
                "crm-k4-0",
                "proposed",
            ]
        )
    )


def outcomes():
    lock = read(OUT / "lock.json")
    base, chosen = lock["reference"], lock["chosen"]
    available = {
        r["method"]: r
        for r in source("policy_absolute")
        if r["scope"] == scope() and r["arm"] == "U2"
    }
    rows = [available[name] for name in common_methods(lock) if name in available]
    fig, axes = plt.subplots(
        1,
        3,
        figsize=(13.2, 5.4),
        layout="constrained",
        gridspec_kw={"width_ratios": [1.45, 1, 1]},
    )
    y = np.arange(len(rows))
    offsets = np.zeros(len(rows))
    fields = [
        (number(rows, "S_lo"), TEAL, "Verified safe"),
        (number(rows, "V_lo"), ORANGE, "Reserve breach"),
        (number(rows, "A"), BLUE, "Abstained"),
        (
            100 * number(rows, "safe_unknown") / number(rows, "n"),
            GRAY,
            "Outcome unknown",
        ),
    ]
    fields.append(
        (
            np.maximum(0, 100 - sum(f[0] for f in fields)),
            "#D3BF95",
            "Other known failure",
        )
    )
    for values, color, label in fields:
        axes[0].barh(y, values, left=offsets, height=0.66, color=color, label=label)
        offsets += values
    axes[0].set(
        title="A  All-request outcomes", xlabel="Share of requests (%)", xlim=(0, 100)
    )
    axes[0].set_yticks(y, [r["method"] for r in rows], fontsize=8.5)
    axes[0].invert_yaxis()
    axes[0].legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=7.4
    )
    grid(axes[0], "x")
    comparisons = {
        r["comparator"]: r for r in source("policy_paired") if r["scope"] == scope()
    }
    selected = [comparisons[r["method"]] for r in rows if r["method"] != chosen]
    for ax, metric, title in zip(
        axes[1:],
        ("dS", "dV"),
        ("B  Safe access difference", "C  Reserve breaches avoided"),
        strict=True,
    ):
        interval(ax, np.arange(len(selected)), selected, metric)
        ax.set_yticks(
            np.arange(len(selected)), [r["comparator"] for r in selected], fontsize=8
        )
        ax.invert_yaxis()
        ax.set(
            title=title,
            xlabel=f"{'Policy minus comparator' if metric == 'dS' else 'Comparator minus policy'} (pp)",
        )
        ax.axvline(-5 if metric == "dS" else 3, color=ORANGE, ls="--", lw=0.8)
    fig.suptitle(
        f"{chosen} against locked {base} · {scope()} · {rows[0]['n']} requests · {selected[0]['draws']} draws",
        fontsize=13,
    )
    return fig


def robustness():
    rows = [
        r
        for r in source("policy_robustness")
        if r["scope"] == scope()
        and r["arm"] == "U2"
        and r["group"] != "complete reachable menus"
    ]
    origins = sorted(r["group"] for r in rows if r["group"].startswith("origin "))
    ordering = (
        ["primary band", "known oracle reachable"]
        + sorted(
            (r["group"] for r in rows if r["group"].startswith("SOC ")),
            key=lambda s: float(s[4:-1]),
        )
        + origins
        + sorted(r["group"] for r in rows if r["group"].startswith("demand "))
    )
    ordered = [next(r for r in rows if r["group"] == name) for name in ordering]
    prior = set(read(OLD / "geometry-panel-v1.json")["heldout_origins"])
    labels = [
        r["group"].replace("rush_hour", "rush hour").replace("demand ", "")
        if not r["group"].startswith("origin ")
        else f"O{origins.index(r['group']) + 1}  ({r['group'][7:]})"
        + ("  ·  held-out" if r["group"][7:] in prior else "")
        for r in ordered
    ]
    fig, axes = plt.subplots(
        1, 2, figsize=(11.8, 7.2), layout="constrained", sharey=True
    )
    for ax, metric, title in zip(
        axes,
        ("dS", "dV"),
        ("A  Safe access", "B  Reserve breaches avoided"),
        strict=True,
    ):
        compact = [r | {f"{metric}_lower": r[f"{metric}_mean"]} for r in ordered]
        interval(ax, np.arange(len(ordered)), compact, metric, low="lo", high="hi")
        ax.set(title=title, xlabel="Conservative paired effect (pp)")
        ax.axvline(-5 if metric == "dS" else 3, color=ORANGE, ls="--", lw=0.8)
    axes[0].set_yticks(
        np.arange(len(ordered)),
        [
            f"{lab}  ·  {r['draws']} draws"
            for lab, r in zip(labels, ordered, strict=True)
        ],
        fontsize=8.5,
    )
    axes[0].invert_yaxis()
    fig.suptitle(
        f"SOC, origin and demand sensitivity · {scope()} · descriptive 95% paired intervals",
        fontsize=13,
    )
    return fig


def mechanisms():
    lock = read(OUT / "lock.json")
    rows = [r for r in source("policy_paired") if r["scope"] == scope()]
    chosen = lock["chosen"]
    desired = [
        lock["reference"],
        "historical-point",
        "crm-global-0",
        "crm-k4-0",
        "crm-k12-0",
        "distance-global-0",
        "selected-ranking-ablation",
        "crm-entry-ranking-ablation",
        "proposed",
    ]
    mapped = {r["comparator"]: r for r in rows}
    sampled = [mapped[name] for name in dict.fromkeys(desired) if name in mapped]
    labels = [r["comparator"] for r in sampled]
    fig, (first, last) = plt.subplots(1, 2, figsize=(11.5, 5.2), layout="constrained")
    y = np.arange(len(labels))
    first.hlines(y, 0, number(sampled, "changed_pct"), color=BLUE, lw=1.05, alpha=0.65)
    first.scatter(
        number(sampled, "changed_pct"),
        y,
        color=BLUE,
        s=33,
        label="First choice changed",
    )
    first.scatter(
        number(sampled, "recovered_pct"),
        y,
        color=TEAL,
        s=40,
        marker="|",
        label="Comparator abstention recovered",
    )
    first.set_yticks(y, labels, fontsize=8.5)
    first.invert_yaxis()
    first.set(
        title="A  Changes relative to the locked policy",
        xlabel="Share of primary requests (%)",
        xlim=(-1, 104),
    )
    first.legend(loc="lower right", fontsize=8)
    events = source("policy_shortfalls")
    absent = []
    for method, color in (
        (lock["reference"], BLUE),
        (chosen, ORANGE),
        ("historical-point", TEAL),
        ("distance-global-0", PURPLE),
    ):
        values = sorted(
            float(r["shortfall_wh"]) for r in events if r["method"] == method
        )
        if not values:
            absent.append(method)
            continue
        last.step(
            [0, *values],
            [0, *np.arange(1, len(values) + 1) * 100 / len(values)],
            where="post",
            color=color,
            lw=1.7,
            label=f"{method} (n={len(values)})",
        )
    for name in absent:
        last.plot([], [], " ", label=f"{name} (0 verified breaches)")
    last.set(
        title="B  Severity among verified breaches",
        xlabel="Reserve shortfall (Wh)",
        ylabel="Cumulative share (%)",
        ylim=(0, 103),
    )
    last.legend(loc="lower right", fontsize=7.9)
    grid(first, "x")
    grid(last)
    fig.suptitle(
        f"Decision ablations and reserve shortfall · {scope()} · selected {chosen}",
        fontsize=13,
    )
    return fig


FIGURES = (
    (
        "fig01_critical_soc_accessibility",
        critical,
        (
            "critical_soc_curves",
            "critical_soc_draw_areas",
            "critical_soc_site_thresholds",
        ),
    ),
    (
        "fig02_energy_threshold_errors",
        predictor_errors,
        ("critical_soc_predictors", "critical_soc_errors"),
    ),
    ("fig03_validation_safety_access_frontier", frontier, ("validation_frontier",)),
    ("fig04_locked_policy_outcomes", outcomes, ("policy_absolute", "policy_paired")),
    ("fig05_soc_and_origin_robustness", robustness, ("policy_robustness",)),
    (
        "fig06_ablation_and_decision_mechanism",
        mechanisms,
        ("policy_paired", "policy_shortfalls"),
    ),
)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    result = {}
    lines = [
        "# Stage 8 figure index",
        "",
        "All PNGs use 320 DPI and have PDF vector companions.",
        "",
        "| Figure | PNG | PDF | Plotted sources |",
        "|---|---|---|---|",
    ]
    for stem, function, inputs in FIGURES:
        figure = function()
        for suffix in ("png", "pdf"):
            path = OUT_DIR / f"{stem}.{suffix}"
            extra = (
                {"metadata": {"CreationDate": None, "ModDate": None}}
                if suffix == "pdf"
                else {}
            )
            figure.savefig(path, dpi=320, bbox_inches="tight", pad_inches=0.10, **extra)
            result[path.relative_to(ROOT).as_posix()] = sha(path)
        plt.close(figure)
        links = []
        for name in inputs:
            path = DATA / f"{name}.csv"
            result[path.relative_to(ROOT).as_posix()] = sha(path)
            links.append(f"[{name}](../../results/stage8/figure_data/{name}.csv)")
        lines.append(
            f"| {stem} | [PNG](../../results/stage8/figures/{stem}.png) | "
            f"[PDF](../../results/stage8/figures/{stem}.pdf) | "
            + " · ".join(links)
            + " |"
        )
    (REPORTS / "FIGURE_INDEX.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    save(OUT_DIR / "hashes.json", result)
    print("Rendered all six Stage 8 figures", flush=True)


if __name__ == "__main__":
    main()
