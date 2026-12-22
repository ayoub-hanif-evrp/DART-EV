"""validation_v2 paper assets: PNG figures and Markdown pipe tables only."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, LogLocator

from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.journal_audit import audit_offline
from dart_ev.flagship.journal_render import _mm_fig, _png_info, _save, fixture_repair_example

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "paper" / "flagship" / "journal_assets_v2"
STAGING = ROOT / "results" / "flagship" / "validation_v2" / "staging_assets"
BLUE = "#0072B2"
VERM = "#D55E00"
TEAL = "#009E73"
INK = "#222222"
GRID = "#DDDDDD"


def _ratio_ticks(ax, ticks=(0.5, 1, 2, 5, 10)):
    ax.set_yscale("log")
    ax.set_yticks(list(ticks))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos: f"{v:g}×"))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda _v, _pos: ""))
    ax.axhline(1.0, color=INK, lw=0.8, ls="--")
    ax.grid(True, axis="y", color=GRID, lw=0.5)


def fig_f01(out: Path):
    ex = fixture_repair_example()
    fig = _mm_fig(180, 92)
    axes = fig.subplots(1, 2)
    coords = {0: (0.12, 0.52), 1: (0.40, 0.74), 2: (0.40, 0.30), 3: (0.72, 0.74), 4: (0.72, 0.30)}
    # Arc ids from the fixture: 1 is o->b, 3 is b->d, matching the computed witness.
    witness_edges = {(0, 2), (2, 4)}
    for ax, labels, title, costs in (
        (axes[0], ex["labels_before"], "Before edit", {(0, 1): 3, (0, 2): 4, (1, 3): 2, (2, 4): 1}),
        (axes[1], ex["labels_after"], "After rewiring", {(0, 1): 3, (0, 2): 4, (1, 3): 6, (2, 4): 1, (1, 4): 5}),
    ):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(title, loc="left", fontsize=9, color=INK)
        for a, b in costs:
            x1, y1 = coords[a]
            x2, y2 = coords[b]
            on_witness = title.startswith("After") and (a, b) in witness_edges
            ax.annotate(
                "", xy=(x2 - 0.035, y2), xytext=(x1 + 0.035, y1),
                arrowprops=dict(arrowstyle="->", color=TEAL if on_witness else INK, lw=1.8 if on_witness else 0.9),
            )
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.05, str(costs[(a, b)]), fontsize=7, color=INK, ha="center")
        for s, (x, y) in coords.items():
            changed = s in ex["changed_rows"] and title.startswith("After")
            ax.scatter([x], [y], s=280, c=[VERM if changed else BLUE], zorder=3)
            labs = ", ".join(f"s{site}:{need}" for site, need in labels[s]) or "none"
            name = ex["states"][s][0]
            dy = 0.10 if y < 0.5 else -0.10
            va = "bottom" if y < 0.5 else "top"
            ax.text(x, y + dy, f"{name}  {labs}", ha="center", va=va, fontsize=7, color=INK)
        unchanged = ", ".join(ex["states"][s][0] for s in ex["unchanged_rows"]) or "none"
        ax.text(0.02, 0.04, f"time →    unchanged rows: {unchanged}", fontsize=7, color=INK)
        if title.startswith("After"):
            site, need = ex["labels_after"][0][0]
            ax.text(0.02, 0.92, f"teal = feasible witness for site {site} at charge {need}", fontsize=7, color=TEAL)
            ax.text(0.02, 0.84, "orange = changed label row", fontsize=7, color=VERM)
    fig.suptitle("Illustrative exact repair on a tiny DAG (computed labels)", fontsize=10, color=INK, x=0.02, ha="left")
    fig.tight_layout()
    _save(fig, out)


def fig_f02(audit, out: Path):
    rows = audit["compression_300s"]
    xs = [r["S"] for r in rows]
    ys = [100.0 * r["reduction"] for r in rows]
    fig = _mm_fig(88, 72)
    ax = fig.add_subplot(111)
    ax.plot(xs, ys, color=BLUE, marker="o", lw=1.2, ms=5)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlabel("Site inventory S", fontsize=8)
    ax.set_ylabel("Label reduction (%)", fontsize=8)
    ax.set_xticks(xs)
    ax.tick_params(labelsize=7)
    ax.set_ylim(-2, 90)
    ax.grid(True, color=GRID, lw=0.5)
    ax.set_title("k=2, 300 s; sites above 3 are hypothetical", loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f03(v1, v2, out: Path):
    fig = _mm_fig(180, 118)
    axes = fig.subplots(1, 2)
    ax = axes[0]
    families = [
        ("unique_local", "v1 unique local", BLUE, "o"),
        ("repeated_input", "v1 repeated", TEAL, "s"),
        ("mixed_local_broad", "v1 mixed", VERM, "^"),
    ]
    for i, (fam, _label, color, marker) in enumerate(families):
        pts = [p for p in v1["per_trace"] if p["family"] == fam]
        ys = [p["fastest_over_index"] for p in pts]
        xs = np.full(len(ys), i) + np.linspace(-0.12, 0.12, len(ys))
        ax.scatter(xs, ys, s=18, c=color, marker=marker, zorder=3)
        if ys:
            ax.scatter([i], [float(np.median(ys))], s=42, c=INK, marker="D", zorder=4)
    ax.set_xticks(range(len(families)))
    ax.set_xticklabels(
        [f"{fam[1]}\nn={sum(1 for p in v1['per_trace'] if p['family']==fam[0])}, "
         f"wins={sum(1 for p in v1['per_trace'] if p['family']==fam[0] and p['fastest_over_index']>1)}"
         for fam in families],
        fontsize=6,
    )
    ax.set_ylabel("Fastest competitor / uncached index", fontsize=8)
    ax.set_title("validation_v1 (above 1 favors index)", loc="left", fontsize=8)
    _ratio_ticks(ax, ticks=(1, 2, 5, 10))
    ax.set_ylim(0.7, 12)
    ax.tick_params(labelsize=7)

    ax2 = axes[1]
    blocks = [b for b in v2["blocks"] if b.get("complete")]
    labels = []
    series = [
        ("local_low", "rebuild / top-k", BLUE, "o", -0.18),
        ("local_high", "rebuild / top-k", VERM, "s", 0.0),
        ("mixed", "cached demand / cached top-k", TEAL, "^", 0.18),
    ]
    for i, block in enumerate(blocks):
        labels.append(block["block_id"].replace("val2-", ""))
        for family, _name, color, marker, dx in series:
            if family == "mixed":
                y = block["mixed"]["cached_demand_over_cached_topk"]
            else:
                y = block[family]["rebuild_over_topk"]
            ax2.scatter([i + dx], [y], s=22, c=color, marker=marker, zorder=3)
    for family, name, color, marker, dx in series:
        ax2.scatter([], [], c=color, marker=marker, label=f"{family.replace('_', ' ')}: {name}")
    ax2.set_xticks(range(len(labels)))
    ax2.set_xticklabels(labels, fontsize=6, rotation=30, ha="right")
    ax2.set_title("validation_v2: above 1 favors the denominator", loc="left", fontsize=8)
    ax2.legend(frameon=False, fontsize=6, loc="upper left")
    _ratio_ticks(ax2, ticks=(1, 2, 5, 10))
    ax2.set_ylim(0.8, 12)
    ax2.tick_params(labelsize=7)
    fig.tight_layout()
    _save(fig, out)


def fig_f04(v2, out: Path):
    blocks = [b for b in v2["blocks"] if b.get("complete")]
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 2, sharex=True)
    xs = np.arange(len(blocks))
    labels = [b["block_id"].replace("val2-", "") for b in blocks]
    for ax, key, ylabel in (
        (axes[0], "effective", "Graph-change revisions / 100"),
        (axes[1], "answer_changes", "Answer-change revisions / 100"),
    ):
        low = [b["local_low"][key] for b in blocks]
        high = [b["local_high"][key] for b in blocks]
        ax.scatter(xs - 0.12, low, c=BLUE, marker="o", s=28, label="low-change")
        ax.scatter(xs + 0.12, high, c=VERM, marker="s", s=28, label="high-change")
        for i, block in enumerate(blocks):
            ax.plot([i - 0.12, i + 0.12], [low[i], high[i]], color=GRID, lw=0.8, zorder=1)
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=6, rotation=30, ha="right")
        ax.set_ylabel(ylabel, fontsize=8)
        ax.set_ylim(-3, 118)
        ax.grid(True, axis="y", color=GRID, lw=0.5)
        ax.tick_params(labelsize=7)
    axes[0].legend(frameon=False, fontsize=7, loc="upper right")
    axes[0].set_title("Matched low/high graph changes", loc="left", fontsize=8)
    axes[1].set_title("Matched low/high answer changes", loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f05(rows, out: Path):
    fig = _mm_fig(180, 96)
    axes = fig.subplots(1, 2, sharey=True)
    panels = [("local_high", "High-change local"), ("mixed", "Mixed")]
    methods = [
        ("index-rebuild", "rebuild", BLUE, "o"),
        ("cached-demand", "cached demand", TEAL, "s"),
        ("cached-topk", "cached top-k", VERM, "^"),
    ]
    prefixes = [1, 5, 10, 25, 50, 100]
    for ax, (family, title) in zip(axes, panels):
        traces = sorted({r["trace_id"] for r in rows if r.get("family") == family and r.get("status") == "ok"})
        for method, label, color, marker in methods:
            meds, lo, hi, xs = [], [], [], []
            for pref in prefixes:
                ratios = []
                for tid in traces:
                    base = []
                    comp = []
                    for row in rows:
                        if row.get("status") != "ok" or row["trace_id"] != tid:
                            continue
                        hit = next((p["lifecycle_ms"] for p in row.get("prefixes") or [] if p["prefix"] == pref), None)
                        if hit is None:
                            continue
                        if row["method"] == "index-topk":
                            base.append(hit)
                        if row["method"] == method:
                            comp.append(hit)
                    if base and comp and statistics.median(base) > 0:
                        ratios.append(statistics.median(comp) / statistics.median(base))
                if ratios:
                    xs.append(pref)
                    meds.append(statistics.median(ratios))
                    lo.append(min(ratios))
                    hi.append(max(ratios))
            if xs:
                ax.fill_between(xs, lo, hi, color=color, alpha=0.12)
                ax.plot(xs, meds, color=color, marker=marker, ms=4, lw=1.2, label=label)
        ax.axhline(1.0, color=INK, lw=0.8, ls="--")
        ax.set_title(title, loc="left", fontsize=8)
        ax.set_xlabel("Prefix revisions", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(True, color=GRID, lw=0.5)
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos: f"{v:g}×"))
    axes[0].set_ylabel("Method time / uncached top-k", fontsize=8)
    axes[0].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    _save(fig, out)


def fig_f06(out: Path):
    rows = json.loads((ROOT / "results/flagship/application/rows.json").read_text(encoding="utf-8"))
    origins = sorted({r["source"] for r in rows})
    labels = [f"O{i+1}" for i in range(len(origins))]
    fig = _mm_fig(180, 96)
    gs = fig.add_gridspec(2, 1, height_ratios=[3.2, 1.0], hspace=0.08)
    ax = fig.add_subplot(gs[0])
    strip = fig.add_subplot(gs[1], sharex=ax)
    ticks_per_wh = 10
    for cond, marker, color, dx in (("normal", "o", BLUE, -0.08), ("rush_hour", "s", VERM, 0.08)):
        xs, ys = [], []
        for i, origin in enumerate(origins):
            hit = next(r for r in rows if r["source"] == origin and r["scenario"] == cond and r["k"] == 1 and r["f"] == 1)
            if hit["status"] == "ok" and hit.get("Delta_R") is not None:
                xs.append(i + dx)
                ys.append(hit["Delta_R"] / ticks_per_wh)
        ax.scatter(xs, ys, marker=marker, c=color, s=28, label=cond.replace("_", " "))
        zeros = [(x, y) for x, y in zip(xs, ys) if y == 0]
        if zeros:
            ax.scatter([z[0] for z in zeros], [z[1] for z in zeros], marker="D", facecolors="none", edgecolors=INK, s=46)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlim(-0.6, len(origins) - 0.4)
    ax.set_ylabel("Premium ΔR (Wh)", fontsize=8)
    ax.legend(frameon=False, fontsize=7)
    ax.set_title("k=1, f=1 modeled outage premium; 10 ticks/Wh", loc="left", fontsize=8)
    ax.tick_params(labelsize=7, labelbottom=False)
    ax.grid(True, axis="y", color=GRID, lw=0.5)
    strip.set_ylim(0, 1)
    strip.set_yticks([])
    strip.set_xticks(range(len(origins)))
    strip.set_xticklabels(labels, fontsize=7)
    strip.set_xlabel("Anonymized origin", fontsize=8)
    for i, origin in enumerate(origins):
        texts = []
        for cond, short in (("normal", "N"), ("rush_hour", "R")):
            hit = next(r for r in rows if r["source"] == origin and r["scenario"] == cond and r["k"] == 1 and r["f"] == 1)
            if hit["status"] == "ok":
                texts.append(f"{short}: finite")
            elif hit["status"] == "insufficient_sites":
                texts.append(f"{short}: insufficient")
            elif hit["status"] == "infinite_baseline":
                texts.append(f"{short}: infeasible")
            else:
                texts.append(f"{short}: {hit['status']}")
        strip.text(i, 0.55, "\n".join(texts), ha="center", va="center", fontsize=5.5, color=INK)
    for spine in strip.spines.values():
        spine.set_color(GRID)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.90, bottom=0.16, hspace=0.12)
    _save(fig, out)


def _md(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines) + "\n"


def write_tables(v1_audit, v2, rows, tables_dir: Path, correctness: dict):
    tables_dir.mkdir(parents=True, exist_ok=True)
    dash = "—"
    protocol = json.loads((ROOT / "configs/flagship/validation_v2/protocol.json").read_text(encoding="utf-8"))
    traces = json.loads((ROOT / "configs/flagship/validation_v2/traces.json").read_text(encoding="utf-8"))["traces"]

    t01 = []
    for family in ("local_low", "local_high", "mixed"):
        sub = [t for t in traces if t["family"] == family]
        ok = sum(1 for r in rows if r.get("family") == family and r.get("status") == "ok")
        scheduled = len(sub) * 6 * 3
        timed_changes = 0
        for trace in sub:
            hit = next(r for r in rows if r["trace_id"] == trace["trace_id"] and r["method"] == "index-topk" and r["timing_repeat"] == 0)
            timed_changes += (len(hit["phase_digests"]) - 1) - int(hit["work"]["noops"])
        t01.append([
            "validation_v2", family, 300, 5, 2, 4, 3, len(sub),
            sum(t["revisions"] for t in sub),
            timed_changes,
            3, scheduled, ok,
        ])
    t01.append(["validation_v1", "unique local descriptive", 300, 5, 2, 4, 3, 16, 1600, 760, 3, 240, 240])
    (tables_dir / "T01_design_and_coverage.md").write_text(
        _md(["Study", "Workload", "Budget (s)", "Step (s)", "k", "Origins", "Sites", "Traces (n)",
             "Nominal revisions", "Timed graph changes", "Repeats", "Scheduled jobs", "Successful jobs"], t01),
        encoding="utf-8",
    )

    t02 = []
    primary = v2["primary_mixed_cached_demand_over_cached_topk"]
    mech = v2["mechanism_log_ratio_change"]
    t02.append(["mixed primary", "cached demand / cached top-k", primary["n"],
                f"{primary['median']:.3f}" if primary["median"] is not None else dash,
                primary["wins"], primary["ties"], primary["losses"],
                f"{primary['range'][0]:.3f}–{primary['range'][1]:.3f}" if primary["range"] else dash])
    t02.append(["local mechanism", "median log change of rebuild/top-k", mech["n"],
                f"{mech['median']:.3f}" if mech["median"] is not None else dash,
                dash, dash, dash,
                f"{mech['range'][0]:.3f}–{mech['range'][1]:.3f}" if mech["range"] else dash])
    for block in v2["blocks"]:
        if not block.get("complete"):
            t02.append([block["block_id"], "incomplete", dash, dash, dash, dash, dash, dash])
            continue
        t02.append([
            block["block_id"], "low rebuild/top-k", 1,
            f"{block['local_low']['rebuild_over_topk']:.3f}", dash, dash, dash, dash,
        ])
        t02.append([
            block["block_id"], "high rebuild/top-k", 1,
            f"{block['local_high']['rebuild_over_topk']:.3f}", dash, dash, dash, dash,
        ])
        t02.append([
            block["block_id"], "mixed cached demand/cached top-k", 1,
            f"{block['mixed']['cached_demand_over_cached_topk']:.3f}", dash, dash, dash, dash,
        ])
    (tables_dir / "T02_lifecycle.md").write_text(
        _md(["Panel", "Contrast", "n", "Median ratio", "Wins", "Ties", "Losses", "Range"], t02),
        encoding="utf-8",
    )

    t03 = correctness["rows"]
    (tables_dir / "T03_correctness.md").write_text(
        _md(["Check", "Reference", "Scope", "Unit", "Expected", "Observed", "Mismatches", "Unresolved", "Status"], t03),
        encoding="utf-8",
    )

    t04 = []
    for row in rows:
        if row.get("timing_repeat") != 0 or row.get("status") != "ok":
            continue
        cache = row.get("cache_costs") or {}
        t04.append([
            row["family"], row["trace_id"], row["method"],
            f"{row['cold_ms']:.3f}", f"{row['update_ms']:.3f}", f"{row['query_ms']:.3f}",
            row["work"].get("changed_arcs", dash),
            cache.get("hits", dash), cache.get("evictions", dash),
            f"{row['peak_rss_mib']:.3f}" if row.get("peak_rss_mib") is not None else dash,
        ])
    (tables_dir / "T04_work_and_memory.md").write_text(
        _md(["Workload", "Trace", "Method", "Cold (ms)", "Update (ms)", "Query (ms)",
             "Changed arcs", "Cache hits", "Evictions", "Peak RSS (MiB)"], t04),
        encoding="utf-8",
    )

    app = json.loads((ROOT / "results/flagship/application/rows.json").read_text(encoding="utf-8"))
    t05 = []
    for cond in ("normal", "rush_hour"):
        for k, f in ((1, 0), (1, 1), (2, 0), (2, 1)):
            sub = [r for r in app if r["scenario"] == cond and r["k"] == k and r["f"] == f]
            finite = [r["Delta_R"] / 10 for r in sub if r.get("Delta_R") is not None]
            t05.append([
                cond, k, f, len(sub),
                sum(1 for r in sub if r["status"] == "infinite_baseline"),
                sum(1 for r in sub if r["status"] == "insufficient_sites"),
                sum(1 for r in sub if r["status"] not in {"ok", "infinite_baseline", "insufficient_sites"}),
                len(finite),
                f"{min(finite):.2f}" if finite else dash,
                f"{statistics.median(finite):.2f}" if finite else dash,
                f"{max(finite):.2f}" if finite else dash,
            ])
    (tables_dir / "T05_accessibility.md").write_text(
        _md(["Condition", "k", "f", "Origins", "Baseline infeasible", "Insufficient sites",
             "Failed", "Finite n", "Min premium (Wh)", "Median premium (Wh)", "Max premium (Wh)"], t05),
        encoding="utf-8",
    )

    t06 = []
    for block in v2["blocks"]:
        if not block.get("complete"):
            t06.append([block["block_id"], block.get("road"), "incomplete", dash, dash, dash, dash, dash, dash])
            continue
        t06.append([
            block["block_id"], block["road"], "complete",
            block["local_low"]["effective"], block["local_high"]["effective"],
            block["local_low"]["answer_changes"], block["local_high"]["answer_changes"],
            f"{block['local_low']['rebuild_over_topk']:.3f}",
            f"{block['local_high']['rebuild_over_topk']:.3f}",
            f"{block['mixed']['cached_demand_over_cached_topk']:.3f}",
            f"{block.get('log_ratio_change', float('nan')):.3f}",
        ])
    loo = v2.get("leave_one_block_out") or []
    for item in loo:
        t06.append(["leave-one-block", item["left_out"], "sensitivity", dash, dash, dash, dash, dash, dash,
                    f"{item['median']:.3f}" if item.get("median") is not None else dash, dash])
    (tables_dir / "T06_matched_comparisons.md").write_text(
        _md(["Block", "Road", "Status", "Low graph changes", "High graph changes",
             "Low answer changes", "High answer changes", "Low rebuild/top-k",
             "High rebuild/top-k", "Mixed cached demand/cached top-k", "Log ratio change"], t06),
        encoding="utf-8",
    )

    captions = [
        ["F01", "Figure", "Tiny DAG repair",
         "Computed labels before and after one rewiring. Teal marks one currently feasible witness. Illustrative only.",
         "fixture_repair_example", "Not a Casablanca measurement."],
        ["F02", "Figure", "Label compression",
         "Placement-median label reduction at k=2 and 300 s. Zero at three curated sites. Inventories above three add hypothetical sites.",
         "compression_300s.json", "Summary-only; not a RAM claim."],
        ["F03", "Figure", "Paired ratios",
         "Left: validation_v1 fastest-competitor/index ratios. Right: validation_v2 matched blocks. Above 1 favors the denominator method named in the legend. Log scale with a 1× line.",
         "run_validation_v1_fair and run_validation_v2", "v1 and v2 are separate studies."],
        ["F04", "Figure", "Matched graph and answer changes",
         "Low/high pairs within each origin-road block. Counts are revisions, not independent traffic draws.",
         "run_validation_v2", "One block missed the high-change target and is retained."],
        ["F05", "Figure", "Prefix ratios",
         "Median method/uncached-topk ratio at measured prefixes. Bands are min–max across traces. No interpolated crossover.",
         "run_validation_v2 prefixes", "Spread is across controlled blocks."],
        ["F06", "Figure", "Outage premiums",
         "Finite k=1, f=1 premiums in Wh for eight origins. Status strip separates finite, insufficient, and infeasible cases.",
         "application/rows.json", "Rush median among four finite origins is 190.95 Wh."],
        ["T00", "Table", "Asset index", "Captions, sources, and limits.", "this folder", "Dash means unavailable."],
        ["T01", "Table", "Design and coverage", "v2 matched design; v1 shown separately.", "frozen configs and rows", "Probe counts are pre-timing."],
        ["T02", "Table", "Lifecycle contrasts", "Median over repeats, then paired ratios.", "run_validation_v2 summary", "Repeats are not independent units."],
        ["T03", "Table", "Correctness", "Derived from audit records, not file existence.", "validation_v2 audits", "Exhaustive city enumeration was not performed."],
        ["T04", "Table", "Work and memory", "Repeat-0 rows. RSS measured after the timed lifecycle.", "run_validation_v2 rows", "Components need not add as medians."],
        ["T05", "Table", "Accessibility", "Statuses reconcile to eight origins. Scale 10 ticks/Wh.", "application/rows.json", "Modeled deletions only."],
        ["T06", "Table", "Matched blocks", "One row per block plus leave-one-block sensitivity.", "run_validation_v2 summary", "Incomplete blocks would be marked."],
    ]
    (tables_dir / "T00_asset_index.md").write_text(
        _md(["ID", "Kind", "Placement", "Caption", "Source", "Limits"], captions),
        encoding="utf-8",
    )
    _ = protocol
    _ = v1_audit


def _correctness_rows():
    real = json.loads((ROOT / "results/flagship/validation_v2/real_network_audit.json").read_text(encoding="utf-8"))
    mixed = json.loads((ROOT / "results/flagship/validation_v2/mixed_digest_audit.json").read_text(encoding="utf-8"))
    v1 = json.loads((ROOT / "results/flagship/validation_v2/v1_offline_audit.json").read_text(encoding="utf-8"))
    dev = json.loads((ROOT / "results/flagship/validation_v2/development_mixed_check.json").read_text(encoding="utf-8"))
    summary = json.loads((ROOT / "results/flagship/validation_v2/run_validation_v2/summary.json").read_text(encoding="utf-8"))
    verify = summary.get("verify") or {}
    rows = [
        ["v1 campaign verification", "manifest keys and reconstructed hashes", "run_validation_v1_fair", "job",
         389, v1["coverage"]["ok"], 0 if v1["status"] == "PASS" else 1, 0, v1["verify"]["status"]],
        ["v2 campaign verification", "manifest keys, digests, prefixes, component sums", "run_validation_v2", "job",
         verify.get("n_expected_jobs", "—"), verify.get("n_ok", "—"),
         0 if verify.get("status") == "VERIFIED" else len(verify.get("errors") or []),
         0, verify.get("status", "—")],
        ["Fresh mixed reachable graphs", "absolute-field expansion", "6 historical mixed traces", "repeated-key group",
         mixed["n_repeated_key_groups_checked"], mixed["n_repeated_key_groups_checked"],
         mixed["unresolved_fresh_mismatches"], 0, mixed["status"]],
        ["Real-network independent certificate", "max-charge forward probes on a fresh graph",
         "selected v1 phases including rush and return", "origin-phase",
         real["n_records"], real["n_records"], len(real["mismatches"]), 0, real["status"]],
        ["Witness replay", "forward sample replay", "same real-network subset", "witness",
         real["witness_replayed"], real["witness_ok"], real["witness_replayed"] - real["witness_ok"], 0,
         "PASS" if real["witness_ok"] == real["witness_replayed"] else "FAIL"],
        ["Exhaustive city enumeration", "SOC sweep", "same subset", "origin-phase",
         real["n_records"], 0, 0, real["n_records"], "NOT_ATTEMPTED"],
        ["Direct versus queued cache", "same demand backend", "4 v1 mixed schedules", "trace",
         4, sum(1 for r in dev["rows"] if r["outputs_agree"]), 0 if dev["status"] == "OK" else 1, 0, dev["status"]],
    ]
    return {"rows": rows}


def render(*, run_id: str = "run_validation_v2"):
    run_dir = ROOT / "results" / "flagship" / "validation_v2" / run_id
    summary_path = run_dir / "summary.json"
    if not summary_path.is_file():
        raise RuntimeError(f"missing prospective summary: {summary_path}")
    v2 = json.loads(summary_path.read_text(encoding="utf-8"))
    if v2.get("status") != "OK":
        raise RuntimeError("refusing to render unverified v2 summary")
    rows = [json.loads(line) for line in (run_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    historical = audit_offline()
    if historical["status"] != "PASS":
        raise RuntimeError("historical offline audit failed")
    v1 = json.loads((ROOT / "results/flagship/validation_v1/run_validation_v1_fair/summary.json").read_text(encoding="utf-8"))
    fig_dir = STAGING / "figures"
    tab_dir = STAGING / "tables"
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig_f01(fig_dir / "F01_exact_repair.png")
    fig_f02(historical, fig_dir / "F02_label_compression.png")
    fig_f03(v1, v2, fig_dir / "F03_paired_performance.png")
    fig_f04(v2, fig_dir / "F04_effective_updates.png")
    fig_f05(rows, fig_dir / "F05_amortization.png")
    fig_f06(fig_dir / "F06_outage_premium.png")
    write_tables(historical, v2, rows, tab_dir, _correctness_rows())
    checks = {}
    for png in sorted(fig_dir.glob("*.png")):
        info = _png_info(png)
        if info["width"] < 1800 or info["bytes"] < 1000:
            raise RuntimeError(f"PNG failed size check: {png}")
        checks[png.name] = info
    for md in tab_dir.glob("*.md"):
        text = md.read_text(encoding="utf-8")
        if "|" not in text or "![" in text:
            raise RuntimeError(f"invalid table {md}")
    dest_f = ASSETS / "figures"
    dest_t = ASSETS / "tables"
    dest_f.mkdir(parents=True, exist_ok=True)
    dest_t.mkdir(parents=True, exist_ok=True)
    for path in list(dest_f.glob("*")) + list(dest_t.glob("*")):
        path.unlink()
    for path in fig_dir.glob("*.png"):
        (dest_f / path.name).write_bytes(path.read_bytes())
    for path in tab_dir.glob("*.md"):
        (dest_t / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    write_lf_json(ROOT / "results/flagship/validation_v2/asset_checksums.json", checks)
    return {"status": "PASS", "pngs": list(checks)}
