"""Deterministic PNG renderer for the final DART-EV presentation package."""

from collections import defaultdict
from statistics import median
import json

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np

from dart_ev.incremental.schema import read
from .release_analysis import PRIOR, SOURCE

BLUE = "#17658a"
ORANGE = "#b65024"
SLATE = "#5f6f7c"
INK = "#202d37"
PALE = "#dde3e8"
TEAL = "#327e77"
PURPLE = "#6b5b95"
GOLD = "#a67c2a"
RESERVE_WH = 1340.0


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
        "axes.edgecolor": "#a2aeb7", "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
        "legend.fontsize": 8.0, "legend.frameon": False, "axes.linewidth": 0.65,
        "savefig.facecolor": "white", "figure.facecolor": "white",
    })


def save(folder, key, fig):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / (key + ".png"), dpi=450)
    plt.close(fig)


def panel(ax, label, title):
    ax.set_title(f"{label}  {title}", loc="left", fontweight="semibold", pad=8)


def horizontal_grid(ax):
    ax.set_axisbelow(True)
    ax.grid(True, axis="y", color="#e9edf0", linewidth=0.6)


def vertical_grid(ax):
    ax.set_axisbelow(True)
    ax.grid(True, axis="x", color="#e9edf0", linewidth=0.6)


def _halo(ax, x, y, text, **kw):
    ax.annotate(text, (x, y), path_effects=[],
                bbox={"fc": "white", "ec": "none", "alpha": 0.88, "pad": 0.55}, **kw)


def schematic(folder):
    """F01 — what DART-EV computes and repairs (illustrative toy values)."""
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.55), layout="constrained")
    capacity = "Capacity / reserve / deadline fixed in the finite model"
    for n, ax in enumerate(axes):
        ax.set(xlim=(-0.45, 2.55), ylim=(-0.95, 1.05))
        ax.axis("off")
        panel(ax, chr(97 + n), "Before revision" if n == 0 else "After local revision")
        positions = [(0, 0), (1, 0), (2, 0.45), (2, -0.45)]
        labels = ("O", "J", "A", "B")
        costs = (("+2", "+3", "+4"), ("+2", "+3", "+6"))[n]
        for j, (a, b) in enumerate(((0, 1), (1, 2), (1, 3))):
            x, y = positions[a]
            u, v = positions[b]
            dirty = n == 1 and j == 2
            ax.annotate("", xy=(u - 0.14, v), xytext=(x + 0.14, y),
                        arrowprops={"arrowstyle": "->", "color": ORANGE if dirty else SLATE,
                                    "lw": 1.55, "linestyle": "--" if dirty else "-"})
            ax.text((x + u) / 2, (y + v) / 2 + (0.12 if j < 2 else -0.20),
                    f"{costs[j]} Wh", color=ORANGE if dirty else INK, ha="center", fontsize=8.1)
        for j, (x, y) in enumerate(positions):
            color = ORANGE if n and j < 2 else BLUE if j < 2 else SLATE
            ax.scatter(x, y, s=250, facecolors="white", edgecolors=color, zorder=4, linewidths=1.2)
            ax.text(x, y, labels[j], ha="center", va="center", weight="bold", color=color, zorder=5)
        # Forward travel note
        ax.text(0.5, 0.72, "travel →", color=SLATE, fontsize=7.5, ha="center")
        # Backward threshold labels under nodes
        ax.text(0, -0.38, "labels A,B\n7, 8 Wh" if n == 0 else "labels A,B\n7, 10 Wh",
                ha="center", fontsize=7.8, color=ORANGE if n else INK)
        ax.text(1, -0.42, "5, 6 Wh" if n == 0 else "5, 8 Wh", ha="center", fontsize=7.8,
                color=ORANGE if n else INK)
        ax.text(2, 0.72, "site A\n2 Wh", ha="center", fontsize=7.6)
        ax.text(2, -0.78, "site B\n2 Wh", ha="center", fontsize=7.6)
        if n == 0:
            ax.text(1.15, 1.0, "threshold ←", color=SLATE, fontsize=7.5, ha="left")
        else:
            ax.text(0.05, 0.95, "changed arc; ancestors repaired", color=ORANGE, fontsize=7.4)
    # Top-k note as a compact third-site illustration under the figure via fig text
    fig.text(0.5, 0.02,
             f"{capacity}. Top-k keeps the k lowest distinct-site thresholds (here k=2); a third candidate is discarded.",
             ha="center", fontsize=7.6, color=SLATE)
    save(folder, "F01_method", fig)


def study_area(folder):
    """F02 — georeferenced Casablanca study map from pinned lon/lat deposit."""
    geo = read(PRIOR / "study_map_lonlat.json")
    shapes = {e: np.asarray(p) for e, p in geo["shapes_lonlat"].items()}
    segs = [p for p in shapes.values() if len(p) >= 2]
    b = geo["bounds_lonlat"]
    city = geo["projection"]["city_origBoundary"]

    fig = plt.figure(figsize=(6.9, 5.35), layout="constrained")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.05, 2.35], wspace=0.08)
    ax_loc = fig.add_subplot(gs[0, 0])
    ax = fig.add_subplot(gs[0, 1])

    # Locator: verified SUMO city footprint + study box (no invented coastline)
    ax_loc.add_patch(Rectangle((city[0], city[1]), city[2] - city[0], city[3] - city[1],
                               facecolor="#f2f4f6", edgecolor=SLATE, lw=0.9, zorder=1))
    ax_loc.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                               facecolor="#d7e6ef", edgecolor=BLUE, lw=1.4, zorder=2))
    ax_loc.scatter([-7.589], [33.573], c=ORANGE, s=18, zorder=3)
    ax_loc.text(-7.575, 33.590, "Casablanca", ha="left", fontsize=8, color=INK)
    ax_loc.text(-7.600, 33.525, "Morocco", ha="center", fontsize=8.5, weight="semibold")
    ax_loc.text(city[0] - 0.004, 0.5 * (city[1] + city[3]), "Atlantic",
                ha="right", va="center", fontsize=7.2, color=SLATE, rotation=90)
    ax_loc.text(0.5 * (b[0] + b[2]), b[3] + 0.003, "study footprint",
                ha="center", fontsize=7.0, color=BLUE)
    ax_loc.set_xlim(city[0] - 0.01, city[2] + 0.01)
    ax_loc.set_ylim(city[1] - 0.008, city[3] + 0.01)
    ax_loc.set_aspect("equal")
    ax_loc.set_xlabel("Longitude")
    ax_loc.set_ylabel("Latitude")
    panel(ax_loc, "a", "Locator")
    ax_loc.tick_params(labelsize=7.2)

    # Detail network
    ax.add_collection(LineCollection(segs, colors="#c5ced6", linewidths=0.28, zorder=1))
    ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False,
                           edgecolor="#9aa7b2", lw=0.8, linestyle=(0, (2, 2)), zorder=2))
    styles = {"U1": (ORANGE, "-", 2.35), "U2": (GOLD, "--", 2.35)}
    for key, item in geo["corridors"].items():
        color, ls, lw = styles[key]
        ax.add_collection(LineCollection([np.asarray(p) for p in item["polylines"]],
                                         colors=color, linewidths=lw, linestyles=ls, zorder=4))
        mid = np.asarray(item["polylines"][0][len(item["polylines"][0]) // 2])
        _halo(ax, mid[0], mid[1], key, textcoords="offset points",
              xytext=(6, 4), fontsize=8, color=color, weight="semibold", ha="left")
    for o in geo["origins"]:
        x, y = o["lonlat"]
        ax.scatter(x, y, c=BLUE, s=22, edgecolor="white", lw=0.45, zorder=5)
        _halo(ax, x, y, o["id"], textcoords="offset points", xytext=(4, 3),
              fontsize=7.4, color=BLUE, ha="left")
    station_offsets = {"S1": (6, 6), "S2": (5, -9), "S3": (-18, -8)}
    for st in geo["stations"]:
        x, y = st["lonlat"]
        ax.scatter(x, y, marker="^", s=48, c=INK, edgecolor="white", lw=0.45, zorder=6)
        dx, dy = station_offsets.get(st["id"], (5, -8))
        _halo(ax, x, y, st["id"], textcoords="offset points", xytext=(dx, dy),
              fontsize=7.6, color=INK, ha="left", weight="semibold")

    # Scale bar ~1 km at mid-latitude
    mid_lat = 0.5 * (b[1] + b[3])
    km_lon = 1.0 / (111.0 * np.cos(np.radians(mid_lat)))
    x_s = b[0] + 0.0025
    y_s = b[1] + 0.0035
    ax.plot([x_s, x_s + km_lon], [y_s, y_s], color=INK, lw=1.5)
    ax.text(x_s + 0.5 * km_lon, y_s + 0.0012, "1 km", ha="center", fontsize=7.5)
    # North arrow
    ax.annotate("N", xy=(b[2] - 0.003, b[3] - 0.004), xytext=(b[2] - 0.003, b[3] - 0.014),
                ha="center", va="top", weight="semibold", fontsize=8,
                arrowprops={"arrowstyle": "-|>", "lw": 0.9, "color": INK})

    # Corridor zoom inset
    u1 = np.vstack([np.asarray(p) for p in geo["corridors"]["U1"]["polylines"]])
    u2 = np.vstack([np.asarray(p) for p in geo["corridors"]["U2"]["polylines"]])
    both = np.vstack([u1, u2])
    pad = 0.0018
    axins = ax.inset_axes([0.58, 0.02, 0.40, 0.28])
    axins.add_collection(LineCollection(segs, colors="#d5dce3", linewidths=0.2, zorder=1))
    axins.add_collection(LineCollection([np.asarray(p) for p in geo["corridors"]["U1"]["polylines"]],
                                        colors=ORANGE, linewidths=2.0, zorder=3))
    axins.add_collection(LineCollection([np.asarray(p) for p in geo["corridors"]["U2"]["polylines"]],
                                        colors=GOLD, linewidths=2.0, linestyles="--", zorder=3))
    axins.set_xlim(both[:, 0].min() - pad, both[:, 0].max() + pad)
    axins.set_ylim(both[:, 1].min() - pad, both[:, 1].max() + pad)
    axins.set_aspect("equal")
    axins.set_xticks([]); axins.set_yticks([])
    axins.set_title("U1 / U2 speed corridors", fontsize=7.0, pad=2)
    ax.indicate_inset_zoom(axins, edgecolor=SLATE)

    ax.set_xlim(b[0] - 0.0015, b[2] + 0.004)
    ax.set_ylim(b[1] - 0.0015, b[3] + 0.002)
    ax.set_aspect("equal")
    ax.axis("off")
    panel(ax, "b", "Study network")

    handles = [
        Line2D([], [], marker="o", linestyle="none", color=BLUE, label="Origin O1–O8", ms=5),
        Line2D([], [], marker="^", linestyle="none", color=INK, label="Approach proxy S1–S3", ms=6),
        Line2D([], [], color=ORANGE, label="U1 speed restriction", lw=2),
        Line2D([], [], color=GOLD, linestyle="--", label="U2 speed restriction", lw=2),
        Line2D([], [], color="#9aa7b2", linestyle=(0, (2, 2)), label="Study bounding box", lw=1),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, handlelength=1.8)
    fig.text(0.5, 0.01,
             "Casablanca-SUMO v2.2 / OSM-derived (CC BY 4.0). S1 Afriquia Panoramique, S2 Marina Shopping, "
             "S3 Massira Corner are street-approach proxies, not operational chargers. "
             "Dashed box is the metric bounding extent of the analyzed passenger graph, not a city boundary.",
             ha="center", fontsize=6.8, color=SLATE)
    save(folder, "F02_study_area", fig)


def compression(folder, package2):
    """F03 — top-k label reduction and construction work."""
    by = package2["compression"]["by_S_k2"]
    Ss = sorted(int(s) for s in by)
    red = [100.0 * by[str(s)]["label_reduction_median"] for s in Ss]
    Lk = [by[str(s)]["Lk_median"] for s in Ss]
    La = [by[str(s)]["La_median"] for s in Ss]
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.85), layout="constrained")

    ax = axes[0]
    bars = ax.bar([str(s) for s in Ss], red, color=BLUE, width=0.72, zorder=3)
    for bar, val in zip(bars, red):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5,
                f"{val:.1f}%", ha="center", va="bottom", fontsize=7.8)
    ax.set(ylim=(0, 100), ylabel="Stored labels removed (%)", xlabel="Nominal site count S (k = 2)")
    panel(ax, "a", "Measured label reduction")
    horizontal_grid(ax)

    ax = axes[1]
    x = np.arange(len(Ss))
    w = 0.38
    ax.bar(x - w / 2, La, width=w, color=PALE, edgecolor=SLATE, label="All-site labels", zorder=3)
    ax.bar(x + w / 2, Lk, width=w, color=BLUE, label="Top-k labels", zorder=3)
    ax.set_xticks(x, [str(s) for s in Ss])
    ax.set(ylabel="Median stored labels", xlabel="Nominal site count S (k = 2)")
    # Emphasize S=100
    i100 = Ss.index(100)
    ax.annotate(f"{int(La[i100]):,}\nvs\n{int(Lk[i100]):,}",
                xy=(i100, La[i100]), xytext=(i100 - 0.9, La[i100] * 0.72),
                fontsize=7.4, color=INK,
                arrowprops={"arrowstyle": "->", "color": SLATE, "lw": 0.8})
    panel(ax, "b", "Median label counts")
    horizontal_grid(ax)
    ax.legend(loc="upper left")
    fig.supxlabel("Effective reachable counts S_x at these S: "
                  + ", ".join(f"{s}→{int(by[str(s)]['S_x_median_of_medians'])}" for s in Ss),
                  fontsize=7.4, color=SLATE, y=-0.02)
    save(folder, "F03_compression", fig)


def repeated_revisions(folder, package2, rows):
    """F04 — when repeated revisions + queries make the index pay off."""
    long = package2["long_revision"]
    order = [("sparse_local_U1", "Sparse local"),
             ("larger_exposed_U2", "Larger exposed"),
             ("reopen_and_noop", "Reopen / no-op"),
             ("mixed_local_broad", "Mixed broad")]
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.15), layout="constrained",
                             gridspec_kw={"width_ratios": [1.35, 1.0]})

    ax = axes[0]
    y = np.arange(len(order))
    h = 0.24
    dart = [long[k]["lifecycle_ms_median"]["index-topk"] / 1000 for k, _ in order]
    rebuild = [long[k]["lifecycle_ms_median"]["index-rebuild"] / 1000 for k, _ in order]
    demand = [long[k]["lifecycle_ms_median"]["demand-maintained"] / 1000 for k, _ in order]
    ratios = [long[k]["lifecycle_ratio_vs_index_topk_median"]["demand-maintained"] for k, _ in order]
    ax.barh(y + h, demand, height=h, color=ORANGE, label="Maintained demand", zorder=3)
    ax.barh(y, rebuild, height=h, color=PURPLE, label="Compressed rebuild", zorder=3)
    ax.barh(y - h, dart, height=h, color=BLUE, label="DART-EV repair", zorder=3)
    for yi, r, d in zip(y, ratios, demand):
        ax.text(d + 0.25, yi + h, f"{r:.2f}×", va="center", fontsize=7.6, color=ORANGE)
    ax.set_yticks(y, [lab for _, lab in order])
    ax.set_xlabel("Median full lifecycle time (s)")
    ax.set_xlim(0, max(demand) * 1.18)
    panel(ax, "a", "100-revision full lifecycle")
    vertical_grid(ax)
    ax.legend(loc="lower right", fontsize=7.5)

    ax = axes[1]
    long_rows = [r for r in rows if r.get("kind_name") == "long_revision"]
    ax.axvline(1, color=SLATE, lw=0.9, ls="--", label="Parity")
    colors = {"sparse_local_U1": BLUE, "larger_exposed_U2": TEAL,
              "reopen_and_noop": PURPLE, "mixed_local_broad": ORANGE}
    for i, (key, lab) in enumerate(order):
        vals = [r["ratios_vs_index_topk_lifecycle"]["demand-maintained"]
                for r in long_rows if r["workload_id"] == key]
        ax.scatter(vals, [i] * len(vals), color=colors[key], s=28, alpha=0.85, zorder=3)
        ax.scatter([median(vals)], [i], color=colors[key], s=70, marker="D", zorder=4,
                   edgecolor="white", lw=0.6)
    ax.set_yticks(range(len(order)), [lab for _, lab in order])
    ax.set_xlabel("Maintained-demand / DART-EV lifecycle ratio")
    panel(ax, "b", "Paired ratios (3 repeats)")
    vertical_grid(ax)
    ax.set_xlim(0, max(12.5, max(ratios) * 1.15))
    fig.supxlabel("Same service: 100 revisions, 4 origins, threshold batch after cold start and every revision; "
                  "fixed 300 s / 5 s request; conservative memo invalidation. Ratio = baseline / DART-EV.",
                  fontsize=6.9, color=SLATE)
    save(folder, "F04_repeated_revisions", fig)


def short_lifecycle(folder, package2, rows):
    """F05 — honest short-panel comparison including negative primary result."""
    methods = [("demand-maintained", "Maintained demand", BLUE, "o"),
               ("demand-driven", "Fresh-graph demand", ORANGE, "s"),
               ("forward", "Forward search", TEAL, "^"),
               ("index-rebuild", "Compressed rebuild", PURPLE, "D"),
               ("index-allsite", "All-site maintain", GOLD, "P")]
    life = [r for r in rows if r.get("kind_name") == "lifecycle_design" and r.get("status") == "ok"]
    # Design-level: median of 3 repeats within design_id
    design_vals = {m: [] for m, *_ in methods}
    by_design = defaultdict(list)
    for r in life:
        by_design[r["design_id"]].append(r)
    for design_id, group in sorted(by_design.items()):
        for m, *_ in methods:
            design_vals[m].append(median(g["ratios_vs_index_topk"][m] for g in group))
    design_stats = package2["lifecycle_designs"]["design_level_ratios_vs_index_topk"]

    fig, ax = plt.subplots(figsize=(6.9, 3.05), layout="constrained")
    ax.axvline(1.0, color=SLATE, lw=1.0, ls="--", zorder=1)
    ax.text(1.02, len(methods) - 0.35, "parity", color=SLATE, fontsize=7.5, rotation=90, va="top")
    y = np.arange(len(methods))
    for i, (m, lab, color, marker) in enumerate(methods):
        vals = design_vals[m]
        ax.scatter(vals, [i] * len(vals), color=color, marker=marker, s=26, alpha=0.75, zorder=3)
        med = design_stats[m]["median"]
        ax.scatter([med], [i], color=color, marker=marker, s=90, zorder=4, edgecolor="white", lw=0.7)
        wins = design_stats[m]["wins_gt1"]
        n_d = design_stats[m]["n"]
        ax.text(max(vals) * 1.02 if max(vals) > 1 else med + 0.08, i,
                f"median {med:.3f}×  ({wins}/{n_d})", va="center", fontsize=7.5, color=color)
    ax.set_yticks(y, [lab for _, lab, *_ in methods])
    ax.set_xlabel("Design-level paired lifecycle ratio (baseline / DART-EV)")
    # Use log if forward stretches
    xmax = max(max(design_vals[m]) for m, *_ in methods)
    if xmax > 4:
        ax.set_xscale("log")
        ax.set_xlim(0.45, xmax * 1.35)
        ax.set_xlabel("Design-level paired lifecycle ratio (baseline / DART-EV, log scale)")
    else:
        ax.set_xlim(0.5, xmax * 1.35)
    panel(ax, "a", "Short equal-service panel (16 scenario designs)")
    vertical_grid(ax)
    primary = design_stats["demand-maintained"]["median"]
    fig.text(0.5, 0.02,
             f"Primary comparator (maintained demand) design median {primary:.3f}×; "
             f"{design_stats['demand-maintained']['wins_gt1']}/16 designs favor DART-EV. "
             "Each design median aggregates 3 repeats on a shared historical-motion model — not independent demand draws. "
             f"Verdict: {package2.get('verdict')}.",
             ha="center", fontsize=6.9, color=SLATE)
    save(folder, "F05_short_lifecycle", fig)


def physical_validation(folder, science):
    """F06 — simulated threshold accuracy and reserve feasibility limits."""
    package3 = science["package3_physical"]
    prior = science["prior_effect"]
    forecasts = {p["id"]: p for p in read(SOURCE / "package3_physical/forecasts.json")["evidence"]["predictions"]}
    outcomes = [r for r in read(SOURCE / "package3_physical/outcomes.json")["results"] if r.get("status") == "valid"]

    fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.05), layout="constrained")

    # Panel a: arrival MedAE by scope
    ax = axes[0]
    scopes = [
        ("rank1_same_soc", "Rank-1\nsame-SOC", BLUE),
        ("rank2_same_soc", "Rank-2\nsame-SOC", ORANGE),
        ("ordinary_common_soc_rank1", "Ordinary\nR1", TEAL),
        ("ordinary_common_soc_rank2", "Ordinary\nR2", PURPLE),
        ("near_reserve_stress_rank2", "Near-reserve\nstress R2", GOLD),
    ]
    xs, vals, colors = [], [], []
    for i, (key, lab, color) in enumerate(scopes):
        block = (package3.get("by_scope") or {}).get(key)
        if not block:
            continue
        xs.append(lab)
        vals.append(block["errors"]["arrival_s"]["medae"])
        colors.append(color)
    bars = ax.bar(range(len(vals)), vals, color=colors, zorder=3)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2,
                f"{val:.0f} s", ha="center", fontsize=7.6)
    ax.set_xticks(range(len(xs)), xs, fontsize=7.2)
    ax.set_ylabel("Arrival MedAE (s)")
    ax.set_ylim(0, max(vals) * 1.25)
    panel(ax, "a", "Package 3 arrival error")
    horizontal_grid(ax)
    ax.text(0.98, 0.98,
            f"Prior matched MedAE\n{prior['arrival_s']['old']:.1f}→{prior['arrival_s']['corrected']:.0f} s\n"
            f"{prior['margin_wh']['old']:.0f}→{prior['margin_wh']['corrected']:.1f} Wh",
            transform=ax.transAxes, ha="right", va="top", fontsize=6.8, color=SLATE,
            bbox={"fc": "white", "ec": PALE, "pad": 0.4})

    # Panel b: predicted vs experienced reserve margin
    ax = axes[1]
    groups = [
        ("rank1_same_soc", "Same-SOC R1", BLUE, "o"),
        ("rank2_same_soc", "Same-SOC R2", ORANGE, "s"),
        ("near_reserve_stress_rank2", "Stress R2", GOLD, "^"),
    ]
    for scope, lab, color, marker in groups:
        pts = []
        for row in outcomes:
            if row.get("scope") != scope:
                continue
            pred = forecasts[row["id"]]
            pred_m = pred["min_wh"] - RESERVE_WH
            exp_m = row["physical"]["minimum_wh"] - RESERVE_WH
            pts.append((pred_m, exp_m))
        if not pts:
            continue
        xs, ys = zip(*pts)
        ax.scatter(xs, ys, color=color, marker=marker, s=32, label=lab, zorder=3, alpha=0.9)
    lim = 220
    ax.plot([-lim, lim], [-lim, lim], color=SLATE, lw=0.8, ls=":")
    ax.axhline(0, color=SLATE, lw=0.7)
    ax.axvline(0, color=SLATE, lw=0.7)
    ax.add_patch(Rectangle((0, -lim), lim, lim, facecolor="#f7e6e0", edgecolor="none", alpha=0.55, zorder=0))
    ax.text(lim * 0.55, -lim * 0.72, "false feasible\nquadrant", ha="center", fontsize=7.0, color=ORANGE)
    r2 = package3["by_scope"]["rank2_same_soc"]["classification"]["reserve"]
    stress = package3["by_scope"]["near_reserve_stress_rank2"]["classification"]["reserve"]
    ax.set(xlim=(-lim, lim), ylim=(-lim, lim),
           xlabel="Predicted reserve margin (Wh)", ylabel="Experienced reserve margin (Wh)")
    panel(ax, "b", "Reserve feasibility")
    ax.legend(loc="upper left", fontsize=7.2)
    ax.text(0.98, 0.02,
            f"R2 same-SOC: {r2['tn']}/{r2['n']} TN (0 predicted feasible)\n"
            f"Stress R2 reserve FP: {stress['fp']}/{stress['n']}",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=6.8, color=SLATE,
            bbox={"fc": "white", "ec": PALE, "pad": 0.35})
    fig.supxlabel("Simulator scope only. All-TN same-SOC rank-2 is not evidence of reliable positive recommendations.",
                  fontsize=6.9, color=SLATE)
    save(folder, "F06_physical_validation", fig)


def grids(folder, science):
    """S01 — discretization and resource limits."""
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.75), layout="constrained")
    g = science["grids"]
    ax = axes[0]
    for row in g:
        ax.scatter(row["padding_s"], row["threshold_difference_wh"], color=BLUE, s=22, alpha=0.75, zorder=3)
    if g:
        ax.scatter([median(r["padding_s"] for r in g)],
                   [median(r["threshold_difference_wh"] for r in g)],
                   color=ORANGE, marker="D", s=55, zorder=4, label="Median")
    ax.set(xlabel="Clock padding (s)", ylabel="Min-charge difference (Wh)")
    panel(ax, "a", "Grid vs continuous clock")
    horizontal_grid(ax)
    ax.legend(loc="best", fontsize=7.5)

    ax = axes[1]
    observations = {(r["budget_s"], r["step_s"], r["scope"]): r for r in science["horizons"]}
    xs, ys, colors, markers = [], [], [], []
    for (b, step, scope), row in observations.items():
        if scope != "eight":
            continue
        xs.append(b / 60)
        if row["status"] == "ok":
            ys.append(row["peak_mib"])
            colors.append(BLUE)
            markers.append("o")
        else:
            ys.append(0)
            colors.append(ORANGE)
            markers.append("x")
    for x, y, c, m in zip(xs, ys, colors, markers):
        ax.scatter(x, y if m == "o" else 5, color=c, marker=m, s=40, zorder=3)
    ax.set(xlabel="Horizon (min)", ylabel="Peak memory (MiB)")
    panel(ax, "b", "Eight-origin builds")
    horizontal_grid(ax)
    ax.legend(handles=[Line2D([], [], marker="o", color=BLUE, ls="", label="Complete"),
                       Line2D([], [], marker="x", color=ORANGE, ls="", label="Resource limit")],
              loc="best", fontsize=7.5)
    save(folder, "S01_discretization", fig)


def charging_access(folder, indexes):
    """S02 — signed accessibility change under restriction (same-grid pairs)."""
    geo = read(PRIOR / "network_display.json")
    names = {origin: f"O{i}" for i, origin in enumerate(geo["origins"], 1)}
    # Pair baseline arm R with a corridor restriction (U1 preferred, else U2) at same origin+condition.
    by = {}
    for row in indexes:
        by.setdefault((row["origin"], row["condition"]), {})[row["arm"]] = row
    pairs = []
    for (origin, condition), arms in by.items():
        base = arms.get("R")
        alt = arms.get("U1") or arms.get("U2")
        if not base or not alt:
            continue
        if base.get("status") != "ok" or alt.get("status") != "ok":
            continue
        thr_a = base["answers"].get("threshold_wh") or []
        thr_b = alt["answers"].get("threshold_wh") or []
        pairs.append((origin, condition, thr_a, thr_b, alt["arm"]))
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.95), sharey=True, layout="constrained")
    changes = []
    for i, rank in enumerate((0, 1)):
        ax = axes[i]
        xs, deltas, labels = [], [], []
        for j, (origin, condition, thr_a, thr_b, corridor) in enumerate(pairs):
            if len(thr_a) <= rank or len(thr_b) <= rank:
                continue
            da, db = thr_a[rank], thr_b[rank]
            delta = db - da
            xs.append(j + 1)
            deltas.append(delta)
            labels.append(f"{names.get(origin, '?')}")
            changes.append((abs(delta), names.get(origin, "?"), rank + 1, da, db, delta, corridor, condition))
            ax.scatter([j + 1], [delta], color=BLUE if i == 0 else ORANGE, s=36, zorder=3)
            if delta == 0:
                ax.scatter([j + 1], [0], facecolors="none", edgecolors=SLATE, s=55, zorder=4)
            else:
                ax.text(j + 1, delta + (4 if delta > 0 else -4), names.get(origin, "?"),
                        ha="center", va="bottom" if delta > 0 else "top", fontsize=7.2)
        ax.axhline(0, color=SLATE, lw=0.8)
        ax.set(xlabel="Matched origin–condition pairs")
        panel(ax, chr(97 + i), f"Rank-{i + 1} Δ threshold (Wh)")
        horizontal_grid(ax)
    axes[0].set_ylabel("Restricted − baseline R (Wh)")
    if changes:
        changes.sort(reverse=True)
        _, lab, rank, da, db, delta, corridor, condition = changes[0]
        fig.supxlabel(
            f"Largest |Δ| by rule: {lab} rank-{rank} under {corridor}/{condition}: "
            f"{da:.0f}→{db:.0f} Wh (Δ={delta:+.0f}). Unchanged pairs sit on zero.",
            fontsize=6.9, color=SLATE)
    save(folder, "S02_charging_access", fig)


def validation_diagnostics(folder, science, prior_rows, fresh_rows):
    """S03 — reserve/deadline decision diagnostics across cohorts."""
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.85), layout="constrained")

    # Left: Package 3 reserve confusion counts
    ax = axes[0]
    package3 = science.get("package3_physical") or {}
    labels, tps, fps, tns, fns = [], [], [], [], []
    for key, lab in (("rank1_same_soc", "R1 same-SOC"),
                     ("rank2_same_soc", "R2 same-SOC"),
                     ("near_reserve_stress_rank2", "Stress R2")):
        block = (package3.get("by_scope") or {}).get(key)
        if not block:
            continue
        c = block["classification"]["reserve"]
        labels.append(lab)
        tps.append(c.get("tp", 0)); fps.append(c.get("fp", 0))
        tns.append(c.get("tn", 0)); fns.append(c.get("fn", 0))
    x = np.arange(len(labels))
    ax.bar(x, tps, color=BLUE, label="TP", width=0.6)
    ax.bar(x, fps, bottom=tps, color=ORANGE, label="FP", width=0.6)
    bottom = np.array(tps) + np.array(fps)
    ax.bar(x, tns, bottom=bottom, color=TEAL, label="TN", width=0.6)
    bottom = bottom + np.array(tns)
    ax.bar(x, fns, bottom=bottom, color=SLATE, label="FN", width=0.6)
    ax.set_xticks(x, labels, fontsize=7.5)
    ax.set_ylabel("Cases")
    panel(ax, "a", "Reserve decisions (Package 3)")
    ax.legend(ncol=4, loc="upper center", fontsize=7.0, bbox_to_anchor=(0.5, 1.02))

    # Right: prior vs corrected arrival MedAE bars + fresh selected
    ax = axes[1]
    names = ["Prior old", "Prior corrected", "Fresh selected"]
    vals = [
        science["prior_effect"]["arrival_s"]["old"],
        science["prior_effect"]["arrival_s"]["corrected"],
        science["fresh_metrics"]["index"]["errors"]["arrival_s"]["medae"],
    ]
    cols = [SLATE, BLUE, ORANGE]
    bars = ax.bar(names, vals, color=cols, zorder=3)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, f"{val:.1f} s",
                ha="center", fontsize=7.6)
    ax.set_ylabel("Arrival MedAE (s)")
    panel(ax, "b", "Forecast cohorts")
    horizontal_grid(ax)
    fig.supxlabel("VED Leaf net-electricity traces remain external plausibility only — not local Casablanca validation.",
                  fontsize=6.9, color=SLATE)
    save(folder, "S03_validation_diagnostics", fig)


def _package2_rows():
    return read(SOURCE / "package2_campaign/rows.json")["records"]


def render(folder, science, prior, fresh):
    style()
    main, supp = folder / "main", folder / "supplementary"
    package2 = science.get("package2_campaign") or {}
    rows = _package2_rows() if package2 else []
    schematic(main)
    study_area(main)
    if package2.get("compression"):
        compression(main, package2)
    if package2.get("long_revision"):
        repeated_revisions(main, package2, rows)
    if package2.get("lifecycle_designs"):
        short_lifecycle(main, package2, rows)
    if science.get("package3_physical"):
        physical_validation(main, science)
    grids(supp, science)
    charging_access(supp, science["thresholds"])
    validation_diagnostics(supp, science, prior, fresh)
