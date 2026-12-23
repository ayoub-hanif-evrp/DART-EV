"""Publication figure collection from one audited data model.

Only PNG figures and Markdown tables are written under
``paper/flagship/figure_collection/``. Numeric plot data and checksums stay
outside that tree.
"""

from __future__ import annotations

import json
import math
import shutil
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, LogLocator
from PIL import Image, ImageDraw, ImageFont

from dart_ev.flagship.final_timing import analyze_corrected
from dart_ev.flagship.final_verify import FIGURE_IDS, SHEETS, TABLES
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.journal_audit import audit_offline
from dart_ev.flagship.journal_render import _mm_fig, _png_info, fixture_repair_example
from dart_ev.flagship.validation_v2 import METHODS, analyze_rows

ROOT = Path(__file__).resolve().parents[3]
BLUE = "#0072B2"
TEAL = "#007A5E"
VERM = "#D55E00"
PURPLE = "#7B3294"
CHAR = "#333333"
SKY = "#56B4E9"
INK = "#222222"
GRID = "#E2E2E2"
METHOD_COLOR = {
    "index-topk": BLUE,
    "index-rebuild": CHAR,
    "demand-maintained": TEAL,
    "selective-demand": PURPLE,
    "cached-demand": VERM,
    "cached-topk": SKY,
}
METHOD_MARKER = {
    "index-topk": "o",
    "index-rebuild": "s",
    "demand-maintained": "D",
    "selective-demand": "^",
    "cached-demand": "v",
    "cached-topk": "P",
}
METHOD_LABEL = {
    "index-topk": "Uncached repair",
    "index-rebuild": "Rebuild",
    "demand-maintained": "Uncached demand",
    "selective-demand": "Selective demand",
    "cached-demand": "Cached demand",
    "cached-topk": "Cached repair",
}
FAMILY_LABEL = {
    "local_low": "Low local change",
    "local_high": "High local change",
    "mixed": "Mixed schedule",
}


def _root(root):
    return Path(root) if root else ROOT


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    dpi = fig.dpi
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)
    image = Image.open(path).convert("RGB")
    image.save(path, dpi=(dpi, dpi))


def _style(ax, xlabel=None, ylabel=None):
    ax.tick_params(labelsize=8, colors=INK, width=0.6, length=3)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(INK)
    ax.spines["bottom"].set_color(INK)
    ax.grid(True, color=GRID, lw=0.5, zorder=0)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9, color=INK)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9, color=INK)


def _ratio_axis(ax, ticks=(0.5, 1, 2, 5)):
    ax.set_xscale("log")
    ax.set_xticks(list(ticks))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}×"))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda _v, _p: ""))
    ax.axvline(1.0, color=INK, lw=0.8, ls="--", zorder=1)


def _panel(ax, letter):
    ax.text(-0.08, 1.04, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", color=INK, va="bottom")


def _method_ticks(ax):
    ax.set_xticks(range(len(METHODS)))
    ax.set_xticklabels(
        ["Uncached\nrepair", "Rebuild", "Uncached\ndemand", "Selective\ndemand", "Cached\ndemand", "Cached\nrepair"],
        fontsize=7,
    )


def _ratio_yaxis(ax, ticks=(0.5, 1, 2, 5, 10)):
    ax.set_yscale("log")
    ax.set_yticks(list(ticks))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}×"))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda _v, _p: ""))


def build_plot_model(run_id: str, root: Path | None = None):
    root = _root(root)
    manifest = _read(root / "configs/flagship/validation_v2/manifest.json")
    traces = _read(root / "configs/flagship/validation_v2/traces.json")["traces"]
    corrected_dir = root / "results/flagship/final_audit" / run_id
    original_dir = root / "results/flagship/validation_v2/run_validation_v2"
    if (corrected_dir / "rows.jsonl").is_file() and (corrected_dir / "summary.json").is_file():
        rows = _rows(corrected_dir / "rows.jsonl")
        summary = analyze_corrected(rows, jobs=manifest["jobs"], traces=traces)
        timing_scope = "corrected"
        source_run = run_id
        source_path = f"results/flagship/final_audit/{run_id}/rows.jsonl"
    else:
        rows = _rows(original_dir / "rows.jsonl")
        summary = analyze_rows(rows, jobs=manifest["jobs"], traces=traces)
        # Enrich original summary with the same block aggregation used for figures.
        summary = analyze_corrected(
            [{**r, "enclosing_ms": r["lifecycle_ms"], "units": "milliseconds",
              "cache_keys_computed": r["method"] in {"cached-demand", "cached-topk"},
              "work": {**r["work"], "graph_noops": r["work"].get("noops", 0),
                       "key_computations": 0 if r["method"] not in {"cached-demand", "cached-topk"} else 1}}
             for r in rows],
            jobs=manifest["jobs"], traces=traces,
        )
        timing_scope = "original_v2_timer_corrected_timing_pending"
        source_run = "run_validation_v2"
        source_path = "results/flagship/validation_v2/run_validation_v2/rows.jsonl"
    original_rows = _rows(original_dir / "rows.jsonl")
    original_summary = analyze_rows(original_rows, jobs=manifest["jobs"], traces=traces)
    model = {
        "timing_scope": timing_scope,
        "run_id": source_run,
        "requested_run_id": run_id,
        "source_path": source_path,
        "summary": summary,
        "original_primary": original_summary.get("primary_mixed_cached_demand_over_cached_topk"),
        "original_mechanism": original_summary.get("mechanism_log_ratio_change"),
        "traces": [{k: t[k] for k in ("trace_id", "block_id", "family", "road", "origins", "probe_effective")} for t in traces],
        "rows": [
            {
                "trace_id": r["trace_id"],
                "block_id": r.get("block_id"),
                "family": r.get("family"),
                "method": r["method"],
                "timing_repeat": r["timing_repeat"],
                "lifecycle_ms": r.get("lifecycle_ms"),
                "cold_ms": r.get("cold_ms"),
                "update_ms": r.get("update_ms"),
                "query_ms": r.get("query_ms"),
                "peak_rss_mib": r.get("peak_rss_mib"),
                "work": r.get("work"),
                "prefixes": r.get("prefixes"),
                "thresholds_cold": r.get("thresholds_cold"),
                "thresholds_final": r.get("thresholds_final"),
                "status": r.get("status"),
            }
            for r in rows if r.get("status") == "ok"
        ],
        "capacity": _read(root / "results/flagship/validation_v2/cache_capacity_replay.json"),
        "application": _read(root / "results/flagship/application/rows.json"),
        "compression": audit_offline()["compression_300s"],
        "service": _read(root / "results/flagship/final_audit/v2_service_audit.json") if (root / "results/flagship/final_audit/v2_service_audit.json").is_file() else None,
        "ten_site": _read(root / "results/flagship/final_audit/ten_site_sensitivity.json") if (root / "results/flagship/final_audit/ten_site_sensitivity.json").is_file() else None,
        "rank": _read(corrected_dir / "rank_coverage.json") if (corrected_dir / "rank_coverage.json").is_file() else None,
        "timeline": _read(root / "results/flagship/final_audit/b00_mixed_timeline.json") if (root / "results/flagship/final_audit/b00_mixed_timeline.json").is_file() else None,
        "cases": _read(root / "configs/flagship/final_audit/service_cases.json") if (root / "configs/flagship/final_audit/service_cases.json").is_file() else None,
        "scope_note": (
            "Corrected clocks include static identity and scenario keys."
            if timing_scope == "corrected"
            else "Corrected timing pending. Figures that use clocks show the original v2 timer."
        ),
    }
    return model


def _blocks(model):
    return [b for b in model["summary"]["blocks"] if b.get("complete")]


def fig_f01(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 92)
    ax, ax2 = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.15, 1]})
    ys = np.arange(len(blocks))
    ratios = [b["mixed"]["cached_demand_over_cached_topk"] for b in blocks]
    ax.scatter(ratios, ys, s=28, c=VERM, marker="o", zorder=3, label="Block ratio")
    med = statistics.median(ratios)
    ax.scatter([med], [-1.15], s=46, c=INK, marker="D", zorder=4, label="Median")
    _ratio_axis(ax, ticks=(1, 2, 5))
    ax.set_yticks(list(ys) + [-1.15])
    ax.set_yticklabels([b["display_id"] for b in blocks] + ["Median"])
    ax.set_ylim(-1.8, len(blocks) - 0.4)
    ax.set_xlim(0.9, max(5.2, max(ratios) * 1.15))
    _style(ax, "Cached demand / cached repair", None)
    wins = sum(r > 1 for r in ratios)
    ax.set_title(f"Mixed schedules, {wins}/{len(ratios)} blocks above 1×", loc="left", fontsize=9)
    _panel(ax, "A")
    for i, b in enumerate(blocks):
        ax2.plot([b["mixed"]["times_s"]["cached-topk"], b["mixed"]["times_s"]["cached-demand"]], [i, i], color=GRID, lw=1.0, zorder=1)
        ax2.scatter([b["mixed"]["times_s"]["cached-topk"]], [i], s=26, c=SKY, marker="P", zorder=3)
        ax2.scatter([b["mixed"]["times_s"]["cached-demand"]], [i], s=26, c=VERM, marker="v", zorder=3)
    ax2.set_yticks(ys)
    ax2.set_yticklabels([b["display_id"] for b in blocks])
    _style(ax2, "Lifecycle time (s)", None)
    ax2.scatter([], [], c=SKY, marker="P", label="Cached repair")
    ax2.scatter([], [], c=VERM, marker="v", label="Cached demand")
    ax2.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax2.set_title("Paired absolute times", loc="left", fontsize=9)
    _panel(ax2, "B")
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.22)
    _save(fig, out)


def fig_f02(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 88)
    ax = fig.add_subplot(111)
    for i, b in enumerate(blocks):
        lo = b["local_low"]["rebuild_over_topk"]
        hi = b["local_high"]["rebuild_over_topk"]
        ax.plot([lo, hi], [i, i], color=CHAR, lw=0.8, zorder=2)
        ax.scatter([lo], [i], s=28, c=BLUE, marker="o", zorder=3)
        ax.scatter([hi], [i], s=28, c=VERM, marker="s", zorder=3)
        if b["block_id"] == "val2-b04":
            ax.text(hi * 1.04, i, "B04", fontsize=7, color=INK, va="center")
    _ratio_axis(ax, ticks=(1, 2, 5, 10))
    ax.set_yticks(range(len(blocks)))
    ax.set_yticklabels([b["display_id"] for b in blocks])
    ax.set_xlim(0.8, 12)
    _style(ax, "Rebuild / uncached repair", None)
    ax.scatter([], [], c=BLUE, marker="o", label="Low local change")
    ax.scatter([], [], c=VERM, marker="s", label="High local change")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title("Above 1× favors uncached repair over rebuild", loc="left", fontsize=9)
    fig.tight_layout()
    _save(fig, out)


def fig_f03(model, out):
    blocks = _blocks(model)
    vals = [b["log_ratio_change"] for b in blocks]
    fig = _mm_fig(88, 92)
    ax = fig.add_subplot(111)
    ax.axvline(0.0, color=INK, lw=0.8, ls="--")
    ax.scatter(vals, range(len(blocks)), s=28, c=TEAL, marker="o", zorder=3)
    med = statistics.median(vals)
    ax.scatter([med], [-1.1], s=42, c=INK, marker="D", zorder=4)
    ax.set_yticks(list(range(len(blocks))) + [-1.1])
    ax.set_yticklabels([b["display_id"] for b in blocks] + ["Median"])
    _style(ax, "Change in ln(rebuild / uncached repair)", None)
    ax.set_title("High minus low, natural-log units", loc="left", fontsize=9)
    fig.tight_layout()
    _save(fig, out)


def _plain_log_ticks(ax, ticks):
    ax.set_xscale("log")
    ax.set_xticks(list(ticks))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}"))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda _v, _p: ""))


def _method_rows(ax):
    ax.set_yticks(range(len(METHODS)))
    ax.set_yticklabels([METHOD_LABEL[m] for m in METHODS], fontsize=7)
    ax.invert_yaxis()


def fig_f04(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 3, sharey=True)
    for ax, family, letter in zip(axes, ("local_low", "local_high", "mixed"), "ABC"):
        for j, method in enumerate(METHODS):
            vals = [b[family]["times_s"][method] for b in blocks]
            jitter = np.linspace(-0.16, 0.16, len(vals))
            ax.scatter(vals, np.full(len(vals), j) + jitter, s=16, c=METHOD_COLOR[method], marker=METHOD_MARKER[method], zorder=3)
            ax.scatter([statistics.median(vals)], [j], s=42, facecolors="none", edgecolors=INK, marker=METHOD_MARKER[method], lw=0.9, zorder=4)
        ticks = (1, 2, 5, 10, 20, 50) if family == "mixed" else (0.5, 1, 2, 5, 10)
        _plain_log_ticks(ax, ticks)
        if family != "mixed":
            ax.set_xlim(0.22, 12)
        else:
            ax.set_xlim(0.7, 55)
        _method_rows(ax)
        _style(ax, "Lifecycle time (s)", None)
        ax.set_title(FAMILY_LABEL[family], loc="left", fontsize=8)
        _panel(ax, letter)
    fig.tight_layout()
    _save(fig, out)


def fig_f05(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 92)
    axes = fig.subplots(1, 3, sharey=True)
    for ax, family, letter in zip(axes, ("local_low", "local_high", "mixed"), "ABC"):
        ratios = [b[family]["fastest_rival_over_cached_topk"] for b in blocks]
        ax.scatter(ratios, range(len(blocks)), s=28, c=BLUE, marker="o", zorder=3)
        for i, ratio in enumerate(ratios):
            if ratio < 1:
                ax.scatter([ratio], [i], s=52, facecolors="none", edgecolors=VERM, lw=1.1, zorder=4)
        _ratio_axis(ax, ticks=(0.5, 1, 2, 5))
        ax.set_xlim(0.3, max(4.5, max(ratios) * 1.25))
        _style(ax, "Fastest other / cached repair", None)
        rivals = sorted({METHOD_LABEL[b[family]["fastest_rival"]] for b in blocks})
        ax.set_title(f"{FAMILY_LABEL[family]}\nFastest other: {', '.join(rivals)}", loc="left", fontsize=8)
        _panel(ax, letter)
    axes[0].set_yticks(range(len(blocks)))
    axes[0].set_yticklabels([b["display_id"] for b in blocks])
    fig.tight_layout()
    _save(fig, out)


def fig_f06(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 88)
    axes = fig.subplots(1, 3, sharey=True)
    for ax, family, letter in zip(axes, ("local_low", "local_high", "mixed"), "ABC"):
        for i, b in enumerate(blocks):
            d = b[family]["demand_over_cached_demand"]
            t = b[family]["topk_over_cached_topk"]
            ax.scatter([d], [i - 0.12], s=22, c=VERM, marker="v", zorder=3)
            ax.scatter([t], [i + 0.12], s=22, c=SKY, marker="P", zorder=3)
        _ratio_axis(ax, ticks=(0.5, 1, 2, 5, 10))
        _style(ax, "Uncached / cached", None)
        hits = [b[family]["cached_topk_work"].get("cache_hits_batches", 0) for b in blocks]
        ax.set_title(f"{FAMILY_LABEL[family]}\nhit batches {min(hits)}–{max(hits)}", loc="left", fontsize=8)
        _panel(ax, letter)
    axes[0].set_yticks(range(len(blocks)))
    axes[0].set_yticklabels([b["display_id"] for b in blocks])
    axes[2].scatter([], [], c=VERM, marker="v", label="Demand")
    axes[2].scatter([], [], c=SKY, marker="P", label="Repair")
    axes[2].legend(frameon=False, fontsize=7, loc="upper left")
    fig.tight_layout()
    _save(fig, out)


def _prefix_panel(model, families, out, ylabel, ratio_key):
    fig = _mm_fig(180, 78)
    axes = fig.subplots(1, len(families), sharey=True)
    if len(families) == 1:
        axes = [axes]
    marks = [1, 5, 10, 25, 50, 100]
    for ax, family, letter in zip(axes, families, "ABC"):
        block_series = []
        for b in _blocks(model):
            tid = b[family]["trace_id"]
            series = []
            for pref in marks:
                vals = {}
                for method in ("index-rebuild", "index-topk", "cached-demand", "cached-topk"):
                    samples = [
                        p["lifecycle_ms"]
                        for r in model["rows"] if r["trace_id"] == tid and r["method"] == method
                        for p in r["prefixes"] if p["prefix"] == pref
                    ]
                    vals[method] = statistics.median(samples)
                if ratio_key == "rebuild":
                    series.append(vals["index-rebuild"] / vals["index-topk"])
                else:
                    series.append(vals["cached-demand"] / vals["cached-topk"])
            block_series.append(series)
            ax.plot(marks, series, color=BLUE, lw=0.6, alpha=0.7)
        med = [statistics.median(col) for col in zip(*block_series)]
        ax.plot(marks, med, color=INK, lw=1.6)
        ax.axhline(1.0, color=INK, lw=0.8, ls="--")
        _ratio_yaxis(ax, ticks=(0.5, 1, 2, 5, 10))
        ax.set_xticks(marks)
        _style(ax, "Revisions", ylabel if letter == "A" else None)
        ax.set_title(FAMILY_LABEL[family], loc="left", fontsize=8)
        _panel(ax, letter)
    fig.tight_layout()
    _save(fig, out)


def fig_f07(model, out):
    _prefix_panel(model, ("local_low", "local_high"), out, "Rebuild / uncached repair", "rebuild")


def fig_f08(model, out):
    blocks = _blocks(model)
    marks = [1, 5, 10, 25, 50, 100]
    fig = _mm_fig(180, 78)
    ax, ax2 = fig.subplots(1, 2)
    series = []
    abs_c = {m: [] for m in marks}
    abs_k = {m: [] for m in marks}
    for b in blocks:
        tid = b["mixed"]["trace_id"]
        ratios = []
        for pref in marks:
            cd = statistics.median([p["lifecycle_ms"] for r in model["rows"] if r["trace_id"] == tid and r["method"] == "cached-demand" for p in r["prefixes"] if p["prefix"] == pref])
            ck = statistics.median([p["lifecycle_ms"] for r in model["rows"] if r["trace_id"] == tid and r["method"] == "cached-topk" for p in r["prefixes"] if p["prefix"] == pref])
            ratios.append(cd / ck)
            abs_c[pref].append(cd / 1000)
            abs_k[pref].append(ck / 1000)
        series.append(ratios)
        ax.plot(marks, ratios, color=VERM, lw=0.6, alpha=0.75)
    ax.plot(marks, [statistics.median(col) for col in zip(*series)], color=INK, lw=1.6)
    ax.axhline(1.0, color=INK, lw=0.8, ls="--")
    _ratio_yaxis(ax, ticks=(0.5, 1, 2, 5))
    ax.set_xticks(marks)
    _style(ax, "Revisions", "Cached demand / cached repair")
    ax.set_title("Mixed prefix ratios", loc="left", fontsize=9)
    _panel(ax, "A")
    ax2.plot(marks, [statistics.median(abs_k[m]) for m in marks], color=SKY, marker="P", lw=1.2, label="Cached repair")
    ax2.plot(marks, [statistics.median(abs_c[m]) for m in marks], color=VERM, marker="v", lw=1.2, label="Cached demand")
    ax2.set_xticks(marks)
    _style(ax2, "Revisions", "Median cumulative time (s)")
    ax2.legend(frameon=False, fontsize=7)
    ax2.set_title("Absolute cumulative time", loc="left", fontsize=9)
    _panel(ax2, "B")
    fig.tight_layout()
    _save(fig, out)


def fig_f09(model, out):
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 3, sharey=True)
    fields = [("cold_ms", "Cold"), ("update_ms", "Updates"), ("query_ms", "Queries")]
    mixed = [r for r in model["rows"] if r["family"] == "mixed"]
    for ax, (field, title), letter in zip(axes, fields, "ABC"):
        for j, method in enumerate(METHODS):
            vals = [r[field] / 1000.0 for r in mixed if r["method"] == method]
            jitter = np.linspace(-0.16, 0.16, len(vals))
            ax.scatter(vals, np.full(len(vals), j) + jitter, s=12, c=METHOD_COLOR[method], marker=METHOD_MARKER[method], zorder=3)
            ax.scatter([statistics.median(vals)], [j], s=36, facecolors="none", edgecolors=INK, marker="o", zorder=4)
        ticks = {"cold_ms": (0.2, 0.5, 1), "update_ms": (0.5, 1, 5, 10, 20), "query_ms": (0.001, 0.01, 0.1, 1, 10)}[field]
        _plain_log_ticks(ax, ticks)
        if field == "query_ms":
            ax.set_xlim(0.0002, 20)
        _method_rows(ax)
        _style(ax, "Time (s)", None)
        ax.set_title(f"Mixed schedule, {title.lower()}", loc="left", fontsize=8)
        _panel(ax, letter)
    fig.tight_layout()
    _save(fig, out)


def fig_f10(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 92)
    ax, ax2 = fig.subplots(1, 2, sharey=True)
    for i, b in enumerate(blocks):
        for family, marker, color, dy in (("local_low", "o", BLUE, -0.12), ("local_high", "s", VERM, 0.12)):
            ax.scatter([b[family]["effective"]], [i + dy], s=26, c=color, marker=marker, zorder=3)
            ax2.scatter([b[family]["answer_changes"]], [i + dy], s=26, c=color, marker=marker, zorder=3)
    ax.axvspan(10, 25, color=BLUE, alpha=0.08, zorder=0)
    ax.axvspan(70, 90, color=VERM, alpha=0.08, zorder=0)
    ax.set_xlim(-2, 104)
    ax2.set_xlim(-2, 104)
    ax.set_yticks(range(len(blocks)))
    ax.set_yticklabels([b["display_id"] for b in blocks])
    _style(ax, "Graph-change revisions / 100", None)
    _style(ax2, "Answer-change revisions / 100", None)
    ax.set_title("Target bands apply to graph counts only", loc="left", fontsize=8)
    ax2.set_title("Answer changes; B04 is zero at both intensities", loc="left", fontsize=8)
    ax.scatter([], [], c=BLUE, marker="o", label="Low")
    ax.scatter([], [], c=VERM, marker="s", label="High")
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(1.05, -0.16), ncol=2)
    _panel(ax, "A")
    _panel(ax2, "B")
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.20)
    _save(fig, out)


def fig_f11(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 3, sharey=True)
    missing = False
    for i, b in enumerate(blocks):
        for family, marker, color, dy in (("local_low", "o", BLUE, -0.12), ("local_high", "s", VERM, 0.12)):
            work = b[family]["work_index_topk"]
            if work.get("recomputed") is None or work.get("changed_signatures") is None:
                missing = True
                continue
            axes[0].scatter([work["recomputed"]], [i + dy], s=22, c=color, marker=marker, zorder=3)
            axes[1].scatter([work["changed_signatures"]], [i + dy], s=22, c=color, marker=marker, zorder=3)
            denom = work["recomputed"]
            if denom:
                axes[2].scatter([work["changed_signatures"] / denom], [i + dy], s=22, c=color, marker=marker, zorder=3)
    if missing:
        raise RuntimeError("F11 missing diagnostic counters")
    axes[0].set_yticks(range(len(blocks)))
    axes[0].set_yticklabels([b["display_id"] for b in blocks])
    _style(axes[0], "Recomputed rows", None)
    _style(axes[1], "Changed signatures", None)
    _style(axes[2], "Changed / recomputed", None)
    axes[0].set_title("Uncached repair work", loc="left", fontsize=8)
    axes[0].scatter([], [], c=BLUE, marker="o", label="Low local change")
    axes[0].scatter([], [], c=VERM, marker="s", label="High local change")
    axes[0].legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(1.15, -0.18), ncol=2)
    for ax, letter in zip(axes, "ABC"):
        _panel(ax, letter)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.20)
    _save(fig, out)


def fig_f12(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 2, sharey=True)
    for ax, key, title, letter in (
        (axes[0], "cached_topk_work", "Cached repair", "A"),
        (axes[1], "cached_demand_work", "Cached demand", "B"),
    ):
        for i, b in enumerate(blocks):
            work = b["mixed"].get(key)
            if not work or work.get("cache_hits_batches") is None or work.get("broad_scans") is None:
                raise RuntimeError("F12 missing corrected cache counters")
            ax.scatter([100], [i], s=18, c=CHAR, marker="|", zorder=3)
            ax.scatter([work.get("cache_hits_batches")], [i], s=24, c=TEAL, marker="o", zorder=3)
            ax.scatter([work.get("materialized_updates", work.get("direct_updates"))], [i], s=24, c=VERM, marker="s", zorder=3)
            ax.scatter([work.get("broad_scans")], [i], s=24, c=PURPLE, marker="^", zorder=3)
        ax.set_xlim(-2, 108)
        _style(ax, "Count per 100 mixed revisions", None)
        ax.set_title(title, loc="left", fontsize=9)
        _panel(ax, letter)
    axes[0].set_yticks(range(len(blocks)))
    axes[0].set_yticklabels([b["display_id"] for b in blocks])
    axes[0].scatter([], [], c=CHAR, marker="|", label="Requested revisions")
    axes[0].scatter([], [], c=TEAL, marker="o", label="Hit batches")
    axes[0].scatter([], [], c=VERM, marker="s", label="Materialized updates")
    axes[0].scatter([], [], c=PURPLE, marker="^", label="Broad scans")
    axes[0].legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(1.05, -0.16), ncol=4)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.22)
    _save(fig, out)


def fig_f13(model, out):
    rows = model["capacity"]["rows"]
    fig = _mm_fig(180, 78)
    ax, ax2 = fig.subplots(1, 2)
    caps = [8, 32, 128, 256]
    grouped = {}
    for cap in caps:
        fracs = []
        evs = []
        for trace in sorted({r["trace_id"] for r in rows}):
            hit = next(r for r in rows if r["trace_id"] == trace and r["capacity"] == cap)
            fracs.append(hit["batch_hits"] / hit["n_requests"])
            evs.append(hit["evictions"])
        grouped[cap] = (fracs, evs)
    n_traces = len({r["trace_id"] for r in rows})
    coincide = all(len(set(grouped[c][0])) == 1 and len(set(grouped[c][1])) == 1 for c in caps)
    note = f"Simulation; cold included; {n_traces} traces coincide" if coincide else "Simulation; cold included"
    for cap in caps:
        fracs, evs = grouped[cap]
        ax.scatter([cap] * len(fracs), fracs, s=22, c=BLUE, marker="o", zorder=3)
        ax2.scatter([cap] * len(evs), evs, s=22, c=VERM, marker="s", zorder=3)
    ax.plot(caps, [statistics.median(grouped[c][0]) for c in caps], color=INK, lw=1.1)
    ax2.plot(caps, [statistics.median(grouped[c][1]) for c in caps], color=INK, lw=1.1)
    for axis in (ax, ax2):
        axis.set_xscale("log", base=2)
        axis.set_xticks(caps)
        axis.set_xticklabels([str(c) for c in caps])
        _style(axis, "Source-entry capacity", None)
    ax.set_ylim(-0.02, 1.02)
    ax.set_ylabel("Simulated batch-hit fraction", fontsize=9, color=INK)
    ax2.set_ylabel("Simulated evictions", fontsize=9, color=INK)
    ax.set_title(note, loc="left", fontsize=8)
    ax2.set_title("Evictions, same simulation", loc="left", fontsize=8)
    _panel(ax, "A")
    _panel(ax2, "B")
    fig.tight_layout()
    _save(fig, out)


def fig_f14(model, out):
    timeline = model.get("timeline")
    if not timeline:
        raise RuntimeError("F14 missing timeline replay")
    rows = timeline["rows"]
    fig = _mm_fig(180, 92)
    axes = fig.subplots(4, 1, sharex=True)
    tracks = [
        ("requested_kind", "Requested field"),
        ("cache", "Cache"),
        ("materialized", "Materialized field"),
        ("answer_changed", "Answer changed"),
    ]
    kind_map = {"cold": 0, "local": 1, "normal": 2, "rush": 3}
    cache_map = {"cold_store": 0, "miss": 1, "hit": 2}

    def _mat_kind(label):
        if label == "cold":
            return "cold"
        if str(label).startswith("local"):
            return "local"
        if str(label).startswith("rush"):
            return "rush"
        if str(label).startswith("normal") or label == "cold":
            return "normal"
        return "normal"

    xs = [r["revision"] for r in rows]
    for ax, (key, label), letter in zip(axes, tracks, "ABCD"):
        if key == "requested_kind":
            ys = [kind_map.get(r.get("requested_kind") or "cold", 0) for r in rows]
            ax.set_yticks([0, 1, 2, 3])
            ax.set_yticklabels(["Cold", "Local", "Normal", "Rush"], fontsize=7)
        elif key == "cache":
            ys = [cache_map[r["cache"]] for r in rows]
            ax.set_yticks([0, 1, 2])
            ax.set_yticklabels(["Store", "Miss", "Hit"], fontsize=7)
        elif key == "materialized":
            ys = [kind_map[_mat_kind(r["materialized"])] for r in rows]
            ax.set_yticks([0, 1, 2, 3])
            ax.set_yticklabels(["Cold", "Local", "Normal", "Rush"], fontsize=7)
        else:
            ys = [1 if r["answer_changed"] else 0 for r in rows]
            ax.set_yticks([0, 1])
            ax.set_yticklabels(["No", "Yes"], fontsize=7)
        ax.step(xs, ys, where="mid", color=BLUE, lw=0.9)
        ax.set_ylabel(label, fontsize=8)
        ax.tick_params(labelsize=7)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.text(-0.18, 1.02, letter, transform=ax.transAxes, fontsize=10, fontweight="bold", color=INK, va="bottom")
    axes[-1].set_xlabel("Revision", fontsize=9)
    changed = sum(1 for r in rows if r["revision"] > 0 and r["answer_changed"])
    axes[0].set_title(f"B00 mixed worked example, untimed replay; answer changed on {changed}/100 revisions", loc="left", fontsize=8)
    fig.tight_layout()
    fig.subplots_adjust(left=0.22)
    _save(fig, out)


def fig_f15(model, out):
    summary = model["summary"]
    full = summary["primary_mixed_cached_demand_over_cached_topk"]["median"]
    items = [("Full estimate", full, 8)]
    for row in summary.get("leave_one_block_out") or []:
        items.append((f"Omit {row['left_out'].replace('val2-', '').upper()}", row["median"], row.get("n", 7)))
    for row in summary.get("leave_one_road_out") or []:
        items.append((f"Omit road {row['left_out_road']}", row["median"], row.get("n")))
    joint = summary.get("leave_b03_b06_out")
    if joint:
        items.append(("Omit B03 and B06", joint["median"], joint["n"]))
    fig = _mm_fig(180, 110)
    ax = fig.add_subplot(111)
    ys = list(range(len(items)))[::-1]
    ax.axvline(full, color=INK, lw=0.8, ls="--")
    ax.scatter([it[1] for it in items], ys, s=26, c=BLUE, marker="o", zorder=3)
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{name}  n={n}" for name, _v, n in items], fontsize=7)
    _style(ax, "Median cached demand / cached repair", None)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:.2f}×"))
    ax.set_title("Sensitivity estimates, not confidence intervals", loc="left", fontsize=9)
    fig.tight_layout()
    _save(fig, out)


def fig_f16(model, out):
    blocks = _blocks(model)
    fig = _mm_fig(180, 88)
    ax = fig.add_subplot(111)
    for i, b in enumerate(blocks):
        tid = b["mixed"]["trace_id"]
        for method, color, marker, dy in (("cached-demand", VERM, "v", -0.12), ("cached-topk", SKY, "P", 0.12)):
            vals = [r["lifecycle_ms"] for r in model["rows"] if r["trace_id"] == tid and r["method"] == method]
            med = statistics.median(vals)
            rel = [(v / med) - 1.0 for v in vals]
            ax.scatter(rel, [i + dy] * len(rel), s=18, c=color, marker=marker, zorder=3)
    ax.axvline(0.0, color=INK, lw=0.8, ls="--")
    ax.set_yticks(range(len(blocks)))
    ax.set_yticklabels([b["display_id"] for b in blocks])
    _style(ax, "Fractional deviation from the block-method median", None)
    ax.scatter([], [], c=VERM, marker="v", label="Cached demand")
    ax.scatter([], [], c=SKY, marker="P", label="Cached repair")
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    ax.set_title("Three measured repeats, not independent experiments", loc="left", fontsize=9)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.20)
    _save(fig, out)


def fig_f17(model, out):
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 3, sharey=True)
    for ax, family, letter in zip(axes, ("local_low", "local_high", "mixed"), "ABC"):
        for j, method in enumerate(METHODS):
            vals = [r["peak_rss_mib"] for r in model["rows"] if r["family"] == family and r["method"] == method and r.get("peak_rss_mib") is not None]
            if not vals:
                continue
            jitter = np.linspace(-0.12, 0.12, len(vals))
            ax.scatter(vals, np.full(len(vals), j) + jitter, s=18, c=METHOD_COLOR[method], marker=METHOD_MARKER[method], zorder=3)
        _method_rows(ax)
        if family == "mixed":
            ax.set_xlim(120, 360)
            ax.set_xticks([150, 230, 310])
        else:
            ax.set_xlim(110, 200)
            ax.set_xticks([125, 150, 175])
        _style(ax, "Peak RSS (MiB)", None)
        ax.set_title(f"{FAMILY_LABEL[family]}", loc="left", fontsize=8)
        _panel(ax, letter)
    axes[0].text(0.0, 1.12, "Full-process peak RSS; measured on repeat 0 only", transform=axes[0].transAxes, fontsize=8, color=INK)
    fig.tight_layout()
    fig.subplots_adjust(top=0.86)
    _save(fig, out)


def fig_f18(model, out):
    fig = _mm_fig(180, 78)
    ax = fig.add_subplot(111)
    rank = model.get("rank")
    if rank and rank.get("rows"):
        cold = rank["cold_block_origin"]
        labels = ["Cold rank 1", "Cold rank 2"]
        nums = [cold["rank1_finite"], cold["rank2_finite"]]
        dens = [cold["n"], cold["n"]]
        later = [r for r in rank["rows"] if r["phase"] > 0]
        labels += ["Later rank 1", "Later rank 2"]
        nums += [sum(r["rank1_finite"] for r in later), sum(r["rank2_finite"] for r in later)]
        dens += [len(later), len(later)]
        note = "Full phase replay. Cold counts each block once."
    else:
        # Endpoints only, one rebuild row per trace, cold counted once per block.
        seen = set()
        cold_r1 = cold_r2 = cold_n = 0
        fin_r1 = fin_r2 = fin_n = 0
        for row in model["rows"]:
            if row["method"] != "index-rebuild" or row["timing_repeat"] != 0:
                continue
            if row["block_id"] not in seen:
                seen.add(row["block_id"])
                for thr in row["thresholds_cold"].values():
                    cold_n += 1
                    cold_r1 += int(thr[0] is not None)
                    cold_r2 += int(len(thr) > 1 and thr[1] is not None)
            for thr in row["thresholds_final"].values():
                fin_n += 1
                fin_r1 += int(thr[0] is not None)
                fin_r2 += int(len(thr) > 1 and thr[1] is not None)
        labels = ["Cold rank 1", "Cold rank 2", "Final rank 1", "Final rank 2"]
        nums = [cold_r1, cold_r2, fin_r1, fin_r2]
        dens = [cold_n, cold_n, fin_n, fin_n]
        note = "Endpoints only. Cold counts each block once, not 32 distinct origins."
    xs = np.arange(len(labels))
    fracs = [n / d if d else 0 for n, d in zip(nums, dens)]
    ax.bar(xs, fracs, color=[BLUE, SKY, TEAL, VERM][:len(labels)], width=0.7)
    for x, n, d in zip(xs, nums, dens):
        ax.text(x, (n / d if d else 0) + 0.03, f"{n}/{d}", ha="center", fontsize=7, color=INK)
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, 1.15)
    _style(ax, None, "Finite threshold fraction")
    ax.set_title(note, loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f19(model, out):
    ten = model.get("ten_site")
    if not ten:
        raise RuntimeError("F19 missing ten-site sensitivity")
    fig = _mm_fig(180, 78)
    ax = fig.add_subplot(111)
    labels = []
    vals_ge = []
    vals_gt = []
    for key, label in (
        ("three_cold", "3 sites, cold"),
        ("ten_cold", "10 sites, cold"),
        ("three_final", "3 sites, final"),
        ("ten_final", "10 sites, final"),
    ):
        block = ten["summary"][key]
        n = block["n_origin_phases"]
        labels.append(f"{label}\n≥2: {block['reachable_ge_2']}/{n}\n>2: {block['reachable_gt_2']}/{n}")
        vals_ge.append(block["reachable_ge_2"] / n if n else 0)
        vals_gt.append(block["reachable_gt_2"] / n if n else 0)
    xs = np.arange(len(labels))
    ax.bar(xs - 0.18, vals_ge, width=0.36, color=BLUE, label="At least 2 reachable sites")
    ax.bar(xs + 0.18, vals_gt, width=0.36, color=VERM, label="More than 2 reachable sites")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylim(0, 1.05)
    _style(ax, None, "Fraction of origin-phases")
    ax.legend(frameon=False, fontsize=7)
    ax.set_title("Seven added sites are hypothetical", loc="left", fontsize=9)
    fig.tight_layout()
    _save(fig, out)


def fig_f20(model, out):
    rows = model["compression"]
    xs = [r["S"] for r in rows]
    ys = [100.0 * r["reduction"] for r in rows]
    fig = _mm_fig(88, 72)
    ax = fig.add_subplot(111)
    ax.plot(xs, ys, color=BLUE, marker="o", lw=1.2, ms=5)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xticks(xs)
    ax.set_ylim(-2, max(90, max(ys) + 5))
    _style(ax, "Site inventory", "Label reduction (%)")
    ax.set_title("Historical 300 s, k=2; sites above 3 are hypothetical", loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def _app_pairs(model):
    rows = model["application"]
    origins = sorted({r["source"] for r in rows})
    return rows, origins


def _origin_labels(origins):
    return [str(origin)[-4:] for origin in origins]


def fig_f21(model, out):
    rows, origins = _app_pairs(model)
    fig = _mm_fig(180, 96)
    ax, ax2 = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.35, 0.85]}, sharey=True)
    finite_rush = []
    for i, origin in enumerate(origins):
        for scenario, marker, color, dy, xpos in (
            ("normal", "o", BLUE, -0.14, 0.22),
            ("rush_hour", "s", VERM, 0.14, 0.62),
        ):
            rec = next(r for r in rows if r["source"] == origin and r["scenario"] == scenario and r["k"] == 1 and r["f"] == 1)
            if rec.get("Delta_R") is None:
                ax2.scatter([xpos], [i + dy], s=22, facecolors="none", edgecolors=color, marker=marker, zorder=3)
            else:
                wh = rec["Delta_R"] / 10.0
                ax.scatter([wh], [i + dy], s=26, c=color, marker=marker, zorder=3)
                if scenario == "rush_hour":
                    finite_rush.append(wh)
    med = statistics.median(finite_rush)
    ax.axvline(med, color=INK, lw=0.8, ls="--")
    ax.set_yticks(range(len(origins)))
    ax.set_yticklabels(_origin_labels(origins))
    ax.set_ylim(-0.6, len(origins) - 0.4)
    _style(ax, "Outage premium (Wh)", "Origin")
    ax.set_title(f"k=1, f=1; rush median {med:.2f} Wh", loc="left", fontsize=8)
    ax.scatter([], [], c=BLUE, marker="o", label="Normal")
    ax.scatter([], [], c=VERM, marker="s", label="Rush hour")
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax2.set_xlim(0, 1)
    ax2.set_xticks([0.22, 0.62])
    ax2.set_xticklabels(["Normal", "Rush"], fontsize=7)
    ax2.set_title("Unavailable, outside the numeric scale", loc="left", fontsize=8)
    ax2.tick_params(axis="y", left=False, labelleft=False)
    for spine in ("top", "right", "left"):
        ax2.spines[spine].set_visible(False)
    _panel(ax, "A")
    _panel(ax2, "B")
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.20)
    _save(fig, out)


def fig_f22(model, out):
    rows, _origins = _app_pairs(model)
    fig = _mm_fig(180, 88)
    ax = fig.add_subplot(111)
    labels = []
    finite = []
    insuff = []
    base = []
    fail = []
    for scenario in ("normal", "rush_hour"):
        for k in (1, 2):
            for f in (0, 1):
                sub = [r for r in rows if r["scenario"] == scenario and r["k"] == k and r["f"] == f]
                labels.append(f"{'Normal' if scenario=='normal' else 'Rush'}\nk={k}, f={f}")
                finite.append(sum(r["status"] == "ok" for r in sub))
                insuff.append(sum(r["status"] == "insufficient_sites" for r in sub))
                base.append(sum(r["status"] == "infinite_baseline" for r in sub))
                fail.append(sum(r["status"] not in {"ok", "insufficient_sites", "infinite_baseline"} for r in sub))
    xs = np.arange(len(labels))
    ax.bar(xs, finite, color=TEAL, label="Finite")
    ax.bar(xs, insuff, bottom=finite, color=VERM, label="Insufficient sites")
    bottom2 = [a + b for a, b in zip(finite, insuff)]
    ax.bar(xs, base, bottom=bottom2, color=CHAR, label="Baseline infeasible")
    bottom3 = [a + b for a, b in zip(bottom2, base)]
    ax.bar(xs, fail, bottom=bottom3, color=PURPLE, label="Calculation failure")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, fontsize=6)
    ax.set_ylim(0, 8.5)
    ax.set_yticks(range(0, 9))
    _style(ax, None, "Origins out of 8")
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    ax.set_title("Three curated sites plus one hypothetical site", loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f23(model, out):
    rows, origins = _app_pairs(model)
    fig = _mm_fig(180, 100)
    axes = fig.subplots(1, 3, gridspec_kw={"width_ratios": [1.15, 1.15, 0.7]}, sharey=True)
    finite = []
    for i, origin in enumerate(origins):
        for scenario, color, panel in (("normal", BLUE, axes[0]), ("rush_hour", VERM, axes[1])):
            r1 = next(r for r in rows if r["source"] == origin and r["scenario"] == scenario and r["k"] == 1 and r["f"] == 0)
            r2 = next(r for r in rows if r["source"] == origin and r["scenario"] == scenario and r["k"] == 2 and r["f"] == 0)
            if r1.get("R_k") is None or r2.get("R_k") is None:
                axes[2].scatter(
                    [0.28 if scenario == "normal" else 0.68],
                    [i + (-0.12 if scenario == "normal" else 0.12)],
                    s=22, facecolors="none", edgecolors=color, marker="o" if scenario == "normal" else "s",
                )
                continue
            q1, q2 = r1["R_k"] / 10.0, r2["R_k"] / 10.0
            finite.extend([q1, q2])
            panel.plot([q1, q2], [i, i], color=color, lw=0.8, zorder=2)
            panel.scatter([q1], [i], s=22, facecolors="white", edgecolors=color, marker="o", zorder=3)
            panel.scatter([q2], [i], s=22, c=color, marker="o", zorder=3)
    lo, hi = min(finite), max(finite)
    pad = max(8.0, 0.08 * (hi - lo))
    for ax, title, letter in ((axes[0], "Normal", "A"), (axes[1], "Rush hour", "B")):
        ax.set_xlim(lo - pad, hi + pad)
        _style(ax, "Starting charge (Wh)", None)
        ax.set_title(title, loc="left", fontsize=8)
        _panel(ax, letter)
    axes[0].set_yticks(range(len(origins)))
    axes[0].set_yticklabels(_origin_labels(origins))
    axes[0].set_ylim(-0.6, len(origins) - 0.4)
    axes[0].scatter([], [], facecolors="white", edgecolors=INK, marker="o", label="Rank 1")
    axes[0].scatter([], [], c=INK, marker="o", label="Rank 2")
    axes[0].legend(frameon=False, fontsize=7, loc="lower right")
    axes[2].set_xlim(0, 1)
    axes[2].set_xticks([0.28, 0.68])
    axes[2].set_xticklabels(["Normal", "Rush"], fontsize=7)
    axes[2].set_title("Unavailable", loc="left", fontsize=8)
    axes[2].tick_params(axis="y", left=False, labelleft=False)
    for spine in ("top", "right", "left"):
        axes[2].spines[spine].set_visible(False)
    _panel(axes[2], "C")
    fig.suptitle("Starting-charge thresholds, f=0; axis spans the observed range", fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.subplots_adjust(top=0.88)
    _save(fig, out)


def fig_f24(model, out):
    ex = fixture_repair_example()
    fig = _mm_fig(180, 108)
    axes = fig.subplots(1, 2)
    coords = {0: (0.16, 0.58), 1: (0.46, 0.78), 2: (0.46, 0.38), 3: (0.78, 0.78), 4: (0.78, 0.38)}
    cost_pos = {
        (0, 1): (0.28, 0.72),
        (0, 2): (0.28, 0.44),
        (1, 3): (0.62, 0.84),
        (2, 4): (0.62, 0.32),
        (1, 4): (0.66, 0.58),
    }
    witness_ids = set(ex["witness"].get("arc_ids") or [])
    arc_lookup = {(0, 1): 0, (0, 2): 1, (1, 3): 2, (2, 4): 3, (1, 4): 4}
    for ax, labels, title, costs, letter in (
        (axes[0], ex["labels_before"], "Before edit", {(0, 1): 3, (0, 2): 4, (1, 3): 2, (2, 4): 1}, "A"),
        (axes[1], ex["labels_after"], "After edit", {(0, 1): 3, (0, 2): 4, (1, 3): 6, (2, 4): 1, (1, 4): 5}, "B"),
    ):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(title, loc="left", fontsize=9, color=INK)
        _panel(ax, letter)
        for a, b in costs:
            x1, y1 = coords[a]
            x2, y2 = coords[b]
            on_witness = title.startswith("After") and arc_lookup[(a, b)] in witness_ids
            ax.annotate("", xy=(x2 - 0.04, y2), xytext=(x1 + 0.04, y1),
                        arrowprops=dict(arrowstyle="->", color=TEAL if on_witness else INK, lw=1.6 if on_witness else 0.9))
            cx, cy = cost_pos[(a, b)]
            ax.text(cx, cy, str(costs[(a, b)]), fontsize=8, color=INK, ha="center", va="center")
        for s, (x, y) in coords.items():
            changed = s in ex["changed_rows"] and title.startswith("After")
            ax.scatter([x], [y], s=240, c=[VERM if changed else BLUE], zorder=3)
            ax.text(x, y, ex["states"][s][0], ha="center", va="center", fontsize=8, color="white", zorder=4)
        lines = []
        for s in range(5):
            labs = ", ".join(f"site {site} needs {need}" for site, need in labels[s]) or "none"
            lines.append(f"{ex['states'][s][0]}: {labs}")
        ax.text(0.02, 0.22, "\n".join(lines[:3]), fontsize=6.5, color=INK, va="top")
        ax.text(0.52, 0.22, "\n".join(lines[3:]), fontsize=6.5, color=INK, va="top")
        ax.text(0.02, 0.03, "Illustration on a tested tiny graph", fontsize=7, color=INK)
        if title.startswith("After"):
            site = ex["witness"]["site"]
            need = ex["witness"]["threshold_wh"]
            reserve = ex["witness"]["minimum_wh_at_threshold"]
            ax.text(0.02, 0.96, f"Witness for site {site} at charge {need}; reserve {reserve}", fontsize=7, color=TEAL)
            ax.text(0.02, 0.91, "Changed label rows in orange", fontsize=7, color=VERM)
    fig.tight_layout()
    _save(fig, out)


FIGURE_FUNCS = {
    "F01_mixed_primary.png": fig_f01,
    "F02_matched_local.png": fig_f02,
    "F03_local_contrast.png": fig_f03,
    "F04_absolute_times.png": fig_f04,
    "F05_fastest_rival.png": fig_f05,
    "F06_cache_by_backend.png": fig_f06,
    "F07_local_prefixes.png": fig_f07,
    "F08_mixed_prefixes.png": fig_f08,
    "F09_time_components.png": fig_f09,
    "F10_graph_and_answers.png": fig_f10,
    "F11_repair_work.png": fig_f11,
    "F12_reconciliation.png": fig_f12,
    "F13_cache_capacity.png": fig_f13,
    "F14_request_timeline.png": fig_f14,
    "F15_robustness.png": fig_f15,
    "F16_repeat_variation.png": fig_f16,
    "F17_memory.png": fig_f17,
    "F18_rank_coverage.png": fig_f18,
    "F19_inventory_sensitivity.png": fig_f19,
    "F20_label_compression.png": fig_f20,
    "F21_outage_premiums.png": fig_f21,
    "F22_accessibility_status.png": fig_f22,
    "F23_charge_thresholds.png": fig_f23,
    "F24_exact_repair_example.png": fig_f24,
}

SHORT_NAMES = {
    "F01_mixed_primary.png": "Mixed primary",
    "F02_matched_local.png": "Matched local",
    "F03_local_contrast.png": "Local contrast",
    "F04_absolute_times.png": "Absolute times",
    "F05_fastest_rival.png": "Fastest rival",
    "F06_cache_by_backend.png": "Cache by backend",
    "F07_local_prefixes.png": "Local prefixes",
    "F08_mixed_prefixes.png": "Mixed prefixes",
    "F09_time_components.png": "Time components",
    "F10_graph_and_answers.png": "Graph and answers",
    "F11_repair_work.png": "Repair work",
    "F12_reconciliation.png": "Reconciliation",
    "F13_cache_capacity.png": "Cache capacity",
    "F14_request_timeline.png": "Request timeline",
    "F15_robustness.png": "Robustness",
    "F16_repeat_variation.png": "Repeat variation",
    "F17_memory.png": "Memory",
    "F18_rank_coverage.png": "Rank coverage",
    "F19_inventory_sensitivity.png": "Inventory sensitivity",
    "F20_label_compression.png": "Label compression",
    "F21_outage_premiums.png": "Outage premiums",
    "F22_accessibility_status.png": "Accessibility",
    "F23_charge_thresholds.png": "Charge thresholds",
    "F24_exact_repair_example.png": "Exact repair example",
}


def _md(headers, rows):
    align = []
    for h in headers:
        align.append("---:" if h.lower() not in {"figure", "table", "block", "method", "condition", "check", "item", "id", "name", "scope", "status", "question", "panel"} else "---")
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(align) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines) + "\n"


def _fmt(value, digits=3):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def write_tables(model, tables_dir: Path, omitted):
    tables_dir.mkdir(parents=True, exist_ok=True)
    summary = model["summary"]
    blocks = _blocks(model)
    gallery = []
    questions = {
        "F01_mixed_primary.png": "How large is the mixed benefit against equally cached demand?",
        "F02_matched_local.png": "Does repair gain more over rebuilding under heavier local changes?",
        "F03_local_contrast.png": "How stable is the within-block log contrast?",
        "F04_absolute_times.png": "What does each method cost?",
        "F05_fastest_rival.png": "Which method wins against the best other implementation?",
        "F06_cache_by_backend.png": "How much of the mixed gain is caching rather than repair?",
        "F07_local_prefixes.png": "When does local repair overtake rebuild?",
        "F08_mixed_prefixes.png": "How does the primary mixed comparison evolve?",
        "F09_time_components.png": "Where is time spent?",
        "F10_graph_and_answers.png": "How often does a graph edit affect an answer?",
        "F11_repair_work.png": "How much work propagates?",
        "F12_reconciliation.png": "What work did caching avoid on mixed schedules?",
        "F13_cache_capacity.png": "What fits in the simulated cache?",
        "F14_request_timeline.png": "What does one mixed request sequence do?",
        "F15_robustness.png": "What happens if one block, road, or shared pair is omitted?",
        "F16_repeat_variation.png": "How stable are the three timing repeats?",
        "F17_memory.png": "Does speed require extra memory?",
        "F18_rank_coverage.png": "How often is the second rank finite?",
        "F19_inventory_sensitivity.png": "How does site availability change with inventory?",
        "F20_label_compression.png": "How does label count change with inventory?",
        "F21_outage_premiums.png": "What outage premiums remain finite?",
        "F22_accessibility_status.png": "How many origins retain service?",
        "F23_charge_thresholds.png": "What additional charge separates rank 1 from rank 2?",
        "F24_exact_repair_example.png": "What does exact repair change on a tiny graph?",
    }
    groups = [
        ("Timing and named comparisons", [
            "F01_mixed_primary.png", "F02_matched_local.png", "F03_local_contrast.png",
            "F04_absolute_times.png", "F05_fastest_rival.png", "F07_local_prefixes.png",
            "F08_mixed_prefixes.png", "F09_time_components.png", "F15_robustness.png",
            "F16_repeat_variation.png", "F17_memory.png",
        ]),
        ("Cache, repair work, and controls", [
            "F06_cache_by_backend.png", "F10_graph_and_answers.png", "F11_repair_work.png",
            "F12_reconciliation.png", "F13_cache_capacity.png", "F14_request_timeline.png",
            "F24_exact_repair_example.png",
        ]),
        ("Coverage, inventory, and application", [
            "F18_rank_coverage.png", "F19_inventory_sensitivity.png", "F20_label_compression.png",
            "F21_outage_premiums.png", "F22_accessibility_status.png", "F23_charge_thresholds.png",
        ]),
    ]
    for title, names in groups:
        gallery.extend([f"## {title}", "", "| Figure | Preview | Question |", "| --- | --- | --- |"])
        for name in names:
            if name in omitted:
                gallery.append(f"| {name} | omitted | {omitted[name]} |")
            else:
                gallery.append(f"| {SHORT_NAMES[name]} | [{name}](../figures/{name}) | {questions[name]} |")
        gallery.append("")
    (tables_dir / "T00_gallery.md").write_text("\n".join(gallery).rstrip() + "\n", encoding="utf-8", newline="\n")

    roads = {}
    for b in blocks:
        roads.setdefault(b["road"], []).append(b["display_id"])
    design_rows = []
    high_inside = high_above = high_below = 0
    for b in blocks:
        hi = b["local_high"]["effective"]
        if 70 <= hi <= 90:
            high_inside += 1
        elif hi > 90:
            high_above += 1
        else:
            high_below += 1
        design_rows.append([
            b["display_id"], b["road"], b["local_low"]["effective"], b["local_high"]["effective"],
            b["local_low"]["answer_changes"], b["local_high"]["answer_changes"],
        ])
    (tables_dir / "T01_design_and_coverage.md").write_text(
        _md(["Block", "Road", "Low graph changes", "High graph changes", "Low answer changes", "High answer changes"], design_rows)
        + f"\nHigh-change band 70–90: {high_inside}/8 inside, {high_above} above, {high_below} below.\n"
        + f"Roads: " + "; ".join(f"{road}: {', '.join(ids)}" for road, ids in roads.items()) + ".\n"
        + "B03 and B06 share one road and one unordered origin set.\n",
        encoding="utf-8", newline="\n",
    )

    life_rows = []
    for family in ("local_low", "local_high", "mixed"):
        for method in METHODS:
            vals = [b[family]["times_s"][method] for b in blocks]
            life_rows.append([FAMILY_LABEL[family], METHOD_LABEL[method], len(vals), _fmt(statistics.median(vals)), _fmt(min(vals)), _fmt(max(vals))])
    (tables_dir / "T02_lifecycle.md").write_text(
        _md(["Workload", "Method", "Blocks", "Median s", "Min s", "Max s"], life_rows)
        + f"\nTiming scope: {model['timing_scope']}. {model['scope_note']}\n",
        encoding="utf-8", newline="\n",
    )

    primary = summary["primary_mixed_cached_demand_over_cached_topk"]
    mech = summary["mechanism_log_ratio_change"]
    ratio_rows = [
        ["Mixed cached demand / cached repair", primary["n"], _fmt(primary["median"], 4), primary["wins"], primary["ties"], primary["losses"],
         f"{_fmt(primary['range'][0], 3)}–{_fmt(primary['range'][1], 3)}"],
        ["Local low rebuild / uncached repair", summary["local_low_rebuild_over_topk"]["n"], _fmt(summary["local_low_rebuild_over_topk"]["median"], 4),
         summary["local_low_rebuild_over_topk"]["wins"], summary["local_low_rebuild_over_topk"]["ties"], summary["local_low_rebuild_over_topk"]["losses"],
         f"{_fmt(summary['local_low_rebuild_over_topk']['range'][0], 3)}–{_fmt(summary['local_low_rebuild_over_topk']['range'][1], 3)}"],
        ["Local high rebuild / uncached repair", summary["local_high_rebuild_over_topk"]["n"], _fmt(summary["local_high_rebuild_over_topk"]["median"], 4),
         summary["local_high_rebuild_over_topk"]["wins"], summary["local_high_rebuild_over_topk"]["ties"], summary["local_high_rebuild_over_topk"]["losses"],
         f"{_fmt(summary['local_high_rebuild_over_topk']['range'][0], 3)}–{_fmt(summary['local_high_rebuild_over_topk']['range'][1], 3)}"],
        ["Log contrast high minus low", mech["n"], _fmt(mech["median"], 4), "—", "—", "—",
         f"{_fmt(mech['range'][0], 3)}–{_fmt(mech['range'][1], 3)}"],
    ]
    block_lines = [_md(["Block", "Mixed ratio", "Low rebuild/repair", "High rebuild/repair", "Log contrast"], [
        [b["display_id"], _fmt(b["mixed"]["cached_demand_over_cached_topk"], 3),
         _fmt(b["local_low"]["rebuild_over_topk"], 3), _fmt(b["local_high"]["rebuild_over_topk"], 3),
         _fmt(b["log_ratio_change"], 3)]
        for b in blocks
    ])]
    (tables_dir / "T03_ratios_and_blocks.md").write_text(
        _md(["Contrast", "n", "Median", "Wins", "Ties", "Losses", "Range"], ratio_rows) + "\n" + block_lines[0]
        + f"\nOriginal-timer mixed median, kept separate: {_fmt(model['original_primary']['median'], 4)}.\n",
        encoding="utf-8", newline="\n",
    )

    service = model.get("service") or {}
    ten = model.get("ten_site") or {}
    cases = model.get("cases") or {}
    check_rows = [
        ["Frozen certificate cases", cases.get("expected_primary_origin_phases", "—"), service.get("n_records", "—"),
         len(service.get("mismatches") or []), "complete" if service.get("n_records") == cases.get("expected_primary_origin_phases") else "incomplete"],
        ["Finite ranks certified", "—", service.get("n_finite_ranks", "—"), "—", "counted from records"],
        ["Unanswered ranks", "—", service.get("n_unanswered_ranks", "—"), "—", "counted separately"],
        ["Live witness replays", service.get("witness_replayed", "—"), service.get("witness_ok", "—"),
         (service.get("witness_replayed") or 0) - (service.get("witness_ok") or 0), "materialized phases only"],
        ["Ten-site origin-phases", ten.get("expected_rows", "—"), ten.get("n_rows", "—"), len(ten.get("mismatches") or []),
         "complete" if ten.get("n_rows") == ten.get("expected_rows") else "incomplete"],
        ["Exhaustive city enumeration", service.get("n_records", "—"), 0, 0, "not attempted"],
    ]
    (tables_dir / "T04_independent_checks.md").write_text(
        _md(["Check", "Expected", "Observed", "Mismatches", "Status"], check_rows),
        encoding="utf-8", newline="\n",
    )

    work_rows = []
    for b in blocks:
        w = b["mixed"]["cached_topk_work"]
        work_rows.append([
            b["display_id"], 100, w.get("cache_hits_batches"), w.get("cache_miss_batches"),
            w.get("materialized_updates", w.get("direct_updates")), w.get("broad_scans"),
            b["local_low"]["cached_topk_work"].get("cache_hits_batches"),
            b["local_high"]["cached_topk_work"].get("cache_hits_batches"),
        ])
    (tables_dir / "T05_cache_and_work.md").write_text(
        _md(["Block", "Mixed revisions", "Hit batches", "Miss batches", "Materialized updates", "Broad scans", "Low local hits", "High local hits"], work_rows)
        + "\nHit batches are query batches, not source-entry counts. A skipped hit is not a graph no-op.\n",
        encoding="utf-8", newline="\n",
    )

    if model.get("rank"):
        cold = model["rank"]["cold_block_origin"]
        later = [r for r in model["rank"]["rows"] if r["phase"] > 0]
        rank_rows = [
            ["Cold, each block once", cold["n"], cold["rank1_finite"], cold["rank2_finite"]],
            ["Later origin-phases", len(later), sum(r["rank1_finite"] for r in later), sum(r["rank2_finite"] for r in later)],
        ]
        scope = "full untimed phase replay; cold counts are not 32 distinct origins"
    else:
        rank_rows = [["Cold and final endpoints", "see F18", "see F18", "see F18"]]
        scope = "endpoints only"
    (tables_dir / "T06_rank_coverage.md").write_text(
        _md(["Scope", "Origin positions", "Finite rank 1", "Finite rank 2"], rank_rows) + f"\nCoverage source: {scope}.\n",
        encoding="utf-8", newline="\n",
    )

    app_rows = []
    for scenario in ("normal", "rush_hour"):
        for k in (1, 2):
            for f in (0, 1):
                sub = [r for r in model["application"] if r["scenario"] == scenario and r["k"] == k and r["f"] == f]
                finite = [r["Delta_R"] / 10 for r in sub if r.get("Delta_R") is not None]
                app_rows.append([
                    scenario, k, f, len(sub),
                    sum(r["status"] == "ok" for r in sub),
                    sum(r["status"] == "insufficient_sites" for r in sub),
                    sum(r["status"] == "infinite_baseline" for r in sub),
                    _fmt(statistics.median(finite), 2) if finite else "—",
                ])
    (tables_dir / "T07_accessibility.md").write_text(
        _md(["Condition", "k", "f", "Origins", "Finite", "Insufficient", "Baseline infeasible", "Median premium Wh"], app_rows)
        + "\nScale: 10 ticks per Wh. Inventory is three curated sites plus one hypothetical site.\n"
        + "Origin labels in F21 and F23 are the last four digits of: "
        + ", ".join(sorted({r["source"] for r in model["application"]}))
        + ".\n",
        encoding="utf-8", newline="\n",
    )

    rob = [["Full", 8, _fmt(primary["median"], 4)]]
    for row in summary.get("leave_one_block_out") or []:
        rob.append([f"Omit {row['left_out']}", row.get("n", 7), _fmt(row["median"], 4)])
    for row in summary.get("leave_one_road_out") or []:
        rob.append([f"Omit road {row['left_out_road']}", row.get("n"), _fmt(row["median"], 4)])
    joint = summary.get("leave_b03_b06_out") or {}
    if joint:
        rob.append(["Omit B03 and B06", joint.get("n"), _fmt(joint.get("median"), 4)])
    (tables_dir / "T08_robustness.md").write_text(
        _md(["Omission", "Retained n", "Median mixed ratio"], rob) + "\nThese are sensitivity estimates, not confidence intervals.\n",
        encoding="utf-8", newline="\n",
    )

    (tables_dir / "T09_timing_scope.md").write_text(
        _md(["Item", "Value"], [
            ["Timing scope", model["timing_scope"]],
            ["Run", model["run_id"]],
            ["Source", model["source_path"]],
            ["Original mixed median", _fmt(model["original_primary"]["median"], 4)],
            ["Displayed mixed median", _fmt(primary["median"], 4)],
            ["Note", model["scope_note"]],
        ]),
        encoding="utf-8", newline="\n",
    )

    shortlist = {
        "F01_mixed_primary.png", "F02_matched_local.png", "F04_absolute_times.png",
        "F06_cache_by_backend.png", "F10_graph_and_answers.png", "F15_robustness.png",
        "F18_rank_coverage.png", "F21_outage_premiums.png",
    }
    catalog = []
    kinds = {
        "F13_cache_capacity.png": "simulated",
        "F14_request_timeline.png": "replayed example",
        "F20_label_compression.png": "historical descriptive",
        "F21_outage_premiums.png": "measured application",
        "F22_accessibility_status.png": "measured application",
        "F23_charge_thresholds.png": "measured application",
        "F24_exact_repair_example.png": "illustrative",
    }
    for name in FIGURE_IDS:
        catalog.append([
            name.replace(".png", ""),
            SHORT_NAMES[name],
            kinds.get(name, "measured" if model["timing_scope"] == "corrected" else "original timer"),
            model["run_id"] if name < "F20" else "see source",
            "shortlist" if name in shortlist else "available",
            omitted.get(name, "rendered"),
        ])
    (tables_dir / "T10_catalog.md").write_text(
        _md(["ID", "Name", "Evidence", "Run", "Selection", "Status"], catalog)
        + "\nProvisional shortlist: F01, F02, F04, F06, F10, F15, F18, F21.\n",
        encoding="utf-8", newline="\n",
    )


def _contact_sheets(fig_dir: Path, preview_dir: Path):
    preview_dir.mkdir(parents=True, exist_ok=True)
    names = list(FIGURE_IDS)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    for sheet_i in range(4):
        chunk = names[sheet_i * 6:(sheet_i + 1) * 6]
        canvas = Image.new("RGB", (4252, 3200), "white")
        draw = ImageDraw.Draw(canvas)
        cell_w, cell_h = 2000, 980
        for i, name in enumerate(chunk):
            path = fig_dir / name
            img = Image.open(path).convert("RGB")
            img.thumbnail((cell_w - 40, cell_h - 80))
            col, row = i % 2, i // 2
            x = 80 + col * (cell_w + 80)
            y = 40 + row * (cell_h + 40)
            draw.text((x, y), f"{name[:3]}  {SHORT_NAMES[name]}", fill=(20, 20, 20), font=font)
            canvas.paste(img, (x, y + 46))
        canvas.save(preview_dir / f"sheet_0{sheet_i+1}.png", dpi=(600, 600))


def render_collection(*, run_id: str = "run_corrected_timing", root: str | None = None):
    root_path = _root(root)
    model = build_plot_model(run_id, root=root_path)
    if model["summary"].get("status") != "OK":
        raise RuntimeError("refusing to render an unverified timing summary")
    out_root = root_path / "results/flagship/final_audit" / run_id
    staging = out_root / "staging_collection"
    if staging.exists():
        shutil.rmtree(staging)
    fig_dir = staging / "figures"
    tab_dir = staging / "tables"
    preview_dir = staging / "preview"
    fig_dir.mkdir(parents=True)
    omitted = {}
    for name, func in FIGURE_FUNCS.items():
        try:
            func(model, fig_dir / name)
        except RuntimeError as err:
            omitted[name] = str(err)
    write_tables(model, tab_dir, omitted)
    if not omitted:
        _contact_sheets(fig_dir, preview_dir)
    checks = {"figures": {}, "tables": {}, "preview": {}}
    for png in sorted(fig_dir.glob("*.png")):
        info = _png_info(png)
        if info["width"] < 2000 or info["bytes"] < 2000:
            raise RuntimeError(f"PNG failed size check: {png}")
        checks["figures"][png.name] = info["sha256"]
    for md in sorted(tab_dir.glob("*.md")):
        text = md.read_text(encoding="utf-8")
        if "|" not in text:
            raise RuntimeError(f"invalid table {md}")
        checks["tables"][f"tables/{md.name}"] = sha256_file(md)
    dest = root_path / "paper" / "flagship" / "figure_collection"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(staging, dest)
    for png in sorted((dest / "preview").glob("*.png")) if (dest / "preview").exists() else []:
        checks["preview"][f"preview/{png.name}"] = sha256_file(png)
    write_lf_json(out_root / "plot_model_meta.json", {
        "timing_scope": model["timing_scope"],
        "run_id": model["run_id"],
        "omitted": omitted,
        "n_rows": len(model["rows"]),
    })
    # Store a compact audited model without the full row dump duplicated in the paper tree.
    slim = dict(model)
    slim.pop("rows")
    write_lf_json(out_root / "plot_model.json", slim)
    write_lf_json(root_path / "results/flagship/final_audit/collection_checksums.json", checks)
    status = "PASS" if not omitted and len(checks["figures"]) == 24 else "FAIL"
    return {"status": status, "omitted": omitted, "figures": sorted(checks["figures"]), "timing_scope": model["timing_scope"]}
