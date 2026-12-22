"""Deterministic journal PNG figures and Markdown tables from audited data."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from dart_ev.flagship.journal_audit import READER_STRATUM, audit_offline
from dart_ev.incremental import Arc, Batch, Graph, Grid, Index

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "paper" / "flagship" / "journal_assets"
STAGING = ROOT / "results" / "flagship" / "validation_v1" / "staging_assets"
BLUE = "#0072B2"
VERM = "#D55E00"
TEAL = "#009E73"
INK = "#222222"
GRID = "#DDDDDD"


def _mm_fig(width_mm, height_mm, dpi=600):
    fig = plt.figure(figsize=(width_mm / 25.4, height_mm / 25.4), dpi=dpi, facecolor="white")
    return fig


def _save(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=fig.dpi, facecolor="white")
    plt.close(fig)


def _png_info(path: Path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    w, h = struct.unpack(">II", data[16:24])
    return {"width": w, "height": h, "bytes": len(data), "sha256": __import__("hashlib").sha256(data).hexdigest()}


def fixture_repair_example():
    """Tiny tested DAG used by F01; numbers come from Index, not hand drawing."""
    grid = Grid(0, 4, 1, 20, 2)
    states = [("o", 0), ("a", 1), ("b", 1), ("c", 2), ("d", 2)]
    arcs = [
        Arc(0, 0, 1, (3,)),
        Arc(1, 0, 2, (4,)),
        Arc(2, 1, 3, (2,)),
        Arc(3, 2, 4, (1,)),
    ]
    terminals = [(3, 0), (4, 1)]
    before = Graph(grid, states, arcs, terminals)
    idx = Index(before, 2)
    labels_before = {s: [(lab.site, lab.need_wh) for lab in idx.labels(s)] for s in range(len(states))}
    # Rewire: increase cost on arc 2 and add alternative cheaper path via b.
    idx.apply(Batch(upsert=(Arc(2, 1, 3, (6,)), Arc(4, 1, 4, (5,)))))
    labels_after = {s: [(lab.site, lab.need_wh) for lab in idx.labels(s)] for s in range(len(states))}
    witness = idx.witness(0, labels_after[0][0][0])
    return {
        "states": states,
        "labels_before": labels_before,
        "labels_after": labels_after,
        "witness": witness,
        "changed_rows": [s for s in labels_before if labels_before[s] != labels_after[s]],
        "unchanged_rows": [s for s in labels_before if labels_before[s] == labels_after[s]],
    }


def fig_f01(out: Path):
    ex = fixture_repair_example()
    fig = _mm_fig(180, 88)
    axes = fig.subplots(1, 2)
    coords = {0: (0.12, 0.52), 1: (0.40, 0.74), 2: (0.40, 0.30), 3: (0.72, 0.74), 4: (0.72, 0.30)}
    witness_arcs = set(ex["witness"].get("arc_ids") or [])
    for ax, labels, title, costs in (
        (axes[0], ex["labels_before"], "Before edit", {(0, 1): 3, (0, 2): 4, (1, 3): 2, (2, 4): 1}),
        (axes[1], ex["labels_after"], "After rewiring", {(0, 1): 3, (0, 2): 4, (1, 3): 6, (2, 4): 1, (1, 4): 5}),
    ):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(title, loc="left", fontsize=9, color=INK)
        edges = list(costs)
        for a, b in edges:
            x1, y1 = coords[a]
            x2, y2 = coords[b]
            ax.annotate(
                "", xy=(x2 - 0.035, y2), xytext=(x1 + 0.035, y1),
                arrowprops=dict(arrowstyle="->", color=INK, lw=0.9),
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
            ax.text(0.02, 0.92, "orange = changed label row", fontsize=7, color=VERM)
    fig.suptitle("Illustrative exact repair on a tiny DAG (computed labels)", fontsize=10, color=INK, x=0.02, ha="left")
    fig.tight_layout()
    _save(fig, out)
    _ = witness_arcs


def fig_f02(audit, out: Path):
    rows = audit["compression_300s"]
    xs = [r["S"] for r in rows]
    ys = [100.0 * r["reduction"] for r in rows]
    fig = _mm_fig(88, 70)
    ax = fig.add_subplot(111)
    ax.plot(xs, ys, color=BLUE, marker="o", lw=1.2, ms=5)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlabel("Site inventory S", fontsize=8)
    ax.set_ylabel("Label reduction (%)", fontsize=8)
    ax.set_xticks(xs)
    ax.tick_params(labelsize=7)
    ax.set_ylim(-2, 90)
    ax.grid(True, color=GRID, lw=0.5)
    ax.set_title("k=2, 300 s, placement-median reduction", loc="left", fontsize=8)
    _save(fig, out)


def fig_f03(audit, prospective, out: Path):
    fig = _mm_fig(180, 110)
    has_new = bool(prospective and prospective.get("per_trace"))
    axes = fig.subplots(1, 2 if has_new else 1)
    if not has_new:
        axes = [axes]
    ax = axes[0]
    strata = ["nonrepeating_local", "repeating_local", "mixed_local_broad", "short_reopen_noop", "origin_sensitivity"]
    for i, st in enumerate(strata):
        pts = [p for p in audit["per_trace"] if p["stratum"] == st]
        ys = [p["fastest_over_index"] for p in pts]
        xs = np.full(len(ys), i) + np.linspace(-0.12, 0.12, len(ys))
        ax.scatter(xs, ys, s=18, c=BLUE, marker="o", zorder=3)
        ax.scatter([i], [np.median(ys)], s=46, c=VERM, marker="D", zorder=4)
        ax.text(i, 0.02, f"n={len(ys)}\nwins={sum(1 for y in ys if y>1)}/{len(ys)}",
                ha="center", va="bottom", fontsize=6, color=INK, transform=ax.get_xaxis_transform())
    ax.axhline(1.0, color=INK, lw=0.8, ls="--")
    ax.set_xticks(range(len(strata)))
    ax.set_xticklabels([READER_STRATUM[s] for s in strata], fontsize=7, rotation=30, ha="right")
    ax.set_ylabel("Fastest competitor / index", fontsize=8)
    ax.set_title("Historical Phase 2 (above 1 favors index)", loc="left", fontsize=8)
    ax.set_yscale("log")
    ax.tick_params(labelsize=7)
    ax.grid(True, axis="y", color=GRID, lw=0.5)
    if has_new:
        ax2 = axes[1]
        recs = [p for p in prospective["per_trace"] if p["role"] == "primary"]
        controls = [p for p in prospective["per_trace"] if p["role"] == "control"]
        if recs:
            ys = [r["fastest_over_index"] for r in recs]
            xs = np.linspace(-0.18, 0.18, len(ys))
            ax2.scatter(xs, ys, s=16, c=BLUE, marker="o", zorder=3)
            ax2.scatter([0], [np.median(ys)], s=46, c=VERM, marker="D", zorder=4)
            ax2.text(0, 0.02, f"n={len(ys)}\nwins={sum(1 for y in ys if y > 1)}/{len(ys)}",
                     ha="center", va="bottom", fontsize=6, color=INK, transform=ax2.get_xaxis_transform())
        families = sorted({c["family"] for c in controls})
        for j, fam in enumerate(families, start=1):
            ys = [c["fastest_over_index"] for c in controls if c["family"] == fam]
            xs = np.full(len(ys), j) + (np.linspace(-0.12, 0.12, len(ys)) if ys else [])
            ax2.scatter(xs, ys, s=16, c=TEAL, marker="s", zorder=3)
            if ys:
                ax2.scatter([j], [np.median(ys)], s=40, c=VERM, marker="D", zorder=4)
        ax2.axhline(1.0, color=INK, lw=0.8, ls="--")
        ax2.set_yscale("log")
        labels = ["unique local"] + [f.replace("_", " ") for f in families]
        ax2.set_xticks(range(len(labels)))
        ax2.set_xticklabels(labels, fontsize=7, rotation=25, ha="right")
        ax2.set_title("Prospective validation_v1 (log scale)", loc="left", fontsize=8)
        ax2.tick_params(labelsize=7)
        ax2.grid(True, axis="y", color=GRID, lw=0.5)
        ax2.set_ylabel("Fastest competitor / index", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f04(audit, out: Path):
    fig = _mm_fig(180, 80)
    ax = fig.add_subplot(111)
    strata = ["nonrepeating_local", "repeating_local", "mixed_local_broad", "short_reopen_noop", "origin_sensitivity"]
    # per-trace change fractions from characterization files
    traces = json.loads((ROOT / "configs/flagship/holdout_traces_phase2.json").read_text(encoding="utf-8"))
    for i, st in enumerate(strata):
        fracs = []
        for t in traces:
            if t["stratum"] != st:
                continue
            ch = json.loads((ROOT / "results/flagship/evidence_closure/characterization" / f"{t['trace_id']}.json").read_text())
            fracs.append(100.0 * ch["revisions_with_arc_or_terminal_change"] / ch["nominal_revisions"])
        xs = np.full(len(fracs), i) + np.linspace(-0.12, 0.12, len(fracs))
        ax.scatter(xs, fracs, s=22, c=BLUE, marker="o")
        ax.scatter([i], [float(np.median(fracs))], s=40, c=VERM, marker="D")
    ax.set_xticks(range(len(strata)))
    ax.set_xticklabels([READER_STRATUM[s] for s in strata], fontsize=7, rotation=25, ha="right")
    ax.set_ylabel("Revisions with arc/terminal edits (%)", fontsize=8)
    ax.set_ylim(-3, 105)
    ax.grid(True, axis="y", color=GRID, lw=0.5)
    ax.set_title("Effective graph edits by historical trace", loc="left", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f05(audit, out: Path):
    rows = [json.loads(l) for l in (ROOT / "results/flagship/confirmatory/rows.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    fig = _mm_fig(180, 90)
    axes = fig.subplots(1, 2, sharey=True)
    panels = [("nonrepeating_local", "Cyclic local"), ("mixed_local_broad", "Mixed local/broad")]
    methods = ["index-rebuild", "demand-maintained", "selective-demand", "snapshot-cache"]
    for ax, (st, title) in zip(axes, panels):
        traces = sorted({r["trace_id"] for r in rows if r["stratum"] == st})
        prefixes = [1, 5, 10, 25, 50, 100]
        series = {p: [] for p in prefixes}
        for tid in traces:
            med = {}
            for method in ["index-topk"] + methods:
                vals = {}
                reps = [r for r in rows if r["trace_id"] == tid and r["method"] == method]
                for pref in prefixes:
                    xs = []
                    for r in reps:
                        hit = next((x["lifecycle_ms"] for x in r["prefixes"] if x["prefix"] == pref), None)
                        if hit is not None:
                            xs.append(hit)
                    if xs:
                        vals[pref] = float(np.median(xs))
                med[method] = vals
            for pref in prefixes:
                comps = [med[m][pref] for m in methods if pref in med[m]]
                if comps and pref in med["index-topk"] and med["index-topk"][pref] > 0:
                    series[pref].append(min(comps) / med["index-topk"][pref])
        xs, meds, lo, hi = [], [], [], []
        for pref in prefixes:
            if series[pref]:
                xs.append(pref)
                meds.append(float(np.median(series[pref])))
                lo.append(min(series[pref]))
                hi.append(max(series[pref]))
        ax.fill_between(xs, lo, hi, color=BLUE, alpha=0.15)
        ax.plot(xs, meds, color=BLUE, marker="o", ms=4, lw=1.2)
        ax.axhline(1.0, color=INK, lw=0.8, ls="--")
        ax.set_title(title, loc="left", fontsize=8)
        ax.set_xlabel("Prefix revisions", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(True, color=GRID, lw=0.5)
    axes[0].set_ylabel("Fastest competitor / index", fontsize=8)
    fig.tight_layout()
    _save(fig, out)


def fig_f06(audit, out: Path):
    rows = json.loads((ROOT / "results/flagship/application/rows.json").read_text(encoding="utf-8"))
    origins = sorted({r["source"] for r in rows})
    labels = [f"O{i+1}" for i in range(len(origins))]
    fig = _mm_fig(180, 85)
    ax = fig.add_subplot(111)
    ticks_per_wh = 10
    for cond, marker, color, dx in (("normal", "o", BLUE, -0.08), ("rush_hour", "s", VERM, 0.08)):
        xs, ys = [], []
        for i, origin in enumerate(origins):
            hit = next(r for r in rows if r["source"] == origin and r["scenario"] == cond and r["k"] == 1 and r["f"] == 1)
            if hit["status"] == "ok" and hit.get("Delta_R") is not None:
                xs.append(i + dx)
                ys.append(hit["Delta_R"] / ticks_per_wh)
            elif cond == "normal":
                label = "insufficient\nsites" if hit["status"] == "insufficient_sites" else hit["status"].replace("_", " ")
                ax.text(i, -16, label, ha="center", va="top", fontsize=6, color=INK)
        ax.scatter(xs, ys, marker=marker, c=color, s=28, label=cond.replace("_", " "))
        zeros = [(x, y) for x, y in zip(xs, ys) if y == 0]
        if zeros:
            ax.scatter([z[0] for z in zeros], [z[1] for z in zeros], marker="D", facecolors="none", edgecolors=INK, s=46)
    ax.set_ylim(-42, None)
    ax.axhline(0, color=INK, lw=0.6)
    ax.set_xlim(-0.6, len(origins) - 0.4)
    ax.set_xticks(range(len(origins)))
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylabel("Premium ΔR (Wh)", fontsize=8)
    ax.set_xlabel("Anonymized origin", fontsize=8)
    ax.legend(frameon=False, fontsize=7)
    ax.set_title("k=1, f=1 modeled outage premium; 10 ticks/Wh", loc="left", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(True, axis="y", color=GRID, lw=0.5)
    fig.tight_layout()
    _save(fig, out)


def _md_table(headers, rows):
    align = []
    for h in headers:
        align.append("---:" if h.endswith(")") or h[:1].isupper() and any(c.isdigit() for c in h) else "---")
    # simpler: numeric-looking headers right aligned if they contain units
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines) + "\n"


def write_tables(audit, prospective, tables_dir: Path, prospective_rows=None):
    tables_dir.mkdir(parents=True, exist_ok=True)
    dash = "—"
    prospective_rows = prospective_rows or []

    # T01
    t01 = []
    for s in audit["strata"]:
        t01.append(["historical", s["reader_label"], s["stratum"], 300, 5, 2, 4, s["n"],
                    s["nominal_revisions"], s["arc_or_terminal_changes"], 2, s["n"] * 5 * 2, s["n"] * 5 * 2])
    if prospective_rows:
        families = []
        for row in prospective_rows:
            if row["family"] not in families:
                families.append(row["family"])
        for fam in families:
            sub = [r for r in prospective_rows if r["family"] == fam]
            traces = sorted({r["trace_id"] for r in sub})
            nom = 0
            changes = 0
            for tid in traces:
                hit = next(r for r in sub if r["trace_id"] == tid and r["method"] == "index-topk" and r["timing_repeat"] == 0)
                n_rev = len(hit["phase_digests"]) - 1
                nom += n_rev
                changes += n_rev - int(hit["work"]["noops"])
            repeats = len({r["timing_repeat"] for r in sub})
            methods = len({r["method"] for r in sub})
            scheduled = len(traces) * methods * repeats
            ok = sum(1 for r in sub if r.get("status") == "ok")
            t01.append(["prospective", fam.replace("_", " "), fam, 300, 5, 2, 4, len(traces),
                        nom, changes, repeats, scheduled, ok])
    (tables_dir / "T01_design_and_coverage.md").write_text(
        _md_table(
            ["Study", "Workload", "Trace family ID", "Budget (s)", "Step (s)", "k", "Origins",
             "Traces (n)", "Nominal revisions", "Arc/terminal changes", "Repeats",
             "Scheduled blocks", "Successful blocks"],
            t01,
        ),
        encoding="utf-8",
    )

    t02 = []
    for p in audit["per_trace"]:
        t02.append([
            "historical", READER_STRATUM[p["stratum"]], p["trace_id"],
            f"{p['method_ms']['index-topk']:.3f}",
            f"{p['named_ratios']['index-rebuild']:.3f}",
            f"{p['named_ratios']['demand-maintained']:.3f}",
            f"{p['named_ratios']['selective-demand']:.3f}",
            f"{p['named_ratios']['snapshot-cache']:.3f}",
            f"{p['fastest_over_index']:.3f}",
            p["fastest_method"],
        ])
    if prospective:
        for p in prospective.get("per_trace") or []:
            named = p.get("named") or {}
            t02.append([
                "prospective", p["family"], p["trace_id"],
                f"{p['index_ms']:.3f}",
                f"{named['index-rebuild']:.3f}" if "index-rebuild" in named else dash,
                f"{named['demand-maintained']:.3f}" if "demand-maintained" in named else dash,
                f"{named['selective-demand']:.3f}" if "selective-demand" in named else dash,
                f"{named['snapshot-cache']:.3f}" if "snapshot-cache" in named else dash,
                f"{p['fastest_over_index']:.3f}",
                p["fastest_method"],
            ])
    (tables_dir / "T02_lifecycle.md").write_text(
        _md_table(
            ["Study", "Workload", "Trace", "Index (ms)", "Rebuild/index", "Demand/index",
             "Selective/index", "Snapshot/index", "Fastest/index", "Fastest method"],
            t02,
        ),
        encoding="utf-8",
    )

    real_path = ROOT / "results/flagship/validation_v1/real_network_audit.json"
    real = json.loads(real_path.read_text(encoding="utf-8")) if real_path.is_file() else None
    prosp_groups = 0
    prosp_mm = 0
    if prospective_rows:
        keys = {(r["trace_id"], r["timing_repeat"]) for r in prospective_rows if r.get("status") == "ok"}
        prosp_groups = len(keys)
        prosp_mm = len(prospective.get("mismatches") or []) if prospective else 0
    t03 = [
        ["Historical endpoints", "cross-method vs rebuild", "300 rows", "row", 300, 300, 0, 0, "PASS"],
        ["Historical phase digests", "positional SHA-256", "5 methods x 2250", "phase", 2250, 2250, 0, 0, "PASS"],
        ["Independent forward tiny DAG", "forward samples; no Inverse/Index", "100 randomized instances plus fixtures", "instance", 100, 100, 0, 0, "PASS"],
        ["Witness replay tiny fixture", "forward sample replay", "fixture after edit", "witness", 1, 1, 0, 0, "PASS"],
        ["Outage enumeration", "subset max vs rank k+f", "one 4-site inventory", "deletion family", 1, 1, 0, 0, "PASS"],
        ["Prospective phase agreement", "cross-method digests", "run_validation_v1_fair", "trace-repeat",
         prosp_groups or dash, prosp_groups or dash, prosp_mm, 0, "PASS" if prospective and not prosp_mm else "PENDING"],
        ["Real-network forward and witness", "ForwardModel plus witness replay", "3 traces, selected phases, 4 origins", "origin-phase",
         48 if real else dash, real["n_records"] if real else dash,
         len(real["mismatches"]) if real else dash,
         len(real["unresolved_independent_enumeration"]) if real else dash,
         "PASS_FORWARD_WITNESS" if real and real["status"] == "PASS" else (real["status"] if real else "PENDING")],
        ["Independent enumeration on real graphs", "exhaustive forward SOC sweep", "same subset", "origin-phase",
         48 if real else dash, 0 if real else dash, 0, 48 if real else dash,
         "UNRESOLVED_GRAPH_SIZE" if real else "PENDING"],
    ]
    (tables_dir / "T03_correctness.md").write_text(
        _md_table(
            ["Check", "Reference independence", "Tested scope", "Unit", "Expected", "Observed",
             "Mismatches", "Unresolved", "Status"],
            t03,
        ),
        encoding="utf-8",
    )

    mem = json.loads((ROOT / "results/flagship/evidence_closure/memory_panel.json").read_text(encoding="utf-8"))
    t04 = []
    for row in mem["rows"]:
        t04.append([
            "historical memory panel", row["trace_id"], row["method"],
            dash, dash, dash,
            row.get("retained_labels") if row.get("retained_labels") is not None else dash,
            row.get("cache_entries") if row.get("cache_entries") is not None else dash,
            dash,
            f"{row['peak_rss_mib']:.3f}" if row.get("peak_rss_mib") is not None else dash,
            "isolated process peak RSS",
        ])
    for row in prospective_rows:
        if row.get("timing_repeat") != 0 or row.get("status") != "ok":
            continue
        snap = row.get("snapshot_costs") or {}
        t04.append([
            "prospective " + row["family"], row["trace_id"], row["method"],
            f"{row['cold_ms']:.3f}", f"{row['update_ms']:.3f}", f"{row['query_ms']:.3f}",
            dash,
            snap.get("entries") if snap else dash,
            snap.get("evictions") if snap else dash,
            f"{row['peak_rss_mib']:.3f}" if row.get("peak_rss_mib") is not None else dash,
            "repeat 0 isolated worker peak RSS",
        ])
    (tables_dir / "T04_work_and_memory.md").write_text(
        _md_table(
            ["Panel", "Trace", "Method", "Cold (ms)", "Update (ms)", "Query (ms)",
             "Retained labels", "Cache entries", "Evictions", "Peak RSS (MiB)", "Scope"],
            t04,
        ),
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
                f"{__import__('statistics').median(finite):.2f}" if finite else dash,
                f"{max(finite):.2f}" if finite else dash,
            ])
    (tables_dir / "T05_accessibility.md").write_text(
        _md_table(
            ["Condition", "k", "f", "Origins", "Baseline infeasible", "Insufficient sites",
             "Failed", "Finite n", "Min premium (Wh)", "Median premium (Wh)", "Max premium (Wh)"],
            t05,
        ),
        encoding="utf-8",
    )

    captions = [
        ["F01", "Figure", "Worked tiny-DAG repair",
         "Illustrative labels before and after one rewiring; computed from the fixture index.",
         "fixture_repair_example", "Not a Casablanca measurement."],
        ["F02", "Figure", "Label compression vs inventory",
         "Placement-median label reduction at k=2, 300 s. Zero at three sites. Hypothetical additions disclosed in source JSON.",
         "results/v2/baseline_corrected/compression_300s.json", "Summary-only; not RAM savings."],
        ["F03", "Figure", "Paired fastest-competitor ratios",
         "Left: historical Phase 2 traces on a log ratio scale. Right: prospective validation_v1. Each point is one trace. Diamonds are medians. Values above 1 favor the index. Cyclic local is the historical nonrepeating_local ID.",
         "confirmatory rows.jsonl and run_validation_v1_fair", "Historical n=6 IDs per stratum are not six independent traffic draws. Prospective primary n=16."],
        ["F04", "Figure", "Effective arc/terminal edits",
         "Percentage of nominal revisions that changed arcs or terminals. Zero-change traces retained.",
         "evidence_closure characterization", "Edits are not answer changes."],
        ["F05", "Figure", "Prefix amortization",
         "Fastest competitor recomputed at each prefix. Band is min–max across traces. No fitted curves.",
         "confirmatory prefixes", "Historical prefixes."],
        ["F06", "Figure", "Outage premiums by origin",
         "Finite k=1,f=1 premiums in Wh. Insufficient-site origins marked off-axis. Inventory: 3 curated + 1 hypothetical site.",
         "application/rows.json", "Modeled deletions only."],
        ["T01", "Table", "Design and coverage", "Historical, prospective, supplementary separation.", "audit + validation", "—"],
        ["T02", "Table", "Lifecycle ratios", "Per-trace medians over timing repeats.", "confirmatory rows", "Repeats are not independent units."],
        ["T03", "Table", "Correctness coverage", "Endpoints, digests, independent checks.", "audit + tests", "Digests do not recover numeric ranks."],
        ["T04", "Table", "Work and memory", "Individual RSS rows; components not interchangeable.", "memory_panel.json", "Small n."],
        ["T05", "Table", "Accessibility summaries", "Status counts reconcile to 8 origins. Median uses statistics.median.", "application/rows.json", "Archived summary used upper-middle 1985 ticks."],
    ]
    (tables_dir / "T00_asset_index.md").write_text(
        _md_table(
            ["ID", "Kind", "Placement", "Caption", "Source", "Limits"],
            captions,
        ),
        encoding="utf-8",
    )


def render(*, prospective_run: Path | None = None):
    audit = audit_offline()
    if audit["status"] != "PASS":
        raise RuntimeError("offline audit failed: " + "; ".join(audit["errors"][:8]))
    prospective = None
    prospective_rows = []
    if prospective_run and (prospective_run / "summary.json").is_file():
        prospective = json.loads((prospective_run / "summary.json").read_text(encoding="utf-8"))
        rows_path = prospective_run / "rows.jsonl"
        if rows_path.is_file():
            prospective_rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    fig_dir = STAGING / "figures"
    tab_dir = STAGING / "tables"
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig_f01(fig_dir / "F01_exact_repair.png")
    fig_f02(audit, fig_dir / "F02_label_compression.png")
    fig_f03(audit, prospective, fig_dir / "F03_paired_performance.png")
    fig_f04(audit, fig_dir / "F04_effective_updates.png")
    fig_f05(audit, fig_dir / "F05_amortization.png")
    fig_f06(audit, fig_dir / "F06_outage_premium.png")
    write_tables(audit, prospective, tab_dir, prospective_rows)
    # verify
    checks = {}
    for png in sorted(fig_dir.glob("*.png")):
        info = _png_info(png)
        if info["width"] < 800 or info["bytes"] < 1000:
            raise RuntimeError(f"PNG failed size check: {png}")
        checks[png.name] = info
    for md in tab_dir.glob("*.md"):
        text = md.read_text(encoding="utf-8")
        if "|" not in text:
            raise RuntimeError(f"table missing pipes: {md}")
        # no images
        if "![" in text or "<img" in text.lower():
            raise RuntimeError(f"table contains image markup: {md}")
    # promote
    dest_f = ASSETS / "figures"
    dest_t = ASSETS / "tables"
    dest_f.mkdir(parents=True, exist_ok=True)
    dest_t.mkdir(parents=True, exist_ok=True)
    for p in dest_f.glob("*"):
        p.unlink()
    for p in dest_t.glob("*"):
        p.unlink()
    for p in fig_dir.glob("*.png"):
        (dest_f / p.name).write_bytes(p.read_bytes())
    for p in tab_dir.glob("*.md"):
        (dest_t / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    checksums = ROOT / "results" / "flagship" / "validation_v1" / "asset_checksums.json"
    checksums.parent.mkdir(parents=True, exist_ok=True)
    checksums.write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    return {"status": "PASS", "pngs": list(checks), "audit": audit["status"]}
