"""Journal-style figures generated from the compact numerical evidence."""

from statistics import median

import matplotlib

matplotlib.use("Agg")
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter

from .publication import group

BLUE, ORANGE, GREEN, GRAY = "#136591", "#b35127", "#23745b", "#596779"
PATCH_NAMES = ["No-op", "Local 0.1%", "Closure", "Reopen", "Random 1%", "Random 5%",
               "Random 20%", "Global", "Restore"]


def save(output, name, figure):
    folder = output / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    figure.savefig(folder / (name + ".png"), dpi=300, facecolor="white")
    figure.savefig(folder / (name + ".pdf"), metadata={"CreationDate": None, "ModDate": None})
    plt.close(figure)


def schematic(output):
    fig, ax = plt.subplots(figsize=(7.1, 2.45), layout="constrained")
    ax.set(xlim=(0, 10), ylim=(0, 3))
    ax.axis("off")
    boxes = [(1.25, 2.02, "Predecessor\ntop-k row"), (5.0, 2.02, "Modified source\nrecompute all outgoing arcs"),
             (8.75, 2.02, "Successor rows\nand terminal options")]
    for x, y, label in boxes:
        ax.text(x, y, label, ha="center", va="center", size=10, color="white" if x == 5.0 else "#172532",
                bbox={"boxstyle": "round,pad=.57", "fc": BLUE if x == 5.0 else "#e4eff3", "ec": BLUE, "lw": 1})
    ax.annotate("", xy=(2.3, 2.02), xytext=(3.45, 2.02), arrowprops={"arrowstyle": "->", "color": ORANGE, "lw": 2})
    ax.annotate("", xy=(6.55, 2.02), xytext=(7.55, 2.02), arrowprops={"arrowstyle": "->", "color": BLUE, "lw": 2})
    ax.text(2.88, 1.47, "enqueue on\nsignature change", ha="center", va="top", color=ORANGE, size=8)
    ax.text(7.03, 1.47, "invert signed\nbattery steps", ha="center", va="top", color=BLUE, size=8)
    ax.annotate("increasing grid time", xy=(9.5, .44), xytext=(.4, .44), va="center",
                arrowprops={"arrowstyle": "->", "color": GRAY}, color=GRAY)
    ax.set_title("Backward feasibility and incremental repair", loc="left", pad=5, weight="bold")
    save(output, "F01_algorithm", fig)


def speed(output, bench):
    fig, (ratios, latency) = plt.subplots(1, 2, figsize=(10.4, 4.5), layout="constrained")
    phases = bench["phases"]
    for number, row in enumerate(phases):
        value = row["paired_e2e_ratio"]
        ratios.errorbar(value, number, xerr=[[value - row["lower_95"]], [row["upper_95"] - value]],
                        fmt="o", markersize=5, color=BLUE, capsize=2)
    ratios.axvline(1, color=GRAY, lw=1, ls="--")
    ratios.set(xscale="log", xlabel="FULL-K / DART-EV end-to-end latency",
               yticks=range(len(phases)), yticklabels=PATCH_NAMES)
    ratios.set_xticks([.8, 1, 2, 3, 4, 5])
    ratios.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
    ratios.xaxis.set_minor_formatter(NullFormatter())
    ratios.invert_yaxis()
    ratios.set_title("(a) Matched ratio and clustered interval", loc="left")
    for key, name, color, offset in (("dart", "DART-EV", BLUE, -.1), ("full", "FULL-K", ORANGE, .1)):
        latency.scatter([r[f"{key}_median_ms"] for r in phases],
                        [i + offset for i in range(len(phases))], label=name, color=color, s=22)
        for i, row in enumerate(phases):
            latency.plot([row[f"{key}_median_ms"], row[f"{key}_p90_ms"]], [i + offset] * 2, color=color)
    latency.set(xscale="log", xlabel="Latency (ms), median to p90",
                yticks=range(len(phases)), yticklabels=PATCH_NAMES)
    latency.invert_yaxis()
    latency.legend(loc="upper right", frameon=False)
    latency.set_title("(b) Absolute elapsed time", loc="left")
    save(output, "F02_update_latency", fig)


def scaling(output, bench):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), layout="constrained")
    index = group(bench["builds"], lambda r: (r["case"], r["method"]))
    panels = [
        (["grid-k2", "grid-k4", "grid-k8"], "Retained sites k", "k", "(a) Vary k, 25 sites"),
        (["grid-sites10", "grid-k4", "grid-sites50"], "Available sites", "sites", "(b) Vary S, k = 4"),
    ]
    for ax, (names, label, key, title) in zip(axes, panels, strict=True):
        for method, color in (("FULL-K", BLUE), ("FULL-S", ORANGE), ("DART-EV", GREEN), ("REPAIR-S", GRAY)):
            rows = [index[name, method] for name in names]
            points = [(r[0][key], median([p["peak_bytes"] for p in r]) / 2**20) for r in rows if r]
            if points:
                ax.plot(*zip(*points), "o-", color=color, ms=4, label=method)
        ax.set(xlabel=label, ylabel="Peak process working set (MiB)")
        ax.set_title(title, loc="left")
    axes[1].legend(frameon=False, title="Solver", fontsize=8)
    save(output, "F03_memory_scalability", fig)


def affected(output, bench):
    fig, ax = plt.subplots(figsize=(8.2, 3.4), layout="constrained")
    sources = group(bench["pairs"], lambda row: row["phase"])
    phase_names = [row["phase"] for row in bench["phases"]]
    for key, color, offset, label in (
        ("recomputed", BLUE, -.17, "States recomputed"),
        ("changed_signatures", ORANGE, .17, "Signatures changed"),
    ):
        values = [100 * median([r[key] / r["states"] for r in sources[phase]]) for phase in phase_names]
        ax.bar([i + offset for i in range(len(values))], values, width=.31, color=color, label=label)
    ax.set(xticks=range(len(phase_names)), xticklabels=PATCH_NAMES, ylabel="Median share of time states (%)")
    ax.tick_params(axis="x", rotation=27)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("States recomputed and signatures changed", loc="left")
    save(output, "F04_repair_propagation", fig)


def maps(output, app, geometry):
    fig, axes = plt.subplots(2, 2, figsize=(9.0, 7.1), layout="constrained", sharex=True, sharey=True)
    draw = sorted({row["draw"] for row in app["maps"]})[0]
    rows = sorted({r["issue_s"] for r in app["maps"]})
    all_values = [r[key] / 268 for r in app["maps"] for key in ("k1_wh", "k2_wh") if r[key] is not None]
    normalization = Normalize(vmin=min(all_values), vmax=max(all_values))
    shapes = [[[x / 1000, y / 1000] for x, y in path] for path in geometry["roads"].values()]
    for panel, (ax, (issue, rank)) in enumerate(zip(axes.ravel(), [(s, k) for s in rows for k in (1, 2)], strict=True)):
        ax.add_collection(LineCollection(shapes, colors="#b6c4ce", linewidths=.38))
        for n, station in enumerate(geometry["sites"]):
            x, y = geometry["roads"][station["edge"]][-1]
            ax.scatter(x / 1000, y / 1000, marker="^", s=35, color="#172532", zorder=3,
                       label="Site proxy" if n == 0 and panel == 3 else None)
        for row in (r for r in app["maps"] if r["draw"] == draw and r["arm"] == "U2" and r["issue_s"] == issue):
            x, y = (v / 1000 for v in row["xy"])
            value = row[f"k{rank}_wh"]
            if value is None:
                ax.scatter(x, y, marker="x", s=35, color=GRAY, zorder=4)
            else:
                ax.scatter(x, y, c=[value / 268], cmap="viridis", norm=normalization,
                           s=50, edgecolor="white", linewidth=.5, zorder=4)
        ax.autoscale()
        ax.set(aspect="equal", title=f"({chr(97 + panel)}) Issue {issue:,} s, k = {rank}",
               xlabel="Easting (km)", ylabel="Northing (km)")
        ax.label_outer()
        if panel == 3:
            ax.scatter([], [], marker="x", s=35, color=GRAY, label="No modeled route")
            ax.legend(frameon=False, loc="lower right", fontsize=8)
    fig.colorbar(matplotlib.cm.ScalarMappable(norm=normalization, cmap="viridis"), ax=list(axes.ravel()),
                 label="Forecast critical SOC (%)", shrink=.77)
    fig.suptitle("Casablanca access during the speed restriction and after recovery", weight="bold")
    save(output, "F05_casablanca_access", fig)


def validation(output, app):
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.8), layout="constrained")
    data = [row for row in app["outcomes"] if row["status"] == "valid"]
    for ax, xkey, ykey, unit, title in (
        (axes[0], "predicted_arrival_s", "actual_arrival_s", "Elapsed time from issue (s)", "(a) Arrival"),
        (axes[1], "predicted_margin_wh", "actual_margin_wh", "Minimum reserve margin (Wh)", "(b) Battery reserve"),
    ):
        diagonal = []
        for arm, name, color, dot in (("R", "Recurring", BLUE, "o"), ("U2", "Restriction/recovery", ORANGE, "s")):
            selected = [row for row in data if row["arm"] == arm]
            xs = [row[xkey] - (row["issue_s"] if xkey.endswith("_s") else 0) for row in selected]
            ys = [row[ykey] - (row["issue_s"] if ykey.endswith("_s") else 0) for row in selected]
            diagonal += xs + ys
            ax.scatter(xs, ys, color=color, marker=dot, edgecolor="white", linewidth=.4, s=34, label=name, alpha=.85)
        if diagonal and not xkey.endswith("_wh"):
            ax.plot([min(diagonal), max(diagonal)], [min(diagonal), max(diagonal)], color=GRAY, ls="--", lw=1)
        if xkey.endswith("_wh"):
            ax.axhline(0, lw=.65, color="#89939b")
            ax.axvline(0, lw=.65, color="#89939b")
            xs = [row[xkey] for row in data]
            if xs:
                bounds = min(xs) - 5, max(xs) + 5
                ax.set_xlim(*bounds)
                ax.plot(bounds, bounds, color=GRAY, ls="--", lw=1)
        label = unit[:1].lower() + unit[1:]
        ax.set(xlabel=f"Forecast {label}", ylabel=f"SUMO {label}")
        ax.set_title(title, loc="left")
    axes[0].legend(frameon=False, fontsize=8)
    save(output, "F06_forecast_validation", fig)


def figures(output, exact, bench, app, geometry):
    plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titlepad": 9,
                         "axes.labelcolor": "#172532", "axes.edgecolor": "#647281"})
    schematic(output)
    speed(output, bench)
    scaling(output, bench)
    affected(output, bench)
    maps(output, app, geometry)
    validation(output, app)
