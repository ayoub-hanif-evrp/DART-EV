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
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT = ROOT / "results"

MM = 1 / 25.4
W1 = 88 * MM
W2 = 178 * MM

INK = "#222222"
GRID = "#e6e6e6"
BAND = "#f3f3f3"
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
SITES = (3, 10, 25, 50, 100)
GEN = "python -m dart_ev.flagship.manuscript_gallery"

MAIN_FIGURES = (
    "F01_study_area",
    "F02_identity_change",
    "F03_inventory_cost",
    "F04_query_volume",
    "F05_revision_scope",
    "F06_temporal_resolution",
    "F07_departure_energy",
    "F08_rank_availability",
    "F09_route_error",
    "F10_common_energy",
    "F11_second_site_gap",
    "F12_gap_reversals",
    "F13_realization_common_charge",
    "F14_energy_accessibility",
    "F16_systematic_reversals",
)
SUPP_FIGURES = (
    "S01_rank_limit",
    "S02_working_set",
    "S03_resolution_cost",
    "S04_rank_sensitivity",
    "S05_lost_ranks",
    "S06_forecast_bins",
    "S07_pair_reversals",
    "S08_timing_25_sites",
    "S09_block_ratios",
    "S10_local_repair",
    "F15_rounding_penalties",
)
STALE_FIGURES = (
    "F02_rank_availability",
    "F03_common_energy",
    "F04_temporal_resolution",
    "F05_lifecycle_cost",
    "F06_query_volume",
    "F07_index_efficiency",
    "F08_route_error",
    "F09_rank_loss",
    "F10_forecast_bins",
    "S02_block_ratios",
    "S03_inventory_lifecycle",
    "S04_local_repair",
    "S05_placement_seeds",
    "S06_accessibility",
    "S07_pair_classes",
    "S08_charge_decision",
    "S01_timing_25_sites",
    "F07_label_reduction",
    "F07_working_set",
)


def style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 8,
        "axes.labelsize": 8,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.2,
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
        "grid.linewidth": 0.4,
        "axes.axisbelow": True,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.4,
        "ytick.major.size": 2.4,
        "legend.frameon": False,
        "legend.handlelength": 1.5,
        "lines.linewidth": 1.05,
        "lines.markersize": 3.5,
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


def panel(ax, letter, dx=-16, dy=5):
    ax.annotate(
        f"({letter})", xy=(0, 1), xycoords="axes fraction", xytext=(dx, dy),
        textcoords="offset points", fontsize=9, fontweight="bold", ha="left", va="bottom",
    )


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_jsonl(path):
    rows = []
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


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


def fmt(value, digits=3):
    return f"{value:.{digits}f}"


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
                    "median_repair_s": statistics.median(
                        med[(step, nq, block, "index-topk")] for block in BLOCKS
                    ),
                    "median_rival_s": statistics.median(
                        med[(step, nq, block, rival)] for block in BLOCKS
                    ),
                }
                rows.append((summary, block_rows))
    return rows


def load_timing_jobs(folder):
    jobs = []
    for path in sorted(Path(folder).glob("*.json")):
        jobs.append(read_json(path))
    return jobs


def load_inputs():
    geo = first_existing(
        ROOT / "results/source_data/inputs/study_area_map.json",
        ROOT / "results/source/prior/study_area_map.json",
    )
    net = first_existing(
        ROOT / "results/source_data/inputs/network_display.json",
        ROOT / "results/source/prior/network_display.json",
    )
    memory = first_existing(
        ROOT / "results/source_data/inputs/memory_working_set.csv",
        ROOT / "results/flagship/final_audit/run_corrected_timing/staging_collection/source_data/Fig4c_memory.csv",
    )
    rank = first_existing(ROOT / "results/source_data/inputs/rank_cold.csv")
    dynamic = first_existing(ROOT / "results/source_data/inputs/dynamic_repair.csv")
    access = first_existing(ROOT / "results/source_data/inputs/accessibility.csv")
    seeds = first_existing(ROOT / "results/source_data/inputs/placement_seeds.csv")
    inventory = []
    with (ROOT / "results/flagship/final_eval/run_final_eval/rows.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if (row.get("panel") == "blocks" and row.get("placement_seed") == 2026120401
                    and row.get("status") == "ok"):
                inventory.append(row)
    return {
        "geo": read_json(geo),
        "net": read_json(net),
        "protocol": read_json(ROOT / "configs/flagship/reviewer_followup/protocol.json"),
        "traces": read_json(ROOT / "configs/flagship/validation_v2/traces.json"),
        "fe_rows": read_jsonl(ROOT / "results/flagship/final_eval/run_final_eval/rows.jsonl"),
        "inventory": inventory,
        "memory": read_csv(memory),
        "rank": read_csv(rank),
        "dynamic": read_csv(dynamic),
        "access": read_csv(access),
        "seeds": read_csv(seeds),
        "timing3_jobs": read_csv(ROOT / "results/flagship/review2/tables/timing3_jobs.csv"),
        "timing25_jobs": read_csv(ROOT / "results/flagship/review2/tables/timing25_jobs.csv"),
        "timing3_detail": load_timing_jobs(ROOT / "results/flagship/review2/timing3/jobs"),
        "timing3_summary": read_json(ROOT / "results/flagship/review2/timing3/summary.json"),
        "timing25_summary": read_json(ROOT / "results/flagship/review2/timing25/summary.json"),
        "margins": read_csv(ROOT / "results/flagship/review2/tables/margin_summary.csv"),
        "pairs": read_csv(ROOT / "results/flagship/review2/tables/pairs_direct50.csv"),
        "derived_pairs": read_csv(ROOT / "results/flagship/review2/tables/pairs_derived.csv"),
        "forecast": read_csv(ROOT / "results/flagship/review2/tables/forecast_counts.csv"),
        "losses": read_csv(ROOT / "results/flagship/review2/tables/rank_losses.csv"),
        "grids": read_csv(ROOT / "results/flagship/reviewer_followup/figures/FigR2_source.csv"),
        "grid_rows": read_jsonl(ROOT / "results/flagship/reviewer_followup/grids/rows.jsonl"),
        "grid_availability": read_csv(ROOT / "results/flagship/reviewer_followup/tables/grid_availability.csv"),
        "demand": read_csv(ROOT / "results/flagship/reviewer_followup/tables/demand_ratios.csv"),
        "estimates": read_json(ROOT / "results/flagship/reviewer_followup/sumo_new_estimates.json")["rows"],
        "sumo": read_json(ROOT / "results/flagship/reviewer_followup/sumo_new_summary.json"),
        "sumo_cases": read_csv(ROOT / "results/flagship/reviewer_followup/tables/sumo_new_cases.csv"),
        "findings": read_json(ROOT / "results/flagship/final_eval/run_final_eval/findings.json"),
        "k2": read_json(ROOT / "results/flagship/review2/k2_crosscheck.json"),
        "local_work": read_csv(ROOT / "results/flagship/reviewer_followup/tables/local_repair_work.csv"),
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
        "memory_working_set.csv": first_existing(ROOT / "results/source_data/inputs/memory_working_set.csv"),
        "rank_cold.csv": first_existing(ROOT / "results/source_data/inputs/rank_cold.csv"),
        "inventory_lifecycle.csv": first_existing(ROOT / "results/source_data/inputs/inventory_lifecycle.csv"),
        "dynamic_repair.csv": first_existing(ROOT / "results/source_data/inputs/dynamic_repair.csv"),
        "accessibility.csv": first_existing(ROOT / "results/source_data/inputs/accessibility.csv"),
        "placement_seeds.csv": first_existing(ROOT / "results/source_data/inputs/placement_seeds.csv"),
    }
    for name, src in copies.items():
        target = dest / name
        if Path(src).resolve() != target.resolve():
            shutil.copyfile(src, target)


def clear_stale(out):
    for name in STALE_FIGURES:
        for folder in (out / "figures/main", out / "figures/supplementary"):
            for ext in (".pdf", ".svg", ".png"):
                path = folder / f"{name}{ext}"
                if path.is_file():
                    path.unlink()
        csv_path = out / "source_data" / f"{name}.csv"
        if csv_path.is_file():
            csv_path.unlink()
    for folder in (out / "tables/main", out / "tables/supplementary"):
        if folder.is_dir():
            for path in folder.glob("*"):
                if path.is_file():
                    path.unlink()


def mid_edge(shapes, edge):
    pts = np.asarray(shapes[edge], dtype=float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    half = cum[-1] / 2
    i = min(int(np.searchsorted(cum, half, side="right")) - 1, len(seg) - 1)
    t = (half - cum[i]) / seg[i] if seg[i] else 0.0
    x, y = pts[i] + t * (pts[i + 1] - pts[i])
    return [round(float(x), 2), round(float(y), 2)]


def fig_study_area(data, out, source):
    geo, net, traces = data["geo"], data["net"], data["traces"]
    shapes = net["shapes"]
    origins = list(data["protocol"]["primary_origins"])
    extra = list(data["protocol"]["new_origins"])
    roads = sorted(traces["roads"], key=lambda e: shapes[e][0][1])
    road_names = {e: f"R{i}" for i, e in enumerate(roads, 1)}
    stations = geo["stations"]
    origin_xy = {o: mid_edge(shapes, o) for o in origins}
    extra_xy = {o: mid_edge(shapes, o) for o in extra}
    letters = {o: chr(ord("A") + i) for i, o in enumerate(origins)}

    fig = plt.figure(figsize=(W2, 5.55))
    ax = fig.add_axes([0.00, 0.00, 0.50, 1.00])
    axz = fig.add_axes([0.545, 0.26, 0.445, 0.72])
    axl = fig.add_axes([0.545, 0.00, 0.445, 0.24])
    axl.axis("off")

    x0, x1, y0, y1 = 850, 4250, 1200, 9500
    ax.add_patch(Polygon(geo["sea_polygon"], closed=True, facecolor="#e7f1f6", edgecolor="none", zorder=0))
    for cls, color, width in (("local", "#eeeeee", 0.22), ("collector", "#dcdcdc", 0.38), ("arterial", "#c8c8c8", 0.65)):
        ax.add_collection(LineCollection(geo["context_roads"][cls], colors=color, linewidths=width, zorder=1))
    ax.add_collection(LineCollection(list(shapes.values()), colors="#7f8c96", linewidths=0.30, zorder=2))
    ax.plot(*np.asarray(geo["coastline"]).T, color="#8fb0c6", lw=0.7, zorder=3)
    for xy in extra_xy.values():
        ax.scatter(*xy, s=11, marker="v", facecolor="white", edgecolor="#444444", lw=0.45, zorder=6)
    for station in stations:
        ax.scatter(*station["xy"], s=34, marker="s", color="#009E73", edgecolor="white", lw=0.55, zorder=7)
    offsets = {"S1": (40, -250, "left"), "S2": (-120, 120, "right"), "S3": (-130, 0, "right")}
    for station in stations:
        dx, dy, ha = offsets[station["id"]]
        ax.text(station["xy"][0] + dx, station["xy"][1] + dy, station["id"], fontsize=8.6,
                fontweight="bold", color="#00694d", ha=ha, va="center", path_effects=halo(2.4), zorder=8)
    origin_off = {
        origins[0]: (-120, 60, "right"), origins[1]: (90, 90, "left"), origins[2]: (110, 40, "left"),
        origins[3]: (-30, 170, "center"), origins[4]: (0, 190, "center"), origins[5]: (110, 30, "left"),
        origins[6]: (-120, -60, "right"), origins[7]: (-120, 0, "right"),
    }
    for origin in origins:
        x, y = origin_xy[origin]
        ax.scatter(x, y, s=28, marker="^", color=C_REPAIR, edgecolor="white", lw=0.5, zorder=7)
        dx, dy, ha = origin_off[origin]
        ax.text(x + dx, y + dy, letters[origin], fontsize=8.6, fontweight="bold", color="#004a75",
                ha=ha, va="center", path_effects=halo(2.4), zorder=8)
    for edge in roads:
        ax.add_collection(LineCollection([shapes[edge]], colors="#CC79A7", linewidths=2.0, zorder=6))
    zx0, zx1, zy0, zy1 = 2930, 3480, 1880, 2700
    ax.add_patch(Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fill=False, edgecolor=INK, lw=0.7, zorder=9))

    bar_x, bar_y = x1 - 1250, y0 + 130
    for i in range(2):
        ax.add_patch(Rectangle((bar_x + 500 * i, bar_y), 500, 55, facecolor=INK if i == 0 else "white",
                               edgecolor=INK, lw=0.5, zorder=10))
    for i, lab in enumerate(("0", "0.5", "1 km")):
        ax.text(bar_x + 500 * i, bar_y + 110, lab, ha="center", va="bottom", fontsize=7.2,
                path_effects=halo(), zorder=10)
    gamma = np.radians(geo["crs"]["grid_convergence_deg"])
    nx, ny, length = x1 - 300, y1 - 900, 520
    ax.annotate("", xy=(nx + length * np.sin(gamma), ny + length * np.cos(gamma)), xytext=(nx, ny),
                arrowprops={"arrowstyle": "-|>,head_width=0.28,head_length=0.55", "color": INK, "lw": 0.9}, zorder=10)
    ax.text(nx + (length + 150) * np.sin(gamma), ny + length + 150, "N", ha="center", va="center",
            fontsize=8.6, fontweight="bold", zorder=10)
    ax.text(x0 + 120, y1 - 250, "Atlantic Ocean", fontsize=7.6, style="italic", color="#4f7a96", zorder=4)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    lon = [(lab, v) for lab, v in geo["graticule"]["lon"] if x0 <= v <= x1]
    lat = [(lab, v) for lab, v in geo["graticule"]["lat"] if y0 <= v <= y1]
    ax.set_xticks([v for _, v in lon], [lab for lab, _ in lon])
    ax.set_yticks([v for _, v in lat], [lab for lab, _ in lat])
    ax.tick_params(labelsize=7.2, length=2, direction="out")
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#777777")
        spine.set_linewidth(0.5)
    panel(ax, "a", dx=-2, dy=3)

    axz.add_collection(LineCollection(list(shapes.values()), colors="#a7b1b9", linewidths=0.55, zorder=2))
    for edge in roads:
        axz.add_collection(LineCollection([shapes[edge]], colors="#CC79A7", linewidths=2.6, capstyle="butt", zorder=5))
        pts = np.asarray(shapes[edge])
        axz.scatter(pts[[0, -1], 0], pts[[0, -1], 1], s=7, marker="|", color="#8a3d6d", lw=0.7, zorder=6)
        x, y = mid_edge(shapes, edge)
        axz.text(x - 78, y, road_names[edge], fontsize=8.8, fontweight="bold", color="#8a3d6d",
                 ha="right", va="center", path_effects=halo(2.4), zorder=8)
    for station in stations:
        if zx0 <= station["xy"][0] <= zx1 and zy0 <= station["xy"][1] <= zy1:
            axz.scatter(*station["xy"], s=32, marker="s", color="#009E73", edgecolor="white", lw=0.6, zorder=7)
            axz.text(station["xy"][0] + 25, station["xy"][1], station["id"], fontsize=8.6, fontweight="bold",
                     color="#00694d", ha="left", va="center", path_effects=halo(2.4), zorder=8)
    axz.add_patch(Rectangle((zx0 + 40, zy0 + 40), 100, 14, facecolor=INK, edgecolor=INK, lw=0.5, zorder=10))
    axz.text(zx0 + 90, zy0 + 68, "100 m", ha="center", va="bottom", fontsize=7.2, path_effects=halo(), zorder=10)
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
        Line2D([], [], marker="^", ls="none", color=C_REPAIR, mec="white", ms=5, label="Primary origins A–H"),
        Line2D([], [], marker="v", ls="none", mfc="white", mec="#444444", ms=4, label="Additional origins (24)"),
        Line2D([], [], color="#CC79A7", lw=2.0, label="Disrupted segments R1–R4"),
    ]
    legend = axl.legend(handles=handles, loc="upper left", fontsize=7.6, handlelength=1.5, borderaxespad=0.0, labelspacing=0.32)
    fig.canvas.draw()
    legend_box = legend.get_window_extent().transformed(axl.transAxes.inverted())
    axl.text(0.0, legend_box.y0 - 0.04, "WGS 84 / UTM zone 29N.\nRoads: Casablanca-SUMO v2.2 (CC BY 4.0).\nCoastline © OpenStreetMap contributors (ODbL).",
             transform=axl.transAxes, fontsize=6.6, color="#666666", va="top", linespacing=1.22)
    save(fig, out / "figures/main", "F01_study_area")

    rows = []
    for station in stations:
        rows.append({"layer": "curated_station", "id": station["id"], "edge": station["edge"],
                     "x_m": station["xy"][0], "y_m": station["xy"][1]})
    for origin in origins:
        rows.append({"layer": "primary_origin", "id": letters[origin], "edge": origin,
                     "x_m": origin_xy[origin][0], "y_m": origin_xy[origin][1]})
    for i, origin in enumerate(extra, 1):
        rows.append({"layer": "additional_origin", "id": f"N{i:02d}", "edge": origin,
                     "x_m": extra_xy[origin][0], "y_m": extra_xy[origin][1]})
    for edge in roads:
        x, y = mid_edge(shapes, edge)
        rows.append({"layer": "disrupted_road", "id": road_names[edge], "edge": edge, "x_m": x, "y_m": y})
    write_csv(source / "F01_study_area.csv", ["layer", "id", "edge", "x_m", "y_m"], rows)


def fig_identity(out, source):
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.35))
    panels = (
        ("a", "Before", [("A", 5), ("B", 7)], (2, 7)),
        ("b", "After", [("C", 5), ("B", 7)], (2, 5)),
    )
    for ax, (letter, title, succ, ranks) in zip(axes, panels):
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 6.6)
        ax.axis("off")
        ax.text(0.15, 6.35, f"({letter})  {title}", fontsize=9, fontweight="bold", ha="left", va="top")
        parent = (2.3, 3.15)
        child = (7.3, 3.15)
        ax.add_patch(Rectangle((parent[0] - 0.72, parent[1] - 0.55), 1.44, 1.10,
                               facecolor="#f7f7f7", edgecolor=INK, lw=0.8, zorder=3))
        ax.scatter(*child, s=520, marker="o", facecolor="white", edgecolor=INK, lw=0.8, zorder=3)
        ax.add_patch(FancyArrowPatch((child[0] - 0.42, child[1]), (parent[0] + 0.78, parent[1]),
                                     arrowstyle="-|>", mutation_scale=8, color=INK, lw=0.8))
        ax.text(parent[0], parent[1] + 1.05, "Parent, site A", ha="center", va="bottom", fontsize=7.5)
        ax.text(child[0], child[1] + 1.05, "Successor", ha="center", va="bottom", fontsize=7.5)
        ax.text(parent[0], parent[1] + 0.16, "A", ha="center", va="center", fontsize=8)
        ax.text(parent[0], parent[1] - 0.22, "reserve 2", ha="center", va="center", fontsize=6.6)
        ax.text(4.8, 3.42, "0", ha="center", va="bottom", fontsize=7.5, color=REF)
        ax.text(child[0], 1.70, f"({succ[0][0]}, {succ[0][1]}), ({succ[1][0]}, {succ[1][1]})",
                ha="center", va="top", fontsize=8)
        ax.text(parent[0], 1.70, f"ranks ({ranks[0]}, {ranks[1]})", ha="center", va="top", fontsize=8)
    fig.tight_layout(w_pad=1.6)
    save(fig, out / "figures/main", "F02_identity_change")
    write_csv(source / "F02_identity_change.csv",
              ["state", "successor_labels", "parent_ranks", "note"],
              [
                  {"state": "before", "successor_labels": "(A,5),(B,7)", "parent_ranks": "(2,7)",
                   "note": "illustrative; parent is terminal for A at reserve 2"},
                  {"state": "after", "successor_labels": "(C,5),(B,7)", "parent_ranks": "(2,5)",
                   "note": "identity change at the successor"},
              ])


def inventory_blocks(rows):
    out = []
    for sites in SITES:
        blocks = sorted({r["block"] for r in rows if r["sites"] == sites})
        for block in blocks:
            cell = {"sites": sites, "block": block}
            for method in ("allsite-repair", "topk-repair", "allsite-rebuild", "topk-rebuild"):
                sub = [r for r in rows if r["sites"] == sites and r["block"] == block and r["method"] == method]
                cell[f"{method}_labels"] = statistics.median(r["retained_labels"] for r in sub)
                cell[f"{method}_cold_s"] = statistics.median(r["cold_ms"] for r in sub) / 1000.0
                cell[f"{method}_life_s"] = statistics.median(r["lifecycle_ms"] for r in sub) / 1000.0
            cell["label_reduction"] = 1.0 - cell["topk-repair_labels"] / cell["allsite-repair_labels"]
            cell["rebuild_speedup"] = cell["allsite-rebuild_cold_s"] / cell["topk-rebuild_cold_s"]
            out.append(cell)
    return out


def fig_inventory(data, out, source):
    blocks = inventory_blocks(data["inventory"])
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.65))
    for sites in SITES:
        sub = [r for r in blocks if r["sites"] == sites]
        axes[0].scatter([sites] * len(sub), [r["allsite-repair_labels"] / 1000 for r in sub],
                        s=10, color="#999999", marker="o", zorder=2)
        axes[0].scatter([sites] * len(sub), [r["topk-repair_labels"] / 1000 for r in sub],
                        s=10, color=C_REPAIR, marker="o", zorder=2)
        axes[1].scatter([sites] * len(sub), [r["rebuild_speedup"] for r in sub],
                        s=10, color=C_REPAIR, marker="o", zorder=2, alpha=0.75)
    axes[0].plot(SITES, [statistics.median(r["allsite-repair_labels"] for r in blocks if r["sites"] == s) / 1000 for s in SITES],
                 color="#666666", marker="s", label="All sites")
    axes[0].plot(SITES, [statistics.median(r["topk-repair_labels"] for r in blocks if r["sites"] == s) / 1000 for s in SITES],
                 color=C_REPAIR, marker="o", label="Bounded top-k")
    axes[1].plot(SITES, [statistics.median(r["rebuild_speedup"] for r in blocks if r["sites"] == s) for s in SITES],
                 color=C_REPAIR, marker="o")
    axes[1].axhline(1.0, color=REF, lw=0.7, ls="--")
    for ax in axes:
        ax.axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
        ax.set_xscale("log")
        ax.set_xticks(SITES, [str(s) for s in SITES])
        ax.set_xlabel("Charging sites")
    axes[0].set_ylabel("Retained labels (thousands)")
    axes[0].legend(loc="center left")
    axes[1].set_ylabel("All-site / top-k reconstruction")
    panel(axes[0], "a")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / "figures/main", "F03_inventory_cost")
    write_csv(source / "F03_inventory_cost.csv",
              ["sites", "block", "allsite-repair_labels", "topk-repair_labels", "label_reduction",
               "allsite-rebuild_cold_s", "topk-rebuild_cold_s", "rebuild_speedup",
               "allsite-repair_life_s", "topk-repair_life_s"],
              blocks)
    return blocks


def fig_demand(data, out, source):
    rows = data["demand"]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.65), sharey=True)
    queries = [1, 2, 4, 8, 16, 32]
    specs = (
        (axes[0], "maintained_over_repair", C_DEMAND, "^", "Maintained demand", "a"),
        (axes[1], "selective_over_repair", C_SELECTIVE, "D", "Selective demand", "b"),
    )
    for ax, key, color, marker, label, letter in specs:
        for i, q in enumerate(queries):
            pts = [float(r[key]) for r in rows if int(r["n_queried"]) == q]
            ax.scatter([i] * len(pts), pts, s=12, color=color, marker=marker, alpha=0.8, zorder=3)
            ax.plot(i, statistics.median(pts), color=color, marker=marker, ms=4.2, zorder=4)
        meds = [statistics.median(float(r[key]) for r in rows if int(r["n_queried"]) == q) for q in queries]
        ax.plot(range(len(queries)), meds, color=color, lw=1.0, label=label)
        ax.axhline(1.0, color=REF, lw=0.7, ls="--")
        ax.set_xticks(range(len(queries)), [str(q) for q in queries])
        ax.set_xlabel("Queried origins")
        panel(ax, letter)
    axes[0].set_ylabel("Comparator / repair")
    axes[0].legend(loc="upper left")
    axes[1].legend(loc="upper left")
    fig.tight_layout(w_pad=1.8)
    save(fig, out / "figures/main", "F04_query_volume")
    write_csv(source / "F04_query_volume.csv",
              ["n_queried", "block", "repair_s", "maintained_s", "selective_s",
               "maintained_over_repair", "selective_over_repair"], rows)


def revision_rows(jobs):
    rows = []
    for job in jobs:
        if job.get("method") != "index-topk" or int(job.get("n_queried", 0)) != 8 or int(job.get("step_s", 0)) != 1:
            continue
        for rev in job["revisions"]:
            klass = "graph no-op" if rev["graph_noop"] else rev["event_class"]
            rows.append({
                "block": job["block_id"],
                "repeat": job["timing_repeat"],
                "revision": rev["revision"],
                "class": klass,
                "update_ms": rev["update_ms"],
                "recomputed_fraction": (rev["recomputed"] / rev["states"]) if rev["states"] else 0.0,
            })
    return rows


def fig_revisions(data, out, source):
    rows = revision_rows(data["timing3_detail"])
    order = ("graph no-op", "local", "restoration_local", "broad", "restoration_broad")
    labels = {
        "graph no-op": "No-op",
        "local": "Local",
        "restoration_local": "Local\nrestore",
        "broad": "Broad",
        "restoration_broad": "Broad\nrestore",
    }
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.7))
    for i, klass in enumerate(order):
        sub = [r for r in rows if r["class"] == klass]
        axes[0].scatter(np.full(len(sub), i) + np.linspace(-0.12, 0.12, len(sub)),
                        [100 * r["recomputed_fraction"] for r in sub], s=7, color=C_REPAIR, alpha=0.35, zorder=2)
        axes[0].plot([i - 0.22, i + 0.22], [100 * statistics.median(r["recomputed_fraction"] for r in sub)] * 2,
                     color=INK, lw=1.1, zorder=3)
        axes[1].scatter(np.full(len(sub), i) + np.linspace(-0.12, 0.12, len(sub)),
                        [r["update_ms"] for r in sub], s=7, color=C_REBUILD, alpha=0.35, zorder=2)
        axes[1].plot([i - 0.22, i + 0.22], [statistics.median(r["update_ms"] for r in sub)] * 2,
                     color=INK, lw=1.1, zorder=3)
    for ax in axes:
        ax.set_xticks(range(len(order)), [labels[k] for k in order])
    axes[0].set_ylabel("Recomputed states (%)")
    axes[1].set_ylabel("Update time (ms)")
    axes[1].set_yscale("log")
    panel(axes[0], "a")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / "figures/main", "F05_revision_scope")
    write_csv(source / "F05_revision_scope.csv",
              ["block", "repeat", "revision", "class", "update_ms", "recomputed_fraction"], rows)
    return rows


def plot_ratio_panel(ax, block_rows, summary_rows, nq, letter):
    rivals = ("index-rebuild", "demand-maintained", "selective-demand")
    steps = (1, 2, 5)
    for i, rival in enumerate(rivals):
        style_r = RIVAL[rival]
        xs, ys = [], []
        for j, step in enumerate(steps):
            pts = [r for r in block_rows if r["step_s"] == step and r["n_queried"] == nq and r["rival"] == rival]
            for pt in pts:
                ax.scatter(j + (i - 1) * 0.18, pt["ratio"], s=11, color=style_r["color"],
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
    plot_ratio_panel(axes[0], blocks, summary, 4, "a")
    plot_ratio_panel(axes[1], blocks, summary, 8, "b")
    axes[0].legend(loc="upper right")
    fig.tight_layout(w_pad=1.8)
    save(fig, out / folder, name)
    write_csv(source / f"{name}.csv",
              ["sites", "step_s", "n_queried", "rival", "block", "repair_s", "rival_s", "ratio", "repair_faster"],
              blocks)
    return summary, blocks


def step_curve(thresholds, charges):
    n = len(thresholds)
    ys = []
    for charge in charges:
        ys.append(sum(1 for value in thresholds if value is not None and value <= charge) / n)
    return ys


def fig_energy(data, out, source):
    rows = [r for r in data["grid_rows"]
            if r.get("panel") == "primary" and int(r.get("step_s", 0)) == 1 and int(r.get("horizon_s", 0)) == 300]
    charges = np.linspace(1400, 2400, 201)
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.65), sharey=True)
    source_rows = []
    for ax, condition, letter in ((axes[0], "normal", "a"), (axes[1], "rush_hour", "b")):
        sub = [r for r in rows if r["condition"] == condition]
        first, second = [], []
        for row in sub:
            ranks = {item["rank"]: item["threshold_wh"] for item in row.get("ranks", [])}
            first.append(ranks.get(1))
            second.append(ranks.get(2))
            source_rows.append({
                "origin": row["origin"], "condition": condition, "step_s": 1, "horizon_s": 300,
                "rank1_wh": ranks.get(1), "rank2_wh": ranks.get(2),
            })
        ax.step(charges, step_curve(first, charges), where="post", color=C_FIRST, label="One site")
        ax.step(charges, step_curve(second, charges), where="post", color=C_RUSH, ls="--", label="Two sites")
        ax.axvline(1742, color=REF, lw=0.7, ls=":")
        ax.set_xlabel("Departure energy (Wh)")
        ax.set_xlim(1400, 2400)
        ax.set_ylim(-0.02, 1.05)
        ax.set_title("Normal" if condition == "normal" else "Rush hour", fontsize=8, loc="left")
        panel(ax, letter)
    axes[0].set_ylabel("Fraction of eight origins")
    axes[0].legend(loc="upper left")
    axes[1].legend(loc="upper left")
    fig.tight_layout(w_pad=1.8)
    save(fig, out / "figures/main", "F07_departure_energy")
    write_csv(source / "F07_departure_energy.csv",
              ["origin", "condition", "step_s", "horizon_s", "rank1_wh", "rank2_wh"], source_rows)
    return source_rows


def grid_rank_counts(grids):
    rows = []
    for panel_name, n_cond in (("primary", 8), ("new_stratified", 24)):
        for step in (1, 2, 5):
            for condition in ("normal", "rush_hour"):
                match = [r for r in grids if r.get("panel") == panel_name and str(r.get("step_s")) == str(step)
                         and r.get("condition") == condition]
                first = sum(int(r["rank1"]) for r in match)
                second = sum(int(r["rank2"]) for r in match)
                rows.append({
                    "panel": panel_name, "step_s": step, "condition": condition, "n": n_cond,
                    "finite_first": first, "finite_second": second,
                })
    return rows


def fig_ranks(data, out, source):
    counts = grid_rank_counts(data["grids"])
    fig, axes = plt.subplots(2, 2, figsize=(W2, 4.3), sharex=True)
    specs = (
        (axes[0, 0], "primary", "normal", 8, "a"),
        (axes[0, 1], "primary", "rush_hour", 8, "b"),
        (axes[1, 0], "new_stratified", "normal", 24, "c"),
        (axes[1, 1], "new_stratified", "rush_hour", 24, "d"),
    )
    for ax, panel_name, condition, n, letter in specs:
        sub = [r for r in counts if r["panel"] == panel_name and r["condition"] == condition]
        x = np.arange(3)
        w = 0.36
        ax.bar(x - w / 2, [r["finite_first"] for r in sub], w, color=C_FIRST, label="First site")
        ax.bar(x + w / 2, [r["finite_second"] for r in sub], w, color=C_SECOND, label="Second site")
        ax.axhline(n, color=REF, lw=0.6, ls=":")
        ax.set_xticks(x, ["1 s", "2 s", "5 s"])
        ax.set_ylim(0, n + 2)
        ax.set_ylabel("Finite ranks")
        title = ("Primary" if panel_name == "primary" else "Additional") + (
            ", normal" if condition == "normal" else ", rush hour"
        )
        ax.set_title(title, fontsize=8, loc="left")
        panel(ax, letter)
    axes[0, 0].legend(loc="upper right", ncol=2)
    axes[1, 0].set_xlabel("Planning time step")
    axes[1, 1].set_xlabel("Planning time step")
    fig.tight_layout(h_pad=1.4, w_pad=1.6)
    save(fig, out / "figures/main", "F08_rank_availability")
    write_csv(source / "F08_rank_availability.csv",
              ["panel", "step_s", "condition", "n", "finite_first", "finite_second"], counts)
    return counts


def fig_errors(data, out, source):
    cases = [r for r in data["sumo_cases"] if r["status"] == "sealed"]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.75))
    groups = (
        (1, "normal", C_NORMAL, "o"),
        (1, "rush_hour", C_RUSH, "o"),
        (2, "normal", C_NORMAL, "s"),
        (2, "rush_hour", C_RUSH, "s"),
    )
    positions = [1, 2, 3.4, 4.4]
    for pos, (rank, condition, color, marker) in zip(positions, groups):
        vals = [float(r["signed_error_wh"]) for r in cases
                if int(r["rank"]) == rank and r["condition"] == condition]
        jitter = np.linspace(-0.12, 0.12, len(vals))
        axes[0].scatter(np.full(len(vals), pos) + jitter, vals, s=11, color=color, marker=marker, alpha=0.75, zorder=3)
        axes[0].plot([pos - 0.22, pos + 0.22], [statistics.median(vals)] * 2, color=INK, lw=1.05, zorder=4)
    axes[0].axhline(0.0, color=REF, lw=0.7, ls="--")
    axes[0].set_xticks(positions, ["Normal\nfirst", "Rush\nfirst", "Normal\nsecond", "Rush\nsecond"])
    axes[0].set_ylabel("Simulator − model (Wh)")
    panel(axes[0], "a")

    margins = [0, 25, 50, 100, 150, 200]
    derived = [next(m["derived_false_feasible"] for m in data["sumo"]["margins"] if m["margin_wh"] == w) for w in margins]
    axes[1].plot(margins, derived, color=C_REPAIR, marker="o", label="Estimated shortfall")
    observed = next(m for m in data["sumo"]["margins"] if m["margin_wh"] == 50)
    axes[1].scatter([50], [observed["direct_false_feasible"]], s=36, facecolor="white",
                    edgecolor=C_RUSH, lw=1.1, zorder=4, label="Direct +50 Wh")
    axes[1].set_xlabel("Added charge above the route threshold (Wh)")
    axes[1].set_ylabel("Routes missing the reserve")
    axes[1].set_ylim(-1, 45)
    axes[1].legend(loc="upper right")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / "figures/main", "F09_route_error")
    write_csv(source / "F09_route_error.csv",
              ["case", "condition", "rank", "signed_error_wh", "threshold_wh", "required_entry_wh"],
              [{"case": r["case"], "condition": r["condition"], "rank": r["rank"],
                "signed_error_wh": r["signed_error_wh"], "threshold_wh": r["threshold_wh"],
                "required_entry_wh": r["required_entry_wh"]} for r in cases])
    return cases


def fig_pairs(data, out, source):
    rows = [r for r in data["margins"] if r["condition"] in {"normal", "rush_hour"}]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.7))
    margins = [0, 25, 50, 100, 150]
    for condition, color, marker, label in (
        ("normal", C_NORMAL, "o", "Normal"),
        ("rush_hour", C_RUSH, "s", "Rush hour"),
    ):
        vals, ns = [], []
        for margin in margins:
            row = next(r for r in rows if int(r["margin_wh"]) == margin and r["condition"] == condition)
            vals.append(int(row["both"]))
            ns.append(int(row["n"]))
        axes[0].plot(margins, vals, color=color, marker=marker, label=label)
    axes[0].scatter([50, 50], [
        next(int(r["both"]) for r in rows if int(r["margin_wh"]) == 50 and r["condition"] == "normal"),
        next(int(r["both"]) for r in rows if int(r["margin_wh"]) == 50 and r["condition"] == "rush_hour"),
    ], s=42, facecolor="none", edgecolor=INK, lw=0.9, zorder=4, label="Direct check")
    axes[0].set_xlabel("Added charge above the second-site threshold (Wh)")
    axes[0].set_ylabel("Pairs in which both routes pass")
    axes[0].set_ylim(0, 24)
    axes[0].legend(loc="lower right")
    panel(axes[0], "a")

    classes = ("both", "only_first", "only_second", "neither")
    class_labels = ("Both pass", "Only first", "Only second", "Neither")
    colors = (C_REPAIR, C_DEMAND, C_SECOND, "#999999")
    x = np.arange(2)
    bottom = np.zeros(2)
    for cls, label, color in zip(classes, class_labels, colors):
        vals = [sum(1 for r in data["pairs"] if r["condition"] == condition and r["direct_class"] == cls)
                for condition in ("normal", "rush_hour")]
        axes[1].bar(x, vals, 0.55, bottom=bottom, color=color, label=label)
        bottom += np.array(vals)
    axes[1].set_xticks(x, ["Normal", "Rush hour"])
    axes[1].set_ylabel("Complete pairs at +50 Wh")
    axes[1].set_ylim(0, 26)
    axes[1].legend(loc="upper right", ncol=2, fontsize=6.6)
    panel(axes[1], "b")
    fig.tight_layout(w_pad=1.8)
    save(fig, out / "figures/main", "F10_common_energy")
    write_csv(source / "F10_common_energy.csv",
              ["margin_wh", "condition", "n", "both", "only_first", "only_second", "neither"],
              data["margins"])


def memory_summary(memory):
    rows = []
    for sites in SITES:
        for seed in (2026120401, 2026120402, 2026120403):
            cell = {"sites": sites, "seed": seed}
            for mode in ("graph-only", "topk", "allsite"):
                vals = [float(r["current_ws_mib"]) for r in memory
                        if int(r["sites"]) == sites and int(r["seed"]) == seed and r["mode"] == mode]
                cell[mode] = statistics.median(vals)
            cell["ws_reduction"] = 1.0 - cell["topk"] / cell["allsite"]
            rows.append(cell)
    return rows


def fig_s_rank_limit(data, out, source):
    rows = data["rank"]
    fig, ax = plt.subplots(figsize=(W2, 2.6))
    palette = {1: "#0072B2", 2: "#D55E00", 3: "#009E73", 5: "#E69F00", 10: "#56B4E9"}
    for k, marker in ((1, "o"), (2, "s"), (3, "D"), (5, "^"), (10, "v")):
        xs, ys = [], []
        for sites in (25, 50, 100):
            sub = [float(r["label_reduction"]) for r in rows if int(r["sites"]) == sites and int(r["k"]) == k]
            if sub:
                xs.append(sites)
                ys.append(100 * statistics.median(sub))
        ax.plot(xs, ys, color=palette[k], marker=marker, label=f"k = {k}")
    ax.set_xticks([25, 50, 100], ["25", "50", "100"])
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Label reduction (%)")
    ax.legend(loc="upper left", ncol=3)
    save(fig, out / "figures/supplementary", "S01_rank_limit")
    write_csv(source / "S01_rank_limit.csv", list(rows[0].keys()), rows)


def fig_s_working_set(data, out, source):
    mem = memory_summary(data["memory"])
    fig, ax = plt.subplots(figsize=(W2, 2.6))
    for seed, marker, color in ((2026120401, "o", "#1a1a1a"), (2026120402, "s", "#666666"), (2026120403, "^", "#a0a0a0")):
        sub = [r for r in mem if r["seed"] == seed]
        ax.plot([r["sites"] for r in sub], [100 * r["ws_reduction"] for r in sub],
                color=color, marker=marker, label=str(seed))
    ax.axvspan(np.sqrt(30), 120, color=BAND, lw=0, zorder=0)
    ax.set_xscale("log")
    ax.set_xticks(SITES, [str(s) for s in SITES])
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Working-set reduction (%)")
    ax.legend(title="Placement seed", loc="upper left")
    save(fig, out / "figures/supplementary", "S02_working_set")
    write_csv(source / "S02_working_set.csv",
              ["sites", "seed", "graph-only", "topk", "allsite", "ws_reduction"], mem)
    return mem


def fig_s_resolution(data, out, source):
    jobs = [r for r in data["timing3_jobs"] if r["method"] == "index-topk" and int(r["n_queried"]) == 8]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.6))
    rows = []
    for step in (1, 2, 5):
        life, peak = [], []
        for block in BLOCKS:
            sub = [r for r in jobs if int(r["step_s"]) == step and r["block_id"] == block]
            life.append(statistics.median(float(r["lifecycle_ms"]) for r in sub) / 1000.0)
            peak.append(statistics.median(float(r["peak_rss_mib"]) for r in sub))
        axes[0].scatter([step] * 4, life, s=12, color="#8fb8d6", alpha=0.9, zorder=3)
        axes[1].scatter([step] * 4, peak, s=12, color="#8fb8d6", alpha=0.9, zorder=3)
        rows.append({"step_s": step, "median_lifecycle_s": statistics.median(life),
                     "median_peak_rss_mib": statistics.median(peak),
                     "block_lifecycle_s": life, "block_peak_rss_mib": peak})
    axes[0].plot([1, 2, 5], [r["median_lifecycle_s"] for r in rows], color=C_REPAIR, marker="o", zorder=4)
    axes[1].plot([1, 2, 5], [r["median_peak_rss_mib"] for r in rows], color=C_REPAIR, marker="o", zorder=4)
    for ax in axes:
        ax.set_xticks([1, 2, 5], ["1 s", "2 s", "5 s"])
        ax.set_xlabel("Planning time step")
    axes[0].set_ylabel("Repair lifecycle (s)")
    axes[1].set_ylabel("Peak working set (MiB)")
    panel(axes[0], "a")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=2.0)
    save(fig, out / "figures/supplementary", "S03_resolution_cost")
    write_csv(source / "S03_resolution_cost.csv", ["step_s", "median_lifecycle_s", "median_peak_rss_mib"], rows)


def third_rank_counts(grid_rows):
    counts = {}
    for panel_name in ("primary", "new_stratified"):
        for step in (1, 2, 5):
            for condition in ("normal", "rush_hour"):
                match = [r for r in grid_rows if r.get("panel") == panel_name
                         and int(r.get("step_s")) == step and r.get("condition") == condition]
                counts[(panel_name, step, condition)] = sum(
                    1 for r in match if any(int(item.get("rank", 0)) == 3 for item in r.get("ranks", []))
                )
    return counts


def fig_s_sensitivity(data, out, source):
    rows = data["grid_availability"]
    thirds = third_rank_counts(data["grid_rows"])
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.7), sharey=False)
    for ax, panel_name, n, letter in ((axes[0], "primary", 8, "a"), (axes[1], "new_stratified", 24, "b")):
        for condition, color, marker in (("normal", C_NORMAL, "o"), ("rush_hour", C_RUSH, "s")):
            sub = [r for r in rows if r["panel"] == panel_name and r["condition"] == condition]
            sub = sorted(sub, key=lambda r: int(r["step_s"]))
            steps = [int(r["step_s"]) for r in sub]
            ax.plot(steps, [int(r["rank1"]) for r in sub],
                    color=color, marker=marker, label=f"{'Normal' if condition == 'normal' else 'Rush'}, first")
            ax.plot(steps, [int(r["rank2"]) for r in sub],
                    color=color, marker=marker, ls="--", label=f"{'Normal' if condition == 'normal' else 'Rush'}, second")
            ax.plot(steps, [thirds[(panel_name, step, condition)] for step in steps],
                    color=color, marker=marker, ls=":", label=f"{'Normal' if condition == 'normal' else 'Rush'}, third")
        ax.axhline(n, color=REF, lw=0.6, ls=":")
        ax.set_xticks([1, 2, 5], ["1 s", "2 s", "5 s"])
        ax.set_xlabel("Planning time step")
        ax.set_ylabel("Finite ranks")
        ax.set_ylim(-0.4, n + 2)
        panel(ax, letter)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=7.0, frameon=False)
    fig.tight_layout(w_pad=1.8, rect=(0, 0.12, 1, 1))
    save(fig, out / "figures/supplementary", "S04_rank_sensitivity")
    export = []
    for row in rows:
        item = dict(row)
        item["rank3"] = thirds[(row["panel"], int(row["step_s"]), row["condition"])]
        export.append(item)
    write_csv(source / "S04_rank_sensitivity.csv", list(export[0].keys()), export)


def fig_s_losses(data, out, source):
    losses = data["losses"]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.6))
    for rank, color, marker, label in ((1, C_FIRST, "o", "First site"), (2, C_RUSH, "s", "Second site")):
        sub = [r for r in losses if int(r["rank"]) == rank]
        axes[0].scatter([float(r["deadline_slack_s"]) for r in sub],
                        [float(r["coarse_padding_s"]) for r in sub],
                        s=16, color=color, marker=marker, label=label)
        axes[1].scatter([int(r["movements"]) for r in sub],
                        [float(r["coarse_padding_s"]) for r in sub],
                        s=16, color=color, marker=marker, label=label)
    axes[0].set_xlabel("Deadline slack on the 1 s witness (s)")
    axes[0].set_ylabel("Extra elapsed time after 5 s padding (s)")
    axes[1].set_xlabel("Movements on the lost path")
    axes[1].set_ylabel("Extra elapsed time after 5 s padding (s)")
    axes[0].legend(loc="upper right")
    panel(axes[0], "a")
    panel(axes[1], "b")
    fig.tight_layout(w_pad=1.8)
    save(fig, out / "figures/supplementary", "S05_lost_ranks")
    write_csv(source / "S05_lost_ranks.csv", list(losses[0].keys()), losses)


def fig_s_forecast(data, out, source):
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.65), sharey=False)
    for ax, panels, letter, ymax in (
        (axes[0], ("primary_300s", "new_300s"), "a", 20),
        (axes[1], ("new_600s",), "b", 28),
    ):
        labels, audited, multi, cost = [], [], [], []
        for panel_name in panels:
            prefix = "P" if panel_name.startswith("primary") else "A"
            for condition in ("normal", "rush_hour"):
                for rank in (1, 2):
                    match = [r for r in data["forecast"] if r["panel"] == panel_name
                             and r["condition"] == condition and int(r["rank"]) == rank]
                    labels.append(prefix + ("N" if condition == "normal" else "R") + str(rank))
                    audited.append(sum(int(r["n"]) for r in match))
                    multi.append(sum(int(r["multi_bin"]) for r in match))
                    cost.append(sum(int(r["cost_changing_switch"]) for r in match))
        x = np.arange(len(labels))
        w = 0.26
        ax.bar(x - w, audited, w, color="#bdbdbd", label="Audited routes")
        ax.bar(x, multi, w, color=C_REPAIR, label="More than one bin")
        ax.bar(x + w, cost, w, color=C_RUSH, label="Cost-changing switch")
        ax.set_xticks(x, labels)
        ax.set_ylabel("Routes")
        ax.set_ylim(0, ymax)
        panel(ax, letter)
    axes[0].set_xlabel("300 s")
    axes[1].set_xlabel("600 s")
    axes[0].legend(loc="upper left", fontsize=6.4)
    axes[1].legend(loc="upper left", fontsize=6.4)
    fig.tight_layout(w_pad=1.8)
    save(fig, out / "figures/supplementary", "S06_forecast_bins")
    write_csv(source / "S06_forecast_bins.csv", list(data["forecast"][0].keys()), data["forecast"])


def fig_s_reversals(data, out, source):
    rows = data["derived_pairs"]
    fig, ax = plt.subplots(figsize=(W1 * 1.7, 2.7))
    for condition, color, marker in (("normal", C_NORMAL, "o"), ("rush_hour", C_RUSH, "s")):
        sub = [r for r in rows if r["condition"] == condition and r["simulated_order_reversal"] != "True"]
        ax.scatter([float(r["rank1_required_wh"]) for r in sub],
                   [float(r["rank2_required_wh"]) for r in sub],
                   s=16, color=color, marker=marker, label="Normal" if condition == "normal" else "Rush hour")
    rev = [r for r in rows if r["simulated_order_reversal"] == "True"]
    ax.scatter([float(r["rank1_required_wh"]) for r in rev],
               [float(r["rank2_required_wh"]) for r in rev],
               s=28, facecolor="none", edgecolor=INK, lw=0.9, label="Order reversal")
    lims = [
        min(float(r["rank1_required_wh"]) for r in rows) - 40,
        max(float(r["rank2_required_wh"]) for r in rows) + 40,
    ]
    ax.plot(lims, lims, color=REF, lw=0.7, ls="--")
    ax.set_xlim(lims)
    ax.set_ylim(lims)
    ax.set_xlabel("Simulated first-route requirement (Wh)")
    ax.set_ylabel("Simulated second-route requirement (Wh)")
    ax.legend(loc="lower right")
    save(fig, out / "figures/supplementary", "S07_pair_reversals")
    write_csv(source / "S07_pair_reversals.csv",
              ["origin", "condition", "rank1_required_wh", "rank2_required_wh", "simulated_order_reversal"],
              rows)


def fig_s_blocks(blocks, out, source):
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.5), sharey=True)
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
    handles = [
        Line2D([], [], color=INK, marker=marker, ls=ls, label=f"{step} s")
        for step, marker, ls in ((1, "o", "-"), (2, "s", "--"), (5, "^", ":"))
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.05), ncol=3, fontsize=6.8)
    fig.tight_layout(rect=(0, 0, 1, 0.92), w_pad=1.2)
    save(fig, out / "figures/supplementary", "S09_block_ratios")
    write_csv(source / "S09_block_ratios.csv",
              ["sites", "step_s", "n_queried", "rival", "block", "repair_s", "rival_s", "ratio", "repair_faster"],
              blocks)


def fig_s_dynamic(data, out, source):
    rows = [r for r in data["dynamic"] if r["panel"] == "a"]
    fig, ax = plt.subplots(figsize=(W2, 2.6))
    for workload, color, marker, label in (
        ("local_low", C_REPAIR, "o", "Local, low change"),
        ("local_high", C_RUSH, "s", "Local, high change"),
        ("mixed", C_DEMAND, "^", "Mixed"),
    ):
        sub = [r for r in rows if r["workload"] == workload]
        ys = [float(r["rebuild_over_repair"]) for r in sub]
        ax.scatter(range(len(ys)), ys, color=color, marker=marker, s=16, label=label, zorder=3)
        ax.plot([-0.3, len(ys) - 0.7], [statistics.median(ys)] * 2, color=color, lw=1.0)
    ax.axhline(1.0, color=REF, lw=0.7, ls="--")
    ax.set_xticks(range(8), [f"B0{i}" for i in range(8)])
    ax.set_xlabel("Validation block")
    ax.set_ylabel("Rebuild / repair")
    ax.set_ylim(0.4, 8.4)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.18), ncol=3, fontsize=7.0)
    fig.tight_layout()
    save(fig, out / "figures/supplementary", "S10_local_repair")
    write_csv(source / "S10_local_repair.csv", list(rows[0].keys()), rows)


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(h, "")) for h in header) + " |")
    return "\n".join(lines) + "\n"


def error_stats(cases, condition, rank):
    vals = [float(r["signed_error_wh"]) for r in cases if r["condition"] == condition and int(r["rank"]) == rank]
    return {
        "n": len(vals),
        "mean": statistics.mean(vals),
        "median": statistics.median(vals),
        "mae": statistics.mean(abs(v) for v in vals),
    }


def build_tables(data, timing3, timing25, counts, inventory, mem, revisions):
    tables = {}
    tables["T01_study_design"] = {
        "caption": "Network, origin panels, site inventories, time grids, deadlines and vehicle parameters.",
        "note": "The primary inventory uses three curated street-access proxies. Inventories above three sites add hypothetical geometry-only placements. Demand, traffic and battery outcomes are simulated.",
        "header": ["Item", "Value"],
        "rows": [
            {"Item": "Case study", "Value": "Central Casablanca road network"},
            {"Item": "Analysed roads", "Value": "6,268"},
            {"Item": "Primary origins", "Value": "8"},
            {"Item": "Additional origins", "Value": "24"},
            {"Item": "Primary charging sites", "Value": "3 curated access proxies"},
            {"Item": "Optional inventories", "Value": "10, 25, 50 and 100 sites; extras hypothetical"},
            {"Item": "Time grids", "Value": "1, 2 and 5 s"},
            {"Item": "Deadlines", "Value": "300 s timing and access; 600 s simulation"},
            {"Item": "Vehicle capacity / reserve", "Value": "26,800 Wh / 1,340 Wh"},
            {"Item": "Energy discretisation", "Value": "10 ticks per Wh"},
        ],
    }
    tables["T02_methods"] = {
        "caption": "Exact comparison methods, retained information, update behaviour and timing protocol.",
        "note": "The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, 30 revisions and later queries. Ratios use the median within each block, then the median of the four block ratios.",
        "header": ["Method", "Retained information", "Update behaviour"],
        "rows": [
            {"Method": "Top-k repair", "Retained information": "At most two site labels per state",
             "Update behaviour": "Repairs affected ancestors after each revision"},
            {"Method": "Index rebuild", "Retained information": "Complete index rebuilt after each revision",
             "Update behaviour": "Recomputes labels from the revised graph"},
            {"Method": "Maintained demand", "Retained information": "Query-driven rows for materialised origins",
             "Update behaviour": "Clears cached rows when the graph revision changes"},
            {"Method": "Selective demand", "Retained information": "Demand rows for the current query set",
             "Update behaviour": "Recomputes the queried subgraph after revisions"},
        ],
    }
    inv_rows = []
    for sites in SITES:
        sub = [r for r in inventory if r["sites"] == sites]
        inv_rows.append({
            "Sites": sites,
            "All-site labels": f"{statistics.median(r['allsite-repair_labels'] for r in sub):.0f}",
            "Top-k labels": f"{statistics.median(r['topk-repair_labels'] for r in sub):.0f}",
            "Label reduction": (
                f"{100 * (1 - statistics.median(r['topk-repair_labels'] for r in sub) / statistics.median(r['allsite-repair_labels'] for r in sub)):.2f}%"
            ),
            "Reconstruction speedup": fmt(statistics.median(r["rebuild_speedup"] for r in sub)),
            "Top-k repair lifecycle (s)": fmt(statistics.median(r["topk-repair_life_s"] for r in sub)),
        })
    tables["T03_inventory"] = {
        "caption": "Inventory scaling, retained labels, reconstruction and repair performance.",
        "note": "Values are medians across eight validation blocks at placement seed 2026120401. Reconstruction speedup is all-site rebuild cold time divided by top-k rebuild cold time. Inventories above three sites include hypothetical placements.",
        "header": ["Sites", "All-site labels", "Top-k labels", "Label reduction", "Reconstruction speedup", "Top-k repair lifecycle (s)"],
        "rows": inv_rows,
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
    tables["T04_query_volume"] = {
        "caption": "Fixed-extent comparison on a constant 32-origin graph, including sparse-demand losses.",
        "note": "At one queried origin, maintained demand is faster than repair in every block. At two queried origins, repair is slower in median but wins one of four blocks against each demand baseline. The 2.059 median applies only to 32 queried origins.",
        "header": ["Queries", "Maintained / repair", "Maintained range", "Selective / repair", "Repair faster vs maintained"],
        "rows": demand_rows,
    }
    work_rows = []
    for row in data["local_work"]:
        work_rows.append({
            "Workload": row["family"].replace("_", " "),
            "Graph no-ops": row["graph_noops"],
            "Answer changes": row["answer_changes"],
            "Changed arcs": row["changed_arcs"],
            "Repair recomputed": row["repair_recomputed"],
            "Repair (s)": row["repair_s"],
            "Rebuild (s)": row["rebuild_s"],
            "Rebuild / repair": row["rebuild_over_repair"],
        })
    tables["T05_revision_workloads"] = {
        "caption": "Matched 100-revision workloads: effective changes, cumulative changed arcs, recomputed states, times and paired ratios.",
        "note": "The 6.239 rebuild / repair ratio belongs only to the high-change local workload. The mixed workload is near parity. This 100-revision comparison is separate from the 30-revision timing panels.",
        "header": ["Workload", "Graph no-ops", "Answer changes", "Changed arcs", "Repair recomputed", "Repair (s)", "Rebuild (s)", "Rebuild / repair"],
        "rows": work_rows,
    }

    def timing_rows(summary):
        out = []
        for row in summary:
            out.append({
                "Step": f"{row['step_s']} s",
                "Queries": row["n_queried"],
                "Comparator": RIVAL[row["rival"]]["label"],
                "Repair (s)": fmt(row["median_repair_s"]),
                "Comparator (s)": fmt(row["median_rival_s"]),
                "Median ratio": fmt(row["median_ratio"]),
                "Repair faster": f"{row['repair_wins']}/4",
            })
        return out

    tables["T06_time_resolution"] = {
        "caption": "Three-site time-resolution comparison with absolute lifecycle times, paired ratios and block wins.",
        "note": "Each ratio is comparator time divided by top-k repair time. A ratio above 1 means repair is faster. The 25-site companion is Table ST04. One 5 s, eight-query rebuild block on the three-site panel is below 1.",
        "header": ["Step", "Queries", "Comparator", "Repair (s)", "Comparator (s)", "Median ratio", "Repair faster"],
        "rows": timing_rows(timing3),
    }
    rank_rows = []
    for row in counts:
        rank_rows.append({
            "Panel": "Primary 8" if row["panel"] == "primary" else "Additional 24",
            "Condition": "Normal" if row["condition"] == "normal" else "Rush hour",
            "Step": f"{row['step_s']} s",
            "Cases": row["n"],
            "Finite first": f"{row['finite_first']}/{row['n']}",
            "Finite second": f"{row['finite_second']}/{row['n']}",
        })
    tables["T07_availability"] = {
        "caption": "Finite first- and second-site availability at a 300 s deadline by panel, traffic condition and grid.",
        "note": "The combined 64 origin-condition cases give finite first ranks 63, 61 and 48, and finite second ranks 21, 13 and 5, at 1, 2 and 5 s. Missing ranks remain in the denominator.",
        "header": ["Panel", "Condition", "Step", "Cases", "Finite first", "Finite second"],
        "rows": rank_rows,
    }
    err_rows = []
    sealed = [r for r in data["sumo_cases"] if r["status"] == "sealed"]
    for condition, rank in (("normal", 1), ("rush_hour", 1), ("normal", 2), ("rush_hour", 2)):
        stats = error_stats(sealed, condition, rank)
        err_rows.append({
            "Condition": "Normal" if condition == "normal" else "Rush hour",
            "Rank": rank,
            "Routes": stats["n"],
            "Mean error (Wh)": fmt(stats["mean"], 2),
            "Median error (Wh)": fmt(stats["median"], 2),
            "MAE (Wh)": fmt(stats["mae"], 2),
        })
    sealed_errors = [float(r["signed_error_wh"]) for r in sealed]
    err_rows.append({
        "Condition": "All sealed",
        "Rank": "—",
        "Routes": len(sealed_errors),
        "Mean error (Wh)": fmt(statistics.mean(sealed_errors), 2),
        "Median error (Wh)": fmt(data["sumo"]["median_error_wh"], 2),
        "MAE (Wh)": fmt(data["sumo"]["mae_wh"], 2),
    })
    tables["T08_route_error"] = {
        "caption": "Route error by traffic condition and rank, with reserve failures at the model threshold plus 50 Wh.",
        "note": "Signed error is simulator requirement minus model threshold. At +50 Wh, 14 of 91 sealed routes miss the 1,340 Wh reserve: 0 of 46 normal routes and 14 of 45 rush-hour routes. Five cases had no witness and are outside the 91-route denominator.",
        "header": ["Condition", "Rank", "Routes", "Mean error (Wh)", "Median error (Wh)", "MAE (Wh)"],
        "rows": err_rows,
    }
    def margin(condition, value):
        return next(r for r in data["margins"] if r["condition"] == condition and int(r["margin_wh"]) == value)

    def both_text(condition, value):
        row = margin(condition, value)
        return f"{row['both']}/{row['n']}"

    plus = margin("all", 50)
    plus_n = margin("normal", 50)
    plus_r = margin("rush_hour", 50)
    tables["T09_common_energy"] = {
        "caption": "Common-charge results at 600 s. Direct classifications are separated from estimated margins.",
        "note": "Forty-three pairs have both prescribed routes. Five missing second routes lie outside that denominator. At the directly checked common charge equal to the second-site threshold plus 50 Wh, 32 pairs keep both routes, 8 keep only the first, 3 keep only the second, and 0 keep neither. Estimated both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43. Only +50 Wh was checked by direct simulation at the common charge.",
        "header": ["Quantity", "Normal", "Rush hour", "Combined"],
        "rows": [
            {"Quantity": "Complete pairs", "Normal": plus_n["n"], "Rush hour": plus_r["n"], "Combined": plus["n"]},
            {"Quantity": "Direct +50 Wh both pass", "Normal": both_text("normal", 50), "Rush hour": both_text("rush_hour", 50), "Combined": both_text("all", 50)},
            {"Quantity": "Direct +50 Wh only first", "Normal": plus_n["only_first"], "Rush hour": plus_r["only_first"], "Combined": plus["only_first"]},
            {"Quantity": "Direct +50 Wh only second", "Normal": plus_n["only_second"], "Rush hour": plus_r["only_second"], "Combined": plus["only_second"]},
            {"Quantity": "Direct +50 Wh neither", "Normal": plus_n["neither"], "Rush hour": plus_r["neither"], "Combined": plus["neither"]},
            {"Quantity": "Estimated both pass at +0 Wh", "Normal": both_text("normal", 0), "Rush hour": both_text("rush_hour", 0), "Combined": both_text("all", 0)},
            {"Quantity": "Estimated both pass at +25 Wh", "Normal": both_text("normal", 25), "Rush hour": both_text("rush_hour", 25), "Combined": both_text("all", 25)},
            {"Quantity": "Estimated both pass at +50 Wh", "Normal": both_text("normal", 50), "Rush hour": both_text("rush_hour", 50), "Combined": both_text("all", 50)},
            {"Quantity": "Estimated both pass at +100 Wh", "Normal": both_text("normal", 100), "Rush hour": both_text("rush_hour", 100), "Combined": both_text("all", 100)},
            {"Quantity": "Estimated both pass at +150 Wh", "Normal": both_text("normal", 150), "Rush hour": both_text("rush_hour", 150), "Combined": both_text("all", 150)},
        ],
    }
    tables["ST01_block_ratios"] = {
        "caption": "Three-site block ratios.",
        "note": "Each value is the comparator median lifecycle divided by the repair median lifecycle in that block.",
        "header": ["Step", "Queries", "Comparator", "Block", "Repair s", "Comparator s", "Ratio"],
        "rows": [],
    }
    tables["ST02_independent_checks"] = {
        "caption": "Independent checks retained for the manuscript.",
        "note": "Bounded two-site labels were compared with complete-site witnesses on 48 origin-condition cases. Timing panels required matching phase digests. Independent forward certificates cover a sample of the three-site panel only.",
        "header": ["Check", "Result"],
        "rows": [
            {"Check": "Three-site matched lifecycles", "Result": f"{data['timing3_summary']['ok']}/{data['timing3_summary']['n_jobs']}"},
            {"Check": "25-site matched lifecycles", "Result": f"{data['timing25_summary']['ok']}/{data['timing25_summary']['n_jobs']}"},
            {"Check": "Bounded k = 2 versus complete-site witnesses", "Result": f"{data['k2']['n']} cases, {len(data['k2']['mismatches'])} mismatches"},
            {"Check": "Direct and derived +50 Wh pair classes", "Result": "43/43 agree"},
            {"Check": "Bracket checks", "Result": "182"},
        ],
    }
    tables["ST03_forecast_and_rank_loss"] = {
        "caption": "Forecast-bin counts and ranks lost between the 1 s and 5 s grids.",
        "note": "At 300 s, 0 of 53 audited routes use more than one bin. At 600 s, 63 of 91 routes do, including two final lookups that start in the next bin. Of those 63, 36 change a movement cost. Sixteen of 21 finite 1 s second ranks are lost at 5 s. The lost-rank sample contains only ranks that disappear.",
        "header": ["Quantity", "Value"],
        "rows": [
            {"Quantity": "Multi-bin routes at 300 s", "Value": "0/53"},
            {"Quantity": "Multi-bin routes at 600 s", "Value": "63/91"},
            {"Quantity": "Final lookup starts in the next bin", "Value": "2"},
            {"Quantity": "Cost-changing switches among those 63", "Value": "36"},
            {"Quantity": "Lost first ranks, 1 s to 5 s", "Value": "15/63"},
            {"Quantity": "Lost second ranks, 1 s to 5 s", "Value": "16/21"},
            {"Quantity": "Lost ranks in the padding sample", "Value": str(len(data["losses"]))},
        ],
    }
    tables["ST04_timing_twenty_five_sites"] = {
        "caption": "Matched lifecycle ratios on the 25-site inventory.",
        "note": "The 22 added sites are hypothetical. This panel is a scale check. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.",
        "header": ["Step", "Queries", "Comparator", "Repair (s)", "Comparator (s)", "Median ratio", "Repair faster"],
        "rows": timing_rows(timing25),
    }
    seed1 = next(r for r in mem if r["sites"] == 100 and r["seed"] == 2026120401)
    tables["ST05_memory"] = {
        "caption": "Current working set after index construction.",
        "note": "Values are medians of three repeats. Working-set reduction is not peak resident memory and is not the label-count reduction. At 100 sites and seed 2026120401 the working-set reduction is 15.47%, while the inventory-panel label reduction is 74.38%.",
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
    tables["ST06_revision_classes"] = {
        "caption": "Thirty-revision update classes on the three-site panel at 1 s and eight queried origins.",
        "note": "Graph no-ops, local revisions and broad revisions are reported separately. The 100-revision workloads are in Table T05.",
        "header": ["Class", "Updates", "Median update (ms)", "Median recomputed states (%)"],
        "rows": [],
    }
    return tables, seed1


def write_tables(out, tables, block_rows, revisions):
    tables["ST01_block_ratios"]["rows"] = [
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
    class_rows = []
    for klass in ("graph no-op", "local", "restoration_local", "broad", "restoration_broad"):
        sub = [r for r in revisions if r["class"] == klass]
        class_rows.append({
            "Class": klass,
            "Updates": len(sub),
            "Median update (ms)": fmt(statistics.median(r["update_ms"] for r in sub), 2),
            "Median recomputed states (%)": fmt(100 * statistics.median(r["recomputed_fraction"] for r in sub), 2),
        })
    tables["ST06_revision_classes"]["rows"] = class_rows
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

    def p(text, bold=False, size=22, after=120, keep_next=False):
        weight = "<w:b/>" if bold else ""
        keep = "<w:keepNext/><w:keepLines/>" if keep_next else "<w:keepLines/>"
        return (
            f'<w:p><w:pPr>{keep}<w:spacing w:after="{after}"/></w:pPr>'
            f'<w:r><w:rPr>{weight}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
            f'<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/></w:rPr>'
            f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"
        )

    def cell(text, header=False, keep_next=False):
        weight = "<w:b/>" if header else ""
        keep = "<w:keepNext/><w:keepLines/>" if keep_next else "<w:keepLines/>"
        return (
            f"<w:tc><w:tcPr><w:tcW w:w=\"0\" w:type=\"auto\"/></w:tcPr>"
            f"<w:p><w:pPr>{keep}</w:pPr><w:r><w:rPr>{weight}<w:sz w:val=\"18\"/><w:szCs w:val=\"18\"/>"
            f"<w:rFonts w:ascii=\"Times New Roman\" w:hAnsi=\"Times New Roman\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(str(text))}</w:t></w:r></w:p></w:tc>"
        )

    body = [p("Manuscript tables", bold=True, size=32, after=200)]
    body.append(p("Editable tables for the scientific manuscript. Captions sit above each table and notes sit below.", size=20))
    for key in order:
        spec = tables[key]
        body.append(p(key.split("_")[0] + ". " + spec["caption"], bold=True, size=22, after=80, keep_next=True))
        header = '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + "".join(cell(h, True) for h in spec["header"]) + "</w:tr>"
        rows_xml = [header]
        last = len(spec["rows"]) - 1
        for i, row in enumerate(spec["rows"]):
            rows_xml.append(
                "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
                + "".join(cell(row.get(h, ""), keep_next=(i == last)) for h in spec["header"])
                + "</w:tr>"
            )
        body.append(
            '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="222222"/>'
            '<w:left w:val="nil"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="222222"/>'
            '<w:right w:val="nil"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
            '<w:insideV w:val="nil"/>'
            "</w:tblBorders></w:tblPr>"
            + "".join(rows_xml) + "</w:tbl>"
        )
        body.append(p(spec["note"], size=18, after=240, keep_next=False))
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>" + "".join(body) +
        '<w:sectPr><w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/>'
        '<w:pgMar w:top="850" w:right="850" w:bottom="850" w:left="850"/></w:sectPr>'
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
    "F01": "Study area in central Casablanca. Analysed roads are drawn in WGS 84 / UTM zone 29N. Squares mark the three curated charging stations. Filled triangles mark the eight primary origins A–H. Open inverted triangles mark the 24 additional origins. Magenta segments are the disrupted roads R1–R4. Panel (b) enlarges the corridor beside S1.",
    "F02": "Illustrative identity change. At the successor, labels (A, 5) and (B, 7) become (C, 5) and (B, 7). The parent is terminal for A at reserve 2 and is joined to the successor by a zero-energy connection. Its two ranks change from (2, 7) to (2, 5). The drawing is an example, not a measured Casablanca path.",
    "F03": "Inventory size and index cost. (a) Median retained labels for the complete index and the bounded top-k index. Points are validation blocks. (b) Reconstruction speedup, defined as all-site rebuild cold time divided by top-k rebuild cold time. The shaded region marks inventories that include hypothetical sites.",
    "F04": "When index maintenance pays off on a constant 32-origin graph. (a) Maintained demand divided by repair. (b) Selective demand divided by repair. Points are the four blocks; lines join medians. Repair is slower in median at one and two queried origins and faster from eight queried origins onward. At two queried origins, repair wins one of four blocks against each demand baseline. The 2.059 median is the maintained-demand ratio at 32 queried origins only.",
    "F05": "Local and broad revisions on the three-site panel at 1 s and eight queried origins. (a) Fraction of states recomputed by top-k repair. (b) Update time on a logarithmic scale. Marks are individual updates; horizontal strokes are medians. Graph no-ops, local changes and broad changes are separated. The 100-revision workloads are reported separately.",
    "F06": "Matched lifecycle ratios on the three-site inventory. Points are the four timing blocks; lines join median ratios. The clock includes initialisation, 30 revisions and the intervening queries. (a) Four queried origins. (b) Eight queried origins. A ratio above 1 means repair is faster. The 25-site companion is Figure S08.",
    "F07": "Access as a function of departure energy on the eight primary origins, 300 s deadline and 1 s reference grid. Each origin has equal weight. (a) Normal traffic. (b) Rush hour. Solid curves are one distinct site; dashed curves are two distinct sites. The dotted guide is 1,742 Wh.",
    "F08": "Finite first and second ranks at a 300 s deadline. (a, b) Eight primary origins. (c, d) Twenty-four additional origins. Normal and rush-hour conditions are separated. The dotted line is the panel denominator. Counts are discrete feasibility decisions, not interpolated curves.",
    "F09": "Energy prediction errors on prescribed routes at 600 s. (a) Signed simulator-minus-model error on 91 sealed routes, with medians. (b) Estimated routes missing the reserve as the added charge increases, and the directly observed count at +50 Wh. Positive error means the simulator required more entry charge than the model threshold.",
    "F10": "Two alternatives at a common charge on 43 complete pairs. (a) Estimated pairs in which both routes pass, by added charge above the second-site threshold. Open circles mark the directly checked +50 Wh outcomes. (b) Direct classifications at that common charge. Five missing second routes lie outside the 43-pair denominator.",
    "F11": "Distribution of additional model energy required for a second distinct charging site on the original 600 s panel. Points are complete origin-condition pairs. Panel (a) is normal traffic. Panel (b) is rush hour.",
    "F12": "Model energy gap against the difference of simulated first-minus-second prediction errors. The dashed line is the ranking-reversal boundary. Panel (a) is the original held-out realization. Open rings mark reversals. Panel (b) shows the ten later independent realizations; those routes share a realization and are not independent experimental units.",
    "F13": "Direct common-charge outcomes at the second-site threshold plus 50 Wh across independent traffic realizations. Bars show complete pairs and pairs in which both prescribed routes pass. Each bar is one realization.",
    "F14": "Accessibility as a function of departure energy and planning resolution on 64 origin-condition cases at a 300 s deadline. Panels (a) and (c) use a linear energy axis over 1,742–2,000 Wh. Panels (b) and (d) show the full-battery reference at 26,800 Wh separately.",
    "F15": "Fixed-route rounding diagnostic. Panel (a) shows accumulated movement-level penalties on retained witnesses. Panel (b) compares movement-level and grouped penalties on ranks that are finite at 1 s and lost at 5 s. Energy samples and destinations are frozen.",
    "S01": "Retained-label reduction of top-k repair relative to the complete index for k = 1, 2, 3, 5 and 10, on inventories of 25, 50 and 100 sites. Sites above the three curated proxies are hypothetical.",
    "S02": "Current process working-set reduction across three placement seeds. Isolated peak measurements are not shown. Working-set reduction is not the label-count reduction.",
    "S03": "Three-site repair cost at eight queried origins. (a) Lifecycle time. (b) Isolated peak working set. Points are block medians. Site inventory and queried origin count are fixed.",
    "S04": "First-, second- and third-site availability on the 1, 2 and 5 s grids at a 300 s deadline. (a) Eight primary origins. (b) Twenty-four additional origins. Missing ranks remain in the denominator. No third rank is finite on this three-site panel.",
    "S05": "Deadline slack and movement count for ranks that are finite at 1 s and lost at 5 s. The sample contains lost ranks only. Second-rank losses are 16 of 21.",
    "S06": "Forecast-bin use and cost-changing switches. (a) 300 s audits. (b) 600 s routes. Labels use P for the eight primary origins, A for the additional origins, N for normal traffic, R for rush hour, and 1 or 2 for the rank. A new lookup in a later bin is distinct from a route that merely ends after a boundary. At 300 s no audited route uses more than one bin.",
    "S07": "Simulated route requirements for 43 complete pairs. The dashed line is equal simulated requirement. Open circles mark the four pairs whose simulated energy order reverses even though the model still ranks the first site below the second.",
    "S08": "Matched lifecycle ratios on the 25-site inventory, drawn as in Figure F06. The 22 added sites are hypothetical. Every plotted block ratio is above 1; the smallest is 1.007 at 5 s and four queries.",
    "S09": "Three-site block ratios at eight queried origins. (a) Index rebuild. (b) Maintained demand. (c) Selective demand. Marker and line style distinguish the 1, 2 and 5 s steps.",
    "S10": "Rebuild divided by repair on 100-revision workloads with three curated sites. The high-change local workload has median ratio 6.239. The mixed workload is near parity.",
}


def write_docs(out, tables):
    captions = ["# Captions", ""]
    for key, text in CAPTIONS.items():
        kind = "Figure" if key.startswith("F") else "Supplementary figure"
        captions += [f"## {kind} {key}", "", text, ""]
    for key, spec in tables.items():
        captions += [f"## Table {key.split('_')[0]}", "", spec["caption"], "", spec["note"], ""]
    write_text(out / "CAPTIONS.md", "\n".join(captions))

    thumbs = []
    for name in MAIN_FIGURES:
        thumbs.append(
            f"| [{name}](figures/main/{name}.pdf) | ![](figures/main/{name}.png) | "
            f"[PDF](figures/main/{name}.pdf) · [SVG](figures/main/{name}.svg) · [PNG](figures/main/{name}.png) · "
            f"[CSV](source_data/{name}.csv) |"
        )
    readme = f"""# Results

This folder is the manuscript results catalog. Figures and tables are rebuilt from deposited measurements. No new experiment is required to regenerate them.

```sh
python -m dart_ev.flagship.manuscript_gallery
python -m dart_ev.flagship.manuscript_gallery --check
```

Start with the [manuscript handoff](MANUSCRIPT_HANDOFF.md) and [captions](CAPTIONS.md). Editable tables are in [Manuscript_Tables.docx](tables/Manuscript_Tables.docx).

## Main figures

| Figure | Preview | Files |
| --- | --- | --- |
{chr(10).join(thumbs)}

## Main tables

| Table | Files |
| --- | --- |
| T01 study design | [Markdown](tables/main/T01_study_design.md) · [CSV](tables/main/T01_study_design.csv) |
| T02 methods | [Markdown](tables/main/T02_methods.md) · [CSV](tables/main/T02_methods.csv) |
| T03 inventory | [Markdown](tables/main/T03_inventory.md) · [CSV](tables/main/T03_inventory.csv) |
| T04 query volume | [Markdown](tables/main/T04_query_volume.md) · [CSV](tables/main/T04_query_volume.csv) |
| T05 revision workloads | [Markdown](tables/main/T05_revision_workloads.md) · [CSV](tables/main/T05_revision_workloads.csv) |
| T06 time resolution | [Markdown](tables/main/T06_time_resolution.md) · [CSV](tables/main/T06_time_resolution.csv) |
| T07 availability | [Markdown](tables/main/T07_availability.md) · [CSV](tables/main/T07_availability.csv) |
| T08 route error | [Markdown](tables/main/T08_route_error.md) · [CSV](tables/main/T08_route_error.csv) |
| T09 common energy | [Markdown](tables/main/T09_common_energy.md) · [CSV](tables/main/T09_common_energy.csv) |
| T10 second-site gap | [Markdown](tables/main/T10_second_site_gap.md) · [CSV](tables/main/T10_second_site_gap.csv) |
| T11 gap resolution | [Markdown](tables/main/T11_gap_resolution.md) · [CSV](tables/main/T11_gap_resolution.csv) |
| T12 common-charge margins | [Markdown](tables/main/T12_common_charge_margins.md) · [CSV](tables/main/T12_common_charge_margins.csv) |
| T13 energy accessibility | [Markdown](tables/main/T13_energy_accessibility.md) · [CSV](tables/main/T13_energy_accessibility.csv) |
| T14 correctness | [Markdown](tables/main/T14_correctness.md) · [CSV](tables/main/T14_correctness.csv) |
| T15 traffic realizations | [Markdown](tables/main/T15_traffic_realizations.md) · [CSV](tables/main/T15_traffic_realizations.csv) |

## Supplementary figures

| Figure | Preview | Files |
| --- | --- | --- |
"""
    for name in SUPP_FIGURES:
        readme += (
            f"| [{name}](figures/supplementary/{name}.pdf) | ![](figures/supplementary/{name}.png) | "
            f"[PDF](figures/supplementary/{name}.pdf) · [SVG](figures/supplementary/{name}.svg) · "
            f"[PNG](figures/supplementary/{name}.png) |\n"
        )
    readme += """
## Evidence retained beside the catalog

Working measurements remain under `flagship/`. Historical compact deposits remain under `source/`, `v2/` and `verification/` because retained checks still read those records. The published dataset archive and the later dataset-update folder are outside this catalog.

## Scope

The primary computational claim uses three curated sites. Larger inventories include hypothetical sites. Simulation checks prescribed routes. A failed witness does not prove that no other path is feasible. Recommended main-paper figures are F01, F03, F04, F06, F08, F09, F10, F11, F13, F14 and F16. F12 and F15 are supplementary diagnostics.
"""
    write_text(out / "README.md", readme)

    handoff = """# Manuscript handoff

Use this note with the figures and tables in this folder. The scientific text of the repository manuscript draft was not rewritten. Its historical figure files were moved to `paper/manuscript_draft_figures/` so that draft still resolves the images named in its captions.

## Setting

Central Casablanca, 6,268 analysed roads, three curated charging-access proxies, vehicle capacity 26,800 Wh, reserve 1,340 Wh. Larger inventories add hypothetical geometry-only sites. Traffic and battery traces are simulated.

The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, revisions and later queries.

## Recommended use

Prefer F01, F03, F04, F06, F08, F09, F10, F11, F13, F14 and F16 for the main paper. Use F02 only as a method illustration. Use F05 and F07 where the revision mechanism or departure-energy curve is needed. Keep F12, F15, 25-site timing, block ratios and the 100-revision workloads in the supplement unless the text needs them. The final scientific revision report is `flagship/final_revision/SCIENTIFIC_REPORT.md`. The later experimental analysis is `FINAL_SCIENTIFIC_HANDOFF.md`.

## Main findings

- Exact two-site labels matched complete-site witnesses on 48 origin-condition cases.
- At 300 s, finite first ranks on the combined 64 origin-condition cases are 63, 61 and 48 at 1, 2 and 5 s. Finite second ranks are 21, 13 and 5.
- Of 21 second ranks that exist at 1 s, 16 are lost at 5 s.
- Direct +50 Wh simulation: 14 of 91 sealed routes miss the reserve, all in rush hour. Normal traffic: 0 of 46. Rush hour: 14 of 45.
- Common energy at the second-site threshold plus 50 Wh: 32 of 43 pairs pass on both routes; 8 only first, 3 only second, 0 neither. Derived both-pass counts at 0, 25, 50, 100 and 150 Wh are 23, 25, 32, 41 and 43.
- Three-site matched timing completed 288 of 288 lifecycles. At 5 s and eight queries, selective demand / repair is 1.640.
- The optional 25-site panel also completed 288 of 288 lifecycles. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.
- On the constant 32-origin graph, maintained demand / repair is 2.059 only at 32 queried origins. At one queried origin, maintained demand is faster in every block. At two queried origins, repair is slower in median and wins one of four blocks against each demand baseline.
- Forecast lookups stay in one bin on all 53 audited 300 s routes. At 600 s, 63 of 91 routes use more than one bin, and 36 of those change a movement cost.
- Label reduction at 100 sites is 74.38% on the inventory panel. Working-set reduction at the same site count and seed 2026120401 is 15.47%. These are different measurements.
- The 6.239 rebuild / repair ratio applies only to the high-change local 100-revision workload.

## Mapping from earlier figure names

| Earlier name | Current asset |
| --- | --- |
| Study-area map | F01 |
| Rank availability by grid | F08 |
| Common-energy pairs | F10 |
| Three-site timing ratios | F06 |
| Query-volume ratios | F04 |
| Label and working-set efficiency | F03 and S02 |
| Route error | F09 |
| Rank loss | S05 |
| Forecast bins | S06 |
| 25-site timing ratios | S08 |
| Local 100-revision repair | S10 |
| Draft manuscript Fig. historical accessibility | `paper/manuscript_draft_figures/` |

## Limitations

Simulation checks prescribed routes. Four rush-hour pairs reverse the simulated energy order even though the model still ranks the first site below the second. Absolute repair cost at 1 s is much higher than at 5 s. Second-rank availability at 5 s is sparse. Hypothetical sites are not field-validated chargers. No separate Ingolstadt performance comparison is included, because the stored evidence does not support a matched timing panel for that network.

## Files

- Figures: `figures/main/F01`–`F14` and `F16_systematic_reversals`, `figures/supplementary/S01`–`S10` and `F15_rounding_penalties`
- Tables: `tables/main/`, `tables/supplementary/`, `tables/Manuscript_Tables.docx`
- Revision measurements: `flagship/final_revision/`
- Captions: `CAPTIONS.md`
- Sources: `source_data/`, `CLAIM_SOURCES.csv`
- Measurements: `flagship/` working deposits for the matched timing, simulation and inventory studies
"""
    write_text(out / "MANUSCRIPT_HANDOFF.md", handoff)

    def claim(cid, text, value, source, filters, unit, denominator, statistic, rounding, asset):
        return {
            "claim_id": cid,
            "claim": text,
            "value": value,
            "source_path": source,
            "source_revision": "retained deposit",
            "filters": filters,
            "unit_of_analysis": unit,
            "denominator": denominator,
            "statistic": statistic,
            "rounding_rule": rounding,
            "generation_command": GEN,
            "figure_or_table": asset,
        }

    claims = [
        claim("C01", "Three-site timing completion", "288/288", "flagship/review2/timing3/summary.json", "status ok", "lifecycle", "288 jobs", "count", "exact", "T02; ST02"),
        claim("C02", "25-site timing completion", "288/288", "flagship/review2/timing25/summary.json", "status ok", "lifecycle", "288 jobs", "count", "exact", "ST02; ST04"),
        claim("C03", "Three-site 5 s eight-query selective/repair", "1.640", "source_data/F06_temporal_resolution.csv", "sites=3; step=5; queries=8", "block ratio", "4 blocks", "median of block ratios", "3 decimals", "F06; T06"),
        claim("C04", "25-site 1 s four-query rebuild/repair", "1.513", "source_data/S08_timing_25_sites.csv", "sites=25; step=1; queries=4", "block ratio", "4 blocks", "median of block ratios", "3 decimals", "S08; ST04"),
        claim("C05", "25-site 1 s four-query maintained/repair", "1.727", "source_data/S08_timing_25_sites.csv", "sites=25; step=1; queries=4", "block ratio", "4 blocks", "median of block ratios", "3 decimals", "S08; ST04"),
        claim("C06", "25-site 1 s eight-query maintained/repair", "2.156", "source_data/S08_timing_25_sites.csv", "sites=25; step=1; queries=8", "block ratio", "4 blocks", "median of block ratios", "3 decimals", "S08; ST04"),
        claim("C07", "32-origin maintained/repair at 32 queries", "2.059", "source_data/F04_query_volume.csv", "n_queried=32", "block ratio", "4 blocks", "median", "3 decimals", "F04; T04"),
        claim("C08", "Local-high rebuild/repair", "6.239", "source_data/S10_local_repair.csv", "workload=local_high; revisions=100", "block ratio", "8 blocks", "median", "3 decimals", "S10; T05"),
        claim("C09", "100-site label reduction", "74.38%", "source_data/F03_inventory_cost.csv", "sites=100; seed=2026120401", "inventory", "all-site labels", "1 - topk/allsite", "2 decimals", "F03; T03"),
        claim("C10", "100-site working-set reduction, seed 2026120401", "15.47%", "source_data/S02_working_set.csv", "sites=100; seed=2026120401", "working set", "all-site working set", "1 - topk/allsite", "2 decimals", "S02; ST05"),
        claim("C11", "Finite first ranks at 1/2/5 s", "63/61/48", "source_data/F08_rank_availability.csv", "horizon=300 s", "origin-condition", "64", "count", "exact", "F08; T07"),
        claim("C12", "Finite second ranks at 1/2/5 s", "21/13/5", "source_data/F08_rank_availability.csv", "horizon=300 s", "origin-condition", "64", "count", "exact", "F08; T07"),
        claim("C13", "Second-rank loss from 1 s to 5 s", "16/21", "flagship/review2/tables/rank_losses.csv", "rank=2", "lost rank", "21", "count", "exact", "S05; ST03"),
        claim("C14", "Direct +50 Wh reserve failures", "14/91", "flagship/reviewer_followup/sumo_new_summary.json", "margin=50; sealed routes", "route", "91", "count", "exact", "F09; T08"),
        claim("C15", "Common energy +50 Wh both-pass", "32/43", "flagship/review2/tables/margin_summary.csv", "margin=50; complete pairs", "pair", "43", "count", "exact", "F10; T09"),
        claim("C16", "Derived both-pass counts", "23/25/32/41/43", "source_data/F10_common_energy.csv", "margins 0/25/50/100/150", "pair", "43", "count", "exact", "F10; T09"),
        claim("C17", "Forecast multi-bin at 300 s", "0/53", "flagship/review2/tables/forecast_counts.csv", "panels primary_300s and new_300s", "route", "53", "count", "exact", "S06; ST03"),
        claim("C18", "Forecast multi-bin at 600 s", "63/91", "source_data/S06_forecast_bins.csv", "panel=new_600s", "route", "91", "count", "exact", "S06; ST03"),
        claim("C19", "Cost-changing switches at 600 s", "36", "source_data/S06_forecast_bins.csv", "panel=new_600s", "route", "63 multi-bin routes", "count", "exact", "S06; ST03"),
        claim("C20", "Additional-realization ranking reversals", "41/430", "flagship/final_revision/analysis/reversal_diagnostics.csv", "complete pairs", "pair-realization", "430", "count", "exact", "F16; T16"),
        claim("C21", "Focus-order rush-hour reversals", "41/41", "flagship/final_revision/analysis/reversal_summary.json", "rush hour; Massira then Panoramique", "reversal", "41", "count", "exact", "F16; T16"),
        claim("C22", "Original direct +50 Wh joint success", "100.00% / 47.62%", "flagship/final_revision/analysis/traffic_summary.json", "original held-out; normal / rush", "complete pair", "22 / 21", "proportion", "2 decimals", "F13; T17"),
        claim("C23", "Additional-realization direct +50 Wh joint success", "52.73% / 64.76%", "flagship/final_revision/analysis/traffic_summary.json", "ten realizations; normal / rush", "traffic realization", "10 / 10", "mean proportion", "2 decimals", "F13; T17"),
        claim("C24", "Rush minus normal realization difference", "+12.03 pp", "flagship/final_revision/analysis/traffic_summary.json", "unmatched realizations", "traffic realization", "10 vs 10", "mean difference", "2 decimals", "T17"),
        claim("C25", "Matched-origin rush minus normal difference", "+14.29 pp", "flagship/final_revision/analysis/traffic_summary.json", "21 matched origins", "traffic realization", "10 vs 10", "mean difference", "2 decimals", "T17"),
        claim("C26", "Lost-rank rounding median reduction", "89.35%", "flagship/final_revision/analysis/rounding_summary.json", "fixed-route diagnostic", "lost rank", "31", "1 - grouped median / movement median", "2 decimals", "F15; ST09"),
        claim("C27", "Direct versus estimated +50 Wh agreement", "429/430", "flagship/final_revision/traffic/pair_rows.csv", "complete pairs", "pair-realization", "430", "count", "exact", "T18"),
    ]
    write_csv(out / "CLAIM_SOURCES.csv",
              ["claim_id", "claim", "value", "source_path", "source_revision", "filters",
               "unit_of_analysis", "denominator", "statistic", "rounding_rule",
               "generation_command", "figure_or_table"],
              claims)


def protected_checks(data, timing3, timing25, counts):
    errors = []

    def expect(cond, message):
        if not cond:
            errors.append(message)

    expect(data["timing3_summary"]["ok"] == 288 and data["timing3_summary"]["n_jobs"] == 288, "three-site completion")
    expect(data["timing25_summary"]["ok"] == 288 and data["timing25_summary"]["n_jobs"] == 288, "25-site completion")

    def find(summary, step, nq, rival):
        return next(r for r in summary if r["step_s"] == step and r["n_queried"] == nq and r["rival"] == rival)

    expect(round(find(timing3, 5, 8, "selective-demand")["median_ratio"], 3) == 1.640, "1.640 ratio")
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
    expect(len(data["losses"]) == 31, "31 lost ranks")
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
    final600 = sum(int(r["final_lookup_starts_new_bin"]) for r in data["forecast"] if r["panel"] == "new_600s")
    expect(multi600 == 63 and cost600 == 36 and final600 == 2, f"600 s bins {multi600}/{cost600}/{final600}")
    labels100 = next(b for b in data["findings"]["blocks"] if b["sites"] == 100)
    reduction = 1 - labels100["methods"]["topk-repair"]["retained_labels_median"] / labels100["methods"]["allsite-repair"]["retained_labels_median"]
    expect(round(100 * reduction, 2) == 74.38, f"label reduction {reduction}")
    mem = memory_summary(data["memory"])
    seed1 = next(r for r in mem if r["sites"] == 100 and r["seed"] == 2026120401)
    expect(round(100 * seed1["ws_reduction"], 2) == 15.47, f"working set {seed1['ws_reduction']}")
    expect(len(data["k2"]["mismatches"]) == 0 and data["k2"]["n"] == 48, "k2 cross-check")
    expect(sum(1 for r in data["derived_pairs"] if r["simulated_order_reversal"] == "True") == 4, "four reversals")
    return errors


def catalog_files(out):
    required = []
    for name in MAIN_FIGURES:
        for ext in (".pdf", ".svg", ".png"):
            required.append(out / "figures/main" / f"{name}{ext}")
    for name in SUPP_FIGURES:
        for ext in (".pdf", ".svg", ".png"):
            required.append(out / "figures/supplementary" / f"{name}{ext}")
    for name in ("README.md", "CAPTIONS.md", "MANUSCRIPT_HANDOFF.md", "CLAIM_SOURCES.csv",
                 "tables/Manuscript_Tables.docx"):
        required.append(out / name)
    for key in ("T01_study_design", "T02_methods", "T03_inventory", "T04_query_volume",
                "T05_revision_workloads", "T06_time_resolution", "T07_availability",
                "T08_route_error", "T09_common_energy", "T10_second_site_gap",
                "T11_gap_resolution", "T12_common_charge_margins", "T13_energy_accessibility",
                "T14_correctness", "T15_traffic_realizations", "T16_ranking_reversals",
                "T17_traffic_condition_comparison", "T18_margin_sensitivity"):
        required.append(out / "tables/main" / f"{key}.csv")
    required.append(out / "tables/supplementary" / "ST07_rounding.csv")
    required.append(out / "tables/supplementary" / "ST08_route_characteristics.csv")
    required.append(out / "tables/supplementary" / "ST09_rounding_paired.csv")
    required.append(out / "FINAL_SCIENTIFIC_HANDOFF.md")
    required.append(out / "flagship/final_revision/SCIENTIFIC_REPORT.md")
    return required


def build(out):
    out = Path(out)
    style()
    clear_stale(out)
    stage_inputs(out)
    data = load_inputs()
    source = out / "source_data"
    source.mkdir(parents=True, exist_ok=True)
    fig_study_area(data, out, source)
    fig_identity(out, source)
    inventory = fig_inventory(data, out, source)
    fig_demand(data, out, source)
    revisions = fig_revisions(data, out, source)
    timing3, blocks3 = fig_timing(data, out, source, data["timing3_jobs"], 3, "F06_temporal_resolution", "figures/main")
    fig_energy(data, out, source)
    counts = fig_ranks(data, out, source)
    fig_errors(data, out, source)
    fig_pairs(data, out, source)
    fig_s_rank_limit(data, out, source)
    mem = fig_s_working_set(data, out, source)
    fig_s_resolution(data, out, source)
    fig_s_sensitivity(data, out, source)
    fig_s_losses(data, out, source)
    fig_s_forecast(data, out, source)
    fig_s_reversals(data, out, source)
    timing25, _blocks25 = fig_timing(data, out, source, data["timing25_jobs"], 25, "S08_timing_25_sites", "figures/supplementary")
    fig_s_blocks(blocks3, out, source)
    fig_s_dynamic(data, out, source)
    tables, _seed1 = build_tables(data, timing3, timing25, counts, inventory, mem, revisions)
    from dart_ev.flagship.final_revision_catalog import build as build_revision_catalog
    tables.update(build_revision_catalog(include_traffic=True))
    write_tables(out, tables, blocks3, revisions)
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
    leftovers = []
    for name in STALE_FIGURES:
        for folder in (out / "figures/main", out / "figures/supplementary"):
            for ext in (".pdf", ".svg", ".png"):
                path = folder / f"{name}{ext}"
                if path.is_file():
                    leftovers.append(str(path.relative_to(out)))
        csv_path = out / "source_data" / f"{name}.csv"
        if csv_path.is_file():
            leftovers.append(str(csv_path.relative_to(out)))
    if leftovers:
        errors.append("stale catalog files: " + ", ".join(leftovers))
    table = out / "tables/main/T06_time_resolution.csv"
    if table.is_file() and "1.640" not in table.read_text(encoding="utf-8"):
        errors.append("T06 missing 1.640")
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
