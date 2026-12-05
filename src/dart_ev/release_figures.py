"""Clean journal-style PNG renderer for the DART-EV results package."""

from collections import defaultdict
from statistics import median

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
PALE = "#cfd8df"
TEAL = "#327e77"
PURPLE = "#6b5b95"
GOLD = "#a67c2a"
RESERVE_WH = 1340.0


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 10,
        "axes.labelsize": 9.5, "axes.edgecolor": "#a2aeb7", "axes.labelcolor": INK,
        "text.color": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "legend.fontsize": 8.5, "legend.frameon": False, "axes.linewidth": 0.7,
        "savefig.facecolor": "white", "figure.facecolor": "white",
    })


def save(folder, key, fig):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / (key + ".png"), dpi=450, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def panel(ax, letter, title):
    ax.set_title(f"{letter}  {title}", loc="left", fontweight="semibold", pad=6)


def hgrid(ax):
    ax.set_axisbelow(True)
    ax.grid(True, axis="y", color="#eef1f3", linewidth=0.6)


def vgrid(ax):
    ax.set_axisbelow(True)
    ax.grid(True, axis="x", color="#eef1f3", linewidth=0.6)


def schematic(folder):
    """F01 — simple before/after repair sketch."""
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.35), layout="constrained")
    for n, ax in enumerate(axes):
        ax.set(xlim=(-0.35, 2.45), ylim=(-0.85, 0.95))
        ax.axis("off")
        panel(ax, chr(97 + n), "Before a road change" if n == 0 else "After the change")
        pos = [(0, 0), (1, 0), (2, 0.42), (2, -0.42)]
        costs = (("+2", "+3", "+4"), ("+2", "+3", "+6"))[n]
        for j, (a, b) in enumerate(((0, 1), (1, 2), (1, 3))):
            x, y = pos[a]; u, v = pos[b]
            dirty = n == 1 and j == 2
            ax.annotate("", xy=(u - 0.14, v), xytext=(x + 0.14, y),
                        arrowprops={"arrowstyle": "->",
                                    "color": ORANGE if dirty else SLATE,
                                    "lw": 1.6, "linestyle": "--" if dirty else "-"})
            ax.text((x + u) / 2, (y + v) / 2 + (0.12 if j < 2 else -0.18),
                    f"{costs[j]} Wh", ha="center", fontsize=8.2,
                    color=ORANGE if dirty else INK)
        for j, (x, y) in enumerate(pos):
            color = ORANGE if (n and j < 2) else (BLUE if j < 2 else SLATE)
            ax.scatter(x, y, s=230, facecolors="white", edgecolors=color, lw=1.3, zorder=4)
            ax.text(x, y, ("Start", "Mid", "A", "B")[j], ha="center", va="center",
                    fontsize=7.6, weight="bold", color=color, zorder=5)
        ax.text(0, -0.42, "7 & 8 Wh" if n == 0 else "7 & 10 Wh",
                ha="center", fontsize=8, color=ORANGE if n else INK)
        ax.text(1, -0.42, "5 & 6 Wh" if n == 0 else "5 & 8 Wh",
                ha="center", fontsize=8, color=ORANGE if n else INK)
        ax.text(2, 0.68, "A: 2 Wh", ha="center", fontsize=7.8)
        ax.text(2, -0.68, "B: 2 Wh", ha="center", fontsize=7.8)
    save(folder, "F01_method", fig)


def study_area(folder):
    """F02 — clean georeferenced Casablanca map."""
    geo = read(PRIOR / "study_map_lonlat.json")
    shapes = {e: np.asarray(p) for e, p in geo["shapes_lonlat"].items()}
    segs = [p for p in shapes.values() if len(p) >= 2]
    b = geo["bounds_lonlat"]
    city = geo["projection"]["city_origBoundary"]

    fig = plt.figure(figsize=(6.6, 4.85), layout="constrained")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 2.2], wspace=0.06)
    ax_loc = fig.add_subplot(gs[0, 0])
    ax = fig.add_subplot(gs[0, 1])

    ax_loc.add_patch(Rectangle((city[0], city[1]), city[2] - city[0], city[3] - city[1],
                               facecolor="#f3f5f7", edgecolor=SLATE, lw=0.9))
    ax_loc.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1],
                               facecolor="#d5e6f0", edgecolor=BLUE, lw=1.5))
    ax_loc.scatter([-7.589], [33.573], c=ORANGE, s=20, zorder=3)
    ax_loc.text(-7.575, 33.590, "Casablanca", fontsize=8.2, color=INK)
    ax_loc.text(-7.600, 33.528, "Morocco", ha="center", fontsize=8.5, weight="semibold")
    ax_loc.set_xlim(city[0] - 0.008, city[2] + 0.008)
    ax_loc.set_ylim(city[1] - 0.006, city[3] + 0.008)
    ax_loc.set_aspect("equal")
    ax_loc.set_xlabel("Longitude")
    ax_loc.set_ylabel("Latitude")
    ax_loc.tick_params(labelsize=7)
    panel(ax_loc, "a", "City context")

    ax.add_collection(LineCollection(segs, colors="#c8d0d7", linewidths=0.25, zorder=1))
    ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False,
                           edgecolor="#9aa7b2", lw=0.8, linestyle=(0, (2, 2)), zorder=2))
    styles = {"U1": (ORANGE, "-", 2.4), "U2": (GOLD, "--", 2.4)}
    for key, item in geo["corridors"].items():
        color, ls, lw = styles[key]
        ax.add_collection(LineCollection([np.asarray(p) for p in item["polylines"]],
                                         colors=color, linewidths=lw, linestyles=ls, zorder=4))
        mid = np.asarray(item["polylines"][0][len(item["polylines"][0]) // 2])
        ax.text(mid[0] + 0.0012, mid[1], key, fontsize=8, color=color, weight="semibold",
                bbox={"fc": "white", "ec": "none", "alpha": 0.85, "pad": 0.3})
    for o in geo["origins"]:
        x, y = o["lonlat"]
        ax.scatter(x, y, c=BLUE, s=20, edgecolor="white", lw=0.4, zorder=5)
        ax.text(x + 0.0008, y + 0.0008, o["id"], fontsize=7, color=BLUE,
                bbox={"fc": "white", "ec": "none", "alpha": 0.8, "pad": 0.2})
    offsets = {"S1": (0.0015, 0.0012), "S2": (0.0015, -0.0015), "S3": (-0.004, -0.0012)}
    for st in geo["stations"]:
        x, y = st["lonlat"]
        ax.scatter(x, y, marker="^", s=46, c=INK, edgecolor="white", lw=0.4, zorder=6)
        dx, dy = offsets.get(st["id"], (0.0015, -0.0012))
        ax.text(x + dx, y + dy, st["id"], fontsize=7.5, color=INK, weight="semibold",
                bbox={"fc": "white", "ec": "none", "alpha": 0.85, "pad": 0.25})

    mid_lat = 0.5 * (b[1] + b[3])
    km = 1.0 / (111.0 * np.cos(np.radians(mid_lat)))
    xs, ys = b[0] + 0.002, b[1] + 0.003
    ax.plot([xs, xs + km], [ys, ys], color=INK, lw=1.5)
    ax.text(xs + 0.5 * km, ys + 0.001, "1 km", ha="center", fontsize=7.5)
    ax.annotate("N", xy=(b[2] - 0.003, b[3] - 0.004),
                xytext=(b[2] - 0.003, b[3] - 0.012),
                ha="center", va="top", weight="semibold", fontsize=8,
                arrowprops={"arrowstyle": "-|>", "lw": 0.9, "color": INK})

    # Small corridor zoom without title clutter
    both = np.vstack([np.asarray(p) for item in geo["corridors"].values() for p in item["polylines"]])
    pad = 0.0016
    axins = ax.inset_axes([0.62, 0.03, 0.36, 0.26])
    axins.add_collection(LineCollection(segs, colors="#dbe1e6", linewidths=0.18, zorder=1))
    axins.add_collection(LineCollection([np.asarray(p) for p in geo["corridors"]["U1"]["polylines"]],
                                        colors=ORANGE, linewidths=2.0, zorder=3))
    axins.add_collection(LineCollection([np.asarray(p) for p in geo["corridors"]["U2"]["polylines"]],
                                        colors=GOLD, linewidths=2.0, linestyles="--", zorder=3))
    axins.set_xlim(both[:, 0].min() - pad, both[:, 0].max() + pad)
    axins.set_ylim(both[:, 1].min() - pad, both[:, 1].max() + pad)
    axins.set_aspect("equal")
    axins.set_xticks([]); axins.set_yticks([])
    ax.indicate_inset_zoom(axins, edgecolor=SLATE)

    ax.set_xlim(b[0] - 0.0012, b[2] + 0.0035)
    ax.set_ylim(b[1] - 0.0012, b[3] + 0.0018)
    ax.set_aspect("equal")
    ax.axis("off")
    panel(ax, "b", "Study roads")

    fig.legend(handles=[
        Line2D([], [], marker="o", ls="none", color=BLUE, label="Trip starts", ms=5),
        Line2D([], [], marker="^", ls="none", color=INK, label="Charging approaches", ms=6),
        Line2D([], [], color=ORANGE, lw=2, label="Speed limit change U1"),
        Line2D([], [], color=GOLD, ls="--", lw=2, label="Speed limit change U2"),
    ], loc="outside lower center", ncol=4, handlelength=1.6)
    save(folder, "F02_study_area", fig)


def compression(folder, package2):
    """F03 — storage reduction, plain labels."""
    by = package2["compression"]["by_S_k2"]
    sites = sorted(int(s) for s in by)
    pct = [100.0 * by[str(s)]["label_reduction_median"] for s in sites]
    keep = [by[str(s)]["Lk_median"] / 1000 for s in sites]
    full = [by[str(s)]["La_median"] / 1000 for s in sites]

    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.7), layout="constrained")
    ax = axes[0]
    bars = ax.bar([str(s) for s in sites], pct, color=BLUE, width=0.7, zorder=3)
    for bar, val in zip(bars, pct):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2,
                f"{val:.0f}%" if val >= 1 else "0%", ha="center", fontsize=8.2)
    ax.set(ylim=(0, 100), ylabel="Stored labels removed (%)",
           xlabel="Number of charging sites")
    panel(ax, "a", "Space saved (best 2 sites)")
    hgrid(ax)

    ax = axes[1]
    x = np.arange(len(sites))
    w = 0.38
    ax.bar(x - w / 2, full, width=w, color=PALE, edgecolor=SLATE, label="All sites", zorder=3)
    ax.bar(x + w / 2, keep, width=w, color=BLUE, label="Best 2 sites", zorder=3)
    ax.set_xticks(x, [str(s) for s in sites])
    ax.set(ylabel="Stored labels (thousands)", xlabel="Number of charging sites")
    panel(ax, "b", "Labels kept")
    hgrid(ax)
    ax.legend(loc="upper left")
    save(folder, "F03_compression", fig)


def repeated_revisions(folder, package2, rows):
    """F04 — long-revision advantage with absolute times."""
    long = package2["long_revision"]
    order = [("sparse_local_U1", "Local updates"),
             ("larger_exposed_U2", "Broader local updates"),
             ("reopen_and_noop", "Reopen / quiet periods"),
             ("mixed_local_broad", "Mixed updates")]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.95), layout="constrained",
                             gridspec_kw={"width_ratios": [1.35, 1.0]})

    ax = axes[0]
    y = np.arange(len(order))
    h = 0.25
    dart = [long[k]["lifecycle_ms_median"]["index-topk"] / 1000 for k, _ in order]
    rebuild = [long[k]["lifecycle_ms_median"]["index-rebuild"] / 1000 for k, _ in order]
    demand = [long[k]["lifecycle_ms_median"]["demand-maintained"] / 1000 for k, _ in order]
    ratios = [long[k]["lifecycle_ratio_vs_index_topk_median"]["demand-maintained"] for k, _ in order]
    ax.barh(y + h, demand, height=h, color=ORANGE, label="Search without index", zorder=3)
    ax.barh(y, rebuild, height=h, color=PURPLE, label="Full rebuild", zorder=3)
    ax.barh(y - h, dart, height=h, color=BLUE, label="DART-EV", zorder=3)
    for yi, r, d in zip(y, ratios, demand):
        ax.text(d + 0.35, yi + h, f"{r:.1f}×", va="center", fontsize=8, color=ORANGE)
    ax.set_yticks(y, [lab for _, lab in order])
    ax.set_xlabel("Total time for 100 traffic updates (seconds)")
    ax.set_xlim(0, max(demand) * 1.28)
    panel(ax, "a", "Same work, three methods")
    vgrid(ax)
    ax.legend(loc="upper right", fontsize=8, frameon=True, fancybox=False,
              framealpha=0.92, edgecolor="#e5e9ec")

    ax = axes[1]
    long_rows = [r for r in rows if r.get("kind_name") == "long_revision"]
    ax.axvline(1, color=SLATE, lw=0.9, ls="--")
    colors = [BLUE, TEAL, PURPLE, ORANGE]
    for i, ((key, lab), color) in enumerate(zip(order, colors)):
        vals = [r["ratios_vs_index_topk_lifecycle"]["demand-maintained"]
                for r in long_rows if r["workload_id"] == key]
        ax.scatter(vals, [i] * len(vals), color=color, s=34, alpha=0.85, zorder=3)
        ax.scatter([median(vals)], [i], color=color, s=75, marker="D",
                   edgecolor="white", lw=0.6, zorder=4)
    ax.set_yticks(range(len(order)), [lab for _, lab in order])
    ax.set_xlabel("Search time ÷ DART-EV time")
    ax.set_xlim(0, 12.5)
    panel(ax, "b", "Three repeats of each case")
    vgrid(ax)
    save(folder, "F04_repeated_revisions", fig)


def short_lifecycle(folder, package2, rows):
    """F05 — honest short panel, minimal annotation."""
    methods = [
        ("demand-maintained", "Search on updated graph", BLUE, "o"),
        ("demand-driven", "Search from scratch", ORANGE, "s"),
        ("forward", "Forward search", TEAL, "^"),
        ("index-rebuild", "Full rebuild", PURPLE, "D"),
        ("index-allsite", "Keep all sites", GOLD, "P"),
    ]
    life = [r for r in rows if r.get("kind_name") == "lifecycle_design" and r.get("status") == "ok"]
    by_design = defaultdict(list)
    for r in life:
        by_design[r["design_id"]].append(r)
    design_vals = {m: [] for m, *_ in methods}
    for group in by_design.values():
        for m, *_ in methods:
            design_vals[m].append(median(g["ratios_vs_index_topk"][m] for g in group))
    stats = package2["lifecycle_designs"]["design_level_ratios_vs_index_topk"]

    fig, ax = plt.subplots(figsize=(6.6, 2.85), layout="constrained")
    ax.axvline(1.0, color=SLATE, lw=1.0, ls="--", zorder=1)
    y = np.arange(len(methods))
    xmax = max(max(design_vals[m]) for m, *_ in methods)
    use_log = xmax > 4
    for i, (m, lab, color, marker) in enumerate(methods):
        vals = design_vals[m]
        ax.scatter(vals, [i] * len(vals), color=color, marker=marker, s=26, alpha=0.65, zorder=3)
        med = stats[m]["median"]
        ax.scatter([med], [i], color=color, marker=marker, s=90, zorder=4,
                   edgecolor="white", lw=0.7)
        right = max(vals)
        ax.text(right * 1.15 if use_log else right + 0.15, i, f"{med:.2f}",
                va="center", fontsize=8, color=color)
    ax.set_yticks(y, [lab for _, lab, *_ in methods])
    ax.set_xlabel("Relative time (other method ÷ DART-EV)")
    if use_log:
        ax.set_xscale("log")
        ax.set_xlim(0.5, xmax * 1.55)
    else:
        ax.set_xlim(0.5, xmax * 1.35)
    panel(ax, "a", "Sixteen short traffic scenarios")
    vgrid(ax)
    save(folder, "F05_short_lifecycle", fig)


def physical_validation(folder, science):
    """F06 — simulation accuracy without jargon overlays."""
    package3 = science["package3_physical"]
    forecasts = {p["id"]: p for p in read(SOURCE / "package3_physical/forecasts.json")["evidence"]["predictions"]}
    outcomes = [r for r in read(SOURCE / "package3_physical/outcomes.json")["results"] if r.get("status") == "valid"]

    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.85), layout="constrained")
    ax = axes[0]
    scopes = [
        ("rank1_same_soc", "1st site", BLUE),
        ("rank2_same_soc", "2nd site", ORANGE),
        ("near_reserve_stress_rank2", "Near empty", GOLD),
    ]
    labels, vals, colors = [], [], []
    for key, lab, color in scopes:
        block = (package3.get("by_scope") or {}).get(key)
        if not block:
            continue
        labels.append(lab)
        vals.append(block["errors"]["arrival_s"]["medae"])
        colors.append(color)
    bars = ax.bar(range(len(vals)), vals, color=colors, width=0.62, zorder=3)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.0,
                f"{val:.0f} s", ha="center", fontsize=8.2)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylabel("Arrival-time error (seconds)")
    ax.set_ylim(0, max(vals) * 1.22)
    panel(ax, "a", "Arrival-time error")
    hgrid(ax)

    ax = axes[1]
    groups = [
        ("rank1_same_soc", "1st site", BLUE, "o"),
        ("rank2_same_soc", "2nd site", ORANGE, "s"),
        ("near_reserve_stress_rank2", "Near empty", GOLD, "^"),
    ]
    for scope, lab, color, marker in groups:
        xs, ys = [], []
        for row in outcomes:
            if row.get("scope") != scope:
                continue
            pred = forecasts[row["id"]]
            xs.append(pred["min_wh"] - RESERVE_WH)
            ys.append(row["physical"]["minimum_wh"] - RESERVE_WH)
        if xs:
            ax.scatter(xs, ys, color=color, marker=marker, s=34, label=lab, zorder=3, alpha=0.9)
    lim = 210
    ax.plot([-lim, lim], [-lim, lim], color=SLATE, lw=0.8, ls=":")
    ax.axhline(0, color=SLATE, lw=0.7)
    ax.axvline(0, color=SLATE, lw=0.7)
    ax.add_patch(Rectangle((0, -lim), lim, lim, facecolor="#f8ebe6", edgecolor="none",
                           alpha=0.55, zorder=0))
    ax.set(xlim=(-lim, lim), ylim=(-lim, lim),
           xlabel="Predicted spare charge (Wh)", ylabel="Actual spare charge (Wh)")
    panel(ax, "b", "Predicted vs actual spare battery")
    ax.legend(loc="upper left", fontsize=8)
    save(folder, "F06_physical_validation", fig)


def grids(folder, science):
    """S01 — discretization and build limits."""
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.55), layout="constrained")
    g = science["grids"]
    ax = axes[0]
    for row in g:
        ax.scatter(row["padding_s"], row["threshold_difference_wh"],
                   color=BLUE, s=24, alpha=0.75, zorder=3)
    if g:
        ax.scatter([median(r["padding_s"] for r in g)],
                   [median(r["threshold_difference_wh"] for r in g)],
                   color=ORANGE, marker="D", s=55, zorder=4, label="Median")
    ax.set(xlabel="Clock rounding (s)", ylabel="Charge difference (Wh)")
    panel(ax, "a", "Time-step effect")
    hgrid(ax)
    ax.legend(loc="best", fontsize=8)

    ax = axes[1]
    observations = {(r["budget_s"], r["step_s"], r["scope"]): r for r in science["horizons"]}
    for (budget, _step, scope), row in observations.items():
        if scope != "eight":
            continue
        if row["status"] == "ok":
            ax.scatter(budget / 60, row["peak_mib"], color=BLUE, marker="o", s=42, zorder=3)
        else:
            ax.scatter(budget / 60, 8, color=ORANGE, marker="x", s=50, zorder=3)
    ax.set(xlabel="Planning horizon (min)", ylabel="Peak memory (MiB)")
    panel(ax, "b", "Eight-start builds")
    hgrid(ax)
    ax.legend(handles=[
        Line2D([], [], marker="o", color=BLUE, ls="", label="Finished"),
        Line2D([], [], marker="x", color=ORANGE, ls="", label="Hit memory limit"),
    ], loc="best", fontsize=8)
    save(folder, "S01_discretization", fig)


def charging_access(folder, indexes):
    """S02 — accessibility change under restriction."""
    geo = read(PRIOR / "network_display.json")
    names = {origin: f"O{i}" for i, origin in enumerate(geo["origins"], 1)}
    by = {}
    for row in indexes:
        by.setdefault((row["origin"], row["condition"]), {})[row["arm"]] = row
    pairs = []
    for (origin, condition), arms in by.items():
        base = arms.get("R")
        alt = arms.get("U1") or arms.get("U2")
        if not base or not alt or base.get("status") != "ok" or alt.get("status") != "ok":
            continue
        thr_a = base["answers"].get("threshold_wh") or []
        thr_b = alt["answers"].get("threshold_wh") or []
        pairs.append((origin, thr_a, thr_b))

    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.7), sharey=True, layout="constrained")
    changes = []
    for i, rank in enumerate((0, 1)):
        ax = axes[i]
        xs, deltas = [], []
        for j, (origin, thr_a, thr_b) in enumerate(pairs):
            if len(thr_a) <= rank or len(thr_b) <= rank:
                continue
            delta = thr_b[rank] - thr_a[rank]
            xs.append(j + 1)
            deltas.append(delta)
            changes.append((abs(delta), names.get(origin, "?"), rank + 1, thr_a[rank], thr_b[rank], delta))
            ax.scatter([j + 1], [delta], color=BLUE if i == 0 else ORANGE, s=38, zorder=3)
            if abs(delta) < 1e-9:
                ax.scatter([j + 1], [0], facecolors="none", edgecolors=SLATE, s=58, zorder=4)
        ax.axhline(0, color=SLATE, lw=0.8)
        ax.set_xlabel("Matched trip starts")
        panel(ax, chr(97 + i), f"{'First' if i == 0 else 'Second'} charging option")
        hgrid(ax)
    axes[0].set_ylabel("Extra starting charge needed (Wh)")
    save(folder, "S02_charging_access", fig)


def validation_diagnostics(folder, science, prior_rows, fresh_rows):
    """S03 — simple cohort comparison."""
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.55), layout="constrained")
    package3 = science.get("package3_physical") or {}
    ax = axes[0]
    labels, tps, fps, tns, fns = [], [], [], [], []
    for key, lab in (("rank1_same_soc", "1st site"),
                     ("rank2_same_soc", "2nd site"),
                     ("near_reserve_stress_rank2", "Near empty")):
        block = (package3.get("by_scope") or {}).get(key)
        if not block:
            continue
        c = block["classification"]["reserve"]
        labels.append(lab)
        tps.append(c.get("tp", 0)); fps.append(c.get("fp", 0))
        tns.append(c.get("tn", 0)); fns.append(c.get("fn", 0))
    x = np.arange(len(labels))
    ax.bar(x, tps, color=BLUE, label="Correct yes", width=0.62)
    ax.bar(x, fps, bottom=tps, color=ORANGE, label="Wrong yes", width=0.62)
    bottom = np.array(tps) + np.array(fps)
    ax.bar(x, tns, bottom=bottom, color=TEAL, label="Correct no", width=0.62)
    bottom = bottom + np.array(tns)
    ax.bar(x, fns, bottom=bottom, color=SLATE, label="Wrong no", width=0.62)
    ax.set_xticks(x, labels)
    ax.set_ylabel("Number of trips")
    panel(ax, "a", "Battery-reserve decisions")
    ax.legend(ncol=2, loc="upper right", fontsize=7.5)

    ax = axes[1]
    names = ["Old forecast", "Corrected\nforecast", "New holdout"]
    vals = [
        science["prior_effect"]["arrival_s"]["old"],
        science["prior_effect"]["arrival_s"]["corrected"],
        science["fresh_metrics"]["index"]["errors"]["arrival_s"]["medae"],
    ]
    bars = ax.bar(names, vals, color=[SLATE, BLUE, ORANGE], zorder=3)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{val:.0f} s", ha="center", fontsize=8)
    ax.set_ylabel("Arrival-time error (seconds)")
    panel(ax, "b", "Forecast improvement")
    hgrid(ax)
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
