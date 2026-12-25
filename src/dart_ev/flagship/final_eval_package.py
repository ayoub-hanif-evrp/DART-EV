"""Offline tables and figures for the frozen final evaluation deposit.

This module does not rerun timing. It reads deposited jobs, the frozen summary,
and the corrected accessibility analysis.
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

from dart_ev.flagship.final_eval import BLOCKS, INVENTORIES, OUT_ROOT, SEEDS
from dart_ev.flagship.io_lf import write_lf_json

SCALE = 10.0


def _median(vals):
    vals = [v for v in vals if v is not None]
    return None if not vals else statistics.median(vals)


def _rows(run_dir: Path):
    rows = []
    for line in (run_dir / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _dump(path: Path, header, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(",".join(header) + "\n")
        for row in data:
            handle.write(",".join("" if row.get(c) is None else str(row.get(c)) for c in header) + "\n")


def write_extra_tables(run_dir: Path):
    rows = _rows(run_dir)
    tables = run_dir / "tables"

    block_rows = []
    for sites in INVENTORIES:
        for block in BLOCKS:
            rec = {"sites": sites, "block": block}
            for method in ("allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair"):
                vals = [
                    r["lifecycle_ms"] for r in rows
                    if r.get("panel") == "blocks" and r.get("status") == "ok"
                    and r.get("sites") == sites and r.get("block") == block and r.get("method") == method
                ]
                rec[method] = _median(vals)
                rec[f"{method}_min"] = None if not vals else min(vals)
                rec[f"{method}_max"] = None if not vals else max(vals)
            if rec["allsite-rebuild"] and rec["topk-rebuild"]:
                rec["rebuild_ratio"] = rec["allsite-rebuild"] / rec["topk-rebuild"]
            if rec["topk-rebuild"] and rec["topk-repair"]:
                rec["repair_ratio"] = rec["topk-rebuild"] / rec["topk-repair"]
            labels_a = [
                r["retained_labels"] for r in rows
                if r.get("panel") == "blocks" and r.get("sites") == sites
                and r.get("block") == block and r.get("method") == "allsite-rebuild"
            ]
            labels_t = [
                r["retained_labels"] for r in rows
                if r.get("panel") == "blocks" and r.get("sites") == sites
                and r.get("block") == block and r.get("method") == "topk-rebuild"
            ]
            rec["allsite_labels"] = _median(labels_a)
            rec["topk_labels"] = _median(labels_t)
            if rec["allsite_labels"]:
                rec["label_reduction"] = (rec["allsite_labels"] - rec["topk_labels"]) / rec["allsite_labels"]
            changes = [
                r["work"]["answer_changes"] for r in rows
                if r.get("panel") == "blocks" and r.get("sites") == sites
                and r.get("block") == block and r.get("method") == "topk-repair" and r.get("repeat") == 0
            ]
            rec["answer_changes"] = None if not changes else changes[0]
            block_rows.append(rec)
    _dump(
        tables / "blocks_detail.csv",
        [
            "sites", "block", "allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair",
            "rebuild_ratio", "repair_ratio", "allsite_labels", "topk_labels", "label_reduction",
            "answer_changes",
        ],
        block_rows,
    )

    cache_rows = []
    for panel in ("cache_controlled", "cache_natural"):
        groups = defaultdict(list)
        for row in rows:
            if row.get("panel") == panel and row.get("status") == "ok":
                groups[(row.get("trace"), row.get("method"))].append(row)
        traces = sorted({k[0] for k in groups})
        for trace in traces:
            rec = {"panel": panel, "trace": trace}
            for method in ("index-topk", "cached-topk", "cached-demand"):
                items = groups.get((trace, method), [])
                rec[f"{method}_ms"] = _median([r["lifecycle_ms"] for r in items])
                rec[f"{method}_cold_ms"] = _median([r["cold_ms"] for r in items])
                rec[f"{method}_post_cold_ms"] = _median([r["post_cold_ms"] for r in items])
                rec[f"{method}_identity_ms"] = _median([r["identity_ms"] for r in items])
                rec[f"{method}_hit"] = _median([r.get("achieved_hit_rate") for r in items])
                rec[f"{method}_revisions"] = None if not items else items[0].get("revisions")
                rec[f"{method}_cold_share"] = _median([r.get("cold_share") for r in items])
            if rec.get("cached-topk_ms") and rec.get("index-topk_ms"):
                rec["cached_repair_over_uncached"] = rec["cached-topk_ms"] / rec["index-topk_ms"]
            if rec.get("cached-demand_ms") and rec.get("cached-topk_ms"):
                rec["cached_demand_over_cached_repair"] = rec["cached-demand_ms"] / rec["cached-topk_ms"]
            cache_rows.append(rec)
    _dump(
        tables / "cache_detail.csv",
        [
            "panel", "trace", "index-topk_ms", "cached-topk_ms", "cached-demand_ms",
            "index-topk_post_cold_ms", "cached-topk_post_cold_ms", "cached-topk_identity_ms",
            "cached-topk_hit", "cached-topk_revisions", "cached-topk_cold_share",
            "cached_repair_over_uncached", "cached_demand_over_cached_repair",
        ],
        cache_rows,
    )

    access_path = run_dir / "accessibility_corrected.json"
    access_summary = []
    if access_path.is_file():
        payload = json.loads(access_path.read_text(encoding="utf-8"))
        groups = defaultdict(list)
        for row in payload.get("rows") or []:
            if row.get("status") != "ok":
                continue
            key = (row["sites"], row["horizon"], row["condition"], row["seed"] if row["block"] == "val2-b00" else "blocks")
            # Keep the eight-block primary panel separate from extra B00 seeds.
            if row["seed"] == 2026120401 and row["horizon"] == 300:
                groups[("primary", row["sites"], 300, row["condition"])].append(row)
            if row["block"] == "val2-b00":
                groups[("b00", row["sites"], row["horizon"], row["condition"], row["seed"])].append(row)
        for key, items in groups.items():
            rec = {"panel": key[0], "n": len(items)}
            if key[0] == "primary":
                rec.update({"sites": key[1], "horizon": key[2], "condition": key[3], "seed": 2026120401})
            else:
                rec.update({"sites": key[1], "horizon": key[2], "condition": key[3], "seed": key[4]})
            rec["rank1"] = sum(1 for r in items if r["ranks"][0] is not None)
            rec["rank2"] = sum(1 for r in items if r["ranks"][1] is not None)
            rec["rank3"] = sum(1 for r in items if r["ranks"][2] is not None)
            rec["rank5"] = sum(1 for r in items if r["ranks"][4] is not None)
            rec["rank10"] = sum(1 for r in items if r["ranks"][9] is not None)
            rec["reachable_median"] = _median([r["n_reachable"] for r in items])
            fb = [r["fallback_r2_minus_r1"] for r in items if r.get("fallback_r2_minus_r1") is not None]
            rec["fallback_r2_r1_median_wh"] = None if not fb else _median(fb) / SCALE
            rec["outage_k1_f1_ok"] = sum(1 for r in items if r.get("outage_k1_f1_status") == "ok")
            rec["outage_k2_f1_ok"] = sum(1 for r in items if r.get("outage_k2_f1_status") == "ok")
            d1 = [r["outage_k1_f1_delta"] for r in items if r.get("outage_k1_f1_status") == "ok"]
            d2 = [r["outage_k2_f1_delta"] for r in items if r.get("outage_k2_f1_status") == "ok"]
            rec["outage_k1_f1_median_wh"] = None if not d1 else _median(d1) / SCALE
            rec["outage_k2_f1_median_wh"] = None if not d2 else _median(d2) / SCALE
            rec["hypothetical_sites"] = max(0, rec["sites"] - 3)
            access_summary.append(rec)
        _dump(
            tables / "accessibility_summary.csv",
            [
                "panel", "seed", "sites", "horizon", "condition", "n", "rank1", "rank2", "rank3",
                "rank5", "rank10", "reachable_median", "fallback_r2_r1_median_wh",
                "outage_k1_f1_ok", "outage_k1_f1_median_wh", "outage_k2_f1_ok",
                "outage_k2_f1_median_wh", "hypothetical_sites",
            ],
            access_summary,
        )
    return {"block_rows": len(block_rows), "cache_rows": len(cache_rows), "access_rows": len(access_summary)}


def render_extra_figures(run_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    fig_dir = run_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    rows = _rows(run_dir)

    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    for seed, marker in zip(SEEDS, ("o", "s", "^")):
        xs, ys = [], []
        for rec in summary.get("placements") or []:
            if rec["seed"] == seed and rec.get("rebuild_ratio") is not None:
                xs.append(rec["sites"])
                ys.append(rec["rebuild_ratio"])
        if xs:
            ax.plot(xs, ys, marker=marker, label=str(seed))
    ax.axhline(1.0, color="0.4", linewidth=0.8)
    ax.set_xlabel("Charging sites")
    ax.set_ylabel("All-site rebuild / top-k rebuild")
    ax.set_title("B00 placement-seed rebuild ratios")
    ax.legend(title="Placement seed")
    fig.tight_layout()
    fig.savefig(fig_dir / "placement_rebuild_ratios.png", dpi=160)
    plt.close(fig)

    horizon = [r for r in rows if r.get("panel") == "horizon" and r.get("status") == "ok"]
    if horizon:
        fig, ax = plt.subplots(figsize=(7.6, 4.4))
        labels = []
        allsite = []
        topk = []
        cells = []
        for horizon_s, sites, n_origins in ((900, 3, 4), (900, 25, 4), (900, 50, 1), (900, 100, 1), (1800, 3, 4), (1800, 25, 1)):
            a = _median([r["lifecycle_ms"] for r in horizon if r["horizon"] == horizon_s and r["sites"] == sites and r["n_origins"] == n_origins and r["method"] == "allsite-rebuild"])
            t = _median([r["lifecycle_ms"] for r in horizon if r["horizon"] == horizon_s and r["sites"] == sites and r["n_origins"] == n_origins and r["method"] == "topk-rebuild"])
            if a and t:
                labels.append(f"{horizon_s}s\n{sites} sites\n{n_origins} orig")
                allsite.append(a / 1000.0)
                topk.append(t / 1000.0)
                cells.append((a, t))
        xs = range(len(labels))
        ax.bar([x - 0.18 for x in xs], allsite, width=0.36, label="all-site rebuild")
        ax.bar([x + 0.18 for x in xs], topk, width=0.36, label="top-k rebuild")
        ax.set_xticks(list(xs))
        ax.set_xticklabels(labels)
        ax.set_ylabel("Cold execution time (s)")
        ax.set_title("Longer-horizon cold queries")
        ax.legend()
        fig.tight_layout()
        fig.savefig(fig_dir / "horizon_times.png", dpi=160)
        plt.close(fig)

    cache = [r for r in rows if r.get("panel") in {"cache_controlled", "cache_natural"} and r.get("status") == "ok"]
    if cache:
        fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2))
        for method, marker in (("index-topk", "o"), ("cached-topk", "s"), ("cached-demand", "^")):
            pts = []
            for n in (20, 50, 100, 200):
                vals = [r["lifecycle_ms"] for r in cache if r["panel"] == "cache_controlled" and r["method"] == method and r.get("trace") == f"cache:{n}:0.50"]
                if vals:
                    pts.append((n, _median(vals) / 1000.0))
            if pts:
                axes[0].plot([p[0] for p in pts], [p[1] for p in pts], marker=marker, label=method)
        axes[0].set_xlabel("Controlled revisions")
        axes[0].set_ylabel("Lifecycle time (s)")
        axes[0].set_title("Hit rate 0.50, 3 sites")
        axes[0].legend()
        for family, marker in (("local_high", "o"), ("mixed", "s")):
            for method, ls in (("index-topk", "-"), ("cached-topk", "--")):
                pts = []
                for n in (20, 50, 100):
                    vals = [r["lifecycle_ms"] for r in cache if r["panel"] == "cache_natural" and r["method"] == method and r.get("trace") == f"natural:{family}:{n}"]
                    if vals:
                        pts.append((n, _median(vals) / 1000.0))
                if pts:
                    axes[1].plot([p[0] for p in pts], [p[1] for p in pts], marker=marker, linestyle=ls, label=f"{family} {method}")
        axes[1].set_xlabel("Natural prefix length")
        axes[1].set_ylabel("Lifecycle time (s)")
        axes[1].set_title("Local-high and mixed prefixes")
        axes[1].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(fig_dir / "cache_workloads.png", dpi=160)
        plt.close(fig)

    access_path = run_dir / "accessibility_corrected.json"
    if access_path.is_file():
        payload = json.loads(access_path.read_text(encoding="utf-8"))
        fig, ax = plt.subplots(figsize=(7.4, 4.4))
        for rank, marker in ((1, "o"), (2, "s"), (5, "^"), (10, "D")):
            xs, ys = [], []
            for sites in INVENTORIES:
                items = [
                    r for r in payload["rows"]
                    if r.get("status") == "ok" and r["seed"] == 2026120401 and r["horizon"] == 300
                    and r["sites"] == sites and r["condition"] == "normal"
                ]
                if items:
                    xs.append(sites)
                    ys.append(sum(1 for r in items if r["ranks"][rank - 1] is not None) / len(items))
            if xs:
                ax.plot(xs, ys, marker=marker, label=f"rank {rank}")
        ax.set_xlabel("Charging sites")
        ax.set_ylabel("Fraction of block-origin positions")
        ax.set_ylim(-0.05, 1.05)
        ax.set_title("Normal-condition rank availability")
        ax.legend()
        fig.tight_layout()
        fig.savefig(fig_dir / "accessibility_ranks.png", dpi=160)
        plt.close(fig)

    mem = [r for r in rows if r.get("panel") == "memory" and r.get("status") == "ok" and r.get("block") == "val2-b00" and r.get("placement_seed") == 2026120401]
    if mem:
        fig, ax = plt.subplots(figsize=(7.4, 4.4))
        for mode, marker in (("graph-only", "o"), ("topk", "s"), ("allsite", "^")):
            xs, ys = [], []
            for sites in INVENTORIES:
                vals = [r["current_ws_mib"] for r in mem if r.get("sites") == sites and r.get("memory_mode") == mode]
                if vals:
                    xs.append(sites)
                    ys.append(_median(vals))
            if xs:
                ax.plot(xs, ys, marker=marker, label=mode)
        ax.set_xlabel("Charging sites")
        ax.set_ylabel("Current working set (MiB)")
        ax.set_title("B00 seed 2026120401 memory")
        ax.legend()
        fig.tight_layout()
        fig.savefig(fig_dir / "memory_working_set.png", dpi=160)
        plt.close(fig)

    return {"figures": sorted(p.name for p in fig_dir.glob("*.png"))}


def write_findings(run_dir: Path):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    access = None
    if (run_dir / "accessibility_corrected.json").is_file():
        access = json.loads((run_dir / "accessibility_corrected.json").read_text(encoding="utf-8"))
    findings = {
        "run_id": run_dir.name,
        "frozen_status_counts": summary.get("status_counts"),
        "frozen_mismatch_jobs": summary.get("mismatch_jobs"),
        "accessibility_corrected_status": None if access is None else access.get("status"),
        "accessibility_corrected_mismatches": None if access is None else len(access.get("mismatches") or []),
        "blocks": summary.get("blocks"),
        "rank": summary.get("rank"),
        "note": (
            "The frozen accessibility job is quarantined because Index.labels() truncated "
            "all-site rows to k=2. Use accessibility_corrected.json."
        ),
    }
    write_lf_json(run_dir / "findings.json", findings)
    return findings


def main():
    run_dir = OUT_ROOT / "run_final_eval"
    extra = write_extra_tables(run_dir)
    figs = render_extra_figures(run_dir)
    findings = write_findings(run_dir)
    print(json.dumps({"tables": extra, "figures": figs, "findings_run": findings["run_id"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
