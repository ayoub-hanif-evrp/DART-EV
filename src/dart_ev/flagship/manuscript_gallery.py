"""Manuscript results gallery.

Reads deposited measurements only. Rebuilds figures, tables and source data
into ``results/`` or a caller-supplied directory. No experiment is rerun.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import statistics
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patheffects
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = ROOT / "results"

MM = 1 / 25.4
W15 = 140 * MM
W2 = 190 * MM

INK = "#222222"
GRID = "#e4e4e4"
BAND = "#f4f4f4"
REF = "#666666"

C_REPAIR = "#0072B2"
C_REBUILD = "#D55E00"
C_DEMAND = "#E69F00"
C_SELECTIVE = "#009E73"
C_NORMAL = "#0072B2"
C_RUSH = "#D55E00"
C_FIRST = "#0072B2"
C_SECOND = "#56B4E9"

RIVAL = {
    "index-rebuild": {"label": "Index rebuild", "color": C_REBUILD, "marker": "s"},
    "demand-maintained": {"label": "Maintained demand", "color": C_DEMAND, "marker": "^"},
    "selective-demand": {"label": "Selective demand", "color": C_SELECTIVE, "marker": "D"},
}

BLOCKS = ("rx-b00", "rx-b01", "rx-b02", "rx-b03")
METHODS = ("index-topk", "index-rebuild", "demand-maintained", "selective-demand")


def style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7.5,
        "axes.labelsize": 7.5,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 6.6,
        "axes.linewidth": 0.6,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.45,
        "axes.axisbelow": True,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.6,
        "ytick.major.size": 2.6,
        "legend.frameon": False,
        "legend.handlelength": 1.6,
        "lines.linewidth": 1.05,
        "lines.markersize": 3.6,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "dart-ev-manuscript",
        "figure.dpi": 150,
    })


def halo(width=2.0):
    return [patheffects.withStroke(linewidth=width, foreground="white")]


def panel(ax, letter, dx=-18, dy=6):
    ax.annotate(
        f"({letter})", xy=(0, 1), xycoords="axes fraction", xytext=(dx, dy),
        textcoords="offset points", fontsize=8.5, fontweight="bold", ha="left", va="bottom",
    )


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, header, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(["" if row.get(c) is None else row.get(c) for c in header])


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def first_existing(*paths):
    for path in paths:
        path = Path(path)
        if path.is_file():
            return path
    raise FileNotFoundError("none of: " + ", ".join(str(p) for p in paths))


def save(fig, folder, name):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.pdf", bbox_inches="tight", pad_inches=0.03,
                metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(folder / f"{name}.svg", bbox_inches="tight", pad_inches=0.03, metadata={"Date": None})
    fig.savefig(folder / f"{name}.png", dpi=600, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def median_ratio_table(jobs, sites):
    by = defaultdict(list)
    for row in jobs:
        by[(int(row["step_s"]), int(row["n_queried"]), row["block_id"], row["method"])].append(
            float(row["lifecycle_ms"]) / 1000.0
        )
    med = {key: statistics.median(vals) for key, vals in by.items()}
    rows = []
    for step in (1, 2, 5):
        for nq in (4, 8):
            for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
                block_rows = []
                for block in BLOCKS:
                    repair = med[(step, nq, block, "index-topk")]
                    other = med[(step, nq, block, rival)]
                    block_rows.append({
                        "sites": sites,
                        "step_s": step,
                        "n_queried": nq,
                        "rival": rival,
                        "block": block,
                        "repair_s": repair,
                        "rival_s": other,
                        "ratio": other / repair,
                        "repair_faster": other > repair,
                    })
                ratios = [r["ratio"] for r in block_rows]
                summary = {
                    "sites": sites,
                    "step_s": step,
                    "n_queried": nq,
                    "rival": rival,
                    "n_blocks": 4,
                    "median_ratio": statistics.median(ratios),
                    "min_ratio": min(ratios),
                    "max_ratio": max(ratios),
                    "repair_wins": sum(1 for r in block_rows if r["repair_faster"]),
                }
                rows.append((summary, block_rows))
    return rows


def load_inputs():
    geo = first_existing(
        ROOT / "results/source_data/inputs/study_area_map.json",
        ROOT / "results/source/prior/study_area_map.json",
    )
    net = first_existing(
        ROOT / "results/source_data/inputs/network_display.json",
        ROOT / "results/source/prior/network_display.json",
    )
    traces = ROOT / "configs/flagship/validation_v2/traces.json"
    fe_rows = ROOT / "results/flagship/final_eval/run_final_eval/rows.jsonl"
    memory = first_existing(
        ROOT / "results/source_data/inputs/memory_working_set.csv",
        ROOT / "paper/figures/final/source_data/Fig4c_memory.csv",
    )
    rank = first_existing(
        ROOT / "results/source_data/inputs/rank_cold.csv",
        ROOT / "paper/figures/final/source_data/Fig4ab_rank.csv",
    )
    lifecycle = first_existing(
        ROOT / "results/source_data/inputs/inventory_lifecycle.csv",
        ROOT / "paper/figures/final/source_data/Fig3a_lifecycle_times.csv",
    )
    dynamic = first_existing(
        ROOT / "results/source_data/inputs/dynamic_repair.csv",
        ROOT / "paper/figures/final/source_data/Fig5_dynamic_repair.csv",
    )
    access = first_existing(
        ROOT / "results/source_data/inputs/accessibility.csv",
        ROOT / "paper/figures/final/source_data/Fig7_accessibility.csv",
    )
    seeds = first_existing(
        ROOT / "results/source_data/inputs/placement_seeds.csv",
        ROOT / "paper/figures/final/source_data/FigS1_placement_seeds.csv",
    )
    return {
        "geo": read_json(geo),
        "net": read_json(net),
        "geo_path": geo,
        "net_path": net,
        "traces": read_json(traces),
        "fe_path": fe_rows,
        "memory": read_csv(memory),
        "memory_path": memory,
        "rank": read_csv(rank),
        "lifecycle": read_csv(lifecycle),
        "dynamic": read_csv(dynamic),
        "access": read_csv(access),
        "seeds": read_csv(seeds),
        "timing3_jobs": read_csv(ROOT / "results/flagship/review2/tables/timing3_jobs.csv"),
        "timing25_jobs": read_csv(ROOT / "results/flagship/review2/tables/timing25_jobs.csv"),
        "timing3_summary": read_json(ROOT / "results/flagship/review2/timing3/summary.json"),
        "timing25_summary": read_json(ROOT / "results/flagship/review2/timing25/summary.json"),
        "margins": read_csv(ROOT / "results/flagship/review2/tables/margin_summary.csv"),
        "pairs": read_csv(ROOT / "results/flagship/review2/tables/pairs_direct50.csv"),
        "forecast": read_csv(ROOT / "results/flagship/review2/tables/forecast_counts.csv"),
        "losses": read_csv(ROOT / "results/flagship/review2/tables/rank_losses.csv"),
        "grids": read_csv(ROOT / "results/flagship/reviewer_followup/figures/FigR2_source.csv"),
        "demand": read_csv(ROOT / "results/flagship/reviewer_followup/tables/demand_ratios.csv"),
        "estimates": read_json(ROOT / "results/flagship/reviewer_followup/sumo_new_estimates.json")["rows"],
        "sumo": read_json(ROOT / "results/flagship/reviewer_followup/sumo_new_summary.json"),
        "findings": read_json(ROOT / "results/flagship/final_eval/run_final_eval/findings.json"),
        "k2": read_json(ROOT / "results/flagship/review2/k2_crosscheck.json"),
    }


def stage_inputs(out):
    dest = Path(out) / "source_data" / "inputs"
    dest.mkdir(parents=True, exist_ok=True)
    copies = {
        "study_area_map.json": first_existing(
            ROOT / "results/source_data/inputs/study_area_map.json",
            ROOT / "results/source/prior/study_area_map.json",
        ),
        "network_display.json": first_existing(
            ROOT / "results/source_data/inputs/network_display.json",
            ROOT / "results/source/prior/network_display.json",
        ),
        "memory_working_set.csv": first_existing(
            ROOT / "results/source_data/inputs/memory_working_set.csv",
            ROOT / "paper/figures/final/source_data/Fig4c_memory.csv",
        ),
        "rank_cold.csv": first_existing(
            ROOT / "results/source_data/inputs/rank_cold.csv",
            ROOT / "paper/figures/final/source_data/Fig4ab_rank.csv",
        ),
        "inventory_lifecycle.csv": first_existing(
            ROOT / "results/source_data/inputs/inventory_lifecycle.csv",
            ROOT / "paper/figures/final/source_data/Fig3a_lifecycle_times.csv",
        ),
        "dynamic_repair.csv": first_existing(
            ROOT / "results/source_data/inputs/dynamic_repair.csv",
            ROOT / "paper/figures/final/source_data/Fig5_dynamic_repair.csv",
        ),
        "accessibility.csv": first_existing(
            ROOT / "results/source_data/inputs/accessibility.csv",
            ROOT / "paper/figures/final/source_data/Fig7_accessibility.csv",
        ),
        "placement_seeds.csv": first_existing(
            ROOT / "results/source_data/inputs/placement_seeds.csv",
            ROOT / "paper/figures/final/source_data/FigS1_placement_seeds.csv",
        ),
    }
    for name, src in copies.items():
        target = dest / name
        if Path(src).resolve() != target.resolve():
            shutil.copyfile(src, target)
    return copies


def fig_study_area(data, out, source):
    geo, net, traces = data["geo"], data["net"], data["traces"]
    shapes = net["shapes"]
    origins = []
    for tr in traces["traces"]:
        for origin in tr["origins"]:
            if origin not in origins:
                origins.append(origin)
    roads = sorted(traces["roads"], key=lambda e: shapes[e][0][1])
    road_names = {e: f"R{i}" for i, e in enumerate(roads, 1)}

    added = None
    with data["fe_path"].open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if (row.get("panel") == "blocks" and row.get("sites") == 100
                    and row.get("placement_seed") == 2026120401 and row.get("block") == "val2-b00"):
                added = row["placement"]["added_edges"]
                break
    if added is None:
        raise RuntimeError("100-site placement missing")
    hyp = np.array([shapes[e][len(shapes[e]) // 2] for e in added])
    stations = geo["stations"]

    def mid(edge):
        pts = np.asarray(shapes[edge], dtype=float)
        seg = np.hypot(*np.diff(pts, axis=0).T)
        cum = np.concatenate([[0.0], np.cumsum(seg)])
        half = cum[-1] / 2
        i = min(int(np.searchsorted(cum, half, side="right")) - 1, len(seg) - 1)
        t = (half - cum[i]) / seg[i] if seg[i] else 0.0
        x, y = pts[i] + t * (pts[i + 1] - pts[i])
        return [round(float(x), 2), round(float(y), 2)]

    origin_xy = {o: mid(o) for o in origins}
    letters = {o: chr(ord("A") + i) for i, o in enumerate(origins)}

    fig = plt.figure(figsize=(W15, 5.85))
    ax = fig.add_axes([0.00, 0.00, 0.48, 1.00])
    axz = fig.add_axes([0.54, 0.38, 0.44, 0.60])
    axl = fig.add_axes([0.54, 0.00, 0.44, 0.34])
    axl.axis("off")

    x0, x1, y0, y1 = 850, 4250, 1200, 9500
    ax.add_patch(Polygon(geo["sea_polygon"], closed=True, facecolor="#e6f0f6", edgecolor="none", zorder=0))
    for cls, color, width in (("local", "#eeeeee", 0.25), ("collector", "#dcdcdc", 0.4), ("arterial", "#c8c8c8", 0.7)):
        ax.add_collection(LineCollection(geo["context_roads"][cls], colors=color, linewidths=width, zorder=1))
    ax.add_collection(LineCollection(list(shapes.values()), colors="#7f8c96", linewidths=0.32, zorder=2))
    ax.plot(*np.asarray(geo["coastline"]).T, color="#8fb0c6", lw=0.7, zorder=3)
    ax.scatter(hyp[:, 0], hyp[:, 1], s=8, marker="o", facecolor="white", edgecolor="#555555", lw=0.5, zorder=5)
    for station in stations:
        ax.scatter(*station["xy"], s=28, marker="s", color="#009E73", edgecolor="white", lw=0.6, zorder=7)
    offsets = {"S1": (40, -250, "left"), "S2": (-120, 120, "right"), "S3": (-130, 0, "right")}
    for station in stations:
        dx, dy, ha = offsets[station["id"]]
        ax.text(station["xy"][0] + dx, station["xy"][1] + dy, station["id"], fontsize=6.5,
                fontweight="bold", color="#00694d", ha=ha, va="center", path_effects=halo(), zorder=8)
    origin_off = {
        "1499532548": (-120, 60, "right"), "1499522986": (90, 90, "left"), "1499518741": (110, 40, "left"),
        "392582856": (-30, 170, "center"), "1499520886": (0, 190, "center"), "1499538401": (110, 30, "left"),
        "1499535070": (-120, -60, "right"), "1499531309": (-120, 0, "right"),
    }
    for origin in origins:
        x, y = origin_xy[origin]
        ax.scatter(x, y, s=24, marker="^", color=C_REPAIR, edgecolor="white", lw=0.55, zorder=7)
        dx, dy, ha = origin_off[origin]
        ax.text(x + dx, y + dy, letters[origin], fontsize=6.5, fontweight="bold", color="#004a75",
                ha=ha, va="center", path_effects=halo(), zorder=8)
    for edge in roads:
        ax.add_collection(LineCollection([shapes[edge]], colors="#CC79A7", linewidths=2.1, zorder=6))
    zx0, zx1, zy0, zy1 = 2930, 3480, 1880, 2700
    ax.add_patch(Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fill=False, edgecolor=INK, lw=0.7, zorder=9))

    bar_x, bar_y = x1 - 1250, y0 + 130
    for i in range(2):
        ax.add_patch(Rectangle((bar_x + 500 * i, bar_y), 500, 55, facecolor=INK if i == 0 else "white",
                               edgecolor=INK, lw=0.5, zorder=10))
    for i, lab in enumerate(("0", "0.5", "1 km")):
        ax.text(bar_x + 500 * i, bar_y + 110, lab, ha="center", va="bottom", fontsize=5.8,
                path_effects=halo(), zorder=10)
    gamma = np.radians(geo["crs"]["grid_convergence_deg"])
    nx, ny, length = x1 - 300, y1 - 900, 520
    ax.annotate("", xy=(nx + length * np.sin(gamma), ny + length * np.cos(gamma)), xytext=(nx, ny),
                arrowprops={"arrowstyle": "-|>,head_width=0.28,head_length=0.55", "color": INK, "lw": 0.9}, zorder=10)
    ax.text(nx + (length + 150) * np.sin(gamma), ny + length + 150, "N", ha="center", va="center",
            fontsize=7, fontweight="bold", zorder=10)
    ax.text(x0 + 120, y1 - 250, "Atlantic Ocean", fontsize=6, style="italic", color="#4f7a96", zorder=4)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    lon = [(lab, v) for lab, v in geo["graticule"]["lon"] if x0 <= v <= x1]
    lat = [(lab, v) for lab, v in geo["graticule"]["lat"] if y0 <= v <= y1]
    ax.set_xticks([v for _, v in lon], [lab for lab, _ in lon])
    ax.set_yticks([v for _, v in lat], [lab for lab, _ in lat])
    ax.tick_params(labelsize=5.6, length=2, direction="out")
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#777777")
        spine.set_linewidth(0.5)
    panel(ax, "a", dx=-2, dy=3)

    axz.add_collection(LineCollection(list(shapes.values()), colors="#a7b1b9", linewidths=0.6, zorder=2))
    for edge in roads:
        axz.add_collection(LineCollection([shapes[edge]], colors="#CC79A7", linewidths=2.8, capstyle="butt", zorder=5))
        pts = np.asarray(shapes[edge])
        axz.scatter(pts[[0, -1], 0], pts[[0, -1], 1], s=7, marker="|", color="#8a3d6d", lw=0.7, zorder=6)
        x, y = mid(edge)
        axz.text(x - 32, y, road_names[edge], fontsize=6.5, fontweight="bold", color="#8a3d6d",
                 ha="right", va="center", path_effects=halo(), zorder=8)
    for station in stations:
        if zx0 <= station["xy"][0] <= zx1 and zy0 <= station["xy"][1] <= zy1:
            axz.scatter(*station["xy"], s=36, marker="s", color="#009E73", edgecolor="white", lw=0.7, zorder=7)
            axz.text(station["xy"][0] + 25, station["xy"][1], station["id"], fontsize=6.5, fontweight="bold",
                     color="#00694d", ha="left", va="center", path_effects=halo(), zorder=8)
    in_zoom = hyp[(hyp[:, 0] >= zx0) & (hyp[:, 0] <= zx1) & (hyp[:, 1] >= zy0) & (hyp[:, 1] <= zy1)]
    if len(in_zoom):
        axz.scatter(in_zoom[:, 0], in_zoom[:, 1], s=12, marker="o", facecolor="white", edgecolor="#555555", lw=0.55, zorder=6)
    for origin in origins:
        x, y = origin_xy[origin]
        if zx0 <= x <= zx1 and zy0 <= y <= zy1:
            axz.scatter(x, y, s=28, marker="^", color=C_REPAIR, edgecolor="white", lw=0.55, zorder=7)
    axz.add_patch(Rectangle((zx0 + 40, zy0 + 40), 100, 14, facecolor=INK, edgecolor=INK, lw=0.5, zorder=10))
    axz.text(zx0 + 90, zy0 + 68, "100 m", ha="center", va="bottom", fontsize=5.8, path_effects=halo(), zorder=10)
    axz.set_xlim(zx0, zx1)
    axz.set_ylim(zy0, zy1)
    axz.set_aspect("equal")
    axz.set_xticks([])
    axz.set_yticks([])
    axz.grid(False)
    for spine in axz.spines.values():
        spine.set_visible(True)
        spine.set_color("#777777")
        spine.set_linewidth(0.5)
    panel(axz, "b", dx=-2, dy=3)

    handles = [
        Line2D([], [], color="#7f8c96", lw=1.0, label=f"Analysed roads ({net['n_roads']:,})"),
        Line2D([], [], marker="s", ls="none", color="#009E73", mec="white", ms=5, label="Curated stations S1–S3"),
        Line2D([], [], marker="o", ls="none", mfc="white", mec="#555555", ms=3.5, mew=0.6,
               label="Hypothetical sites, 100-site inventory"),
        Line2D([], [], marker="^", ls="none", color=C_REPAIR, mec="white", ms=5, label="Trip origins A–H"),
        Line2D([], [], color="#CC79A7", lw=2.2, label="Disrupted segments R1–R4"),
    ]
    axl.legend(handles=handles, loc="upper left", fontsize=6.3, handlelength=1.5, borderaxespad=0.0, labelspacing=0.65)
    axl.text(0.0, 0.02, "WGS 84 / UTM zone 29N.\nRoads: Casablanca-SUMO v2.2 (CC BY 4.0).\nCoastline © OpenStreetMap contributors (ODbL).",
             transform=axl.transAxes, fontsize=5.3, color="#666666", va="bottom", linespacing=1.35)
    save(fig, out / "figures/main", "F01_study_area")

    rows = []
    for station in stations:
        rows.append({"layer": "curated_station", "id": station["id"], "edge": station["edge"],
                     "x_m": station["xy"][0], "y_m": station["xy"][1]})
    for edge, (x, y) in zip(added, hyp):
        rows.append({"layer": "hypothetical_site", "id": "", "edge": edge, "x_m": round(float(x), 2), "y_m": round(float(y), 2)})
    for origin in origins:
        rows.append({"layer": "origin", "id": letters[origin], "edge": origin,
                     "x_m": origin_xy[origin][0], "y_m": origin_xy[origin][1]})
    for edge in roads:
        x, y = mid(edge)
        rows.append({"layer": "disrupted_road", "id": road_names[edge], "edge": edge, "x_m": x, "y_m": y})
    write_csv(source / "F01_study_area.csv", ["layer", "id", "edge", "x_m", "y_m"], rows)


def grid_rank_counts(grids):
    rows = []
    for panel_name, n_cond in (("primary", 8), ("new_stratified", 24)):
        for step in (1, 2, 5):
            first = second = 0
            for row in grids:
                if row.get("panel") == panel_name and row.get("step_s") == str(step) and row.get("condition") in {"normal", "rush_hour"}:
                    first += int(row["rank1"])
                    second += int(row["rank2"])
            rows.append({
                "panel": panel_name, "step_s": step, "n": 2 * n_cond,
                "finite_first": first, "finite_second": second,
            })
    return rows


def fig_ranks(data, out, source):
    counts = grid_rank_counts(data["grids"])
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.55), sharey=False)
    for ax, panel_name, title_n, letter in (
        (axes[0], "primary", 16, "a"),
        (axes[1], "new_stratified", 48, "b"),
    ):
        sub = [r for r in counts if r["panel"] == panel_name]
        x = np.arange(3)
        w = 0.36
        ax.bar(x - w / 2, [r["finite_first"] for r in sub], w, color=C_FIRST, label="First site")
        ax.bar(x + w / 2, [r["finite_second"] for r in sub], w, color=C_SECOND, label="Second site")
        ax.set_xticks(x, ["1 s", "2 s", "5 s"])
        ax.set_xlabel("Planning time step")
        ax.set_ylabel("Finite ranks")
        ax.set_ylim(0, title_n + 2)
        ax.set_yticks(range(0, title_n + 1, 4 if title_n == 16 else 8))
        ax.axhline(title_n, color=REF, lw=0.6, ls=":")
        panel(ax, letter)
    axes[0].legend(loc="upper right", ncol=2)
    fig.tight_layout(w_pad=2.2)
    save(fig, out / "figures/main", "F02_rank_availability")
    write_csv(source / "F02_rank_availability.csv",
              ["panel", "step_s", "n", "finite_first", "finite_second"], counts)
    return counts


def fig_pairs(data, out, source):
    rows = [r for r in data["margins"] if r["condition"] in {"normal", "rush_hour"}]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    margins = [0, 25, 50, 100, 150]
    x = np.arange(len(margins))
    w = 0.36
    for offset, condition, color, label in ((-w / 2, "normal", C_NORMAL, "Normal"), (w / 2, "rush_hour", C_RUSH, "Rush hour")):
        vals = []
        ns = []
        for margin in margins:
            row = next(r for r in rows if int(r["margin_wh"]) == margin and r["condition"] == condition)
            vals.append(int(row["both"]))
            ns.append(int(row["n"]))
        ax.bar(x + offset, vals, w, color=color, label=label)
    ax.set_xticks(x, [str(m) for m in margins])
    ax.set_xlabel("Added charge above the second-site threshold (Wh)")
    ax.set_ylabel("Pairs in which both routes pass")
    ax.set_ylim(0, 28)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=2)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F03_common_energy")
    write_csv(source / "F03_common_energy.csv",
              ["margin_wh", "condition", "n", "both", "only_first", "only_second", "neither"],
              data["margins"])


def plot_ratio_panel(ax, block_rows, summary_rows, step_filter, nq, letter):
    rivals = ("index-rebuild", "demand-maintained", "selective-demand")
    steps = step_filter
    for i, rival in enumerate(rivals):
        style_r = RIVAL[rival]
        xs, ys = [], []
        for j, step in enumerate(steps):
            pts = [r for r in block_rows if r["step_s"] == step and r["n_queried"] == nq and r["rival"] == rival]
            for k, pt in enumerate(pts):
                ax.scatter(j + (i - 1) * 0.18, pt["ratio"], s=12, color=style_r["color"],
                           marker=style_r["marker"], zorder=3, alpha=0.85)
            med = next(s["median_ratio"] for s in summary_rows
                       if s["step_s"] == step and s["n_queried"] == nq and s["rival"] == rival)
            xs.append(j + (i - 1) * 0.18)
            ys.append(med)
        ax.plot(xs, ys, color=style_r["color"], lw=1.0, zorder=2, label=style_r["label"] if letter == "a" else None)
    ax.axhline(1.0, color=REF, lw=0.7, ls="--")
    ax.set_xticks(range(len(steps)), [f"{s} s" for s in steps])
    ax.set_xlabel("Planning time step")
    ax.set_ylabel("Comparator / repair")
    panel(ax, letter)


def fig_timing(data, out, source, jobs, sites, name, folder):
    packed = median_ratio_table(jobs, sites)
    summary = [p[0] for p in packed]
    blocks = [row for p in packed for row in p[1]]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.7), sharey=True)
    plot_ratio_panel(axes[0], blocks, summary, (1, 2, 5), 4, "a")
    plot_ratio_panel(axes[1], blocks, summary, (1, 2, 5), 8, "b")
    axes[0].legend(loc="upper right")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / folder, name)
    write_csv(source / f"{name}.csv",
              ["sites", "step_s", "n_queried", "rival", "block", "repair_s", "rival_s", "ratio", "repair_faster"],
              blocks)
    return summary, blocks


def fig_absolute(data, out, source, jobs3, jobs25):
    def repair_medians(jobs, sites):
        rows = []
        for step in (1, 2, 5):
            vals = []
            for block in BLOCKS:
                times = [float(r["lifecycle_ms"]) / 1000 for r in jobs
                         if int(r["step_s"]) == step and int(r["n_queried"]) == 8
                         and r["block_id"] == block and r["method"] == "index-topk"]
                vals.append(statistics.median(times))
            rows.append({"sites": sites, "step_s": step, "median_repair_s": statistics.median(vals),
                         "block_medians": vals})
        return rows

    three = repair_medians(jobs3, 3)
    twenty = repair_medians(jobs25, 25)
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    x = np.arange(3)
    w = 0.34
    ax.bar(x - w / 2, [r["median_repair_s"] for r in three], w, color=C_REPAIR, label="3 curated sites")
    ax.bar(x + w / 2, [r["median_repair_s"] for r in twenty], w, color="#56B4E9", label="25-site inventory")
    ax.set_xticks(x, ["1 s", "2 s", "5 s"])
    ax.set_xlabel("Planning time step")
    ax.set_ylabel("Repair lifecycle (s)")
    ax.legend(loc="upper right")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F05_lifecycle_cost")
    rows = []
    for item in three + twenty:
        for block, value in zip(BLOCKS, item["block_medians"]):
            rows.append({"sites": item["sites"], "step_s": item["step_s"], "block": block,
                         "repair_s": value, "n_queried": 8})
        rows.append({"sites": item["sites"], "step_s": item["step_s"], "block": "median",
                     "repair_s": item["median_repair_s"], "n_queried": 8})
    write_csv(source / "F05_lifecycle_cost.csv", ["sites", "step_s", "block", "n_queried", "repair_s"], rows)
    return three, twenty


def fig_demand(data, out, source):
    rows = data["demand"]
    fig, ax = plt.subplots(figsize=(W15, 2.75))
    queries = [1, 2, 4, 8, 16, 32]
    for key, color, marker, label in (
        ("maintained_over_repair", C_DEMAND, "^", "Maintained demand"),
        ("selective_over_repair", C_SELECTIVE, "D", "Selective demand"),
    ):
        xs, ys = [], []
        for i, q in enumerate(queries):
            pts = [float(r[key]) for r in rows if int(r["n_queried"]) == q]
            for pt in pts:
                ax.scatter(i, pt, s=12, color=color, marker=marker, alpha=0.8, zorder=3)
            xs.append(i)
            ys.append(statistics.median(pts))
        ax.plot(xs, ys, color=color, marker=marker, label=label, zorder=2)
    ax.axhline(1.0, color=REF, lw=0.7, ls="--")
    ax.set_xticks(range(len(queries)), [str(q) for q in queries])
    ax.set_xlabel("Queried origins")
    ax.set_ylabel("Comparator / repair")
    ax.legend(loc="upper left")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F06_query_volume")
    write_csv(source / "F06_query_volume.csv",
              ["n_queried", "block", "repair_s", "maintained_s", "selective_s",
               "maintained_over_repair", "selective_over_repair"], rows)


def memory_summary(memory):
    rows = []
    for sites in (3, 10, 25, 50, 100):
        for seed in (2026120401, 2026120402, 2026120403):
            cell = {"sites": sites, "seed": seed}
            for mode in ("graph-only", "topk", "allsite"):
                vals = [float(r["current_ws_mib"]) for r in memory
                        if int(r["sites"]) == sites and int(r["seed"]) == seed and r["mode"] == mode]
                cell[mode] = statistics.median(vals)
            cell["ws_reduction"] = 1.0 - cell["topk"] / cell["allsite"]
            rows.append(cell)
    return rows


def fig_efficiency(data, out, source):
    findings = data["findings"]
    mem = memory_summary(data["memory"])
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.7))
    sites = [3, 10, 25, 50, 100]
    labels = []
    for n in sites:
        block = next(b for b in findings["blocks"] if b["sites"] == n)
        full = block["methods"]["allsite-repair"]["retained_labels_median"]
        top = block["methods"]["topk-repair"]["retained_labels_median"]
        labels.append(1.0 - top / full)
    axes[0].plot(sites, [100 * v for v in labels], color=C_REPAIR, marker="o")
    axes[0].axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    axes[0].set_xscale("log")
    axes[0].set_xticks(sites, [str(s) for s in sites])
    axes[0].set_xlabel("Charging sites")
    axes[0].set_ylabel("Label reduction (%)")
    axes[0].set_ylim(0, 90)
    panel(axes[0], "a")

    for seed, marker, color in ((2026120401, "o", "#1a1a1a"), (2026120402, "s", "#666666"), (2026120403, "^", "#a0a0a0")):
        sub = [r for r in mem if r["seed"] == seed]
        axes[1].plot([r["sites"] for r in sub], [100 * r["ws_reduction"] for r in sub],
                     color=color, marker=marker, label=str(seed))
    axes[1].axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    axes[1].set_xscale("log")
    axes[1].set_xticks(sites, [str(s) for s in sites])
    axes[1].set_xlabel("Charging sites")
    axes[1].set_ylabel("Working-set reduction (%)")
    axes[1].legend(title="Seed", loc="upper left")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / "figures/main", "F07_index_efficiency")
    write_csv(source / "F07_label_reduction.csv", ["sites", "label_reduction"],
              [{"sites": s, "label_reduction": v} for s, v in zip(sites, labels)])
    write_csv(source / "F07_working_set.csv",
              ["sites", "seed", "graph-only", "topk", "allsite", "ws_reduction"], mem)
    return labels, mem


def fig_errors(data, out, source):
    rows = [r for r in data["estimates"] if r.get("status") == "estimated"]
    fig, ax = plt.subplots(figsize=(W15, 2.75))
    for rank, color, marker in ((1, C_FIRST, "o"), (2, C_RUSH, "s")):
        vals = [float(r["signed_error_wh"]) for r in rows if str(r["case"]).endswith(f"-r{rank}")]
        jitter = np.linspace(-0.12, 0.12, len(vals))
        ax.scatter(np.full(len(vals), rank) + jitter, vals, s=12, color=color, marker=marker, alpha=0.75, zorder=3)
        ax.plot([rank - 0.22, rank + 0.22], [statistics.median(vals)] * 2, color=INK, lw=1.1, zorder=4)
    ax.axhline(0.0, color=REF, lw=0.7, ls="--")
    ax.set_xticks([1, 2], ["First site", "Second site"])
    ax.set_ylabel("Simulator − model (Wh)")
    ax.set_xlim(0.5, 2.5)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F08_route_error")
    write_csv(source / "F08_route_error.csv",
              ["case", "signed_error_wh", "model_threshold_wh", "required_entry_wh"],
              [{"case": r["case"], "signed_error_wh": r["signed_error_wh"],
                "model_threshold_wh": r["model_threshold_wh"], "required_entry_wh": r["required_entry_wh"]}
               for r in rows])
    return rows


def fig_losses(data, out, source):
    losses = data["losses"]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    slack = [float(r["deadline_slack_s"]) for r in losses]
    pad = [float(r["coarse_padding_s"]) for r in losses]
    ranks = [int(r["rank"]) for r in losses]
    for rank, color, marker, label in ((1, C_FIRST, "o", "First site"), (2, C_RUSH, "s", "Second site")):
        xs = [s for s, r in zip(slack, ranks) if r == rank]
        ys = [p for p, r in zip(pad, ranks) if r == rank]
        ax.scatter(xs, ys, s=16, color=color, marker=marker, label=label, zorder=3)
    ax.set_xlabel("Deadline slack on the 1 s witness (s)")
    ax.set_ylabel("Extra elapsed time after 5 s padding (s)")
    ax.legend(loc="upper right")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F09_rank_loss")
    write_csv(source / "F09_rank_loss.csv", list(losses[0].keys()), losses)


def fig_forecast(data, out, source):
    rows = [r for r in data["forecast"] if r["panel"] == "new_600s"]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    labels = []
    multi, cost = [], []
    for condition in ("normal", "rush_hour"):
        for rank in (1, 2):
            row = next(r for r in rows if r["condition"] == condition and int(r["rank"]) == rank)
            labels.append(("Normal" if condition == "normal" else "Rush") + f"\nrank {rank}")
            multi.append(int(row["multi_bin"]))
            cost.append(int(row["cost_changing_switch"]))
    x = np.arange(len(labels))
    w = 0.36
    ax.bar(x - w / 2, multi, w, color=C_REPAIR, label="Lookups in more than one bin")
    ax.bar(x + w / 2, cost, w, color=C_RUSH, label="At least one cost-changing switch")
    ax.set_xticks(x, labels)
    ax.set_ylabel("Routes")
    ax.set_ylim(0, 28)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.18), ncol=2)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/main", "F10_forecast_bins")
    write_csv(source / "F10_forecast_bins.csv", list(data["forecast"][0].keys()), data["forecast"])


def fig_s_blocks(blocks, out, source):
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.55), sharey=True)
    for ax, rival, letter in zip(axes, ("index-rebuild", "demand-maintained", "selective-demand"), "abc"):
        style_r = RIVAL[rival]
        for step, marker, ls in ((1, "o", "-"), (2, "s", "--"), (5, "^", ":")):
            ys = [next(r["ratio"] for r in blocks if r["block"] == b and r["step_s"] == step
                       and r["n_queried"] == 8 and r["rival"] == rival) for b in BLOCKS]
            ax.plot(range(4), ys, color=style_r["color"], ls=ls, marker=marker, label=f"{step} s")
        ax.axhline(1.0, color=REF, lw=0.7, ls="--")
        ax.set_xticks(range(4), ["B00", "B01", "B02", "B03"])
        ax.set_xlabel(style_r["label"])
        panel(ax, letter)
    axes[0].set_ylabel("Comparator / repair")
    axes[2].legend(loc="upper right", fontsize=6.2)
    fig.tight_layout(w_pad=1.4)
    save(fig, out / "figures/supplementary", "S02_block_ratios")
    write_csv(source / "S02_block_ratios.csv",
              ["sites", "step_s", "n_queried", "rival", "block", "repair_s", "rival_s", "ratio", "repair_faster"],
              blocks)


def fig_s_inventory(data, out, source):
    rows = data["lifecycle"]
    fig, ax = plt.subplots(figsize=(W15, 2.75))
    methods = (
        ("allsite-rebuild", C_REBUILD, "s", "Full rebuild"),
        ("allsite-repair", C_DEMAND, "s", "Full repair"),
        ("topk-rebuild", C_SECOND, "o", "Top-k rebuild"),
        ("topk-repair", C_REPAIR, "o", "Top-k repair"),
    )
    sites = [3, 10, 25, 50, 100]
    for method, color, marker, label in methods:
        ys = []
        for n in sites:
            vals = [float(r["median_lifecycle_s"]) for r in rows if r["method"] == method and int(r["sites"]) == n]
            ys.append(statistics.median(vals))
        ax.plot(sites, ys, color=color, marker=marker, label=label)
    ax.axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    ax.set_xscale("log")
    ax.set_xticks(sites, [str(s) for s in sites])
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Lifecycle time (s)")
    ax.legend(loc="upper left")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S03_inventory_lifecycle")
    write_csv(source / "S03_inventory_lifecycle.csv", list(rows[0].keys()), rows)


def fig_s_dynamic(data, out, source):
    rows = [r for r in data["dynamic"] if r["panel"] == "a"]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    for workload, color, marker, label in (
        ("local_low", C_REPAIR, "o", "Local, low change"),
        ("local_high", C_RUSH, "s", "Local, high change"),
        ("mixed", C_DEMAND, "^", "Mixed"),
    ):
        sub = [r for r in rows if r["workload"] == workload]
        ys = [float(r["rebuild_over_repair"]) for r in sub]
        ax.scatter(range(len(ys)), ys, color=color, marker=marker, s=18, label=label, zorder=3)
        ax.plot([-0.3, len(ys) - 0.7], [statistics.median(ys)] * 2, color=color, lw=1.0)
    ax.axhline(1.0, color=REF, lw=0.7, ls="--")
    ax.set_xticks(range(8), [f"B0{i}" for i in range(8)])
    ax.set_xlabel("Validation block")
    ax.set_ylabel("Rebuild / repair")
    ax.set_ylim(0.6, 8.4)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S04_local_repair")
    write_csv(source / "S04_local_repair.csv", list(rows[0].keys()), rows)


def fig_s_seeds(data, out, source):
    rows = data["seeds"]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    for seed, marker, color in ((2026120401, "o", "#1a1a1a"), (2026120402, "s", "#666666"), (2026120403, "^", "#a0a0a0")):
        sub = [r for r in rows if r["ratio"] == "allsite-rebuild/topk-repair" and r["block"] == "val2-b00"
               and int(r["seed"]) == seed]
        if not sub:
            sub = [r for r in rows if "topk-repair" in r["ratio"] and r["block"] == "val2-b00" and int(r["seed"]) == seed]
        sub = sorted(sub, key=lambda r: int(r["sites"]))
        ax.plot([int(r["sites"]) for r in sub], [float(r["value"]) for r in sub], color=color, marker=marker, label=str(seed))
    ax.axhline(1.0, color=REF, lw=0.7, ls="--")
    ax.axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    ax.set_xscale("log")
    ax.set_xticks([3, 10, 25, 50, 100], ["3", "10", "25", "50", "100"])
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Full rebuild / top-k repair")
    ax.legend(title="Placement seed", loc="upper left")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S05_placement_seeds")
    write_csv(source / "S05_placement_seeds.csv", list(rows[0].keys()), rows)


def fig_s_access(data, out, source):
    rows = [r for r in data["access"] if r["panel"] == "a" and r["condition"] == "normal"]
    fig, ax = plt.subplots(figsize=(W15, 2.7))
    sites = [3, 10, 25, 50, 100]
    for rank, color, marker in ((1, C_FIRST, "o"), (2, C_SECOND, "s"), (3, C_RUSH, "^")):
        ys = []
        for n in sites:
            row = next((r for r in rows if int(r["sites"]) == n and int(r["rank"]) == rank), None)
            ys.append(int(row["finite"]) if row else 0)
        ax.plot(sites, ys, color=color, marker=marker, label=f"At least {rank} site" + ("s" if rank > 1 else ""))
    ax.axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    ax.set_xscale("log")
    ax.set_xticks(sites, [str(s) for s in sites])
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Positions with a finite rank")
    ax.set_ylim(0, 34)
    ax.legend(loc="lower right")
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S06_accessibility")
    write_csv(source / "S06_accessibility.csv", list(data["access"][0].keys()), data["access"])


def fig_s_classes(data, out, source):
    pairs = data["pairs"]
    fig, ax = plt.subplots(figsize=(W15, 2.6))
    classes = ("both", "only_first", "only_second", "neither")
    labels = ("Both pass", "Only first", "Only second", "Neither")
    colors = (C_REPAIR, C_DEMAND, C_SECOND, "#999999")
    x = np.arange(2)
    bottom = np.zeros(2)
    conditions = ("normal", "rush_hour")
    counts = []
    for cls, label, color in zip(classes, labels, colors):
        vals = []
        for condition in conditions:
            n = sum(1 for r in pairs if r["condition"] == condition and r["direct_class"] == cls)
            vals.append(n)
            counts.append({"condition": condition, "class": cls, "n": n})
        ax.bar(x, vals, 0.55, bottom=bottom, color=color, label=label)
        bottom += np.array(vals)
    ax.set_xticks(x, ["Normal", "Rush hour"])
    ax.set_ylabel("Complete pairs")
    ax.set_ylim(0, 28)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=4)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S07_pair_classes")
    write_csv(source / "S07_pair_classes.csv", ["condition", "class", "n"], counts)


def fig_s_forecast300(data, out, source):
    rows = [r for r in data["grids"] if r.get("charge_wh") == "1742.0"]
    fig, ax = plt.subplots(figsize=(W15, 2.6))
    steps = (1, 2, 5)
    x = np.arange(len(steps))
    w = 0.36
    normal = [int(next(r["equal_normal"] for r in rows if int(r["step_s"]) == s)) for s in steps]
    rush = [int(next(r["equal_rush"] for r in rows if int(r["step_s"]) == s)) for s in steps]
    ax.bar(x - w / 2, normal, w, color=C_NORMAL, label="Normal")
    ax.bar(x + w / 2, rush, w, color=C_RUSH, label="Rush hour")
    ax.set_xticks(x, ["1 s", "2 s", "5 s"])
    ax.set_xlabel("Planning time step")
    ax.set_ylabel("Origins with first rank ≤ 1,742 Wh")
    ax.set_ylim(0, 10)
    ax.legend(loc="upper right", ncol=2)
    panel(ax, "a", dx=-28)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S08_charge_decision")
    write_csv(source / "S08_charge_decision.csv",
              ["step_s", "equal_normal", "equal_rush", "n"],
              [{"step_s": s, "equal_normal": n, "equal_rush": h, "n": 8} for s, n, h in zip(steps, normal, rush)])


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(h, "")) for h in header) + " |")
    return "\n".join(lines) + "\n"


def fmt(value, digits=3):
    return f"{value:.{digits}f}"


def build_tables(data, timing3, timing25, counts, labels, mem, three_abs, twenty_abs):
    tables = {}
    tables["T01_study_design"] = {
        "caption": "Study design and measurement contracts.",
        "note": "The primary inventory uses three curated street-access proxies. Inventories above three sites add hypothetical geometry-only placements. Demand, traffic and battery outcomes are simulated.",
        "header": ["Item", "Value"],
        "rows": [
            {"Item": "Case study", "Value": "Central Casablanca road network"},
            {"Item": "Analysed roads", "Value": "6,268"},
            {"Item": "Primary charging sites", "Value": "3 curated access proxies"},
            {"Item": "Optional inventories", "Value": "10, 25, 50 and 100 sites; extras hypothetical"},
            {"Item": "Vehicle capacity / reserve", "Value": "26,800 Wh / 1,340 Wh"},
            {"Item": "Energy discretisation", "Value": "10 ticks per Wh"},
            {"Item": "Matched timing deadline", "Value": "300 s; issue time 900 s"},
            {"Item": "Common-energy deadline", "Value": "600 s"},
            {"Item": "Lifecycle clock", "Value": "cold + update + query; cold includes initialisation"},
            {"Item": "Timing aggregation", "Value": "median within block, then median of four block ratios"},
        ],
    }
    tables["T02_correctness"] = {
        "caption": "Exactness checks retained for the manuscript.",
        "note": "Bounded two-site labels were compared with complete-site witnesses on 48 origin-condition cases. Timing panels required matching phase digests across methods.",
        "header": ["Check", "Result"],
        "rows": [
            {"Check": "Three-site matched lifecycles", "Result": f"{data['timing3_summary']['ok']}/{data['timing3_summary']['n_jobs']}"},
            {"Check": "25-site matched lifecycles", "Result": f"{data['timing25_summary']['ok']}/{data['timing25_summary']['n_jobs']}"},
            {"Check": "Bounded k = 2 versus complete-site witnesses", "Result": f"{data['k2']['n']} cases, {len(data['k2']['mismatches'])} mismatches"},
            {"Check": "Direct and derived +50 Wh pair classes", "Result": "43/43 agree"},
        ],
    }
    rank_rows = []
    for row in counts:
        rank_rows.append({
            "Sample": "Primary 8 origins" if row["panel"] == "primary" else "New 24 origins",
            "Step": f"{row['step_s']} s",
            "Cases": row["n"],
            "Finite first": row["finite_first"],
            "Finite second": row["finite_second"],
        })
    tables["T03_rank_availability"] = {
        "caption": "Finite first and second ranks at a 300 s deadline.",
        "note": "Counts combine normal and rush-hour cases. The 1 s grid is the finer reference. The 5 s grid is retained for computational comparison.",
        "header": ["Sample", "Step", "Cases", "Finite first", "Finite second"],
        "rows": rank_rows,
    }
    def timing_rows(summary):
        out = []
        for row in summary:
            out.append({
                "Step": f"{row['step_s']} s",
                "Queries": row["n_queried"],
                "Comparator": RIVAL[row["rival"]]["label"],
                "Median ratio": fmt(row["median_ratio"]),
                "Range": f"{fmt(row['min_ratio'])}–{fmt(row['max_ratio'])}",
                "Repair faster": f"{row['repair_wins']}/4",
            })
        return out
    tables["T04_timing_three_sites"] = {
        "caption": "Matched lifecycle ratios on the three-site inventory.",
        "note": "Each ratio is comparator time divided by top-k repair time. A ratio above 1 means repair is faster. One 5 s, eight-query rebuild block is below 1.",
        "header": ["Step", "Queries", "Comparator", "Median ratio", "Range", "Repair faster"],
        "rows": timing_rows(timing3),
    }
    tables["T05_timing_twenty_five_sites"] = {
        "caption": "Matched lifecycle ratios on the 25-site inventory.",
        "note": "The 22 added sites are hypothetical. This panel is a scale check, not field validation of those sites.",
        "header": ["Step", "Queries", "Comparator", "Median ratio", "Range", "Repair faster"],
        "rows": timing_rows(timing25),
    }
    demand_rows = []
    for q in (1, 2, 4, 8, 16, 32):
        maintained = [float(r["maintained_over_repair"]) for r in data["demand"] if int(r["n_queried"]) == q]
        selective = [float(r["selective_over_repair"]) for r in data["demand"] if int(r["n_queried"]) == q]
        demand_rows.append({
            "Queries": q,
            "Maintained / repair": fmt(statistics.median(maintained)),
            "Maintained range": f"{fmt(min(maintained))}–{fmt(max(maintained))}",
            "Selective / repair": fmt(statistics.median(selective)),
            "Repair faster vs maintained": f"{sum(v > 1 for v in maintained)}/4",
        })
    tables["T06_query_volume"] = {
        "caption": "Constant 32-origin graph, 5 s step, demand comparators.",
        "note": "At one queried origin, maintained demand is faster than repair in every block. The 2.059 median applies only to 32 queried origins.",
        "header": ["Queries", "Maintained / repair", "Maintained range", "Selective / repair", "Repair faster vs maintained"],
        "rows": demand_rows,
    }
    tables["T07_common_energy"] = {
        "caption": "Common-energy outcomes on 43 complete pairs.",
        "note": "Both routes receive the second-site threshold plus the listed margin. A failed prescribed route does not exclude another path to the same site. Margins other than the direct +50 Wh confirmation are derived from estimated requirements.",
        "header": ["Added Wh", "Normal both-pass", "Rush-hour both-pass", "Combined both-pass"],
        "rows": [
            {
                "Added Wh": m,
                "Normal both-pass": f"{next(r['both'] for r in data['margins'] if r['condition']=='normal' and int(r['margin_wh'])==m)}/22",
                "Rush-hour both-pass": f"{next(r['both'] for r in data['margins'] if r['condition']=='rush_hour' and int(r['margin_wh'])==m)}/21",
                "Combined both-pass": f"{next(r['both'] for r in data['margins'] if r['condition']=='all' and int(r['margin_wh'])==m)}/43",
            }
            for m in (0, 25, 50, 100, 150)
        ],
    }
    plus = next(r for r in data["margins"] if r["condition"] == "all" and int(r["margin_wh"]) == 50)
    tables["T08_simulation"] = {
        "caption": "Simulated reserve checks.",
        "note": "The 14/91 count is the direct +50 Wh observation on 91 sealed routes. The common-energy +50 Wh row uses the same charge on both routes of a pair.",
        "header": ["Quantity", "Value"],
        "rows": [
            {"Quantity": "Direct +50 Wh false-feasible routes", "Value": "14/91"},
            {"Quantity": "Normal / rush-hour split of those failures", "Value": "0/46 and 14/45"},
            {"Quantity": "Direct +50 Wh pair classes", "Value": f"{plus['both']} both, {plus['only_first']} only first, {plus['only_second']} only second, {plus['neither']} neither"},
            {"Quantity": "Signed-error MAE on 91 routes", "Value": f"{data['sumo']['mae_wh']:.2f} Wh"},
            {"Quantity": "Signed-error median", "Value": f"{data['sumo']['median_error_wh']:.2f} Wh"},
        ],
    }
    high = [float(r["rebuild_over_repair"]) for r in data["dynamic"] if r["panel"] == "a" and r["workload"] == "local_high"]
    low = [float(r["rebuild_over_repair"]) for r in data["dynamic"] if r["panel"] == "a" and r["workload"] == "local_low"]
    mixed = [float(r["rebuild_over_repair"]) for r in data["dynamic"] if r["panel"] == "a" and r["workload"] == "mixed"]
    seed1 = next(r for r in mem if r["sites"] == 100 and r["seed"] == 2026120401)
    tables["T09_efficiency_and_scope"] = {
        "caption": "Index efficiency and workload boundaries.",
        "note": "Label reduction and working-set reduction are different measurements. The 6.239 ratio belongs only to the high-change local 100-revision workload.",
        "header": ["Quantity", "Value"],
        "rows": [
            {"Quantity": "100-site retained-label reduction, inventory panel", "Value": f"{100 * labels[-1]:.2f}%"},
            {"Quantity": "100-site working-set reduction, seed 2026120401", "Value": f"{100 * seed1['ws_reduction']:.2f}%"},
            {"Quantity": "Local-low rebuild / repair, 100 revisions", "Value": fmt(statistics.median(low))},
            {"Quantity": "Local-high rebuild / repair, 100 revisions", "Value": fmt(statistics.median(high))},
            {"Quantity": "Mixed rebuild / repair, 100 revisions", "Value": fmt(statistics.median(mixed))},
            {"Quantity": "Three-site repair lifecycle, 8 queries, 1 / 2 / 5 s", "Value": " / ".join(fmt(r["median_repair_s"]) for r in three_abs) + " s"},
            {"Quantity": "25-site repair lifecycle, 8 queries, 1 / 2 / 5 s", "Value": " / ".join(fmt(r["median_repair_s"]) for r in twenty_abs) + " s"},
        ],
    }
    tables["ST01_block_ratios_three_sites"] = {
        "caption": "Three-site block ratios.",
        "note": "Each value is the comparator median lifecycle divided by the repair median lifecycle in that block.",
        "header": ["Step", "Queries", "Comparator", "Block", "Repair s", "Comparator s", "Ratio"],
        "rows": [],
    }
    tables["ST02_forecast_and_rank_loss"] = {
        "caption": "Forecast-bin counts and 1 s to 5 s rank loss.",
        "note": "A 300 s route stays inside one bin. At 600 s, 63 of 91 routes use more than one bin, including two routes whose final lookup starts in the next bin. Sixteen of 21 finite 1 s second ranks are lost at 5 s.",
        "header": ["Quantity", "Value"],
        "rows": [
            {"Quantity": "Multi-bin routes at 300 s", "Value": "0/53"},
            {"Quantity": "Multi-bin routes at 600 s", "Value": "63/91"},
            {"Quantity": "Cost-changing switches among those 63", "Value": "36"},
            {"Quantity": "Lost first ranks, 1 s to 5 s", "Value": "15/63"},
            {"Quantity": "Lost second ranks, 1 s to 5 s", "Value": "16/21"},
        ],
    }
    tables["ST03_memory_by_seed"] = {
        "caption": "Current working set after index construction.",
        "note": "Values are medians of three repeats. Working set is not peak resident memory and is not the label-count reduction.",
        "header": ["Sites", "Seed", "Graph only (MiB)", "Top-k (MiB)", "Full index (MiB)", "Reduction"],
        "rows": [
            {
                "Sites": r["sites"], "Seed": r["seed"],
                "Graph only (MiB)": fmt(r["graph-only"], 3),
                "Top-k (MiB)": fmt(r["topk"], 3),
                "Full index (MiB)": fmt(r["allsite"], 3),
                "Reduction": f"{100 * r['ws_reduction']:.2f}%",
            }
            for r in mem
        ],
    }
    return tables


def write_tables(out, tables, block_rows):
    tables["ST01_block_ratios_three_sites"]["rows"] = [
        {
            "Step": f"{r['step_s']} s",
            "Queries": r["n_queried"],
            "Comparator": RIVAL[r["rival"]]["label"],
            "Block": r["block"],
            "Repair s": fmt(r["repair_s"]),
            "Comparator s": fmt(r["rival_s"]),
            "Ratio": fmt(r["ratio"]),
        }
        for r in block_rows
    ]
    main_ids = [k for k in tables if k.startswith("T")]
    supp_ids = [k for k in tables if k.startswith("ST")]
    for folder, ids in ((out / "tables/main", main_ids), (out / "tables/supplementary", supp_ids)):
        folder.mkdir(parents=True, exist_ok=True)
        for key in ids:
            spec = tables[key]
            write_csv(folder / f"{key}.csv", spec["header"], spec["rows"])
            text = f"# {key.replace('_', ' ')}\n\n{spec['caption']}\n\n{md_table(spec['header'], spec['rows'])}\n*{spec['note']}*\n"
            write_text(folder / f"{key}.md", text)
    write_docx(out / "tables/Manuscript_Tables.docx", tables)


def write_docx(path, tables):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    order = [k for k in tables if k.startswith("T")] + [k for k in tables if k.startswith("ST")]

    def p(text, bold=False, size=22, after=120):
        weight = "<w:b/>" if bold else ""
        return (
            f'<w:p><w:pPr><w:spacing w:after="{after}"/></w:pPr>'
            f'<w:r><w:rPr>{weight}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
            f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/></w:rPr>'
            f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"
        )

    def cell(text, header=False):
        fill = '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>' if header else ""
        weight = "<w:b/>" if header else ""
        return (
            f"<w:tc><w:tcPr>{fill}<w:tcW w:w=\"0\" w:type=\"auto\"/></w:tcPr>"
            f"<w:p><w:r><w:rPr>{weight}<w:sz w:val=\"18\"/><w:szCs w:val=\"18\"/>"
            f"<w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(str(text))}</w:t></w:r></w:p></w:tc>"
        )

    body = [p("Manuscript tables", bold=True, size=32, after=200)]
    body.append(p("Editable tables for the scientific manuscript. Captions and notes sit with each table.", size=20))
    for key in order:
        spec = tables[key]
        body.append(p(key.replace("_", " ") + ". " + spec["caption"], bold=True, size=22, after=80))
        rows_xml = ["<w:tr>" + "".join(cell(h, True) for h in spec["header"]) + "</w:tr>"]
        for row in spec["rows"]:
            rows_xml.append("<w:tr>" + "".join(cell(row.get(h, "")) for h in spec["header"]) + "</w:tr>")
        body.append(
            '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="666666"/>'
            '<w:left w:val="nil"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="666666"/>'
            '<w:right w:val="nil"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="DDDDDD"/>'
            '<w:insideV w:val="nil"/>'
            "</w:tblBorders></w:tblPr>"
            + "".join(rows_xml) + "</w:tbl>"
        )
        body.append(p(spec["note"], size=18, after=240))
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>" + "".join(body) +
        '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
        "</w:body></w:document>"
    )
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document)


CAPTIONS = {
    "F01": "Study area in central Casablanca. Analysed roads are drawn in WGS 84 / UTM zone 29N. Squares mark the three curated charging stations. Open circles mark hypothetical sites in the 100-site inventory. Triangles mark trip origins A–H. Magenta segments are the disrupted roads R1–R4. Panel (b) enlarges the corridor beside S1.",
    "F02": "Finite first and second ranks at a 300 s deadline. (a) Eight primary origins, 16 origin-condition cases. (b) Twenty-four new origins, 48 cases. Counts fall as the planning step coarsens from 1 s to 5 s. The dotted line is the number of cases.",
    "F03": "Common-energy success on 43 complete pairs. Both prescribed routes receive the second-site threshold plus the added charge. A pair succeeds only if both routes keep the 1,340 Wh reserve and arrive within 600 s. At +50 Wh, 22/22 normal pairs and 10/21 rush-hour pairs succeed.",
    "F04": "Matched lifecycle ratios on the three-site inventory. Points are the four timing blocks; lines join median ratios. The clock includes initialisation, 30 revisions and the intervening queries. (a) Four queried origins. (b) Eight queried origins. A ratio above 1 means repair is faster. At 5 s and eight queries, rebuild is faster on one block.",
    "F05": "Median repair lifecycle at eight queried origins. Each bar is the median of four block medians. Cost rises sharply at finer steps. The 25-site inventory is a scale check with 22 hypothetical sites.",
    "F06": "Demand comparators on a constant 32-origin graph at a 5 s step. Points are blocks; lines join medians. Repair is slower than maintained demand at one queried origin and faster from eight queried origins onward. The 2.059 median is the 32-query maintained-demand ratio only.",
    "F07": "Index efficiency. (a) Retained-label reduction of top-k repair relative to full repair on the inventory panel. At 100 sites the reduction is 74.38%. (b) Current working-set reduction after index construction. At 100 sites and seed 2026120401 the reduction is 15.47%. The shaded region marks inventories that include hypothetical sites.",
    "F08": "Signed simulator-minus-model error on 91 sealed routes at a 600 s deadline. Horizontal marks are medians. Positive error means the simulator required more entry charge than the model threshold.",
    "F09": "Ranks that are finite at 1 s and lost at 5 s. Every lost rank has positive padding after the 1 s witness is replayed with 5 s advancement. Second-rank losses are 16 of 21.",
    "F10": "Forecast lookups at a 600 s deadline. A route is multi-bin when its movement lookups occupy more than one 300 s bin. Of 91 routes, 63 are multi-bin and 36 have at least one cost-changing switch.",
    "S01": "Matched lifecycle ratios on the 25-site inventory, drawn as in Figure 4. Repair is faster than every comparator in every block. The closest cells are 5 s and four queries.",
    "S02": "Three-site block ratios at eight queried origins. (a) Index rebuild. (b) Maintained demand. (c) Selective demand. Marker and line style distinguish the 1 s, 2 s and 5 s steps. At 5 s, index rebuild is faster than repair on block B02.",
    "S03": "Mixed 20-revision lifecycle time against inventory size, eight validation blocks. The shaded region marks hypothetical site counts.",
    "S04": "Rebuild divided by repair on 100-revision workloads with three curated sites. The high-change local workload has median ratio 6.239. The mixed workload is near parity.",
    "S05": "Placement-seed sensitivity of full rebuild divided by top-k repair on block B00.",
    "S06": "Positions with at least k finite ranks under normal traffic, 300 s deadline, primary seed. Positions share origins and are not independent trials.",
    "S07": "Direct +50 Wh pair classes. Normal traffic: 22 both-pass. Rush hour: 10 both-pass, 8 only-first, 3 only-second.",
    "S08": "Equal-origin first-rank decisions at 1,742 Wh on the eight primary origins. Normal traffic remains 8/8 at every step. Rush hour is 6/8 at 1 s and 2 s, and 5/8 at 5 s.",
}


def write_docs(out, tables):
    captions = ["# Figure captions", ""]
    for key, text in CAPTIONS.items():
        kind = "Figure" if key.startswith("F") else "Supplementary Figure"
        captions.append(f"## {kind} {key}")
        captions.append("")
        captions.append(text)
        captions.append("")
    write_text(out / "CAPTIONS.md", "\n".join(captions))

    readme = """# Results

This folder is the manuscript results catalog. Figures and tables are rebuilt from deposited measurements. No new experiment is required to regenerate them.

```sh
python -m dart_ev.flagship.manuscript_gallery
python -m dart_ev.flagship.manuscript_gallery --check
```

## Reading order

1. [Manuscript handoff](MANUSCRIPT_HANDOFF.md)
2. [Captions](CAPTIONS.md)
3. Main figures in `figures/main/`
4. Main tables in `tables/main/` and `tables/Manuscript_Tables.docx`
5. Supplementary figures and tables
6. Numeric sources in `source_data/`
7. Claim-to-source map in `CLAIM_SOURCES.csv`

## Evidence retained beside the catalog

Working measurements remain under `flagship/`. The published dataset archive and the later dataset-update folder are outside this catalog and were not modified by the gallery rebuild.

## Scope

The primary computational claim uses three curated sites. Larger inventories include hypothetical sites. Simulation checks prescribed routes. A failed witness does not prove that no other path is feasible.
"""
    write_text(out / "README.md", readme)

    handoff = """# Manuscript handoff

Use this note with the figures and tables in this folder. The repository manuscript files were not rewritten.

## Setting

Central Casablanca, 6,268 analysed roads, three curated charging-access proxies, vehicle capacity 26,800 Wh, reserve 1,340 Wh. Larger inventories add hypothetical geometry-only sites. Traffic and battery traces are simulated.

The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, revisions and later queries.

## Main findings

- Exact two-site labels matched complete-site witnesses on 48 origin-condition cases.
- At 300 s, finite first ranks on the combined 64 origin-condition cases are 63, 61 and 48 at 1, 2 and 5 s. Finite second ranks are 21, 13 and 5.
- Of 21 second ranks that exist at 1 s, 16 are lost at 5 s.
- Direct +50 Wh simulation: 14 of 91 sealed routes miss the reserve, all in rush hour. Normal traffic: 0 of 46. Rush hour: 14 of 45.
- Common energy at the second-site threshold plus 50 Wh: 32 of 43 pairs pass on both routes; 8 only first, 3 only second, 0 neither. Derived both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43.
- Three-site matched timing completed 288 of 288 lifecycles. At 5 s and eight queries, selective demand / repair is 1.640.
- The optional 25-site panel also completed 288 of 288 lifecycles. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.
- On the constant 32-origin graph, maintained demand / repair is 2.059 only at 32 queried origins. At one queried origin, maintained demand is faster in every block.
- Forecast lookups stay in one bin on all 53 audited 300 s routes. At 600 s, 63 of 91 routes use more than one bin, and 36 of those change a movement cost.
- Label reduction at 100 sites is 74.38% on the inventory panel. Working-set reduction at the same site count and seed 2026120401 is 15.47%. These are different measurements.
- The 6.239 rebuild / repair ratio applies only to the high-change local 100-revision workload.

## Limitations

Simulation checks prescribed routes. Four rush-hour pairs reverse the simulated energy order even though the model still ranks the first site below the second. Absolute repair cost at 1 s is much higher than at 5 s. Second-rank availability at 5 s is sparse. Hypothetical sites are not field-validated chargers.

## Files

- Figures: `figures/main/F01`–`F10`, `figures/supplementary/S01`–`S08` (`S08` is the 1,742 Wh decision by time step)
- Tables: `tables/main/`, `tables/supplementary/`, `tables/Manuscript_Tables.docx`
- Captions: `CAPTIONS.md`
- Sources: `source_data/`, `CLAIM_SOURCES.csv`
- Measurements: `flagship/review2/`, `flagship/reviewer_followup/`, `flagship/final_eval/`, `flagship/final_audit/`
"""
    write_text(out / "MANUSCRIPT_HANDOFF.md", handoff)

    claims = [
        {"claim": "Three-site timing completion", "value": "288/288", "source": "flagship/review2/timing3/summary.json", "figure_or_table": "T02"},
        {"claim": "25-site timing completion", "value": "288/288", "source": "flagship/review2/timing25/summary.json", "figure_or_table": "T02"},
        {"claim": "Three-site 5 s eight-query selective/repair", "value": "1.640", "source": "source_data/F04_temporal_resolution.csv", "figure_or_table": "F04; T04"},
        {"claim": "25-site 1 s four-query rebuild/repair", "value": "1.513", "source": "source_data/S01_timing_25_sites.csv", "figure_or_table": "S01; T05"},
        {"claim": "25-site 1 s four-query maintained/repair", "value": "1.727", "source": "source_data/S01_timing_25_sites.csv", "figure_or_table": "S01; T05"},
        {"claim": "25-site 1 s eight-query maintained/repair", "value": "2.156", "source": "source_data/S01_timing_25_sites.csv", "figure_or_table": "S01; T05"},
        {"claim": "32-origin maintained/repair at 32 queries", "value": "2.059", "source": "source_data/F06_query_volume.csv", "figure_or_table": "F06; T06"},
        {"claim": "Local-high rebuild/repair", "value": "6.239", "source": "source_data/S04_local_repair.csv", "figure_or_table": "S04; T09"},
        {"claim": "100-site label reduction", "value": "74.38%", "source": "source_data/F07_label_reduction.csv", "figure_or_table": "F07; T09"},
        {"claim": "100-site working-set reduction, seed 2026120401", "value": "15.47%", "source": "source_data/F07_working_set.csv", "figure_or_table": "F07; T09"},
        {"claim": "Finite first ranks at 1/2/5 s", "value": "63/61/48", "source": "source_data/F02_rank_availability.csv", "figure_or_table": "F02; T03"},
        {"claim": "Finite second ranks at 1/2/5 s", "value": "21/13/5", "source": "source_data/F02_rank_availability.csv", "figure_or_table": "F02; T03"},
        {"claim": "Second-rank loss from 1 s to 5 s", "value": "16/21", "source": "flagship/review2/tables/rank_losses.csv", "figure_or_table": "F09; ST02"},
        {"claim": "Direct +50 Wh reserve failures", "value": "14/91", "source": "flagship/reviewer_followup/sumo_new_summary.json", "figure_or_table": "T08"},
        {"claim": "Common energy +50 Wh both-pass", "value": "32/43", "source": "flagship/review2/tables/margin_summary.csv", "figure_or_table": "F03; T07"},
        {"claim": "Derived both-pass counts", "value": "23/25/32/41/43", "source": "source_data/F03_common_energy.csv", "figure_or_table": "F03; T07"},
        {"claim": "Forecast multi-bin at 300 s", "value": "0/53", "source": "flagship/review2/tables/forecast_counts.csv", "figure_or_table": "ST02"},
        {"claim": "Primary origins at or below 1,742 Wh, 5 s", "value": "8/8 normal, 5/8 rush hour", "source": "source_data/S08_charge_decision.csv", "figure_or_table": "S08"},
        {"claim": "Forecast multi-bin at 600 s", "value": "63/91", "source": "source_data/F10_forecast_bins.csv", "figure_or_table": "F10; ST02"},
        {"claim": "Cost-changing switches at 600 s", "value": "36", "source": "source_data/F10_forecast_bins.csv", "figure_or_table": "F10; ST02"},
    ]
    write_csv(out / "CLAIM_SOURCES.csv", ["claim", "value", "source", "figure_or_table"], claims)


def protected_checks(data, timing3, timing25, counts):
    errors = []

    def expect(cond, message):
        if not cond:
            errors.append(message)

    expect(data["timing3_summary"]["ok"] == 288 and data["timing3_summary"]["n_jobs"] == 288, "three-site completion")
    expect(data["timing25_summary"]["ok"] == 288 and data["timing25_summary"]["n_jobs"] == 288, "25-site completion")
    def find(summary, step, nq, rival):
        return next(r for r in summary if r["step_s"] == step and r["n_queried"] == nq and r["rival"] == rival)
    expect(abs(find(timing3, 5, 8, "selective-demand")["median_ratio"] - 1.6404726088723833) < 1e-9, "1.640 ratio")
    expect(abs(find(timing25, 1, 4, "index-rebuild")["median_ratio"] - 1.5127) < 5e-4, "1.513 ratio")
    expect(round(find(timing25, 1, 4, "index-rebuild")["median_ratio"], 3) == 1.513, "1.513 rounded")
    expect(round(find(timing25, 1, 4, "demand-maintained")["median_ratio"], 3) == 1.727, "1.727 rounded")
    expect(round(find(timing25, 1, 8, "demand-maintained")["median_ratio"], 3) == 2.156, "2.156 rounded")
    maintained32 = [float(r["maintained_over_repair"]) for r in data["demand"] if int(r["n_queried"]) == 32]
    expect(round(statistics.median(maintained32), 3) == 2.059, "2.059 ratio")
    high = [float(r["rebuild_over_repair"]) for r in data["dynamic"] if r["panel"] == "a" and r["workload"] == "local_high"]
    expect(round(statistics.median(high), 3) == 6.239, "6.239 ratio")
    first = [sum(r["finite_first"] for r in counts if r["step_s"] == s) for s in (1, 2, 5)]
    second = [sum(r["finite_second"] for r in counts if r["step_s"] == s) for s in (1, 2, 5)]
    expect(first == [63, 61, 48], f"first ranks {first}")
    expect(second == [21, 13, 5], f"second ranks {second}")
    expect(sum(1 for r in data["losses"] if int(r["rank"]) == 2) == 16, "16 second-rank losses")
    expect(data["sumo"]["margins"][2]["direct_false_feasible"] == 14, "14/91")
    plus = next(r for r in data["margins"] if r["condition"] == "all" and int(r["margin_wh"]) == 50)
    expect(int(plus["both"]) == 32 and int(plus["only_first"]) == 8 and int(plus["only_second"]) == 3 and int(plus["neither"]) == 0, "32/8/3/0")
    both = [int(next(r["both"] for r in data["margins"] if r["condition"] == "all" and int(r["margin_wh"]) == m)) for m in (0, 25, 50, 100, 150)]
    expect(both == [23, 25, 32, 41, 43], f"derived both-pass {both}")
    multi300 = sum(int(r["multi_bin"]) for r in data["forecast"] if r["panel"] in {"primary_300s", "new_300s"})
    n300 = sum(int(r["n"]) for r in data["forecast"] if r["panel"] in {"primary_300s", "new_300s"})
    expect(multi300 == 0 and n300 == 53, f"300 s bins {multi300}/{n300}")
    multi600 = sum(int(r["multi_bin"]) for r in data["forecast"] if r["panel"] == "new_600s")
    cost600 = sum(int(r["cost_changing_switch"]) for r in data["forecast"] if r["panel"] == "new_600s")
    expect(multi600 == 63 and cost600 == 36, f"600 s bins {multi600}/{cost600}")
    labels100 = next(b for b in data["findings"]["blocks"] if b["sites"] == 100)
    reduction = 1 - labels100["methods"]["topk-repair"]["retained_labels_median"] / labels100["methods"]["allsite-repair"]["retained_labels_median"]
    expect(round(100 * reduction, 2) == 74.38, f"label reduction {reduction}")
    mem = memory_summary(data["memory"])
    seed1 = next(r for r in mem if r["sites"] == 100 and r["seed"] == 2026120401)
    expect(round(100 * seed1["ws_reduction"], 2) == 15.47, f"working set {seed1['ws_reduction']}")
    expect(len(data["k2"]["mismatches"]) == 0 and data["k2"]["n"] == 48, "k2 cross-check")
    return errors


def catalog_files(out):
    required = []
    for name in ("F01_study_area", "F02_rank_availability", "F03_common_energy", "F04_temporal_resolution",
                 "F05_lifecycle_cost", "F06_query_volume", "F07_index_efficiency", "F08_route_error",
                 "F09_rank_loss", "F10_forecast_bins"):
        for ext in (".pdf", ".svg", ".png"):
            required.append(out / "figures/main" / f"{name}{ext}")
    for name in ("S01_timing_25_sites", "S02_block_ratios", "S03_inventory_lifecycle", "S04_local_repair",
                 "S05_placement_seeds", "S06_accessibility", "S07_pair_classes", "S08_charge_decision"):
        for ext in (".pdf", ".svg", ".png"):
            required.append(out / "figures/supplementary" / f"{name}{ext}")
    for name in ("README.md", "CAPTIONS.md", "MANUSCRIPT_HANDOFF.md", "CLAIM_SOURCES.csv",
                 "tables/Manuscript_Tables.docx"):
        required.append(out / name)
    return required


def build(out):
    out = Path(out)
    style()
    stage_inputs(out)
    data = load_inputs()
    source = out / "source_data"
    source.mkdir(parents=True, exist_ok=True)
    fig_study_area(data, out, source)
    counts = fig_ranks(data, out, source)
    fig_pairs(data, out, source)
    timing3, blocks3 = fig_timing(data, out, source, data["timing3_jobs"], 3, "F04_temporal_resolution", "figures/main")
    three_abs, twenty_abs = fig_absolute(data, out, source, data["timing3_jobs"], data["timing25_jobs"])
    fig_demand(data, out, source)
    labels, mem = fig_efficiency(data, out, source)
    fig_errors(data, out, source)
    fig_losses(data, out, source)
    fig_forecast(data, out, source)
    timing25, blocks25 = fig_timing(data, out, source, data["timing25_jobs"], 25, "S01_timing_25_sites", "figures/supplementary")
    fig_s_blocks(blocks3, out, source)
    fig_s_inventory(data, out, source)
    fig_s_dynamic(data, out, source)
    fig_s_seeds(data, out, source)
    fig_s_access(data, out, source)
    fig_s_classes(data, out, source)
    fig_s_forecast300(data, out, source)
    tables = build_tables(data, timing3, timing25, counts, labels, mem, three_abs, twenty_abs)
    write_tables(out, tables, blocks3)
    write_docs(out, tables)
    errors = protected_checks(data, timing3, timing25, counts)
    missing = [str(p) for p in catalog_files(out) if not p.is_file()]
    if missing:
        errors.append("missing files: " + ", ".join(missing))
    return errors


def check(out):
    out = Path(out)
    data = load_inputs()
    timing3 = [p[0] for p in median_ratio_table(data["timing3_jobs"], 3)]
    timing25 = [p[0] for p in median_ratio_table(data["timing25_jobs"], 25)]
    counts = grid_rank_counts(data["grids"])
    errors = protected_checks(data, timing3, timing25, counts)
    missing = [str(p.relative_to(out)) for p in catalog_files(out) if not p.is_file()]
    if missing:
        errors.append("missing files: " + ", ".join(missing))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="Rebuild or check the manuscript results gallery.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.check:
        errors = check(args.out)
    else:
        errors = build(args.out)
    if errors:
        raise SystemExit("catalog check failed:\n- " + "\n- ".join(errors))
    print(f"{'Checked' if args.check else 'Wrote'} manuscript gallery at {args.out}")


if __name__ == "__main__":
    main()
