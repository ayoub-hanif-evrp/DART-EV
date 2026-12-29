"""Tables, figures, and findings inputs for the reviewer-extension campaign."""

from __future__ import annotations

import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "results" / "flagship" / "reviewer_extension" / "run_production"
OUT = ROOT / "results" / "flagship" / "reviewer_extension"
FIG = OUT / "figures"
TAB = OUT / "tables"

INK = "#222222"
GRID = "#e6e6e6"
REF = "#555555"
METHOD = {
    "index-topk": {"label": "Top-k repair", "color": "#0072B2", "marker": "o", "ls": "-", "face": "#0072B2"},
    "index-rebuild": {"label": "Top-k rebuild", "color": "#56B4E9", "marker": "o", "ls": "--", "face": "white"},
    "demand-maintained": {"label": "Maintained demand", "color": "#D55E00", "marker": "s", "ls": "-", "face": "#D55E00"},
    "selective-demand": {"label": "Selective demand", "color": "#E69F00", "marker": "D", "ls": "--", "face": "white"},
    "forward-binary": {"label": "Forward binary search", "color": "#009E73", "marker": "^", "ls": ":", "face": "white"},
}
MM = 1 / 25.4
W2 = 190 * MM


def style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 7,
        "axes.labelsize": 7,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "legend.fontsize": 6.2,
        "axes.linewidth": 0.6,
        "axes.edgecolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.4,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    })


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    for ext, kw in (("pdf", {}), ("png", {"dpi": 600})):
        fig.savefig(FIG / f"{name}.{ext}", **kw)
    plt.close(fig)


def read_rows():
    rows = []
    for path in sorted((RUN / "jobs").glob("*.json")):
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    return rows


def write_csv(name, fieldnames, rows):
    TAB.mkdir(parents=True, exist_ok=True)
    with (TAB / name).open("w", encoding="utf-8", newline="\n") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for row in rows:
            w.writerow(row)


def iqr(vals):
    if not vals:
        return None, None, None
    q = st.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0], vals[0], vals[0]]
    return st.median(vals), q[0], q[2]


def block_medians(rows, panel):
    groups = defaultdict(list)
    for r in rows:
        if r.get("status") == "ok" and r.get("panel") == panel:
            groups[(r["block_id"], r["n_queried"], r["method"])].append(r["lifecycle_ms"])
    return {k: st.median(v) for k, v in groups.items()}


def analyze():
    rows = read_rows()
    ok = [r for r in rows if r.get("status") == "ok"]
    primary = block_medians(ok, "primary")
    blocks = sorted({r["block_id"] for r in ok if r.get("panel") == "primary"})
    life_rows = []
    speed_rows = []
    fastest = defaultdict(lambda: defaultdict(int))
    for n in (1, 4, 16, 32):
        for method in METHOD:
            if method == "forward-binary":
                continue
            vals = [primary[(b, n, method)] / 1000 for b in blocks if (b, n, method) in primary]
            med, lo, hi = iqr(vals)
            life_rows.append({
                "panel": "primary", "n_queried": n, "method": method, "n_blocks": len(vals),
                "median_s": None if med is None else round(med, 4),
                "q1_s": None if lo is None else round(lo, 4),
                "q3_s": None if hi is None else round(hi, 4),
                "min_s": None if not vals else round(min(vals), 4),
                "max_s": None if not vals else round(max(vals), 4),
            })
        for b in blocks:
            times = {m: primary.get((b, n, m)) for m in METHOD if m != "forward-binary"}
            if any(v is None for v in times.values()):
                continue
            winner = min(times, key=times.get)
            fastest[n][winner] += 1
            for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
                speed_rows.append({
                    "panel": "primary", "block": b, "n_queried": n,
                    "contrast": f"{rival}/index-topk",
                    "ratio": round(times[rival] / times["index-topk"], 4),
                    "index_s": round(times["index-topk"] / 1000, 4),
                    "rival_s": round(times[rival] / 1000, 4),
                })
    write_csv("lifecycle_by_origins.csv",
              ["panel", "n_queried", "method", "n_blocks", "median_s", "q1_s", "q3_s", "min_s", "max_s"], life_rows)
    write_csv("paired_speedups.csv",
              ["panel", "block", "n_queried", "contrast", "ratio", "index_s", "rival_s"], speed_rows)

    # Break-even: smallest queried-origin count at which index-topk median lifecycle
    # is below a rival, reported per block rather than as a universal point.
    cross = []
    for rival in ("demand-maintained", "selective-demand", "index-rebuild"):
        for b in blocks:
            first = None
            flags = []
            for n in (1, 4, 16, 32):
                idx = primary.get((b, n, "index-topk"))
                oth = primary.get((b, n, rival))
                if idx is None or oth is None:
                    continue
                wins = idx < oth
                flags.append((n, wins, round(oth / idx, 4)))
                if wins and first is None:
                    first = n
            cross.append({
                "rival": rival, "block": b, "first_n_index_faster": first if first is not None else "",
                "ratios": ";".join(f"{n}:{ratio}" for n, _, ratio in flags),
                "index_faster_at": ";".join(str(n) for n, wins, _ in flags if wins),
            })
    write_csv("breakeven_by_block.csv",
              ["rival", "block", "first_n_index_faster", "index_faster_at", "ratios"], cross)

    # Component breakdown, median across blocks of block-median times.
    comp = []
    for n in (1, 4, 16, 32):
        for method in ("index-topk", "index-rebuild", "demand-maintained", "selective-demand"):
            cells = defaultdict(list)
            for r in ok:
                if r["panel"] == "primary" and r["n_queried"] == n and r["method"] == method:
                    cells[r["block_id"]].append(r)
            for field in ("cold_ms", "update_ms", "query_ms"):
                vals = [st.median([x[field] for x in rs]) / 1000 for rs in cells.values()]
                med, lo, hi = iqr(vals)
                comp.append({
                    "n_queried": n, "method": method, "component": field,
                    "median_s": None if med is None else round(med, 4),
                    "q1_s": None if lo is None else round(lo, 4),
                    "q3_s": None if hi is None else round(hi, 4),
                })
    write_csv("component_breakdown.csv",
              ["n_queried", "method", "component", "median_s", "q1_s", "q3_s"], comp)

    graphs = []
    for r in ok:
        if r["panel"] == "primary" and r["method"] == "index-topk" and r["timing_repeat"] == 0:
            graphs.append({
                "block": r["block_id"], "n_queried": r["n_queried"],
                "cold_states": r["cold_states"], "cold_arcs": r["cold_arcs"],
            })
    write_csv("graph_sizes.csv", ["block", "n_queried", "cold_states", "cold_arcs"], graphs)

    # Complement
    comp_med = block_medians(ok, "complement")
    comp_rows = []
    for b in sorted({r["block_id"] for r in ok if r["panel"] == "complement"}):
        for n in (1, 4, 32):
            for method in ("index-topk", "index-rebuild", "demand-maintained", "selective-demand"):
                if (b, n, method) in comp_med:
                    comp_rows.append({
                        "block": b, "n_queried": n, "method": method,
                        "median_s": round(comp_med[(b, n, method)] / 1000, 4),
                    })
    write_csv("complement_lifecycle.csv", ["block", "n_queried", "method", "median_s"], comp_rows)

    # Forward
    fwd = []
    for r in ok:
        if r["panel"] == "forward" or (
            r["panel"] == "primary" and r["block_id"] in {"rx-b00", "rx-b01"} and r["n_queried"] in {1, 4}
        ):
            fwd.append({
                "panel": r["panel"], "block": r["block_id"], "n_queried": r["n_queried"],
                "method": r["method"], "repeat": r["timing_repeat"],
                "lifecycle_s": round(r["lifecycle_ms"] / 1000, 4),
            })
    write_csv("forward_baseline.csv",
              ["panel", "block", "n_queried", "method", "repeat", "lifecycle_s"], fwd)

    # Mechanism from index-topk revisions, repeat 0, primary, queried volumes pooled
    # within block. Experimental unit remains the block.
    mech = []
    rev_path = RUN / "revisions.jsonl"
    revs = [json.loads(l) for l in rev_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    paired = {}
    for rev in revs:
        if rev["panel"] != "primary" or rev["timing_repeat"] != 0:
            continue
        paired[(rev["block_id"], rev["n_queried"], rev["revision"], rev["method"])] = rev
    for (block, n, revision, method), rev in paired.items():
        if method != "index-topk":
            continue
        reb = paired.get((block, n, revision, "index-rebuild"))
        if reb is None:
            continue
        denom = rev["states"] or 0
        alpha = (rev["recomputed"] or 0) / denom if denom else None
        changed_share = None
        if rev["recomputed"]:
            changed_share = (rev["changed_signatures"] or 0) / rev["recomputed"]
        speed = None
        if rev["update_ms"] and rev["update_ms"] > 0:
            speed = reb["update_ms"] / rev["update_ms"]
        mech.append({
            "block": block, "n_queried": n, "revision": revision,
            "alpha": None if alpha is None else round(alpha, 6),
            "changed_share": None if changed_share is None else round(changed_share, 6),
            "update_speedup": None if speed is None else round(speed, 4),
            "graph_noop": rev["graph_noop"],
            "answer_changed": rev["answer_changed"],
            "changed_arcs": rev["changed_arcs"],
            "reconcile_ms": rev["reconcile_ms"],
            "label_ms": rev["label_ms"],
            "mode": rev["mode"],
            "states": rev["states"],
            "reachable_states": rev["reachable_states"],
            "retained_unreachable": rev["retained_unreachable"],
            "broad": rev["mode"] == "scan",
        })
    write_csv("mechanism_revisions.csv", list(mech[0]) if mech else ["block"], mech)

    # Revision taxonomy counts, one repeat, primary index-topk.
    tax = []
    for n in (1, 4, 16, 32):
        items = [m for m in mech if m["n_queried"] == n]
        tax.append({
            "n_queried": n,
            "revisions": len(items),
            "graph_noop": sum(1 for m in items if m["graph_noop"]),
            "graph_changed": sum(1 for m in items if not m["graph_noop"]),
            "answer_changed": sum(1 for m in items if m["answer_changed"]),
            "signature_changed_revisions": sum(
                1 for m in items if m["changed_share"] not in (None, 0) and (m["changed_share"] or 0) > 0
            ),
            "broad_scans": sum(1 for m in items if m["broad"]),
        })
    write_csv("revision_taxonomy.csv", list(tax[0]), tax)

    # Secondary analyses. No-ops stay in the primary lifecycle. These tables
    # restrict post-cold time to graph-changing revisions, and split local
    # versus broad revisions. The block remains the experimental unit.
    rev_rows = [json.loads(line) for line in (RUN / "revisions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    methods = ("index-topk", "index-rebuild", "demand-maintained", "selective-demand")

    def subset_seconds(block, n, method, predicate):
        by_rep = defaultdict(float)
        counts = defaultdict(int)
        for rev in rev_rows:
            if rev["panel"] != "primary" or rev["block_id"] != block or rev["n_queried"] != n or rev["method"] != method:
                continue
            if predicate(rev):
                by_rep[rev["timing_repeat"]] += rev["update_ms"] + rev["query_ms"]
                counts[rev["timing_repeat"]] += 1
        if not by_rep:
            return None, 0
        return st.median(by_rep.values()) / 1000, int(st.median(counts.values()))

    effective_rows = []
    split_rows = []
    blocks = sorted({r["block_id"] for r in rev_rows if r["panel"] == "primary"})
    for n in (1, 4, 16, 32):
        for block in blocks:
            times = {}
            n_eff = None
            for method in methods:
                sec, count = subset_seconds(block, n, method, lambda rev: not rev["graph_noop"])
                times[method] = sec
                if method == "index-topk":
                    n_eff = count
            if any(v is None for v in times.values()) or times["index-topk"] == 0:
                continue
            for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
                effective_rows.append({
                    "block": block, "n_queried": n, "n_effective": n_eff,
                    "contrast": f"{rival}/index-topk",
                    "index_s": round(times["index-topk"], 4),
                    "rival_s": round(times[rival], 4),
                    "ratio": round(times[rival] / times["index-topk"], 4),
                })
            for kind, predicate in (
                ("local", lambda rev: rev["mode"] == "local"),
                ("broad", lambda rev: rev["mode"] == "scan"),
            ):
                kind_times = {}
                kind_n = None
                for method in methods:
                    sec, count = subset_seconds(block, n, method, predicate)
                    kind_times[method] = sec
                    if method == "index-topk":
                        kind_n = count
                if any(v is None for v in kind_times.values()):
                    continue
                split_rows.append({
                    "block": block, "n_queried": n, "kind": kind, "n_revisions": kind_n,
                    "index_topk_s": round(kind_times["index-topk"], 4),
                    "index_rebuild_s": round(kind_times["index-rebuild"], 4),
                    "demand_maintained_s": round(kind_times["demand-maintained"], 4),
                    "selective_demand_s": round(kind_times["selective-demand"], 4),
                    "rebuild_over_repair": None if not kind_times["index-topk"] else round(kind_times["index-rebuild"] / kind_times["index-topk"], 4),
                    "demand_over_repair": None if not kind_times["index-topk"] else round(kind_times["demand-maintained"] / kind_times["index-topk"], 4),
                    "selective_over_repair": None if not kind_times["index-topk"] else round(kind_times["selective-demand"] / kind_times["index-topk"], 4),
                })
    write_csv("secondary_effective_speedups.csv",
              ["block", "n_queried", "n_effective", "contrast", "index_s", "rival_s", "ratio"], effective_rows)
    write_csv("localized_vs_broad.csv",
              ["block", "n_queried", "kind", "n_revisions", "index_topk_s", "index_rebuild_s",
               "demand_maintained_s", "selective_demand_s", "rebuild_over_repair",
               "demand_over_repair", "selective_over_repair"], split_rows)

    summary = {
        "n_rows": len(rows),
        "n_ok": len(ok),
        "failures": [
            {"job_id": r.get("job_id"), "status": r.get("status")}
            for r in rows if r.get("status") != "ok"
        ],
        "fastest_counts": {str(n): dict(fastest[n]) for n in fastest},
        "lifecycle": life_rows,
        "breakeven": cross,
    }
    (OUT / "analysis_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return {"primary": primary, "blocks": blocks, "speed": speed_rows, "mech": mech, "comp": comp_med, "ok": ok}


def figures(data):
    style()
    primary, blocks = data["primary"], data["blocks"]

    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.45), constrained_layout=True)
    ax = axes[0]
    offsets = {"index-topk": 0.92, "index-rebuild": 0.97, "demand-maintained": 1.03, "selective-demand": 1.08}
    for method, stl in METHOD.items():
        if method == "forward-binary":
            continue
        xs, ys = [], []
        for n in (1, 4, 16, 32):
            vals = []
            for b in blocks:
                if (b, n, method) in primary:
                    val = primary[(b, n, method)] / 1000
                    vals.append(val)
                    ax.scatter([n * offsets[method]], [val], s=8, marker=stl["marker"],
                               facecolor=stl["face"], edgecolor=stl["color"], lw=0.5, alpha=0.7, zorder=3)
            if vals:
                xs.append(n)
                ys.append(st.median(vals))
        ax.plot(xs, ys, color=stl["color"], marker=stl["marker"], mfc=stl["face"], mec=stl["color"],
                ms=3.6, lw=1.0, ls=stl["ls"], label=stl["label"], zorder=4)
    ax.set_xscale("log")
    ax.set_xticks([1, 4, 16, 32], ["1", "4", "16", "32"])
    ax.set_xlabel("Distinct queried origins")
    ax.set_ylabel("Lifecycle time (s)")
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", frameon=False)
    ax.text(-0.08, 1.02, "(a)", transform=ax.transAxes, fontsize=8, fontweight="bold")

    ax = axes[1]
    ok = data["ok"]
    for method, stl in METHOD.items():
        if method == "forward-binary":
            continue
        xs, ys = [], []
        for n in (1, 4, 16, 32):
            cells = defaultdict(list)
            for r in ok:
                if r["panel"] == "primary" and r["n_queried"] == n and r["method"] == method:
                    cells[r["block_id"]].append(r["update_ms"] + r["query_ms"])
            vals = [st.median(v) / 1000 for v in cells.values()]
            for val in vals:
                ax.scatter([n * offsets[method]], [max(val, 1e-4)], s=8, marker=stl["marker"],
                           facecolor=stl["face"], edgecolor=stl["color"], lw=0.5, alpha=0.7, zorder=3)
            if vals:
                xs.append(n)
                ys.append(st.median(vals))
        ax.plot(xs, ys, color=stl["color"], marker=stl["marker"], mfc=stl["face"], mec=stl["color"],
                ms=3.6, lw=1.0, ls=stl["ls"], zorder=4)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([1, 4, 16, 32], ["1", "4", "16", "32"])
    ax.set_xlabel("Distinct queried origins")
    ax.set_ylabel("Post-cold update and query time (s)")
    ax.text(-0.08, 1.02, "(b)", transform=ax.transAxes, fontsize=8, fontweight="bold")
    save(fig, "FigA_query_volume")

    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.45), constrained_layout=True)
    ax = axes[0]
    mech = [m for m in data["mech"] if m["alpha"] is not None and m["update_speedup"] is not None and not m["graph_noop"]]
    for broad, color, marker, label in (
        (False, "#0072B2", "o", "Local revision"),
        (True, "#D55E00", "s", "Broad revision"),
    ):
        pts = [m for m in mech if m["broad"] is broad]
        ax.scatter([max(m["alpha"], 1e-6) for m in pts], [m["update_speedup"] for m in pts],
                   s=8, marker=marker, facecolor=color, edgecolor=color, alpha=0.35, lw=0.4, label=label, zorder=3)
    ax.axhline(1.0, color=REF, lw=0.6, zorder=2)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Recomputed-state fraction α")
    ax.set_ylabel("Update speedup, rebuild / repair")
    ax.legend(loc="best", frameon=False)
    ax.text(-0.08, 1.02, "(a)", transform=ax.transAxes, fontsize=8, fontweight="bold")

    ax = axes[1]
    local = [m for m in data["mech"] if not m["broad"] and not m["graph_noop"] and m["label_ms"] not in (None,) and m["reconcile_ms"] > 0 and m["label_ms"] > 0]
    broad = [m for m in data["mech"] if m["broad"] and m["label_ms"] not in (None,) and m["reconcile_ms"] > 0 and m["label_ms"] > 0]
    ax.scatter([m["reconcile_ms"] for m in local], [m["label_ms"] for m in local],
               s=8, marker="o", color="#0072B2", alpha=0.35, label="Local revision")
    ax.scatter([m["reconcile_ms"] for m in broad], [m["label_ms"] for m in broad],
               s=10, marker="s", color="#D55E00", alpha=0.45, label="Broad revision")
    ax.set_xlabel("Graph reconciliation (ms)")
    ax.set_ylabel("Label maintenance (ms)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    positive = [m for m in local + broad if m["reconcile_ms"] > 0 and m["label_ms"] > 0]
    lo = min(min(m["reconcile_ms"], m["label_ms"]) for m in positive)
    hi = max(max(m["reconcile_ms"], m["label_ms"]) for m in positive)
    ax.plot([lo, hi], [lo, hi], color=REF, lw=0.6)
    ax.legend(loc="upper left", frameon=False)
    ax.text(-0.08, 1.02, "(b)", transform=ax.transAxes, fontsize=8, fontweight="bold")
    save(fig, "FigB_mechanism")

    # Accessibility curves from stored thresholds. Charge grid in Wh.
    acc = json.loads((ROOT / "results/flagship/final_eval/run_final_eval/accessibility_corrected.json").read_text(encoding="utf-8"))
    scale = acc["scale_ticks_per_wh"]
    reserve, capacity = 1340.0, 26800.0
    charges = np.linspace(reserve, capacity, 400)
    fig, axes = plt.subplots(1, 2, figsize=(W2, 2.45), constrained_layout=True, sharey=True)
    rank_style = {1: "#0072B2", 2: "#D55E00", 3: "#009E73"}
    for ax, sites, tag in ((axes[0], 3, "(a)"), (axes[1], 25, "(b)")):
        for cond in ("normal", "rush_hour"):
            items = [r for r in acc["rows"] if r["seed"] == 2026120401 and r["horizon"] == 300
                     and r["sites"] == sites and r["condition"] == cond and r["status"] == "ok"]
            for j, color in rank_style.items():
                thresholds = sorted(
                    r["ranks"][j - 1] / scale / 1000.0
                    for r in items if r["ranks"][j - 1] is not None
                )
                xs = [reserve / 1000.0]
                ys = [sum(1 for value in thresholds if value <= reserve / 1000.0) / len(items)]
                for value in thresholds:
                    xs.append(value)
                    ys.append(sum(1 for other in thresholds if other <= value) / len(items))
                xs.append(4.0)
                ys.append(ys[-1])
                ax.step(xs, ys, where="post", color=color,
                        ls="-" if cond == "normal" else (0, (1.2, 1.0)),
                        lw=1.15 if cond == "normal" else 0.9)
        ax.axvspan(reserve / 1000.0, 1.80, color="#f3f3f3", zorder=0)
        ax.axvline(reserve / 1000, color=REF, lw=0.5, ls=":")
        ax.set_xlabel("Initial battery charge (kWh)")
        ax.set_xlim(reserve / 1000, 4.0)
        ax.set_ylim(-0.02, 1.02)
        ax.text(-0.08, 1.02, tag, transform=ax.transAxes, fontsize=8, fontweight="bold")
    axes[0].set_ylabel("Positions with at least j sites")
    axes[0].legend(handles=[
        Line2D([], [], color=rank_style[1], lw=1.15, label="j = 1"),
        Line2D([], [], color=rank_style[2], lw=1.15, label="j = 2"),
        Line2D([], [], color=rank_style[3], lw=1.15, label="j = 3"),
        Line2D([], [], color=INK, lw=1.15, label="Normal"),
        Line2D([], [], color=INK, lw=0.9, ls=(0, (1.2, 1.0)), label="Rush hour"),
    ], loc="center right", frameon=False)
    save(fig, "FigC_charge_accessibility")


def main():
    data = analyze()
    figures(data)
    print(json.dumps({"figures": str(FIG), "tables": str(TAB)}))


if __name__ == "__main__":
    main()
