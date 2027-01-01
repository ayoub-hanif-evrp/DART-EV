"""Publication figures for the review-2 common-energy and timing results."""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "review2"

COLORS = {
    "normal": "#0072B2",
    "rush": "#D55E00",
    "combined": "#009E73",
    "index-rebuild": "#0072B2",
    "demand-maintained": "#D55E00",
    "selective-demand": "#009E73",
}
RIVAL_MARKERS = {
    "index-rebuild": "o",
    "demand-maintained": "s",
    "selective-demand": "D",
}
RIVAL_LABELS = {
    "index-rebuild": "Rebuild",
    "demand-maintained": "Maintained demand",
    "selective-demand": "Selective demand",
}
BLOCK_MARKERS = {"rx-b00": "o", "rx-b01": "s", "rx-b02": "D", "rx-b03": "^"}
BLOCK_DX = {"rx-b00": -0.045, "rx-b01": -0.015, "rx-b02": 0.015, "rx-b03": 0.045}
RIVAL_DX = {"index-rebuild": -0.16, "demand-maintained": 0.0, "selective-demand": 0.16}


def _read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _style():
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "axes.labelsize": 9,
        "axes.titlesize": 9.5,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 7.2,
        "axes.linewidth": 0.7,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.04,
    })


def _panel_label(ax, letter):
    ax.text(-0.14, 1.08, letter, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")


def summary_median(values):
    """Median of the four block ratios. Even counts average the two middle values."""
    return statistics.median(values)


def figv2_summary_points(ratios=None):
    if ratios is None:
        ratios = _read_csv(OUT / "tables" / "timing3_ratios.csv")
    points = []
    for queries in (4, 8):
        for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
            for step in (1, 2, 5):
                rows = [row for row in ratios
                        if int(row["step_s"]) == step and int(row["n_queried"]) == queries and row["rival"] == rival]
                values = [float(row["ratio"]) for row in rows]
                points.append({
                    "step_s": step,
                    "n_queried": queries,
                    "rival": rival,
                    "median_ratio": summary_median(values),
                    "n_blocks": len(values),
                })
    return points


def _load_jsonl(path: Path):
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def timing_summary_from_rows(panel):
    rows = [row for row in _load_jsonl(OUT / panel / "rows.jsonl") if row.get("status") == "ok"]
    summary = []
    for step in (1, 2, 5):
        for queries in (4, 8):
            for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
                ratios = []
                wins = 0
                for block in ("rx-b00", "rx-b01", "rx-b02", "rx-b03"):
                    repair = statistics.median([
                        row["lifecycle_ms"] / 1000.0 for row in rows
                        if row["block_id"] == block and row["step_s"] == step
                        and row["n_queried"] == queries and row["method"] == "index-topk"
                    ])
                    rival_s = statistics.median([
                        row["lifecycle_ms"] / 1000.0 for row in rows
                        if row["block_id"] == block and row["step_s"] == step
                        and row["n_queried"] == queries and row["method"] == rival
                    ])
                    ratio = rival_s / repair
                    ratios.append(ratio)
                    wins += int(repair < rival_s)
                summary.append({
                    "step_s": step,
                    "n_queried": queries,
                    "rival": rival,
                    "median_ratio": summary_median(ratios),
                    "min_ratio": min(ratios),
                    "max_ratio": max(ratios),
                    "repair_wins": wins,
                })
    return summary


RIVAL_FROM_LABEL = {
    "rebuild": "index-rebuild",
    "maintained demand": "demand-maintained",
    "selective demand": "selective-demand",
}


def parse_handoff_ratio_tables(text=None):
    if text is None:
        text = (OUT / "WRITING_AGENT_HANDOFF.md").read_text(encoding="utf-8")
    tables = []
    current = None
    for line in text.splitlines():
        if line.startswith("| Step | Queries | Rival |"):
            current = []
            tables.append(current)
            continue
        if current is None:
            continue
        if not line.startswith("|"):
            current = None
            continue
        if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 6 or not cells[0].endswith("s"):
            continue
        low, high = cells[4].replace("–", "-").split("-")
        current.append({
            "step_s": int(cells[0].split()[0]),
            "n_queried": int(cells[1]),
            "rival": RIVAL_FROM_LABEL[cells[2]],
            "median_ratio": float(cells[3]),
            "min_ratio": float(low),
            "max_ratio": float(high),
            "repair_wins": int(cells[5].split("/")[0]),
        })
    return tables


def verify_reported_ratios():
    tables = parse_handoff_ratio_tables()
    if len(tables) != 2:
        raise SystemExit(f"expected two handoff ratio tables, found {len(tables)}")
    mismatches = []
    for panel, reported in (("timing3", tables[0]), ("timing25", tables[1])):
        computed = {(row["step_s"], row["n_queried"], row["rival"]): row for row in timing_summary_from_rows(panel)}
        if len(reported) != 18:
            mismatches.append({"panel": panel, "kind": "row_count", "n": len(reported)})
        for row in reported:
            key = (row["step_s"], row["n_queried"], row["rival"])
            raw = computed[key]
            rounded = {
                "median_ratio": round(raw["median_ratio"], 3),
                "min_ratio": round(raw["min_ratio"], 3),
                "max_ratio": round(raw["max_ratio"], 3),
                "repair_wins": raw["repair_wins"],
            }
            for field in ("median_ratio", "min_ratio", "max_ratio", "repair_wins"):
                if row[field] != rounded[field]:
                    mismatches.append({
                        "panel": panel,
                        "cell": key,
                        "field": field,
                        "reported": row[field],
                        "computed": rounded[field],
                        "raw": raw[field] if field != "repair_wins" else raw[field],
                    })
    source = {
        (int(row["step_s"]), int(row["n_queried"]), row["rival"]): float(row["median_ratio"])
        for row in _read_csv(OUT / "figures" / "FigV2_timing_ratios_source.csv")
    }
    for point in figv2_summary_points():
        key = (point["step_s"], point["n_queried"], point["rival"])
        if abs(point["median_ratio"] - source[key]) > 1e-12:
            mismatches.append({
                "panel": "figv2",
                "cell": key,
                "field": "median_ratio",
                "reported": point["median_ratio"],
                "computed": source[key],
            })
    payload = {"status": "ok" if not mismatches else "mismatch", "n_mismatches": len(mismatches), "mismatches": mismatches}
    print(json.dumps(payload, indent=2))
    if mismatches:
        raise SystemExit(1)
    return payload


def make_figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    _style()
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    margins = _read_csv(OUT / "figures" / "FigV1_pair_margins_source.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.25))
    xs = [int(row["margin_wh"]) for row in margins]
    axes[0].plot(xs, [int(row["normal_both"]) / int(row["normal_n"]) for row in margins],
                 marker="o", color=COLORS["normal"], label="Normal, 22 pairs")
    axes[0].plot(xs, [int(row["rush_both"]) / int(row["rush_n"]) for row in margins],
                 marker="s", color=COLORS["rush"], label="Rush hour, 21 pairs")
    axes[0].plot(xs, [int(row["combined_both"]) / int(row["combined_n"]) for row in margins],
                 marker="D", color=COLORS["combined"], label="Combined, 43 pairs")
    axes[0].scatter([50], [32 / 43], marker="*", s=90, color="#333333", zorder=4,
                    label="Direct +50 Wh, 32/43")
    axes[0].set_xlabel("Added charge above $R_{(2)}$ (Wh)")
    axes[0].set_ylabel("Both alternatives feasible")
    axes[0].set_xticks(xs)
    axes[0].set_ylim(-0.02, 1.08)
    axes[0].legend(frameon=False, loc="lower right")
    axes[0].set_title("Estimate-derived pair success")
    _panel_label(axes[0], "a")

    direct = _read_csv(OUT / "tables" / "pairs_direct50.csv")
    classes = ("both", "only_first", "only_second", "neither")
    labels = ("Both", "Only first", "Only second", "Neither")
    width = 0.36
    positions = list(range(len(classes)))
    for offset, condition, color, name in (
        (-width / 2, "normal", COLORS["normal"], "Normal"),
        (width / 2, "rush_hour", COLORS["rush"], "Rush hour"),
    ):
        subset = [row for row in direct if row["condition"] == condition]
        counts = [sum(1 for row in subset if row["direct_class"] == klass) for klass in classes]
        bars = axes[1].bar([p + offset for p in positions], counts, width=width, color=color, label=name)
        for bar, count in zip(bars, counts):
            if count:
                axes[1].text(bar.get_x() + bar.get_width() / 2, count + 0.35, str(count),
                             ha="center", va="bottom", fontsize=7.5)
    axes[1].set_xticks(positions)
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("Pairs at $R_{(2)}+50$ Wh")
    axes[1].set_ylim(0, 26)
    axes[1].legend(frameon=False)
    axes[1].set_title("Direct common-energy outcomes")
    _panel_label(axes[1], "b")
    fig.tight_layout()
    fig.savefig(fig_dir / "FigV1_common_energy.pdf")
    fig.savefig(fig_dir / "FigV1_common_energy.png", dpi=600)
    plt.close(fig)

    ratios = _read_csv(OUT / "tables" / "timing3_ratios.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.45), sharey=True)
    for ax, queries, letter in ((axes[0], 4, "a"), (axes[1], 8, "b")):
        ax.axhline(1.0, color="#333333", linewidth=0.7, zorder=1)
        for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
            xs, ys = [], []
            for step in (1, 2, 5):
                rows = [row for row in ratios
                        if int(row["step_s"]) == step and int(row["n_queried"]) == queries and row["rival"] == rival]
                xs.append(step)
                ys.append(summary_median([float(row["ratio"]) for row in rows]))
                for row in rows:
                    ax.scatter(
                        step + RIVAL_DX[rival] + BLOCK_DX[row["block"]],
                        float(row["ratio"]),
                        s=18,
                        color=COLORS[rival],
                        marker=BLOCK_MARKERS[row["block"]],
                        alpha=0.85,
                        zorder=3,
                        linewidths=0.4,
                    )
            ax.plot(xs, ys, color=COLORS[rival], marker=RIVAL_MARKERS[rival],
                    label=RIVAL_LABELS[rival], linewidth=1.15, zorder=2)
        ax.set_xticks([1, 2, 5])
        ax.set_xlim(0.55, 5.45)
        ax.set_xlabel("Time step (s)")
        ax.set_title(f"{queries} queried origins")
        ax.set_ylim(0.88, 2.22)
        _panel_label(ax, letter)
    axes[0].set_ylabel("Comparator / repair lifecycle")
    rival_handles = [
        Line2D([0], [0], color=COLORS[rival], marker=RIVAL_MARKERS[rival], linewidth=1.15,
               label=RIVAL_LABELS[rival])
        for rival in ("index-rebuild", "demand-maintained", "selective-demand")
    ]
    block_handles = [
        Line2D([0], [0], color="#555555", marker=BLOCK_MARKERS[block], linestyle="None",
               label=block)
        for block in ("rx-b00", "rx-b01", "rx-b02", "rx-b03")
    ]
    fig.legend(handles=rival_handles + block_handles, frameon=False, ncol=7,
               loc="lower center", bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(fig_dir / "FigV2_temporal_resolution.pdf")
    fig.savefig(fig_dir / "FigV2_temporal_resolution.png", dpi=600)
    plt.close(fig)
    print("figures", fig_dir)


if __name__ == "__main__":
    make_figures()
    verify_reported_ratios()
