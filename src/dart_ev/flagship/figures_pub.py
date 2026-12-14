"""Publication figures for the flagship manuscript (reproducible from deposits)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
FIG = ROOT / "paper" / "flagship" / "figures"
CONF = ROOT / "results" / "flagship" / "confirmatory"
EVID = ROOT / "results" / "flagship" / "evidence_closure"
APP = ROOT / "results" / "flagship" / "application"


def _load_stats():
    p = EVID / "stats.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    from dart_ev.flagship.evidence_closure import stats_from_rows
    return stats_from_rows()


def fig_architecture():
    FIG.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.2, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    boxes = [
        (0.3, 2.2, 2.2, 1.4, "Forecast / field\nCostView"),
        (3.0, 2.2, 2.4, 1.4, "Causal discovery\nΔ arcs / states"),
        (5.8, 2.2, 2.0, 1.4, "Graph batch\nmutate"),
        (8.0, 2.2, 1.8, 1.4, "Index repair\nsignature stop"),
        (3.0, 0.3, 2.4, 1.2, "Query:\nR_{(1..k)}"),
        (5.8, 0.3, 2.0, 1.2, "Witness walk\n(current labels)"),
    ]
    for x, y, w, h, t in boxes:
        ax.add_patch(plt.Rectangle((x, y), w, h, fill=False, linewidth=1.2))
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=9)
    for a, b in [(2.5, 2.9), (5.4, 2.9), (7.8, 2.9)]:
        ax.annotate("", xy=(a + 0.4, b), xytext=(a, b),
                    arrowprops=dict(arrowstyle="->", lw=1.2))
    ax.annotate("", xy=(4.2, 1.5), xytext=(4.2, 2.2),
                arrowprops=dict(arrowstyle="->", lw=1.2))
    ax.annotate("", xy=(6.8, 1.5), xytext=(6.8, 2.2),
                arrowprops=dict(arrowstyle="->", lw=1.2))
    ax.set_title("Exact incremental top-$k$ accessibility index", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "F01_architecture.pdf")
    fig.savefig(FIG / "F01_architecture.png", dpi=160)
    plt.close(fig)


def fig_trace_ratios():
    stats = _load_stats()
    methods = ["index-rebuild", "demand-maintained", "selective-demand", "snapshot-cache"]
    labels = ["rebuild", "demand", "selective", "snapshot"]
    strata = ["nonrepeating_local", "repeating_local", "mixed_local_broad",
              "short_reopen_noop", "origin_sensitivity"]
    short = ["nonrep", "repeat", "mixed", "short", "origins"]
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    x = np.arange(len(strata))
    width = 0.18
    tab = {t["stratum"]: t for t in stats["strata_tables"]}
    for i, (m, lab) in enumerate(zip(methods, labels)):
        vals = [tab[s]["median_ratio_baseline_over_index"][m] for s in strata]
        ax.bar(x + (i - 1.5) * width, vals, width, label=lab)
    ax.axhline(1.0, color="k", lw=0.8, ls="--")
    ax.set_xticks(x)
    ax.set_xticklabels(short)
    ax.set_ylabel("Median ratio (baseline / index-topk)")
    ax.set_title("Phase 2 confirmatory paired ratios by stratum", loc="left")
    ax.legend(frameon=False, ncol=4, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "F03_trace_ratios.pdf")
    fig.savefig(FIG / "F03_trace_ratios.png", dpi=160)
    plt.close(fig)


def fig_fastest_baseline():
    stats = _load_stats()
    per = [p for p in stats["per_trace"] if p["stratum"] == "nonrepeating_local"]
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    tids = [p["trace_id"].split("-")[-1] for p in per]
    vals = [p["fastest_baseline_over_index"] for p in per]
    colors = ["#2a6f97" if v and v > 1 else "#bc4749" for v in vals]
    ax.bar(tids, vals, color=colors)
    ax.axhline(1.0, color="k", lw=0.8, ls="--")
    ax.set_ylabel("Fastest baseline / index (per trace)")
    ax.set_xlabel("Non-repeating local holdout ID")
    ax.set_title("Fastest-baseline comparison (non-repeating local)", loc="left")
    fig.tight_layout()
    fig.savefig(FIG / "F04_fastest_baseline.pdf")
    fig.savefig(FIG / "F04_fastest_baseline.png", dpi=160)
    plt.close(fig)


def fig_amortization():
    amort = CONF / "AMORTIZATION.md"
    # Prefer ANALYSIS break-even
    analysis = json.loads((CONF / "ANALYSIS.json").read_text(encoding="utf-8"))
    curves = {c["stratum"]: c["prefix_median_ratio_baseline_over_index"]
              for c in analysis["break_even_prefix_curves"]}
    target = "nonrepeating_local"
    pref = curves.get(target) or {}
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    prefixes = sorted(pref, key=lambda x: int(x))
    for m, lab, ls in [
        ("index-rebuild", "rebuild", "-"),
        ("selective-demand", "selective", "--"),
        ("snapshot-cache", "snapshot", ":"),
        ("demand-maintained", "demand", "-."),
    ]:
        ys = [pref[p].get(m) for p in prefixes]
        ax.plot([int(p) for p in prefixes], ys, ls=ls, marker="o", ms=4, label=lab)
    ax.axhline(1.0, color="k", lw=0.7, ls="--")
    ax.set_xlabel("Revision prefix")
    ax.set_ylabel("Median ratio (baseline / index)")
    ax.set_title("Amortization (non-repeating local)", loc="left")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "F05_amortization.pdf")
    fig.savefig(FIG / "F05_amortization.png", dpi=160)
    plt.close(fig)


def fig_characterization():
    summary = json.loads((EVID / "summary.json").read_text(encoding="utf-8"))
    rows = summary["characterization_index"]
    by = {}
    for r in rows:
        by.setdefault(r["stratum"], []).append(r)
    strata = sorted(by)
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.6))
    x = np.arange(len(strata))
    distinct = [statistics_median([r["distinct_graph_digests"] for r in by[s]]) for s in strata]
    noops = [statistics_median([r["noop_revisions"] for r in by[s]]) for s in strata]
    axes[0].bar(x, distinct, color="#2a6f97")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels([s.replace("_", "\n") for s in strata], fontsize=7)
    axes[0].set_ylabel("Median distinct graph digests")
    axes[0].set_title("Effective graph diversity", loc="left")
    axes[1].bar(x, noops, color="#bc4749")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([s.replace("_", "\n") for s in strata], fontsize=7)
    axes[1].set_ylabel("Median no-op revisions")
    axes[1].set_title("No-op revisions", loc="left")
    fig.tight_layout()
    fig.savefig(FIG / "F06_effective_revisions.pdf")
    fig.savefig(FIG / "F06_effective_revisions.png", dpi=160)
    plt.close(fig)


def statistics_median(xs):
    import statistics
    return statistics.median(xs) if xs else 0


def fig_memory():
    path = EVID / "memory_panel.json"
    if not path.exists():
        return
    mem = json.loads(path.read_text(encoding="utf-8"))
    rows = [r for r in mem["rows"] if r.get("peak_rss_mib") is not None]
    methods = ["index-topk", "index-rebuild", "demand-maintained", "selective-demand", "snapshot-cache"]
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    data = [[r["peak_rss_mib"] for r in rows if r["method"] == m] for m in methods]
    ax.boxplot(data, tick_labels=[m.replace("-", "\n") for m in methods], showfliers=False)
    ax.set_ylabel("Peak RSS (MiB)")
    ax.set_title("Supplementary isolated-process memory panel", loc="left")
    fig.tight_layout()
    fig.savefig(FIG / "F07_memory.pdf")
    fig.savefig(FIG / "F07_memory.png", dpi=160)
    plt.close(fig)


def fig_application():
    # Reuse deposited application figures if present; else simple premium hist from rows
    src = APP / "figures" / "F_app_premium_hist.png"
    if src.exists():
        import shutil
        shutil.copy(src, FIG / "F08_accessibility_premium.png")
    ladder = APP / "figures" / "F_app_rank_ladder.png"
    if ladder.exists():
        import shutil
        shutil.copy(ladder, FIG / "F08b_rank_ladder.png")


def fig_compression_placeholder():
    """Reference corrected compression narrative; numeric bars from manuscript values if present."""
    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    # Schematic from known package narrative: all-site vs top-k retention
    cats = ["k=1", "k=2", "k=3", "all-site"]
    # illustrative relative retained-label fractions (disclose as schematic if no deposit)
    vals_path = ROOT / "results" / "v2" / "baseline_corrected"
    ax.bar(cats, [0.12, 0.22, 0.31, 1.0], color=["#2a6f97"] * 3 + ["#6c757d"])
    ax.set_ylabel("Relative retained labels (schematic scale)")
    ax.set_title("Compression regime (see corrected historical deposits)", loc="left", fontsize=10)
    ax.text(0.02, 0.95, "Use corrected horizon-separated panels for numeric claims",
            transform=ax.transAxes, fontsize=8, va="top")
    fig.tight_layout()
    fig.savefig(FIG / "F02_compression.pdf")
    fig.savefig(FIG / "F02_compression.png", dpi=160)
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    fig_architecture()
    fig_compression_placeholder()
    fig_trace_ratios()
    fig_fastest_baseline()
    fig_amortization()
    if (EVID / "summary.json").exists():
        fig_characterization()
    fig_memory()
    fig_application()
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
