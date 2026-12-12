"""Five main publication figures, each computed from deposited records."""

from collections import Counter, defaultdict
from statistics import median

import matplotlib
matplotlib.use("Agg")
from matplotlib import patheffects
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon, Rectangle
import numpy as np

from dart_ev.incremental.schema import read
from .release_analysis import PRIOR, SOURCE

INK = "#1f2a33"
GREY = "#6b7780"
RULE = "#e6eaed"
DART = "#17658a"
REBUILD = "#8c7bb8"
SEARCH = "#c4612f"
FIRST = "#17658a"
SECOND = "#d4952a"
RESERVE_WH = 1340.0

SITES = ("S1", "S2", "S3")
WORKLOADS = (
    ("sparse_local_U1", "Repeated restriction on U1"),
    ("larger_exposed_U2", "Repeated restriction on U2"),
    ("reopen_and_noop", "Restriction, reopening and\nunchanged periods"),
    ("mixed_local_broad", "U1 restriction plus\nnetwork-wide changes"),
)
COHORTS = (
    ("rank1_same_soc", "First alternative", "charge near its threshold"),
    ("rank2_same_soc", "Second alternative", "same charge as first"),
    ("ordinary_common_soc_rank1", "First alternative", "ordinary charge"),
    ("ordinary_common_soc_rank2", "Second alternative", "ordinary charge"),
    ("near_reserve_stress_rank1", "First alternative", "near-reserve stress"),
    ("near_reserve_stress_rank2", "Second alternative", "near-reserve stress"),
    ("rank1_deadline", "First alternative", "deadline stress"),
)
OUTCOMES = (
    ("tp", "Correctly feasible", "#2f6f8f"),
    ("tn", "Correctly infeasible", "#a9c4d4"),
    ("fp", "Incorrectly feasible", "#c0392b"),
    ("fn", "Incorrectly infeasible", "#e8a33d"),
)


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.labelsize": 9,
        "axes.edgecolor": "#9aa5ad", "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
        "axes.spines.right": False, "legend.fontsize": 8.5, "legend.frameon": False,
        "axes.linewidth": 0.7, "savefig.facecolor": "white", "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


def save(folder, key, fig):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / (key + ".png"), dpi=450, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


def package2_rows():
    return [r for r in read(SOURCE / "package2_campaign/rows.json")["records"] if r.get("status") == "ok"]


def compression_stats_legacy_mixed(rows, *, k="2"):
    """HISTORICAL mixed-horizon aggregation used by the sealed package2 summary.

    Do not use for new scientific claims. Prefer :func:`compression_stats` with an
    explicit ``budget_s``. Kept so compact reproduction can still assert equality
    against the immutable sealed summary (S=3 and S=25 mixed 300 s with 600 s).
    """
    out = {}
    key = str(k)
    for S in sorted({r["S"] for r in rows if r.get("kind_name") == "compression_profile"}):
        subset = [r["by_k"][key] for r in rows
                  if r.get("kind_name") == "compression_profile" and r["S"] == S and key in r.get("by_k", {})]
        added = {sum(not site.startswith("curated/") for site in r["placement"]["site_ids"]) for r in rows
                 if r.get("kind_name") == "compression_profile" and r["S"] == S}
        assert len(added) == 1
        out[S] = {
            "n": len(subset),
            "hypothetical": added.pop(),
            "reduction": median(b["label_reduction_1_minus_Lk_over_La"] for b in subset),
            "reachable": median(b["labels"]["index-allsite"]["S_x"]["median"] for b in subset),
            "all_labels": median(b["labels"]["index-allsite"]["total_labels"] for b in subset),
            "top2_labels": median(b["labels"]["index-topk"]["total_labels"] for b in subset),
            "budget_s": "mixed",
            "aggregation": "legacy_mixed_horizons",
        }
    return out


def compression_stats(rows, *, budget_s=300, k="2"):
    """Label reduction by nominal site count S for a single horizon (default 300 s).

    Medians are over deposited profile rows at the selected ``budget_s``. Timing
    repeats of the same placement are not independent traffic designs; callers
    that need placement-level medians should use
    :func:`dart_ev.baseline_corrected.compression_panel`.
    """
    out = {}
    key = str(k)
    profiles = [r for r in rows
                if r.get("kind_name") == "compression_profile" and r.get("budget_s") == budget_s]
    for S in sorted({r["S"] for r in profiles}):
        subset = [r for r in profiles if r["S"] == S and key in r.get("by_k", {})]
        blocks = [r["by_k"][key] for r in subset]
        added = {sum(not site.startswith("curated/") for site in r["placement"]["site_ids"])
                 for r in subset}
        assert len(added) == 1
        out[S] = {
            "n": len(subset),
            "hypothetical": added.pop(),
            "reduction": median(b["label_reduction_1_minus_Lk_over_La"] for b in blocks),
            "reachable": median(b["labels"]["index-allsite"]["S_x"]["median"] for b in blocks),
            "all_labels": median(b["labels"]["index-allsite"]["total_labels"] for b in blocks),
            "top2_labels": median(b["labels"]["index-topk"]["total_labels"] for b in blocks),
            "budget_s": budget_s,
            "aggregation": "single_horizon",
            "placements": len({r["placement"]["placement_seed"] for r in subset}),
            "repeats": sorted({r.get("repeat") for r in subset}),
        }
    return out


def long_revision_stats(rows):
    """Median full-lifecycle seconds and median paired speedups per workload."""
    out = {}
    for key, _ in WORKLOADS:
        group = [r for r in rows if r.get("kind_name") == "long_revision" and r["workload_id"] == key]
        ratios = [r["ratios_vs_index_topk_lifecycle"] for r in group]
        out[key] = {
            "n": len(group),
            "revisions": sorted({r["revisions"] for r in group}),
            "seconds": {m: median(r["lifecycle_total_ms"][m] for r in group) / 1000
                        for m in ("index-topk", "index-rebuild", "demand-maintained")},
            "speedup_search": median(x["demand-maintained"] for x in ratios),
            "speedup_rebuild": median(x["index-rebuild"] for x in ratios),
            "mismatches": sum(r["threshold_mismatch_spots"] for r in group),
        }
    return out


def design_stats(rows):
    """Median over the 16 designs of each design's median repeat ratio."""
    by = defaultdict(list)
    for r in rows:
        if r.get("kind_name") == "lifecycle_design":
            by[r["design_id"]].append(r["ratios_vs_index_topk"])
    out = {}
    for method in ("demand-maintained", "demand-driven", "forward", "index-rebuild", "index-allsite"):
        per = [median(x[method] for x in group) for group in by.values()]
        out[method] = {"median": median(per), "wins": sum(v > 1 for v in per), "n": len(per)}
    return out


def threshold_table(thresholds):
    """Baseline and restricted 600 s thresholds per origin, using the finest grid that completed."""
    geo = read(PRIOR / "network_display.json")
    names = {o: f"O{i}" for i, o in enumerate(geo["origins"], 1)}
    best = {}
    for r in thresholds:
        if r.get("status") != "ok" or r.get("budget_s") != 600:
            continue
        key = (r["origin"], r["arm"])
        if key not in best or r["grid_s"] < best[key]["grid_s"]:
            best[key] = r
    capped = {(r["origin"], r["arm"], r["grid_s"]) for r in thresholds if r.get("status") == "resource_limit"}
    out = []
    for origin in geo["origins"]:
        base = best[(origin, "R")]
        arm = next(a for (o, a) in best if o == origin and a != "R")
        alt = best[(origin, arm)]
        assert alt["grid_s"] == base["grid_s"]
        out.append({
            "origin": names[origin], "condition": base["condition"], "grid_s": base["grid_s"],
            "capped_2s": (origin, "R", 2) in capped, "corridor": arm,
            "sites": [SITES[i] for i in base["answers"]["sites"]],
            "baseline_wh": base["answers"]["threshold_wh"],
            "restricted_sites": [SITES[i] for i in alt["answers"]["sites"]],
            "restricted_wh": alt["answers"]["threshold_wh"],
        })
    return out


def feasibility_counts():
    """Joint (deadline and reserve) decisions per Package 3 cohort from forecasts and outcomes."""
    forecasts = {p["id"]: p for p in read(SOURCE / "package3_physical/forecasts.json")["evidence"]["predictions"]}
    outcomes = [r for r in read(SOURCE / "package3_physical/outcomes.json")["results"] if r.get("status") == "valid"]
    out = {}
    for row in outcomes:
        pred, phys = forecasts[row["id"]], row["physical"]
        budget = row["deadline_s"] - row["issue_s"]
        elapsed = phys["arrival_s"] - row["issue_s"]
        predicted = pred["elapsed_s"] <= budget and pred["min_wh"] >= RESERVE_WH
        actual = elapsed <= budget and phys["minimum_wh"] >= RESERVE_WH
        cell = out.setdefault(row["scope"], {"counts": Counter(), "arrival": [], "margin": []})
        cell["counts"][{(True, True): "tp", (True, False): "fp",
                        (False, False): "tn", (False, True): "fn"}[predicted, actual]] += 1
        cell["arrival"].append(abs(elapsed - pred["elapsed_s"]))
        cell["margin"].append(abs(phys["minimum_wh"] - pred["min_wh"]))
    return {scope: {"n": sum(c["counts"].values()), **{k: c["counts"][k] for k in ("tp", "fp", "tn", "fn")},
                    "arrival_medae_s": median(c["arrival"]), "margin_medae_wh": median(c["margin"])}
            for scope, c in out.items()}


def halo(width=2.4):
    return [patheffects.withStroke(linewidth=width, foreground="white")]


def study_area(folder):
    """F01: Casablanca study area in WGS 84 / UTM zone 29N metres."""
    geo = read(PRIOR / "study_area_map.json")
    net = read(PRIOR / "network_display.json")
    x0, x1, y0, y1 = geo["extent_m"]
    fig, ax = plt.subplots(figsize=(5.2, 7.9), layout="constrained")
    ax.add_patch(Polygon(geo["sea_polygon"], closed=True, facecolor="#dceaf3", edgecolor="none", zorder=0))
    for cls, color, width in (("local", "#e4e7ea", 0.28), ("collector", "#c3c9ce", 0.55),
                              ("arterial", "#9ea7ae", 0.95)):
        ax.add_collection(LineCollection(geo["context_roads"][cls], colors=color, linewidths=width, zorder=1))
    ax.add_collection(LineCollection(list(net["shapes"].values()), colors="#4f6f86", linewidths=0.42, zorder=2))
    ax.plot(*np.asarray(geo["coastline"]).T, color="#7d9db3", lw=0.8, zorder=3)

    corridor_style = {"U1": "#c0392b", "U2": "#7d3c98"}
    corridor_label = {"U1": (3750, 2720), "U2": (3750, 2320)}
    for key, item in geo["corridors"].items():
        ax.add_collection(LineCollection(item["polylines"], colors=corridor_style[key], linewidths=3.2,
                                         capstyle="butt", zorder=5))
        pts = np.vstack(item["polylines"])
        anchor = pts[len(pts) // 2]
        ax.annotate(key, xy=anchor, xytext=corridor_label[key], fontsize=8.5, weight="bold",
                    color=corridor_style[key], va="center", path_effects=halo(),
                    arrowprops={"arrowstyle": "-", "color": corridor_style[key], "lw": 0.8,
                                "shrinkA": 1, "shrinkB": 2}, zorder=7)

    origin_offset = {"O1": (-170, 0, "right"), "O2": (-170, 60, "right"), "O3": (-170, 0, "right"),
                     "O4": (170, 0, "left"), "O5": (-170, -40, "right"), "O6": (170, -40, "left"),
                     "O7": (-170, 0, "right"), "O8": (170, -60, "left")}
    for o in geo["origins"]:
        x, y = o["xy"]
        ax.scatter(x, y, s=34, color="#14324a", edgecolor="white", lw=0.8, zorder=8)
        dx, dy, ha = origin_offset[o["id"]]
        ax.text(x + dx, y + dy, o["id"], ha=ha, va="center", fontsize=8, color="#14324a",
                weight="semibold", path_effects=halo(), zorder=9)
    station_offset = {"S1": (170, -200, "left"), "S2": (-200, 130, "right"), "S3": (0, 250, "center")}
    for s in geo["stations"]:
        x, y = s["xy"]
        ax.scatter(x, y, s=58, marker="s", color="#1e8449", edgecolor="white", lw=0.9, zorder=8)
        dx, dy, ha = station_offset[s["id"]]
        ax.text(x + dx, y + dy, f"{s['id']} {s['short_name']}", ha=ha, va="center", fontsize=7.8,
                color="#145a32", weight="semibold", path_effects=halo(), zorder=9)

    ax.text(700, 10120, "Atlantic Ocean", fontsize=8.5, style="italic", color="#47708c", zorder=4)

    bar_x, bar_y = x1 - 1450, y0 + 380
    for i in range(2):
        ax.add_patch(Rectangle((bar_x + 500 * i, bar_y), 500, 70, facecolor=INK if i == 0 else "white",
                               edgecolor=INK, lw=0.7, zorder=10))
    for i, lab in enumerate(("0", "0.5", "1 km")):
        ax.text(bar_x + 500 * i, bar_y + 140, lab, ha="center", va="bottom", fontsize=7.5,
                path_effects=halo(), zorder=10)

    gamma = np.radians(geo["crs"]["grid_convergence_deg"])
    nx, ny = x1 - 450, y1 - 1250
    length = 700
    ax.annotate("", xy=(nx + length * np.sin(gamma), ny + length * np.cos(gamma)), xytext=(nx, ny),
                arrowprops={"arrowstyle": "-|>,head_width=0.35,head_length=0.7", "color": INK, "lw": 1.3},
                zorder=10)
    ax.text(nx + (length + 170) * np.sin(gamma), ny + length + 170, "N", ha="center", va="center",
            fontsize=9, weight="bold", zorder=10)

    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_xticks([v for _, v in geo["graticule"]["lon"]], [lab for lab, _ in geo["graticule"]["lon"]])
    ax.set_yticks([v for _, v in geo["graticule"]["lat"]], [lab for lab, _ in geo["graticule"]["lat"]])
    ax.tick_params(labelsize=7.5, length=3, direction="out")
    for side in ("top", "right"):
        ax.spines[side].set_visible(True)
    for spine in ax.spines.values():
        spine.set_color("#7f8a92")

    handles = [
        Line2D([], [], color="#4f6f86", lw=1.2, label=f"Analysed road network ({net['n_roads']:,} roads)"),
        Line2D([], [], color="#9ea7ae", lw=1.2, label="Other roads (OpenStreetMap classes)"),
        Line2D([], [], marker="o", ls="none", color="#14324a", ms=5.5, label="Trip origins O1–O8"),
        Line2D([], [], marker="s", ls="none", color="#1e8449", ms=6, label="Charging approach proxies S1–S3"),
        Line2D([], [], color="#c0392b", lw=3, label="Speed-restriction corridor U1"),
        Line2D([], [], color="#7d3c98", lw=3, label="Speed-restriction corridor U2"),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=2, fontsize=7.8, handlelength=1.8,
               columnspacing=1.2)
    ax.text(x0 + 90, y0 + 90, "WGS 84 / UTM zone 29N\nRoads: Casablanca-SUMO v2.2 (CC BY 4.0), from OpenStreetMap\n"
            "Coastline: © OpenStreetMap contributors (ODbL)", ha="left", va="bottom", fontsize=5.6,
            color=GREY, linespacing=1.3, zorder=10,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 2.0})
    save(folder, "F01_study_area", fig)


def charging_accessibility(folder, thresholds):
    """F02: baseline minimum starting charge for the first and second distinct options."""
    rows = threshold_table(thresholds)
    fig, ax = plt.subplots(figsize=(5.6, 3.3), layout="constrained")
    y = np.arange(len(rows))[::-1]
    for yi, row in zip(y, rows):
        a, b = (v / 1000 for v in row["baseline_wh"])
        ax.plot([a, b], [yi, yi], color="#b8c2c9", lw=1.6, zorder=2)
        ax.scatter(a, yi, s=46, color=FIRST, zorder=3)
        ax.scatter(b, yi, s=46, color=SECOND, zorder=3)
    ax.axvline(RESERVE_WH / 1000, color=GREY, lw=0.9, ls="--", zorder=1)
    ax.text(RESERVE_WH / 1000 + 0.012, y[0] + 0.55, "Arrival reserve 1.34 kWh", fontsize=7.8, color=GREY,
            va="bottom")
    ax.set_yticks(y, [row["origin"] for row in rows])
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.set_xlim(1.3, 2.15)
    ax.set_xlabel("Minimum starting charge (kWh)")
    ax.set_ylabel("Trip origin")
    ax.set_axisbelow(True)
    ax.grid(True, axis="x", color=RULE, lw=0.6)
    fig.legend(handles=[
        Line2D([], [], marker="o", ls="none", color=FIRST, ms=6.5, label="First distinct charging option"),
        Line2D([], [], marker="o", ls="none", color=SECOND, ms=6.5, label="Second distinct charging option"),
    ], loc="outside upper center", ncol=2)
    save(folder, "F02_charging_accessibility", fig)


def compression(folder, rows):
    """F03: share of stored labels removed by keeping the two best distinct sites."""
    # Historical figure retained for compact reproduce; corrected panel is results/v2/.
    stats = compression_stats_legacy_mixed(rows)
    sites = sorted(stats)
    values = [100 * stats[s]["reduction"] for s in sites]
    colors = [DART if stats[s]["hypothetical"] else "#5d6d7a" for s in sites]
    fig, ax = plt.subplots(figsize=(4.8, 3.2), layout="constrained")
    x = np.arange(len(sites))
    ax.bar(x, values, width=0.62, color=colors, zorder=3)
    for xi, v, c in zip(x, values, colors):
        if v == 0:
            ax.plot([xi - 0.31, xi + 0.31], [0, 0], color=c, lw=3.5, solid_capstyle="butt", zorder=4,
                    clip_on=False)
    for xi, v in zip(x, values):
        ax.text(xi, v + 1.8, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.5)
    ax.set_xticks(x, [str(s) for s in sites])
    ax.set_xlabel("Number of charging sites, S")
    ax.set_ylabel("Stored labels removed at k = 2 (%)")
    ax.set_ylim(0, 100)
    ax.set_yticks(range(0, 101, 20))
    ax.set_axisbelow(True)
    ax.grid(True, axis="y", color=RULE, lw=0.6)
    ax.legend(handles=[
        Patch(color="#5d6d7a", label="3 real charging approach proxies"),
        Patch(color=DART, label="3 real proxies plus hypothetical sites"),
    ], loc="upper left")
    save(folder, "F03_compression", fig)


def computational_performance(folder, rows):
    """F04: absolute full-lifecycle time for 100 revisions, with paired speedups."""
    stats = long_revision_stats(rows)
    methods = (("index-topk", "DART-EV", DART), ("index-rebuild", "Full rebuild", REBUILD),
               ("demand-maintained", "Maintained-graph search", SEARCH))
    fig, ax = plt.subplots(figsize=(6.6, 3.9), layout="constrained")
    h = 0.26
    centers = np.arange(len(WORKLOADS))[::-1] * 1.15
    for j, (key, label, color) in enumerate(methods):
        ys = centers + (1 - j) * h
        vals = [stats[w]["seconds"][key] for w, _ in WORKLOADS]
        ax.barh(ys, vals, height=h * 0.92, color=color, label=label, zorder=3)
        for yy, v in zip(ys, vals):
            ax.text(v + 0.3, yy, f"{v:.1f} s", va="center", fontsize=7.6, color=INK)
    xmax = 36
    for c, (w, _) in zip(centers, WORKLOADS):
        ax.text(xmax + 0.6, c, f"{stats[w]['speedup_search']:.2f}×", va="center", ha="left",
                fontsize=9, weight="semibold", color=SEARCH)
    ax.text(xmax + 0.6, centers[0] + 1.6 * h, "Paired\nspeedup", va="bottom", ha="left", fontsize=8,
            color=SEARCH)
    ax.set_yticks(centers, [lab for _, lab in WORKLOADS])
    ax.set_xlim(0, xmax)
    ax.set_ylim(centers[-1] - 2 * h, centers[0] + 2 * h)
    ax.set_xlabel("Total time for cold start plus 100 network revisions (s)")
    ax.set_axisbelow(True)
    ax.grid(True, axis="x", color=RULE, lw=0.6)
    fig.legend(loc="outside upper center", ncol=3)
    save(folder, "F04_computational_performance", fig)


def feasibility(folder):
    """F05: correct and incorrect feasibility decisions in the simulator, by cohort."""
    counts = feasibility_counts()
    fig, ax = plt.subplots(figsize=(6.6, 3.7), layout="constrained")
    y = np.arange(len(COHORTS))[::-1]
    for yi, (scope, alt, case) in zip(y, COHORTS):
        left = 0
        for key, _, color in OUTCOMES:
            v = counts[scope][key]
            if v:
                ax.barh(yi, v, left=left, height=0.62, color=color, edgecolor="white", lw=0.8, zorder=3)
                ax.text(left + v / 2, yi, str(v), ha="center", va="center", fontsize=8,
                        color="white" if key in ("tp", "fp") else INK, weight="semibold", zorder=4)
                left += v
    ax.set_yticks(y, [f"{alt}, {case} (n = {counts[s]['n']})" for s, alt, case in COHORTS])
    ax.set_xlim(0, 16)
    ax.set_xticks(range(0, 17, 2))
    ax.set_xlabel("Simulated trips")
    ax.set_axisbelow(True)
    ax.grid(True, axis="x", color=RULE, lw=0.6)
    fig.legend(handles=[Patch(color=c, label=lab) for _, lab, c in OUTCOMES],
              loc="outside upper center", ncol=4, fontsize=8, handlelength=1.2, columnspacing=1.0)
    save(folder, "F05_feasibility_validation", fig)


def render(folder, science, prior, fresh):
    style()
    main = folder / "main"
    rows = package2_rows()
    study_area(main)
    charging_accessibility(main, science["thresholds"])
    compression(main, rows)
    computational_performance(main, rows)
    feasibility(main)
