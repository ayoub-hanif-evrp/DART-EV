"""Derive scale_v1 tables from raw job files. Does not modify frozen evidence."""
from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "results" / "flagship" / "scale_v1" / "run_scale_v1"
JOBS = RUN / "jobs"
OUT = RUN / "tables"
OUT.mkdir(parents=True, exist_ok=True)


def load_rows():
    rows = []
    for path in sorted(JOBS.glob("*.json")):
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    return rows


def med(values):
    values = [v for v in values if v is not None]
    return None if not values else statistics.median(values)


def write_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main():
    rows = load_rows()
    print("n", len(rows), "status", {s: sum(1 for r in rows if r.get("status") == s) for s in sorted({r.get("status") for r in rows})})

    core = [r for r in rows if r.get("panel") == "core_inventory" and r.get("status") == "ok"]
    core_rows = []
    for sites in (3, 10, 25, 50, 100):
        rec = {"sites": sites}
        for method in ("allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair"):
            subset = [r for r in core if r["sites"] == sites and r["method"] == method]
            rec[f"{method}_lifecycle_ms"] = med([r["lifecycle_ms"] for r in subset])
            rec[f"{method}_cold_ms"] = med([r["cold_ms"] for r in subset])
            rec[f"{method}_update_ms"] = med([r["update_ms"] for r in subset])
            rec[f"{method}_query_ms"] = med([r["query_ms"] for r in subset])
            rec[f"{method}_labels"] = med([r["retained_labels"] for r in subset])
            rec[f"{method}_update_p50"] = med([r["update_ms_median"] for r in subset])
            rec[f"{method}_update_p95"] = med([r["update_ms_p95"] for r in subset])
            rec[f"{method}_query_p50"] = med([r["query_ms_median"] for r in subset])
            rec[f"{method}_query_p95"] = med([r["query_ms_p95"] for r in subset])
            rec[f"{method}_recomputed"] = med([r["work"]["recomputed"] for r in subset])
            rec[f"{method}_changed_signatures"] = med([r["work"]["changed_signatures"] for r in subset])
        la = rec["allsite-rebuild_labels"]
        lk = rec["topk-rebuild_labels"]
        rec["label_reduction"] = None if not la else 1 - lk / la
        rec["rebuild_ratio"] = rec["allsite-rebuild_lifecycle_ms"] / rec["topk-rebuild_lifecycle_ms"]
        rec["repair_ratio"] = rec["topk-rebuild_lifecycle_ms"] / rec["topk-repair_lifecycle_ms"]
        rec["allsite_repair_over_topk_repair"] = rec["allsite-repair_lifecycle_ms"] / rec["topk-repair_lifecycle_ms"]
        rec["states"] = med([r["states"] for r in core if r["sites"] == sites])
        rec["arcs"] = med([r["arcs"] for r in core if r["sites"] == sites])
        core_rows.append(rec)

    write_csv(OUT / "core_inventory.csv", list(core_rows[0].keys()), core_rows)

    mem = [r for r in rows if r.get("panel") == "memory" and r.get("status") == "ok"]
    mem_rows = []
    for sites in (3, 25, 50, 100):
        rec = {"sites": sites}
        for mode in ("graph-only", "topk", "allsite"):
            subset = [r for r in mem if r["sites"] == sites and r["memory_mode"] == mode]
            rec[f"{mode}_peak_mib"] = med([r["peak_rss_mib"] for r in subset])
            rec[f"{mode}_labels"] = med([r["retained_labels"] for r in subset])
            rec["states"] = med([r["states"] for r in subset])
            rec["arcs"] = med([r["arcs"] for r in subset])
        rec["allsite_minus_topk_mib"] = rec["allsite_peak_mib"] - rec["topk_peak_mib"]
        rec["topk_minus_graph_mib"] = rec["topk_peak_mib"] - rec["graph-only_peak_mib"]
        rec["allsite_minus_graph_mib"] = rec["allsite_peak_mib"] - rec["graph-only_peak_mib"]
        mem_rows.append(rec)
    write_csv(OUT / "memory.csv", list(mem_rows[0].keys()), mem_rows)

    cache = [r for r in rows if r.get("panel") == "cache" and r.get("status") == "ok"]
    cache_rows = []
    for rate in ("0.00", "0.25", "0.50", "0.75", "1.00"):
        rec = {"target": rate}
        for method in ("index-topk", "index-rebuild", "demand-maintained", "selective-demand", "cached-demand", "cached-topk"):
            subset = [r for r in cache if r.get("cache_target") == rate and r["method"] == method]
            rec[f"{method}_lifecycle_ms"] = med([r["lifecycle_ms"] for r in subset])
            rec[f"{method}_hit_rate"] = med([r.get("achieved_hit_rate") for r in subset])
            rec[f"{method}_hits"] = med([r["work"]["cache_hits_batches"] for r in subset])
            rec[f"{method}_misses"] = med([r["work"]["cache_miss_batches"] for r in subset])
            rec[f"{method}_evictions"] = med([(r.get("cache_costs") or {}).get("evictions") for r in subset])
            rec[f"{method}_request_p50"] = med([r.get("request_ms_median") for r in subset])
            rec[f"{method}_request_p95"] = med([r.get("request_ms_p95") for r in subset])
        rec["cached_demand_over_cached_topk"] = rec["cached-demand_lifecycle_ms"] / rec["cached-topk_lifecycle_ms"]
        rec["cached_topk_over_uncached_topk"] = rec["cached-topk_lifecycle_ms"] / rec["index-topk_lifecycle_ms"]
        cache_rows.append(rec)
    write_csv(OUT / "cache.csv", list(cache_rows[0].keys()), cache_rows)

    rank = [r for r in rows if r.get("panel") == "rank" and r.get("status") == "ok"]
    rank_rows = []
    for sites in (3, 10, 25, 50, 100):
        for k in (1, 2, 3, 5, 10):
            subset_a = [r for r in rank if r["sites"] == sites and r["k"] == k and r["method"] == "allsite-rebuild"]
            subset_t = [r for r in rank if r["sites"] == sites and r["k"] == k and r["method"] == "topk-rebuild"]
            if not subset_a:
                continue
            rec = {
                "sites": sites,
                "k": k,
                "n_allsite": len(subset_a),
                "n_topk": len(subset_t),
                "allsite_cold_ms": med([r["lifecycle_ms"] for r in subset_a]),
                "topk_cold_ms": med([r["lifecycle_ms"] for r in subset_t]),
                "allsite_labels": med([r["retained_labels"] for r in subset_a]),
                "topk_labels": med([r["retained_labels"] for r in subset_t]),
            }
            rec["label_reduction"] = None if not rec["allsite_labels"] else 1 - rec["topk_labels"] / rec["allsite_labels"]
            rec["cold_ratio"] = rec["allsite_cold_ms"] / rec["topk_cold_ms"]
            finite = 0
            total = 0
            for r in subset_t:
                for origin, vec in r["thresholds_cold"].items():
                    total += 1
                    if len(vec) >= k and vec[k - 1] is not None:
                        finite += 1
            rec["finite_rank_k"] = finite
            rec["origin_count"] = total
            rank_rows.append(rec)
    write_csv(OUT / "rank.csv", list(rank_rows[0].keys()), rank_rows)

    horizon = [r for r in rows if r.get("panel") == "horizon"]
    hor_rows = []
    keys = sorted({(r.get("sites"), r.get("horizon"), r.get("n_origins"), r.get("method")) for r in horizon})
    for sites, h, norig, method in keys:
        subset = [r for r in horizon if r.get("sites") == sites and r.get("horizon") == h and r.get("n_origins") == norig and r.get("method") == method]
        rec = {
            "sites": sites,
            "horizon": h,
            "n_origins": norig,
            "method": method,
            "statuses": ",".join(sorted({r.get("status") for r in subset})),
            "n": len(subset),
            "lifecycle_ms": med([r.get("lifecycle_ms") for r in subset if r.get("status") == "ok"]),
            "labels": med([r.get("retained_labels") for r in subset if r.get("status") == "ok"]),
            "states": med([r.get("states") for r in subset if r.get("status") == "ok"]),
            "peak_rss_mib": med([r.get("peak_rss_mib") for r in subset if r.get("status") == "ok"]),
        }
        hor_rows.append(rec)
    write_csv(OUT / "horizon.csv", list(hor_rows[0].keys()), hor_rows)

    origin = [r for r in rows if r.get("panel") == "origin_batch" and r.get("status") == "ok"]
    origin_rows = []
    for sites in (3, 25):
        for norig in (1, 4, 16, 32):
            rec = {"sites": sites, "n_origins": norig}
            for method in ("allsite-rebuild", "topk-rebuild", "topk-repair"):
                subset = [r for r in origin if r["sites"] == sites and r["n_origins"] == norig and r["method"] == method]
                rec[f"{method}_lifecycle_ms"] = med([r["lifecycle_ms"] for r in subset])
                rec[f"{method}_labels"] = med([r["retained_labels"] for r in subset])
            rec["rebuild_ratio"] = rec["allsite-rebuild_lifecycle_ms"] / rec["topk-rebuild_lifecycle_ms"]
            rec["repair_ratio"] = rec["topk-rebuild_lifecycle_ms"] / rec["topk-repair_lifecycle_ms"]
            origin_rows.append(rec)
    write_csv(OUT / "origin_batch.csv", list(origin_rows[0].keys()), origin_rows)

    access = []
    for sites in (3, 10, 25, 50, 100):
        row = next(r for r in core if r["sites"] == sites and r["method"] == "topk-repair" and r["repeat"] == 0)
        cold = row["thresholds_cold"]
        final = row["thresholds_final"]
        rec = {"sites": sites, "n_origins": len(cold)}
        for rank in (1, 2):
            rec[f"cold_finite_rank{rank}"] = sum(1 for vec in cold.values() if len(vec) >= rank and vec[rank - 1] is not None)
            rec[f"final_finite_rank{rank}"] = sum(1 for vec in final.values() if len(vec) >= rank and vec[rank - 1] is not None)
        access.append(rec)
    write_csv(OUT / "accessibility.csv", list(access[0].keys()), access)

    mismatches = [r["job_id"] for r in rows if r.get("agree_with_allsite") is False or r.get("status") == "mismatch"]
    print(json.dumps({
        "n": len(rows),
        "mismatches": mismatches,
        "resource_limit": [r["job_id"] for r in rows if r.get("status") == "resource_limit"],
        "tables": sorted(p.name for p in OUT.glob("*.csv")),
    }, indent=2))


if __name__ == "__main__":
    main()
