"""Publication figures for the final DART-EV evidence set.

Reads deposited results only. No experiment is rerun and no value is altered.
Every plotted value is also written to ``paper/figures/final/source_data``.
"""

from __future__ import annotations

import csv
import heapq
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patheffects
from matplotlib.collections import LineCollection
from matplotlib.colors import TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon, Rectangle
from matplotlib.ticker import FixedLocator, NullLocator

from dart_ev.incremental.schema import read

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "paper" / "figures" / "final"
DATA = OUT / "source_data"
FE = ROOT / "results/flagship/final_eval/run_final_eval"
HIST = ROOT / "results/flagship/final_audit/run_corrected_timing/summary.json"
V1 = ROOT / "results/flagship/scale_v1/run_scale_v1/rows.jsonl"
V2 = ROOT / "results/flagship/scale_v2/run_scale_v2/rows.jsonl"
V2_SUMMARY = ROOT / "results/flagship/scale_v2/run_scale_v2/summary.json"
GEO = ROOT / "results/source/prior/study_area_map.json"
NET = ROOT / "results/source/prior/network_display.json"
V2_TRACES = ROOT / "configs/flagship/validation_v2/traces.json"

MM = 1 / 25.4
W1 = 90 * MM
W15 = 140 * MM
W2 = 190 * MM

INV = (3, 10, 25, 50, 100)
BLOCKS = tuple(f"val2-b0{i}" for i in range(8))
SEEDS = (2026120401, 2026120402, 2026120403)
PRIMARY = 2026120401
CORE = ("allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair")
TICKS_PER_WH = 10.0

INK = "#222222"
GRID = "#e6e6e6"
BAND = "#f3f3f3"
REF = "#555555"

METHOD = {
    "allsite-rebuild": {"label": "Full per-site rebuild", "color": "#D55E00", "marker": "s", "ls": "--", "face": "white"},
    "allsite-repair": {"label": "Full per-site repair", "color": "#E69F00", "marker": "s", "ls": "-", "face": "#E69F00"},
    "topk-rebuild": {"label": "Top-k rebuild", "color": "#56B4E9", "marker": "o", "ls": "--", "face": "white"},
    "topk-repair": {"label": "Top-k repair (DART-EV)", "color": "#0072B2", "marker": "o", "ls": "-", "face": "#0072B2"},
    "cached-topk": {"label": "Cached top-k repair", "color": "#009E73", "marker": "D", "ls": "-", "face": "#009E73"},
    "cached-demand": {"label": "Cached demand search", "color": "#CC79A7", "marker": "^", "ls": "-", "face": "#CC79A7"},
}
MEMORY = {
    "graph-only": {"label": "Graph only", "color": "#7f7f7f", "marker": "v", "face": "#7f7f7f"},
    "topk": {"label": "Graph + top-k index", "color": "#0072B2", "marker": "o", "face": "#0072B2"},
    "allsite": {"label": "Graph + full per-site index", "color": "#D55E00", "marker": "s", "face": "white"},
}
SITE_SHADE = {25: ("#a8a8a8", "^"), 50: ("#646464", "s"), 100: ("#1a1a1a", "o")}
SEED_STYLE = {2026120401: ("#1a1a1a", "o"), 2026120402: ("#646464", "s"), 2026120403: ("#a8a8a8", "^")}
SITE_COLORS = {"S1": "#332288", "S2": "#44AA99", "S3": "#DDCC77"}


def style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7,
        "axes.labelsize": 7,
        "axes.titlesize": 7,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "legend.fontsize": 6.2,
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
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "xtick.minor.size": 1.5,
        "ytick.minor.size": 1.5,
        "legend.frameon": False,
        "legend.handlelength": 1.8,
        "legend.borderaxespad": 0.3,
        "lines.linewidth": 1.0,
        "lines.markersize": 3.5,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "dart-ev-final",
        "figure.dpi": 150,
    })


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", pad_inches=0.02, metadata={"Date": None})
    fig.savefig(OUT / f"{name}.png", dpi=600, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def write_csv(name, header, rows):
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / f"{name}.csv").open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(["" if row.get(c) is None else row.get(c) for c in header])


def med(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def panel(ax, letter, dx=-24, dy=5):
    ax.annotate(f"({letter})", xy=(0, 1), xycoords="axes fraction", xytext=(dx, dy),
                textcoords="offset points", fontsize=8, fontweight="bold", ha="left", va="bottom")


def sites_axis(ax, label=True, band=True, band_label=False):
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(INV))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels([str(s) for s in INV])
    ax.set_xlim(2.35, 128)
    if band:
        ax.axvspan(np.sqrt(30), 128, color=BAND, lw=0, zorder=0)
        if band_label:
            ax.text(6.0, 0.985, "hypothetical sites", transform=ax.get_xaxis_transform(), fontsize=5.8,
                    color="#7a7a7a", style="italic", ha="left", va="top")
    if label:
        ax.set_xlabel("Charging sites")


def method_line(ax, xs, ys, key, **kw):
    st = METHOD[key]
    ax.plot(xs, ys, color=st["color"], ls=st["ls"], marker=st["marker"], mfc=st["face"], mec=st["color"],
            mew=0.8, ms=kw.pop("ms", 3.8), lw=kw.pop("lw", 1.0), label=kw.pop("label", st["label"]), zorder=4, **kw)


def method_points(ax, xs, ys, key, size=5, alpha=0.45):
    st = METHOD[key]
    ax.scatter(xs, ys, s=size, marker=st["marker"], facecolor=st["face"], edgecolor=st["color"], lw=0.45,
               alpha=alpha, zorder=3)


def lx(x, d):
    return x * 10 ** d


BLOCK_OFF = np.linspace(-0.014, 0.014, 8)


def load_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def load():
    fe = load_jsonl(FE / "rows.jsonl")
    acc = json.loads((FE / "accessibility_corrected.json").read_text(encoding="utf-8"))
    hist = json.loads(HIST.read_text(encoding="utf-8"))
    v1 = load_jsonl(V1)
    v2 = load_jsonl(V2)
    return fe, acc, hist, v1, v2


def block_medians(fe, panel_name="blocks", seed=None):
    groups = defaultdict(list)
    for r in fe:
        if r.get("panel") != panel_name or r.get("status") != "ok":
            continue
        if seed is not None and r.get("placement_seed") != seed:
            continue
        groups[(r["sites"], r["block"], r["method"])].append(r)
    return groups


# Figure 1 -----------------------------------------------------------------

def halo(width=2.0):
    return [patheffects.withStroke(linewidth=width, foreground="white")]


def fig1(fe):
    geo = read(GEO)
    net = read(NET)
    traces = json.loads(V2_TRACES.read_text(encoding="utf-8"))
    shapes = net["shapes"]

    origins = []
    for tr in traces["traces"]:
        for o in tr["origins"]:
            if o not in origins:
                origins.append(o)
    roads = sorted(traces["roads"], key=lambda e: shapes[e][0][1])
    road_names = {e: f"R{i}" for i, e in enumerate(roads, 1)}
    block_road = {}
    for tr in traces["traces"]:
        block_road[tr["block_id"]] = tr["road"]

    job = next(r for r in fe if r.get("panel") == "blocks" and r.get("sites") == 100
               and r.get("placement_seed") == PRIMARY and r.get("block") == "val2-b00")
    added = job["placement"]["added_edges"]
    hyp = np.array([shapes[e][len(shapes[e]) // 2] for e in added])
    stations = geo["stations"]

    def mid(e):
        pts = np.asarray(shapes[e], dtype=float)
        seg = np.hypot(*np.diff(pts, axis=0).T)
        cum = np.concatenate([[0.0], np.cumsum(seg)])
        half = cum[-1] / 2
        i = min(int(np.searchsorted(cum, half, side="right")) - 1, len(seg) - 1)
        t = (half - cum[i]) / seg[i] if seg[i] else 0.0
        x, y = pts[i] + t * (pts[i + 1] - pts[i])
        return [round(float(x), 2), round(float(y), 2)]

    origin_xy = {o: mid(o) for o in origins}
    letters = {o: chr(ord("A") + i) for i, o in enumerate(origins)}

    fig = plt.figure(figsize=(W15, 5.9))
    ax = fig.add_axes([0.0, 0.0, 0.47, 1.0])
    axz = fig.add_axes([0.53, 0.40, 0.45, 0.58])
    axl = fig.add_axes([0.53, 0.0, 0.45, 0.34])
    axl.axis("off")

    x0, x1, y0, y1 = 850, 4250, 1200, 9500
    ax.add_patch(Polygon(geo["sea_polygon"], closed=True, facecolor="#e3eef5", edgecolor="none", zorder=0))
    for cls, color, width in (("local", "#eeeeee", 0.25), ("collector", "#dcdcdc", 0.4), ("arterial", "#c8c8c8", 0.7)):
        ax.add_collection(LineCollection(geo["context_roads"][cls], colors=color, linewidths=width, zorder=1))
    ax.add_collection(LineCollection(list(shapes.values()), colors="#8a96a0", linewidths=0.32, zorder=2))
    ax.plot(*np.asarray(geo["coastline"]).T, color="#8fb0c6", lw=0.7, zorder=3)
    ax.scatter(hyp[:, 0], hyp[:, 1], s=9, marker="o", facecolor="white", edgecolor="#555555", lw=0.55, zorder=5)
    for s in stations:
        ax.scatter(*s["xy"], s=30, marker="s", color="#009E73", edgecolor="white", lw=0.7, zorder=7)
    st_off = {"S1": (40, -250, "left"), "S2": (-120, 120, "right"), "S3": (-130, 0, "right")}
    for s in stations:
        dx, dy, ha = st_off[s["id"]]
        ax.text(s["xy"][0] + dx, s["xy"][1] + dy, s["id"], fontsize=6.5, fontweight="bold", color="#00694d",
                ha=ha, va="center", path_effects=halo(), zorder=8)
    o_off = {
        "1499532548": (-120, 60, "right"), "1499522986": (90, 90, "left"), "1499518741": (110, 40, "left"),
        "392582856": (-30, 170, "center"), "1499520886": (0, 190, "center"), "1499538401": (110, 30, "left"),
        "1499535070": (-120, -60, "right"), "1499531309": (-120, 0, "right"),
    }
    for o in origins:
        x, y = origin_xy[o]
        ax.scatter(x, y, s=26, marker="^", color="#0072B2", edgecolor="white", lw=0.6, zorder=7)
        dx, dy, ha = o_off[o]
        ax.text(x + dx, y + dy, letters[o], fontsize=6.5, fontweight="bold", color="#004a75", ha=ha, va="center",
                path_effects=halo(), zorder=8)
    for e in roads:
        ax.add_collection(LineCollection([shapes[e]], colors="#CC79A7", linewidths=2.2, zorder=6))
    zx0, zx1, zy0, zy1 = 2930, 3480, 1880, 2700
    ax.add_patch(Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fill=False, edgecolor=INK, lw=0.7, zorder=9))
    ax.text(zx1 + 60, zy1 + 40, "(b)", fontsize=6.5, ha="left", va="bottom", path_effects=halo(), zorder=9)

    bar_x, bar_y = x1 - 1250, y0 + 130
    for i in range(2):
        ax.add_patch(Rectangle((bar_x + 500 * i, bar_y), 500, 55, facecolor=INK if i == 0 else "white",
                               edgecolor=INK, lw=0.5, zorder=10))
    for i, lab in enumerate(("0", "0.5", "1 km")):
        ax.text(bar_x + 500 * i, bar_y + 110, lab, ha="center", va="bottom", fontsize=5.8, path_effects=halo(),
                zorder=10)
    gamma = np.radians(geo["crs"]["grid_convergence_deg"])
    nx, ny, length = x1 - 300, y1 - 900, 520
    ax.annotate("", xy=(nx + length * np.sin(gamma), ny + length * np.cos(gamma)), xytext=(nx, ny),
                arrowprops={"arrowstyle": "-|>,head_width=0.28,head_length=0.55", "color": INK, "lw": 0.9}, zorder=10)
    ax.text(nx + (length + 150) * np.sin(gamma), ny + length + 150, "N", ha="center", va="center", fontsize=7,
            fontweight="bold", zorder=10)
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
    for side in ("top", "right"):
        ax.spines[side].set_visible(True)
    for spine in ax.spines.values():
        spine.set_color("#777777")
        spine.set_linewidth(0.5)
    panel(ax, "a", dx=-2, dy=3)

    axz.add_collection(LineCollection(list(shapes.values()), colors="#a7b1b9", linewidths=0.6, zorder=2))
    for e in roads:
        axz.add_collection(LineCollection([shapes[e]], colors="#CC79A7", linewidths=3.0, capstyle="butt", zorder=5))
        p = np.asarray(shapes[e])
        axz.scatter(p[[0, -1], 0], p[[0, -1], 1], s=7, marker="|", color="#8a3d6d", lw=0.7, zorder=6)
    for e in roads:
        x, y = mid(e)
        axz.text(x - 32, y, road_names[e], fontsize=6.5, fontweight="bold", color="#8a3d6d", ha="right",
                 va="center", path_effects=halo(), zorder=8)
    for s in stations:
        if zx0 <= s["xy"][0] <= zx1 and zy0 <= s["xy"][1] <= zy1:
            axz.scatter(*s["xy"], s=40, marker="s", color="#009E73", edgecolor="white", lw=0.8, zorder=7)
            axz.text(s["xy"][0] + 25, s["xy"][1], s["id"], fontsize=6.5, fontweight="bold", color="#00694d",
                     ha="left", va="center", path_effects=halo(), zorder=8)
    in_zoom = hyp[(hyp[:, 0] >= zx0) & (hyp[:, 0] <= zx1) & (hyp[:, 1] >= zy0) & (hyp[:, 1] <= zy1)]
    if len(in_zoom):
        axz.scatter(in_zoom[:, 0], in_zoom[:, 1], s=14, marker="o", facecolor="white", edgecolor="#555555", lw=0.6,
                    zorder=6)
    for o in origins:
        x, y = origin_xy[o]
        if zx0 <= x <= zx1 and zy0 <= y <= zy1:
            axz.scatter(x, y, s=30, marker="^", color="#0072B2", edgecolor="white", lw=0.6, zorder=7)
            axz.text(x + 40, y, letters[o], fontsize=6.5, fontweight="bold", color="#004a75", ha="left",
                     va="center", path_effects=halo(), zorder=8)
    zb_x, zb_y = zx0 + 40, zy0 + 40
    axz.add_patch(Rectangle((zb_x, zb_y), 100, 14, facecolor=INK, edgecolor=INK, lw=0.5, zorder=10))
    axz.text(zb_x + 50, zb_y + 30, "100 m", ha="center", va="bottom", fontsize=5.8, path_effects=halo(), zorder=10)
    axz.set_xlim(zx0, zx1)
    axz.set_ylim(zy0, zy1)
    axz.set_aspect("equal")
    axz.set_xticks([])
    axz.set_yticks([])
    axz.grid(False)
    for side in ("top", "right"):
        axz.spines[side].set_visible(True)
    for spine in axz.spines.values():
        spine.set_color("#777777")
        spine.set_linewidth(0.5)
    panel(axz, "b", dx=-2, dy=3)

    handles = [
        Line2D([], [], color="#8a96a0", lw=1.0, label=f"Analysed road network ({net['n_roads']:,} roads)"),
        Line2D([], [], marker="s", ls="none", color="#009E73", mec="white", ms=5,
               label="Curated charging stations S1–S3"),
        Line2D([], [], marker="o", ls="none", mfc="white", mec="#555555", ms=3.5, mew=0.6,
               label="Hypothetical sites (100-site scenario)"),
        Line2D([], [], marker="^", ls="none", color="#0072B2", mec="white", ms=5, label="Trip origins A–H"),
        Line2D([], [], color="#CC79A7", lw=2.4, label="Disrupted road segments R1–R4"),
    ]
    axl.legend(handles=handles, loc="upper left", fontsize=6.2, handlelength=1.6, borderaxespad=0.0,
               labelspacing=0.7)
    axl.text(0.0, 0.08, "WGS 84 / UTM zone 29N. Roads: Casablanca-SUMO v2.2 (CC BY 4.0) from\n"
             "OpenStreetMap; coastline © OpenStreetMap contributors (ODbL).",
             transform=axl.transAxes, fontsize=5.2, color="#666666", va="bottom", linespacing=1.3)
    save(fig, "Fig1_study_area")

    rows = []
    for s in stations:
        rows.append({"layer": "curated_station", "id": s["id"], "edge": s["edge"], "x_m": s["xy"][0], "y_m": s["xy"][1]})
    for e, (x, y) in zip(added, hyp):
        rows.append({"layer": "hypothetical_site", "id": "", "edge": e, "x_m": round(float(x), 2), "y_m": round(float(y), 2)})
    for o in origins:
        rows.append({"layer": "origin", "id": letters[o], "edge": o, "x_m": origin_xy[o][0], "y_m": origin_xy[o][1]})
    for e in roads:
        x, y = mid(e)
        blocks = ",".join(sorted(b.replace("val2-b", "B") for b, r in block_road.items() if r == e))
        rows.append({"layer": "disrupted_road", "id": road_names[e], "edge": e, "x_m": x, "y_m": y, "blocks": blocks})
    write_csv("Fig1_study_area", ["layer", "id", "edge", "x_m", "y_m", "blocks"], rows)
    return {"letters": letters, "road_names": road_names, "block_road": block_road, "n_hyp": len(added),
            "n_roads": net["n_roads"]}


# Figure 2 -----------------------------------------------------------------

def _toy():
    n_rows, n_cols, k = 4, 5, 2
    nodes = [(r, c) for c in range(n_cols) for r in range(n_rows)]
    arcs = {}
    for r in range(n_rows):
        for c in range(n_cols - 1):
            for dr in (-1, 0, 1):
                rr = r + dr
                if 0 <= rr < n_rows:
                    arcs[((r, c), (rr, c + 1))] = 1 + ((3 * r + 5 * c + 7 * (dr + 1)) % 4)
    terminals = {(0, 4): "S1", (2, 3): "S2", (3, 4): "S3"}

    def row_of(n, lab, arcset):
        cand = {}
        if n in terminals:
            cand[terminals[n]] = 0
        for (u, v), w in arcset.items():
            if u != n:
                continue
            for site, need in lab[v].items():
                val = need + w
                if site not in cand or val < cand[site]:
                    cand[site] = val
        return dict(sorted(cand.items(), key=lambda kv: (kv[1], kv[0]))[:k])

    lab = {}
    for n in sorted(nodes, key=lambda n: -n[1]):
        lab[n] = row_of(n, lab, arcs)
    preds = defaultdict(list)
    for (u, v) in arcs:
        preds[v].append(u)

    def repair(arcset, tail):
        lab2 = dict(lab)
        dirty = {tail}
        heap = [(-tail[1], tail)]
        recomputed, changed = [], set()
        while heap:
            _, n = heapq.heappop(heap)
            row = row_of(n, lab2, arcset)
            recomputed.append(n)
            if row != lab2[n]:
                changed.add(n)
                lab2[n] = row
                for p in preds[n]:
                    if p not in dirty:
                        dirty.add(p)
                        heapq.heappush(heap, (-p[1], p))
        return lab2, set(recomputed), changed

    def ancestors(n):
        seen, stack = set(), [n]
        while stack:
            x = stack.pop()
            for p in preds[x]:
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return seen

    best = None
    for arc in sorted(arcs):
        if arc[0] in terminals:
            continue
        arcset = dict(arcs)
        arcset[arc] = arcs[arc] + 6
        lab2, rec, ch = repair(arcset, arc[0])
        anc = ancestors(arc[0])
        if len(ch) < 2 or len(rec - ch) < 2:
            continue
        score = (len(anc) + 1 - len(rec), len(ch))
        if best is None or score > best[0]:
            best = (score, (arc, arcset, lab2, rec, ch, anc))
    if best is None:
        raise RuntimeError("no illustrative disruption found")
    choice = best[1]
    return {"nodes": nodes, "arcs": arcs, "terminals": terminals, "lab": lab, "choice": choice,
            "n_rows": n_rows, "n_cols": n_cols, "k": k}


def fig2():
    toy = _toy()
    nodes, arcs, terminals, lab = toy["nodes"], toy["arcs"], toy["terminals"], toy["lab"]
    arc, arcset, lab2, rec, ch, anc = toy["choice"]
    n_rows = toy["n_rows"]

    def xy(n):
        return n[1] * 1.0, (n_rows - 1 - n[0]) * 0.78

    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.25))
    fig.subplots_adjust(left=0.02, right=0.99, top=0.88, bottom=0.2, wspace=0.12)
    titles = ("Top-k label index", "Arc disruption", "Localized repair")
    for i, ax in enumerate(axes):
        ax.set_xlim(-0.45, 4.75)
        ax.set_ylim(-0.45, 3.1)
        ax.axis("off")
        ax.text(-0.45, 3.1, f"({'abc'[i]}) {titles[i]}", fontsize=7.5, fontweight="bold", ha="left", va="bottom")

    def draw_arcs(ax, highlight=None):
        segs = [[xy(u), xy(v)] for (u, v) in arcs if (u, v) != highlight]
        ax.add_collection(LineCollection(segs, colors="#cfcfcf", linewidths=0.6, zorder=1))
        if highlight is not None:
            u, v = highlight
            ax.annotate("", xy=xy(v), xytext=xy(u),
                        arrowprops={"arrowstyle": "-|>,head_width=0.18,head_length=0.35", "color": "#E69F00",
                                    "lw": 2.0, "shrinkA": 5, "shrinkB": 5}, zorder=3)

    def draw_slots(ax, n, labels):
        x, y = xy(n)
        items = sorted(labels[n].items(), key=lambda kv: (kv[1], kv[0]))
        for j in range(toy["k"]):
            face = SITE_COLORS[items[j][0]] if j < len(items) else "white"
            ax.add_patch(Rectangle((x + 0.11 + j * 0.13, y + 0.08), 0.11, 0.11, facecolor=face, edgecolor="#555555",
                                   lw=0.35, zorder=5))
        if items:
            text = "/".join(str(value) for _site, value in items[: toy["k"]])
            ax.text(x, y - 0.20, text, fontsize=4.6, color="#333333", ha="center", va="top", zorder=6)

    def draw_node(ax, n, face="white", edge="#555555", lw=0.6, size=26):
        x, y = xy(n)
        if n in terminals:
            ax.scatter(x, y, s=size + 6, marker="s", facecolor=SITE_COLORS[terminals[n]], edgecolor=edge, lw=lw, zorder=4)
        else:
            ax.scatter(x, y, s=size, marker="o", facecolor=face, edgecolor=edge, lw=lw, zorder=4)

    origin = (1, 0)
    ax = axes[0]
    draw_arcs(ax)
    for n in nodes:
        draw_node(ax, n)
        draw_slots(ax, n, lab)
    ox, oy = xy(origin)
    ax.scatter(ox, oy, s=90, marker="o", facecolor="none", edgecolor="#0072B2", lw=1.0, zorder=6)
    ax.annotate("", xy=(4.4, -0.32), xytext=(0.0, -0.32),
                arrowprops={"arrowstyle": "-|>,head_width=0.15,head_length=0.3", "color": "#777777", "lw": 0.7})
    ax.text(2.2, -0.42, "time", fontsize=6, color="#666666", ha="center", va="top")
    ax.annotate("", xy=(0.15, 2.8), xytext=(4.25, 2.8),
                arrowprops={"arrowstyle": "-|>,head_width=0.15,head_length=0.3", "color": "#0072B2", "lw": 0.8})
    ax.text(2.2, 2.86, "backward labels, k = 2", fontsize=6, color="#0072B2", ha="center", va="bottom")

    ax = axes[1]
    draw_arcs(ax, highlight=arc)
    for n in nodes:
        if n in anc:
            draw_node(ax, n, face="#fbe3b5", edge="#c98a1b")
        elif n == arc[0]:
            draw_node(ax, n, face="#E69F00", edge="#a86f05", lw=0.8)
        else:
            draw_node(ax, n, face="white", edge="#bbbbbb")
    ax.scatter(ox, oy, s=90, marker="o", facecolor="none", edgecolor="#0072B2", lw=1.0, zorder=6)

    ax = axes[2]
    draw_arcs(ax, highlight=arc)
    for n in nodes:
        if n in ch:
            draw_node(ax, n, face="#0072B2", edge="#004a75", lw=0.7)
            draw_slots(ax, n, lab2)
        elif n in rec:
            draw_node(ax, n, face="white", edge="#0072B2", lw=1.1)
            x, y = xy(n)
            ax.plot([x - 0.13, x + 0.13], [y - 0.16, y - 0.16], color="#0072B2", lw=1.0, zorder=5)
        else:
            draw_node(ax, n, face="#ededed", edge="#bbbbbb")
    ax.scatter(ox, oy, s=90, marker="o", facecolor="none", edgecolor="#0072B2", lw=1.0, zorder=6)

    handles = [
        Line2D([], [], marker="s", ls="none", mfc=SITE_COLORS["S1"], mec="#555555", ms=4.5, label="Access proxy S1"),
        Line2D([], [], marker="s", ls="none", mfc=SITE_COLORS["S2"], mec="#555555", ms=4.5, label="Access proxy S2"),
        Line2D([], [], marker="s", ls="none", mfc=SITE_COLORS["S3"], mec="#555555", ms=4.5, label="Access proxy S3"),
        Line2D([], [], marker="o", ls="none", mfc="none", mec="#0072B2", ms=7, mew=1.0, label="Origin state"),
        Line2D([], [], color="#E69F00", lw=2.0, label="Changed arc"),
        Line2D([], [], marker="o", ls="none", mfc="#fbe3b5", mec="#c98a1b", ms=4.5, label="Upstream states"),
        Line2D([], [], marker="o", ls="none", mfc="#0072B2", mec="#004a75", ms=4.5, label="Recomputed, changed"),
        Line2D([], [], marker="o", ls="none", mfc="white", mec="#0072B2", ms=4.5, mew=1.1,
               label="Recomputed, unchanged (stop)"),
        Line2D([], [], marker="o", ls="none", mfc="#ededed", mec="#bbbbbb", ms=4.5, label="Not visited"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=5, fontsize=6, handlelength=1.3, columnspacing=1.2,
               bbox_to_anchor=(0.5, -0.02))
    save(fig, "Fig2_mechanism")

    rows = []
    for n in nodes:
        rows.append({
            "state": f"r{n[0]}c{n[1]}", "terminal": terminals.get(n, ""),
            "labels_before": ";".join(f"{s}:{v}" for s, v in sorted(lab[n].items(), key=lambda kv: (kv[1], kv[0]))),
            "labels_after": ";".join(f"{s}:{v}" for s, v in sorted(lab2[n].items(), key=lambda kv: (kv[1], kv[0]))),
            "upstream_of_changed_arc": n in anc, "recomputed": n in rec, "changed": n in ch,
        })
    write_csv("Fig2_mechanism_toy", ["state", "terminal", "labels_before", "labels_after",
                                     "upstream_of_changed_arc", "recomputed", "changed"], rows)
    return {"changed_arc": f"r{arc[0][0]}c{arc[0][1]}->r{arc[1][0]}c{arc[1][1]}", "upstream": len(anc),
            "recomputed": len(rec), "changed": len(ch), "states": len(nodes)}


# Figure 3 -----------------------------------------------------------------

def fig3(fe):
    groups = block_medians(fe)
    m = {key: statistics.median(r["lifecycle_ms"] for r in rs) / 1000.0 for key, rs in groups.items()}
    n_rep = {key: len(rs) for key, rs in groups.items()}
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.5), constrained_layout=True)

    ax = axes[0]
    sites_axis(ax, band_label=True)
    moff = {"allsite-rebuild": -0.045, "allsite-repair": -0.015, "topk-rebuild": 0.015, "topk-repair": 0.045}
    out = []
    for meth in CORE:
        medians = []
        for s in INV:
            vals = [m[(s, b, meth)] for b in BLOCKS]
            method_points(ax, [lx(s, moff[meth] + o) for o in BLOCK_OFF], vals, meth, size=5, alpha=0.4)
            medians.append(statistics.median(vals))
            for b, v in zip(BLOCKS, vals):
                out.append({"sites": s, "block": b, "method": meth, "median_lifecycle_s": round(v, 4),
                            "n_repeats": n_rep[(s, b, meth)]})
        method_line(ax, [lx(s, moff[meth]) for s in INV], medians, meth)
    ax.set_ylim(0, None)
    ax.set_ylabel("Lifecycle time (s)")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93))
    panel(ax, "a")

    ax = axes[1]
    sites_axis(ax)
    contrasts = (
        ("Full per-site rebuild / DART-EV", "allsite-rebuild", "topk-repair", "#000000", "o", "#000000"),
        ("Full per-site rebuild / top-k rebuild", "allsite-rebuild", "topk-rebuild", "#555555", "s", "white"),
        ("Top-k rebuild / top-k repair", "topk-rebuild", "topk-repair", "#9a9a9a", "^", "white"),
    )
    coff = (-0.04, 0.0, 0.04)
    ratio_rows = []
    summary = {}
    for i, (label, a, b, color, marker, face) in enumerate(contrasts):
        medians = []
        for s in INV:
            vals = [m[(s, bl, a)] / m[(s, bl, b)] for bl in BLOCKS]
            ax.scatter([lx(s, coff[i] + o) for o in BLOCK_OFF], vals, s=5, marker=marker, facecolor=face,
                       edgecolor=color, lw=0.45, alpha=0.5, zorder=3)
            medians.append(statistics.median(vals))
            summary[(label, s)] = (statistics.median(vals), min(vals), max(vals))
            for bl, v in zip(BLOCKS, vals):
                ratio_rows.append({"contrast": label, "sites": s, "block": bl, "ratio": round(v, 4)})
        ax.plot([lx(s, coff[i]) for s in INV], medians, color=color, marker=marker, mfc=face, mec=color, mew=0.8,
                ms=3.8, lw=1.0, label=label, zorder=4)
    ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
    ax.set_ylabel("Paired speedup (×)")
    lo = min(v[1] for v in summary.values())
    hi = max(v[2] for v in summary.values())
    ax.set_ylim(min(0.8, lo - 0.05), hi + 0.1)
    ax.legend(loc="upper left")
    panel(ax, "b")
    save(fig, "Fig3_scalability")
    write_csv("Fig3a_lifecycle_times", ["sites", "block", "method", "median_lifecycle_s", "n_repeats"], out)
    write_csv("Fig3b_paired_speedups", ["contrast", "sites", "block", "ratio"], ratio_rows)
    abs_med = {(s, meth): statistics.median(m[(s, b, meth)] for b in BLOCKS) for s in INV for meth in CORE}
    return {"ratios": summary, "abs": abs_med}


# Figure 4 -----------------------------------------------------------------

def fig4(fe):
    rank = [r for r in fe if r.get("panel") == "rank" and r.get("status") == "ok"]
    g = defaultdict(list)
    for r in rank:
        g[(r["sites"], r["k"], r["placement_seed"], r["method"])].append(r)
    ks = (1, 2, 3, 5, 10)
    koff = {25: -0.025, 50: 0.0, 100: 0.025}
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.3), constrained_layout=True)
    rows = []
    red_summary, ratio_summary = {}, {}
    for s in (25, 50, 100):
        color, marker = SITE_SHADE[s]
        red_med, rat_med = [], []
        for k in ks:
            reds, rats = [], []
            for seed in SEEDS:
                a = g[(s, k, seed, "allsite-rebuild")]
                t = g[(s, k, seed, "topk-rebuild")]
                la = med([r["retained_labels"] for r in a])
                lt = med([r["retained_labels"] for r in t])
                ta = med([r["lifecycle_ms"] for r in a])
                tt = med([r["lifecycle_ms"] for r in t])
                red = (la - lt) / la
                rat = ta / tt
                reds.append(red)
                rats.append(rat)
                rows.append({"sites": s, "k": k, "seed": seed, "allsite_labels": la, "topk_labels": lt,
                             "label_reduction": round(red, 5), "allsite_cold_ms": ta, "topk_cold_ms": tt,
                             "cold_ratio": round(rat, 4), "n_repeats": len(t)})
            offs = np.array([-0.01, 0.0, 0.01]) + koff[s]
            axes[0].scatter([lx(k, o) for o in offs], [100 * v for v in reds], s=5, marker=marker,
                            facecolor=color, edgecolor=color, lw=0.4, alpha=0.5, zorder=3)
            axes[1].scatter([lx(k, o) for o in offs], rats, s=5, marker=marker, facecolor=color,
                            edgecolor=color, lw=0.4, alpha=0.5, zorder=3)
            red_med.append(statistics.median(reds))
            rat_med.append(statistics.median(rats))
            red_summary[(s, k)] = statistics.median(reds)
            ratio_summary[(s, k)] = (statistics.median(rats), min(rats), max(rats))
        axes[0].plot([lx(k, koff[s]) for k in ks], [100 * v for v in red_med], color=color, marker=marker, ms=3.8,
                     lw=1.0, label=f"{s} sites", zorder=4)
        axes[1].plot([lx(k, koff[s]) for k in ks], rat_med, color=color, marker=marker, ms=3.8, lw=1.0,
                     label=f"{s} sites", zorder=4)
    for ax in axes[:2]:
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(FixedLocator(ks))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xticklabels([str(k) for k in ks])
        ax.set_xlim(0.85, 11.8)
        ax.set_xlabel("Rank k")
    axes[0].set_ylim(0, 100)
    axes[0].set_ylabel("Label reduction (%)")
    axes[0].legend(loc="upper right")
    axes[1].axhline(1.0, color=REF, lw=0.6, zorder=2)
    lo = min(v[1] for v in ratio_summary.values())
    hi = max(v[2] for v in ratio_summary.values())
    axes[1].set_ylim(min(0.85, lo - 0.05), hi + 0.08)
    axes[1].set_ylabel("Cold-query speedup, full / top-k (×)")
    panel(axes[0], "a")
    panel(axes[1], "b")

    ax = axes[2]
    sites_axis(ax, band_label=True)
    mem = [r for r in fe if r.get("panel") == "memory" and r.get("status") == "ok" and r.get("block") == "val2-b00"]
    moff = {"graph-only": -0.03, "topk": 0.0, "allsite": 0.03}
    mem_rows = []
    mem_summary = {}
    for mode, st in MEMORY.items():
        medians = []
        for s in INV:
            vals = [r["current_ws_mib"] for r in mem if r.get("sites") == s and r.get("memory_mode") == mode]
            offs = np.linspace(-0.012, 0.012, len(vals)) + moff[mode]
            ax.scatter([lx(s, o) for o in offs], vals, s=4, marker=st["marker"], facecolor=st["face"],
                       edgecolor=st["color"], lw=0.4, alpha=0.45, zorder=3)
            medians.append(statistics.median(vals))
            mem_summary[(s, mode)] = (statistics.median(vals), len(vals))
            for r in mem:
                if r.get("sites") == s and r.get("memory_mode") == mode:
                    mem_rows.append({"sites": s, "mode": mode, "seed": r.get("placement_seed"), "repeat": r.get("repeat"),
                                     "current_ws_mib": r.get("current_ws_mib"),
                                     "index_rows_bytes": r.get("index_rows_bytes"),
                                     "retained_labels": r.get("retained_labels")})
        ax.plot([lx(s, moff[mode]) for s in INV], medians, color=st["color"], marker=st["marker"], mfc=st["face"],
                mec=st["color"], mew=0.8, ms=3.8, lw=1.0, label=st["label"], zorder=4)
    ax.set_ylim(0, None)
    ax.set_ylabel("Process working set (MiB)")
    ax.legend(loc="lower right")
    panel(ax, "c")
    save(fig, "Fig4_index_efficiency")
    write_csv("Fig4ab_rank", ["sites", "k", "seed", "allsite_labels", "topk_labels", "label_reduction",
                              "allsite_cold_ms", "topk_cold_ms", "cold_ratio", "n_repeats"], rows)
    write_csv("Fig4c_memory", ["sites", "mode", "seed", "repeat", "current_ws_mib", "index_rows_bytes",
                               "retained_labels"], mem_rows)
    return {"reduction": red_summary, "ratio": ratio_summary, "memory": mem_summary}


# Figure 5 -----------------------------------------------------------------

def fig5(fe, hist, v1):
    lm = hist["life_medians"]
    fams = (("local_low", "Local, low"), ("local_high", "Local, high"), ("mixed", "Mixed"))
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.35), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1.0, 1.25, 1.25]})
    rows = []
    summary = {}
    ax = axes[0]
    for i, (fam, label) in enumerate(fams):
        vals = [lm[f"{b}-{fam}|index-rebuild"] / lm[f"{b}-{fam}|index-topk"] for b in BLOCKS]
        xs = i + np.linspace(-0.16, 0.16, 8)
        ax.scatter(xs, vals, s=9, marker="o", facecolor="#0072B2", edgecolor="white", lw=0.4, alpha=0.85, zorder=3)
        mv = statistics.median(vals)
        ax.plot([i - 0.26, i + 0.26], [mv, mv], color=INK, lw=1.2, zorder=4)
        summary[fam] = (mv, min(vals), max(vals))
        for b, v in zip(BLOCKS, vals):
            rows.append({"panel": "a", "workload": fam, "block": b, "sites": 3, "revisions": 100,
                         "topk_repair_s": lm[f"{b}-{fam}|index-topk"] / 1000,
                         "topk_rebuild_s": lm[f"{b}-{fam}|index-rebuild"] / 1000, "rebuild_over_repair": round(v, 4)})
    ax.set_xticks(range(3), [lab for _, lab in fams])
    ax.set_xlim(-0.55, 2.55)
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator([1, 2, 4, 8]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_yticklabels(["1", "2", "4", "8"])
    ax.set_ylim(0.8, 10)
    ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
    ax.set_ylabel("Rebuild / repair time (×)")
    ax.grid(axis="x", visible=False)
    panel(ax, "a")

    ax = axes[1]
    for i, (fam, label) in enumerate(fams):
        rep = [lm[f"{b}-{fam}|index-topk"] / 1000 for b in BLOCKS]
        reb = [lm[f"{b}-{fam}|index-rebuild"] / 1000 for b in BLOCKS]
        xr = i - 0.17 + np.linspace(-0.07, 0.07, 8)
        xb = i + 0.17 + np.linspace(-0.07, 0.07, 8)
        for a, b_, c, d in zip(xr, rep, xb, reb):
            ax.plot([a, c], [b_, d], color="#c9c9c9", lw=0.5, zorder=2)
        method_points(ax, xr, rep, "topk-repair", size=8, alpha=0.9)
        method_points(ax, xb, reb, "topk-rebuild", size=8, alpha=0.9)
    ax.set_xticks(range(3), [lab for _, lab in fams])
    ax.set_xlim(-0.55, 2.55)
    ax.set_yscale("log")
    ax.set_ylabel("Lifecycle time (s)")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="none", mfc=METHOD["topk-repair"]["face"], mec=METHOD["topk-repair"]["color"],
               ms=4, label="Top-k repair (DART-EV)"),
        Line2D([], [], marker="o", ls="none", mfc="white", mec=METHOD["topk-rebuild"]["color"], ms=4,
               label="Top-k rebuild"),
    ], loc="upper left")
    panel(ax, "b")

    ax = axes[2]
    sites_axis(ax, band_label=True)
    groups = block_medians(fe)
    mixed_med = []
    for s in INV:
        vals = []
        for b in BLOCKS:
            rb = statistics.median(r["lifecycle_ms"] for r in groups[(s, b, "topk-rebuild")])
            rp = statistics.median(r["lifecycle_ms"] for r in groups[(s, b, "topk-repair")])
            vals.append(rb / rp)
            rows.append({"panel": "c", "workload": "mixed_prefix", "block": b, "sites": s, "revisions": 20,
                         "topk_repair_s": rp / 1000, "topk_rebuild_s": rb / 1000, "rebuild_over_repair": round(rb / rp, 4)})
        ax.scatter([lx(s, -0.02 + o) for o in BLOCK_OFF], vals, s=7, marker="o", facecolor="#0072B2",
                   edgecolor="white", lw=0.35, alpha=0.8, zorder=3)
        mixed_med.append(statistics.median(vals))
        summary[("mixed20", s)] = (statistics.median(vals), min(vals), max(vals))
    ax.plot([lx(s, -0.02) for s in INV], mixed_med, color="#0072B2", lw=1.0, marker="o", ms=3.8, zorder=4,
            label="Mixed prefix, 8 blocks")
    core = [r for r in v1 if r.get("panel") == "core_inventory" and r.get("status") == "ok"]
    lh = []
    for s in INV:
        rb = statistics.median(r["lifecycle_ms"] for r in core if r["sites"] == s and r["method"] == "topk-rebuild")
        rp = statistics.median(r["lifecycle_ms"] for r in core if r["sites"] == s and r["method"] == "topk-repair")
        lh.append(rb / rp)
        summary[("localhigh20", s)] = rb / rp
        rows.append({"panel": "c", "workload": "local_high_prefix", "block": "val2-b00", "sites": s, "revisions": 20,
                     "topk_repair_s": rp / 1000, "topk_rebuild_s": rb / 1000, "rebuild_over_repair": round(rb / rp, 4)})
    ax.plot([lx(s, 0.02) for s in INV], lh, color="#1a1a1a", lw=1.0, ls="--", marker="D", mfc="white", mec="#1a1a1a",
            ms=3.6, zorder=4, label="Local-high prefix, B00 only")
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator([1, 2, 4, 8]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_yticklabels(["1", "2", "4", "8"])
    ax.set_ylim(0.8, 10)
    ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
    ax.set_ylabel("Rebuild / repair time (×)")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93))
    panel(ax, "c")
    save(fig, "Fig5_dynamic_repair")
    write_csv("Fig5_dynamic_repair", ["panel", "workload", "block", "sites", "revisions", "topk_repair_s",
                                      "topk_rebuild_s", "rebuild_over_repair"], rows)
    return summary


# Figure 6 -----------------------------------------------------------------

def fig6(fe):
    cache = [r for r in fe if r.get("panel") in {"cache_controlled", "cache_natural"} and r.get("status") == "ok"]
    methods = ("topk-repair", "cached-topk", "cached-demand")
    src = {"topk-repair": "index-topk", "cached-topk": "cached-topk", "cached-demand": "cached-demand"}
    off = {"topk-repair": -0.025, "cached-topk": 0.0, "cached-demand": 0.025}
    rows = []
    summary = {}

    def sel(trace, meth):
        return [r for r in cache if r.get("trace") == trace and r.get("method") == src[meth]]

    fig, axes = plt.subplots(2, 2, figsize=(W2, 4.3), constrained_layout=True)
    ax = axes[0, 0]
    rates = ("0.00", "0.25", "0.50", "0.75", "1.00")
    for meth in methods:
        meds = []
        for rate in rates:
            items = sel(f"cache:100:{rate}", meth)
            vals = [r["lifecycle_ms"] / 1000 for r in items]
            x = float(rate)
            method_points(ax, [x + off[meth] + d for d in (-0.008, 0.0, 0.008)][:len(vals)], vals, meth, size=6,
                          alpha=0.5)
            meds.append(statistics.median(vals))
            summary[("controlled", 100, rate, meth)] = statistics.median(vals)
        method_line(ax, [float(r) + off[meth] for r in rates], meds, meth)
    ax.set_xlim(-0.08, 1.08)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "0.25", "0.5", "0.75", "1"])
    ax.set_xlabel("Target cache hit rate")
    ax.set_ylabel("Lifecycle time (s)")
    ax.set_ylim(0, None)
    ax.legend(loc="upper right")
    panel(ax, "a")

    ax = axes[0, 1]
    lengths = (20, 50, 100, 200)
    for meth in methods:
        meds, colds = [], []
        for n in lengths:
            items = sel(f"cache:{n}:0.50", meth)
            vals = [r["lifecycle_ms"] / 1000 for r in items]
            method_points(ax, [lx(n, off[meth] * 0.6 + d) for d in (-0.008, 0.0, 0.008)][:len(vals)], vals, meth,
                          size=6, alpha=0.5)
            meds.append(statistics.median(vals))
            colds.append(statistics.median(r["cold_ms"] / 1000 for r in items))
            summary[("controlled", n, "0.50", meth)] = statistics.median(vals)
            summary[("cold", n, "0.50", meth)] = colds[-1]
        method_line(ax, [lx(n, off[meth] * 0.6) for n in lengths], meds, meth)
        st = METHOD[meth]
        ax.plot([lx(n, off[meth] * 0.6) for n in lengths], colds, color=st["color"], ls=":", lw=0.9, zorder=3)
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(lengths))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels([str(n) for n in lengths])
    ax.set_xlim(16, 250)
    ax.set_xlabel("Revisions (target hit rate 0.5)")
    ax.set_ylabel("Lifecycle time (s)")
    ax.set_ylim(0, None)
    ax.legend(handles=[Line2D([], [], color=INK, lw=1.0, label="Total"),
                       Line2D([], [], color=INK, lw=0.9, ls=":", label="Cold initialization")], loc="upper left")
    panel(ax, "b")

    ax = axes[1, 0]
    nat = (20, 50, 100)
    fam_ls = {"mixed": "-", "local_high": "--"}
    for fam in ("mixed", "local_high"):
        for meth in methods:
            meds = []
            for n in nat:
                items = sel(f"natural:{fam}:{n}", meth)
                vals = [r["lifecycle_ms"] / 1000 for r in items]
                method_points(ax, [lx(n, off[meth] * 0.6 + d) for d in (-0.008, 0.0, 0.008)][:len(vals)], vals, meth,
                              size=6, alpha=0.5)
                meds.append(statistics.median(vals))
                summary[("natural", fam, n, meth)] = statistics.median(vals)
            st = METHOD[meth]
            ax.plot([lx(n, off[meth] * 0.6) for n in nat], meds, color=st["color"], ls=fam_ls[fam], marker=st["marker"],
                    mfc=st["face"] if fam == "mixed" else "white", mec=st["color"], mew=0.8, ms=3.8, lw=1.0, zorder=4)
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(nat))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels([str(n) for n in nat])
    ax.set_xlim(16, 125)
    ax.set_yscale("log")
    ax.set_xlabel("Revisions (natural prefix)")
    ax.set_ylabel("Lifecycle time (s)")
    ax.legend(handles=[
        Line2D([], [], color=INK, lw=1.0, ls="-", marker="o", mfc=INK, ms=3.5, label="Mixed"),
        Line2D([], [], color=INK, lw=1.0, ls="--", marker="o", mfc="white", ms=3.5, label="Local-high"),
    ], loc="upper left")
    panel(ax, "c")

    ax = axes[1, 1]
    for n in lengths:
        rr = ("0.00", "0.50", "1.00") if n != 100 else rates
        for rate in rr:
            items = sel(f"cache:{n}:{rate}", "cached-topk")
            ach = med([r["achieved_hit_rate"] for r in items])
            ax.scatter(lx(n, -0.02), ach, s=14, marker="D", facecolor="white", edgecolor="#7a7a7a", lw=0.7, zorder=3)
            rows.append({"panel": "d", "workload": "controlled", "revisions": n, "target": rate, "achieved": ach})
    for fam in ("mixed", "local_high"):
        ach = []
        for n in nat:
            items = sel(f"natural:{fam}:{n}", "cached-topk")
            ach.append(med([r["achieved_hit_rate"] for r in items]))
            rows.append({"panel": "d", "workload": fam, "revisions": n, "target": "", "achieved": ach[-1]})
            summary[("hit", fam, n)] = ach[-1]
        ax.plot([lx(n, 0.02) for n in nat], ach, color=METHOD["cached-topk"]["color"], ls=fam_ls[fam], marker="D",
                mfc=METHOD["cached-topk"]["color"] if fam == "mixed" else "white",
                mec=METHOD["cached-topk"]["color"], mew=0.8, ms=3.8, lw=1.0, zorder=4)
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(lengths))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels([str(n) for n in lengths])
    ax.set_xlim(16, 250)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("Revisions")
    ax.set_ylabel("Achieved cache hit rate")
    ax.legend(handles=[
        Line2D([], [], marker="D", ls="none", mfc="white", mec="#7a7a7a", ms=4, label="Controlled"),
        Line2D([], [], color=METHOD["cached-topk"]["color"], ls="-", marker="D", mfc=METHOD["cached-topk"]["color"],
               ms=3.5, label="Mixed prefix"),
        Line2D([], [], color=METHOD["cached-topk"]["color"], ls="--", marker="D", mfc="white", ms=3.5,
               label="Local-high prefix"),
    ], loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=3, borderaxespad=0.2)
    panel(ax, "d")
    save(fig, "Fig6_cache")

    for r in cache:
        if r.get("panel") == "cache_natural" and r.get("trace", "").endswith(":200"):
            continue
        meth = {v: k for k, v in src.items()}.get(r["method"])
        rows.append({"panel": "abc", "workload": r["trace"], "revisions": r.get("revisions"),
                     "target": r.get("cache_target") or "", "method": meth, "repeat": r.get("repeat"),
                     "lifecycle_s": r["lifecycle_ms"] / 1000, "cold_s": r["cold_ms"] / 1000,
                     "post_cold_s": r["post_cold_ms"] / 1000, "identity_s": r["identity_ms"] / 1000,
                     "achieved": r.get("achieved_hit_rate")})
    write_csv("Fig6_cache", ["panel", "workload", "revisions", "target", "method", "repeat", "lifecycle_s", "cold_s",
                             "post_cold_s", "identity_s", "achieved"], rows)
    return summary


# Figure 7 -----------------------------------------------------------------

def fig7(acc):
    rows_ok = [r for r in acc["rows"] if r.get("status") == "ok"]
    prim = [r for r in rows_ok if r["seed"] == PRIMARY and r["horizon"] == 300]
    ranks = (1, 2, 3, 5, 10)
    cmap = plt.get_cmap("viridis")
    rank_color = {k: cmap(v) for k, v in zip(ranks, (0.0, 0.28, 0.52, 0.72, 0.88))}
    rank_marker = {1: "o", 2: "s", 3: "^", 5: "D", 10: "v"}
    fig, axes = plt.subplots(1, 3, figsize=(W2, 2.35), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1.0, 1.0, 1.05]})
    ax = axes[0]
    sites_axis(ax, band_label=False)
    out = []
    avail = {}
    identical = True
    for k in ranks:
        ys = []
        for s in INV:
            for cond in ("normal", "rush_hour"):
                items = [r for r in prim if r["sites"] == s and r["condition"] == cond]
                n_ok = sum(1 for r in items if r["ranks"][k - 1] is not None)
                avail[(k, s, cond)] = (n_ok, len(items))
                out.append({"panel": "a", "rank": k, "sites": s, "condition": cond, "finite": n_ok, "n": len(items)})
            identical &= avail[(k, s, "normal")] == avail[(k, s, "rush_hour")]
            n_ok, n = avail[(k, s, "normal")]
            ys.append(n_ok / n)
        ax.plot(INV, ys, color=rank_color[k], marker=rank_marker[k], ms=3.6, lw=1.0, label=f"k = {k}", zorder=4)
    if not identical:
        for k in ranks:
            ax.plot(INV, [avail[(k, s, "rush_hour")][0] / avail[(k, s, "rush_hour")][1] for s in INV],
                    color=rank_color[k], ls="--", lw=0.8, zorder=3)
    ax.set_ylim(-0.03, 1.03)
    ax.set_ylabel("Positions with k reachable sites")
    ax.legend(loc="lower right")
    panel(ax, "a")

    ax = axes[1]
    outage_k = (1, 2, 5, 10)
    mat = np.zeros((len(outage_k), len(INV)))
    counts = np.zeros_like(mat, dtype=int)
    for i, k in enumerate(outage_k):
        for j, s in enumerate(INV):
            items = [r for r in prim if r["sites"] == s and r["condition"] == "normal"]
            n_ok = sum(1 for r in items if r[f"outage_k{k}_f1_status"] == "ok")
            mat[i, j] = n_ok / len(items)
            counts[i, j] = n_ok
            out.append({"panel": "b", "rank": k, "sites": s, "condition": "normal", "finite": n_ok, "n": len(items)})
    im = ax.imshow(mat, cmap="cividis", vmin=0, vmax=1, aspect="auto")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, str(counts[i, j]), ha="center", va="center", fontsize=6,
                    color="white" if mat[i, j] < 0.55 else INK)
    ax.set_xticks(range(len(INV)), [str(s) for s in INV])
    ax.set_yticks(range(len(outage_k)), [f"k = {k}" for k in outage_k])
    ax.set_xlabel("Charging sites")
    ax.grid(False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(True)
    cb = fig.colorbar(im, ax=ax, fraction=0.06, pad=0.03)
    cb.set_label("Share recoverable after one outage", fontsize=6.2)
    cb.ax.tick_params(labelsize=6)
    cb.outline.set_linewidth(0.5)
    ax.axvline(0.5, color="white", lw=1.2)
    panel(ax, "b")

    ax = axes[2]
    sites_axis(ax, band_label=False)
    fb = {}
    for cond, face, offd in (("normal", "#0072B2", -0.03), ("rush_hour", "white", 0.03)):
        meds = []
        xs_med = []
        for s in INV:
            vals = [r["fallback_r2_minus_r1"] / TICKS_PER_WH for r in prim
                    if r["sites"] == s and r["condition"] == cond and r["fallback_r2_minus_r1"] is not None]
            fb[(s, cond)] = vals
            if vals:
                offs = np.linspace(-0.018, 0.018, len(vals)) if len(vals) > 1 else [0.0]
                ax.scatter([lx(s, offd + o) for o in offs], vals, s=5, marker="o", facecolor=face, edgecolor="#0072B2",
                           lw=0.45, alpha=0.55, zorder=3)
                meds.append(statistics.median(vals))
                xs_med.append(lx(s, offd))
            for v in vals:
                out.append({"panel": "c", "rank": 2, "sites": s, "condition": cond, "fallback_wh": v})
        ax.plot(xs_med, meds, color="#0072B2", ls="-" if cond == "normal" else "--", marker="o", mfc=face,
                mec="#0072B2", mew=0.8, ms=3.8, lw=1.0, zorder=4, label="Normal" if cond == "normal" else "Rush hour")
    ax.set_ylim(0, None)
    ax.set_ylabel("Extra charge for second site (Wh)")
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, borderaxespad=0.2)
    panel(ax, "c")
    save(fig, "Fig7_accessibility")
    write_csv("Fig7_accessibility", ["panel", "rank", "sites", "condition", "finite", "n", "fallback_wh"], out)
    return {"avail": avail, "identical": identical, "outage": counts, "fallback": fb}


# Figure 8 -----------------------------------------------------------------

def horizon_cells(fe, v2):
    cells = []

    def add(study, horizon, sites, n_origins, items):
        by = defaultdict(list)
        for r in items:
            by[r["method"]].append(r)
        cells.append({"study": study, "horizon": horizon, "sites": sites, "n_origins": n_origins, "by": by})

    rank = [r for r in fe if r.get("panel") == "rank" and r.get("status") == "ok" and r.get("k") == 2
            and r.get("placement_seed") == PRIMARY]
    for s in (25, 50, 100):
        add("final_eval rank panel", 300, s, 4, [r for r in rank if r["sites"] == s])
    hz2 = [r for r in v2 if r.get("panel") == "horizon" and r.get("status") == "ok" and r.get("horizon") == 600]
    for s in (50, 100):
        add("scale_v2 horizon panel", 600, s, 4, [r for r in hz2 if r["sites"] == s])
    hz = [r for r in fe if r.get("panel") == "horizon" and r.get("status") == "ok"]
    for h, s, o in ((900, 3, 4), (900, 25, 4), (900, 50, 1), (900, 100, 1), (1800, 3, 4), (1800, 25, 1)):
        add("final_eval horizon panel", h, s, o, [r for r in hz if r["horizon"] == h and r["sites"] == s
                                                  and r["n_origins"] == o])
    return cells


def fig8(fe, v2):
    cells = horizon_cells(fe, v2)
    xs, x = [], 0.0
    prev = None
    for c in cells:
        if prev is not None and c["horizon"] != prev:
            x += 0.6
        xs.append(x)
        x += 1.0
        prev = c["horizon"]
    ticklabels = [f"{c['sites']}{'†' if c['n_origins'] == 1 else ''}" for c in cells]
    fig, axes = plt.subplots(2, 2, figsize=(W2, 3.9), constrained_layout=True, sharex=True)
    rows = []
    summary = []
    for c, xc in zip(cells, xs):
        a = c["by"]["allsite-rebuild"]
        t = c["by"]["topk-rebuild"]
        ta = [r["lifecycle_ms"] / 1000 for r in a]
        tt = [r["lifecycle_ms"] / 1000 for r in t]
        ra = [r["peak_rss_mib"] / 1024 for r in a]
        rt = [r["peak_rss_mib"] / 1024 for r in t]
        states = a[0]["states"]
        arcs = a[0]["arcs"]
        reach = a[0].get("reachable_sites") or {}
        reach_med = med(list(reach.values())) if reach else None
        ratio = statistics.median(ta) / statistics.median(tt)
        summary.append({"cell": c, "ratio": ratio, "ta": statistics.median(ta), "tt": statistics.median(tt),
                        "states": states, "arcs": arcs, "rss_a": statistics.median(ra), "rss_t": statistics.median(rt),
                        "n": (len(ta), len(tt)), "reach": reach_med})
        for meth, times, rss, items in (("allsite-rebuild", ta, ra, a), ("topk-rebuild", tt, rt, t)):
            key = "allsite-rebuild" if meth == "allsite-rebuild" else "topk-rebuild"
            dx = -0.16 if meth == "allsite-rebuild" else 0.16
            offs = np.linspace(-0.05, 0.05, len(times)) if len(times) > 1 else [0.0]
            method_points(axes[0, 0], [xc + dx + o for o in offs], times, key, size=8, alpha=0.6)
            axes[0, 0].scatter(xc + dx, statistics.median(times), s=26, marker="_", color=METHOD[key]["color"],
                               lw=1.4, zorder=5)
            method_points(axes[1, 1], [xc + dx + o for o in offs], rss, key, size=8, alpha=0.6)
            axes[1, 1].scatter(xc + dx, statistics.median(rss), s=26, marker="_", color=METHOD[key]["color"],
                               lw=1.4, zorder=5)
            for r, tv, mv in zip(items, times, rss):
                rows.append({"study": c["study"], "horizon_s": c["horizon"], "sites": c["sites"],
                             "n_origins": c["n_origins"], "method": meth, "repeat": r.get("repeat"),
                             "cold_s": round(tv, 4), "peak_rss_gib": round(mv, 4), "states": r["states"],
                             "arcs": r["arcs"], "reachable_sites_median": reach_med})
        axes[0, 1].scatter(xc, ratio, s=22, marker="o", facecolor="#000000" if c["n_origins"] == 4 else "white",
                           edgecolor="#000000", lw=0.8, zorder=4)
        axes[1, 0].bar(xc - 0.17, states / 1e6, width=0.32, color="#9a9a9a", edgecolor="none", zorder=3)
        axes[1, 0].bar(xc + 0.17, arcs / 1e6, width=0.32, color="#d0d0d0", edgecolor="none", zorder=3)

    ax = axes[0, 0]
    ax.set_yscale("log")
    ax.set_ylabel("Cold query time (s)")
    ax.legend(handles=[
        Line2D([], [], marker="s", ls="none", mfc="white", mec=METHOD["allsite-rebuild"]["color"], ms=4,
               label=METHOD["allsite-rebuild"]["label"]),
        Line2D([], [], marker="o", ls="none", mfc="white", mec=METHOD["topk-rebuild"]["color"], ms=4,
               label=METHOD["topk-rebuild"]["label"]),
    ], loc="upper left")
    panel(ax, "a")
    ax = axes[0, 1]
    ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
    ax.set_ylim(0, max(s["ratio"] for s in summary) * 1.12)
    ax.set_ylabel("Speedup, full / top-k (×)")
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="none", mfc="#000000", mec="#000000", ms=4, label="4-origin batch"),
        Line2D([], [], marker="o", ls="none", mfc="white", mec="#000000", ms=4, label="1-origin batch"),
    ], loc="upper left")
    panel(ax, "b")
    ax = axes[1, 0]
    ax.set_ylabel("Expanded graph size (millions)")
    ax.legend(handles=[Patch(facecolor="#9a9a9a", label="States"), Patch(facecolor="#d0d0d0", label="Arcs")],
              loc="upper left")
    panel(ax, "c")
    ax = axes[1, 1]
    ax.set_ylim(0, None)
    ax.set_ylabel("Peak resident memory (GiB)")
    panel(ax, "d")
    groups = defaultdict(list)
    for c, xc in zip(cells, xs):
        groups[c["horizon"]].append(xc)
    for ax in axes.flat:
        ax.set_xticks(xs, ticklabels)
        ax.set_xlim(min(xs) - 0.6, max(xs) + 0.6)
        ax.grid(axis="x", visible=False)
        ax.tick_params(axis="x", labelbottom=True)
    for ax in axes[1, :]:
        for h, pos in groups.items():
            ax.text(np.mean(pos), -0.2, f"{h // 60} min", transform=ax.get_xaxis_transform(), ha="center", va="top",
                    fontsize=6.5, fontweight="bold")
    for ax in axes.flat:
        for h, pos in groups.items():
            if h != min(groups):
                ax.axvline(min(pos) - 0.8, color="#dddddd", lw=0.6, zorder=0)
    save(fig, "Fig8_temporal_scalability")
    write_csv("Fig8_temporal_scalability", ["study", "horizon_s", "sites", "n_origins", "method", "repeat", "cold_s",
                                            "peak_rss_gib", "states", "arcs", "reachable_sites_median"], rows)
    return summary


# Supplementary --------------------------------------------------------------

def figS1(fe):
    lifecycle = defaultdict(list)
    for r in fe:
        if r.get("panel") in {"blocks", "placements"} and r.get("status") == "ok":
            lifecycle[(r["block"], r["placement_seed"], r["sites"], r["method"])].append(r["lifecycle_ms"])
    m = {k: statistics.median(v) for k, v in lifecycle.items()}
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.35), constrained_layout=True)
    rows = []
    for ax, (num, den, ylabel) in zip(axes, (("allsite-rebuild", "topk-rebuild", "Full rebuild / top-k rebuild (×)"),
                                             ("allsite-rebuild", "topk-repair", "Full rebuild / DART-EV (×)"))):
        sites_axis(ax, band_label=ax is axes[0])
        for seed in SEEDS:
            color, marker = SEED_STYLE[seed]
            ys = [m[("val2-b00", seed, s, num)] / m[("val2-b00", seed, s, den)] for s in INV]
            ax.plot(INV, ys, color=color, marker=marker, ms=3.6, lw=1.0, label=f"B00, seed …{str(seed)[-2:]}", zorder=4)
            for s, y in zip(INV, ys):
                rows.append({"ratio": f"{num}/{den}", "block": "val2-b00", "seed": seed, "sites": s, "value": round(y, 4)})
            b4 = [s for s in (25, 100) if ("val2-b04", seed, s, num) in m]
            ys4 = [m[("val2-b04", seed, s, num)] / m[("val2-b04", seed, s, den)] for s in b4]
            ax.scatter([lx(s, 0.03) for s in b4], ys4, s=16, marker=marker, facecolor="white", edgecolor=color,
                       lw=0.8, zorder=5)
            for s, y in zip(b4, ys4):
                rows.append({"ratio": f"{num}/{den}", "block": "val2-b04", "seed": seed, "sites": s, "value": round(y, 4)})
        ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
        ax.set_ylim(0.8, 2.0)
        ax.set_ylabel(ylabel)
    axes[0].legend(handles=[Line2D([], [], color=SEED_STYLE[s][0], marker=SEED_STYLE[s][1], ms=3.6, lw=1.0,
                                   label=f"B00, seed {s}") for s in SEEDS]
                   + [Line2D([], [], marker="o", ls="none", mfc="white", mec="#555555", ms=4, label="B04, same seeds")],
                   loc="upper left", bbox_to_anchor=(0.0, 0.93))
    panel(axes[0], "a")
    panel(axes[1], "b")
    save(fig, "FigS1_placement_seeds")
    write_csv("FigS1_placement_seeds", ["ratio", "block", "seed", "sites", "value"], rows)


def figS2(fe, info):
    groups = block_medians(fe)
    m = {k: statistics.median(r["lifecycle_ms"] for r in v) for k, v in groups.items()}
    road = info["block_road"]
    names = info["road_names"]
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.6), constrained_layout=True)
    rows = []
    norm = TwoSlopeNorm(vmin=0.8, vcenter=1.0, vmax=1.8)
    for ax, (num, den, label) in zip(axes, (("allsite-rebuild", "topk-rebuild", "Full rebuild / top-k rebuild"),
                                            ("topk-rebuild", "topk-repair", "Top-k rebuild / top-k repair"))):
        mat = np.array([[m[(s, b, num)] / m[(s, b, den)] for s in INV] for b in BLOCKS])
        im = ax.imshow(mat, cmap="PuOr_r", norm=norm, aspect="auto")
        for i in range(mat.shape[0]):
            for j in range(mat.shape[1]):
                ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=5.6,
                        color="white" if mat[i, j] > 1.55 or mat[i, j] < 0.86 else INK)
                rows.append({"ratio": label, "block": BLOCKS[i], "road": names[road[BLOCKS[i]]], "sites": INV[j],
                             "value": round(mat[i, j], 4)})
        ax.set_xticks(range(len(INV)), [str(s) for s in INV])
        ax.set_yticks(range(len(BLOCKS)), [f"B0{i} · {names[road[b]]}" for i, b in enumerate(BLOCKS)])
        ax.set_xlabel("Charging sites")
        ax.grid(False)
        for side in ("top", "right"):
            ax.spines[side].set_visible(True)
        cb = fig.colorbar(im, ax=ax, fraction=0.05, pad=0.02)
        cb.set_label(f"{label} (×)", fontsize=6.2)
        cb.ax.tick_params(labelsize=6)
        cb.outline.set_linewidth(0.5)
    panel(axes[0], "a", dx=-38)
    panel(axes[1], "b", dx=-38)
    save(fig, "FigS2_block_ratios")
    write_csv("FigS2_block_ratios", ["ratio", "block", "road", "sites", "value"], rows)


def figS3(acc):
    rows_ok = [r for r in acc["rows"] if r.get("status") == "ok" and r["block"] == "val2-b00" and r["condition"] == "normal"]
    ranks = (1, 2, 5, 10)
    cmap = plt.get_cmap("viridis")
    rank_color = {k: cmap(v) for k, v in zip(ranks, (0.0, 0.28, 0.72, 0.88))}
    rank_marker = {1: "o", 2: "s", 5: "D", 10: "v"}
    sites = (3, 25, 100)
    fig, axes = plt.subplots(1, 2, figsize=(W15, 2.3), constrained_layout=True)
    out = []
    ax = axes[0]
    for k in ranks:
        for h, ls, face in ((300, "--", "white"), (600, "-", None)):
            ys = []
            for s in sites:
                items = [r for r in rows_ok if r["sites"] == s and r["horizon"] == h]
                n_ok = sum(1 for r in items if r["ranks"][k - 1] is not None)
                ys.append(n_ok / len(items))
                out.append({"panel": "a", "rank": k, "sites": s, "horizon_s": h, "finite": n_ok, "n": len(items)})
            ax.plot(range(len(sites)), ys, color=rank_color[k], ls=ls, marker=rank_marker[k],
                    mfc=face or rank_color[k], mec=rank_color[k], ms=3.6, lw=1.0, zorder=4)
    ax.set_xticks(range(len(sites)), [str(s) for s in sites])
    ax.set_xlim(-0.3, len(sites) - 0.7)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Origins with k reachable sites")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Line2D([], [], color=rank_color[k], marker=rank_marker[k], ms=3.6, lw=1.0, label=f"k = {k}")
                       for k in ranks]
              + [Line2D([], [], color=INK, ls="--", lw=1.0, label="5 min"),
                 Line2D([], [], color=INK, ls="-", lw=1.0, label="10 min")], loc="lower right", ncol=2)
    panel(ax, "a")
    ax = axes[1]
    for j, s in enumerate(sites):
        for h, dx, face in ((300, -0.12, "white"), (600, 0.12, "#0072B2")):
            vals = [r["fallback_r2_minus_r1"] / TICKS_PER_WH for r in rows_ok
                    if r["sites"] == s and r["horizon"] == h and r["fallback_r2_minus_r1"] is not None]
            if not vals:
                continue
            offs = np.linspace(-0.04, 0.04, len(vals)) if len(vals) > 1 else [0.0]
            ax.scatter([j + dx + o for o in offs], vals, s=9, marker="o", facecolor=face, edgecolor="#0072B2", lw=0.6,
                       alpha=0.8, zorder=3)
            for v in vals:
                out.append({"panel": "b", "rank": 2, "sites": s, "horizon_s": h, "fallback_wh": v})
    ax.set_xticks(range(len(sites)), [str(s) for s in sites])
    ax.set_xlim(-0.5, len(sites) - 0.5)
    ax.set_ylim(0, None)
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("Extra charge for second site (Wh)")
    ax.grid(axis="x", visible=False)
    ax.legend(handles=[Line2D([], [], marker="o", ls="none", mfc="white", mec="#0072B2", ms=4, label="5 min"),
                       Line2D([], [], marker="o", ls="none", mfc="#0072B2", mec="#0072B2", ms=4, label="10 min")],
              loc="upper right")
    panel(ax, "b")
    save(fig, "FigS3_deadline_accessibility")
    write_csv("FigS3_deadline_accessibility", ["panel", "rank", "sites", "horizon_s", "finite", "n", "fallback_wh"], out)


# Exactness table --------------------------------------------------------------

def exactness_table(fe, acc):
    corr = [r for r in fe if r.get("panel") == "correctness"]
    methods = [r for r in fe if r.get("agree_with_allsite") is not None]
    v2 = json.loads(V2_SUMMARY.read_text(encoding="utf-8")) if V2_SUMMARY.is_file() else {}
    phases = sum(r.get("checked_origin_phases") or 0 for r in corr)
    corr_mm = sum(len(r.get("mismatches") or []) for r in corr)
    blocks_jobs = [r for r in corr if r.get("horizon") == 300]
    horizon_jobs = [r for r in corr if (r.get("horizon") or 300) > 300]
    rows = [
        {"check": "Incremental graph = fresh reconstruction", "reference": "Fresh expansion of the current field",
         "scope": f"{len(blocks_jobs)} traces (8 blocks × 3/25 sites; 2 extra seeds), cold + 5 mixed revisions; "
                  f"{len(horizon_jobs)} cold 15/30-min cells",
         "units": phases, "unit_name": "origin-phases", "mismatches": corr_mm},
        {"check": "Top-k ranks = full per-site ranks", "reference": "Sparse all-site DP",
         "scope": "Same phases as above", "units": phases, "unit_name": "origin-phases", "mismatches": corr_mm},
        {"check": "Forward certificate of ranks and site IDs", "reference": "Independent forward oracle",
         "scope": "Same phases as above", "units": phases, "unit_name": "origin-phases", "mismatches": corr_mm},
        {"check": "Final answers of every timed job", "reference": "Fresh all-site rebuild of the last field",
         "scope": "Lifecycle, rank, cache and horizon jobs",
         "units": len(methods), "unit_name": "jobs", "mismatches": sum(1 for r in methods if r["agree_with_allsite"] is False)},
        {"check": "Accessibility ranks (k ≤ 10)", "reference": "Full all-site rows + forward certificate",
         "scope": f"{acc['n_configs']} configurations, 8 blocks, 3 seeds, 300/600 s",
         "units": acc["n_rows"], "unit_name": "origin rows", "mismatches": len(acc["mismatches"])},
    ]
    write_csv("Table_exactness", ["check", "reference", "scope", "units", "unit_name", "mismatches"], rows)
    md = ["| Check | Reference | Scope | Checked | Mismatches |", "| --- | --- | --- | ---: | ---: |"]
    for r in rows:
        md.append(f"| {r['check']} | {r['reference']} | {r['scope']} | {r['units']:,} {r['unit_name']} | {r['mismatches']} |")
    (OUT / "Table_exactness.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    tex = [
        r"\begin{table}[t]", r"\centering", r"\small",
        r"\caption{Exactness checks on the final evaluation configurations. No check found a mismatch.}",
        r"\label{tab:exactness}", r"\begin{tabular}{p{4.2cm}p{3.6cm}p{5.0cm}rr}", r"\toprule",
        r"Check & Reference & Scope & Checked & Mismatches \\", r"\midrule",
    ]
    for r in rows:
        scope = r["scope"].replace("×", r"$\times$").replace("&", r"\&")
        check = r["check"].replace("≤", r"$\le$")
        tex.append(f"{check} & {r['reference']} & {scope} & {r['units']:,} {r['unit_name']} & {r['mismatches']} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (OUT / "Table_exactness.tex").write_text("\n".join(tex) + "\n", encoding="utf-8", newline="\n")
    return {"phases": phases, "jobs": len(methods), "acc_rows": acc["n_rows"], "corr_jobs": len(corr), "v2": bool(v2)}


def main():
    raise SystemExit(
        "The superseded figure gallery is retired. "
        "Rebuild the manuscript catalog with python -m dart_ev.flagship.manuscript_gallery."
    )
    style()
    fe, acc, hist, v1, v2 = load()
    if acc.get("status") != "ok" or acc.get("mismatches"):
        raise SystemExit("corrected accessibility analysis is not clean")
    info = fig1(fe)
    toy = fig2()
    s3 = fig3(fe)
    s4 = fig4(fe)
    s5 = fig5(fe, hist, v1)
    s6 = fig6(fe)
    s7 = fig7(acc)
    s8 = fig8(fe, v2)
    figS1(fe)
    figS2(fe, info)
    figS3(acc)
    ex = exactness_table(fe, acc)
    return {"info": info, "toy": toy, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7, "s8": s8, "ex": ex}


if __name__ == "__main__":
    out = main()
    print(json.dumps({"toy": out["toy"], "exactness": out["ex"], "accessibility_identical_rush": out["s7"]["identical"]},
                     indent=2, default=str))
