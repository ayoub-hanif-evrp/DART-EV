"""Corrected charging-accessibility analysis for the frozen final evaluation.

The deposited accessibility job in ``run_final_eval`` queried ``Index.labels()``
on an all-site index built with ``k=2``. ``labels()`` returns only ``k`` ranks,
so that job truncated every origin to at most two sites. The frozen runner is
left unchanged. This module recomputes the same frozen configurations from the
full all-site rows and certifies the returned ranks.
"""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.certified.outage_resilience import outage_row_from_site_map
from dart_ev.flagship.final_eval import (
    BLOCKS,
    CFG_DIR,
    INVENTORIES,
    ISSUE,
    OUT_ROOT,
    PRIMARY_SEED,
    SEEDS,
    STEP,
    _limits_for,
    _prepare,
)
from dart_ev.flagship.fresh_graph import expand_fresh
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.flagship.scale_v1 import _pad
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field
from dart_ev.realism.online import OnlineIndex
from dart_ev.realism.package2_campaign import build_context

SCALE_TICKS_PER_WH = 10


def _configs(traces):
    configs = []
    for block in BLOCKS:
        origins = traces["blocks"][block]["mixed20"]["origins"]
        for sites in INVENTORIES:
            configs.append((block, PRIMARY_SEED, sites, 300, origins, "normal"))
            configs.append((block, PRIMARY_SEED, sites, 300, origins, "rush_hour"))
    b00 = traces["blocks"]["val2-b00"]["mixed20"]["origins"]
    for seed in SEEDS:
        for sites in (3, 25, 100):
            for horizon in (300, 600):
                configs.append(("val2-b00", seed, sites, horizon, b00, "normal"))
    seen = set()
    unique = []
    for item in configs:
        key = (item[0], item[1], item[2], item[3], item[5])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _site_order(label):
    return (label.need_wh, label.site)


def run_corrected(run_id: str = "run_final_eval"):
    traces = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    ctx = build_context()
    rows = []
    mismatches = []
    configs = _configs(traces)
    for block, seed, sites, horizon, origins, condition in configs:
        fake = {
            "origins": origins, "sites": sites, "placement_seed": seed, "horizon": horizon,
        }
        topo, origins, placement, footprint = _prepare(fake, ctx)
        field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
        limits = _limits_for(fake)
        try:
            holder = OnlineIndex(
                footprint, field, origins, horizon, STEP, limits, k=10, all_sites=True)
            topk = OnlineIndex(
                footprint, field, origins, horizon, STEP, limits, k=10, all_sites=False)
        except IndexLimit as err:
            rows.append({
                "block": block, "seed": seed, "sites": sites, "horizon": horizon,
                "condition": condition, "status": "resource_limit",
                "states": err.states, "arcs": err.arcs,
            })
            continue
        built, _fresh_rep = expand_fresh(footprint, field, origins, horizon, STEP, limits)
        cache = ProbeCache(built["graph"])
        for origin, source in holder.sources.items():
            bucket = holder.index.rows[holder.index.graph.state(source)]
            labels = sorted(bucket.values(), key=_site_order)
            site_map = {lab.site: lab.need_wh for lab in labels}
            full = _pad([lab.need_wh for lab in labels], 10)
            ranked = _pad([lab.need_wh for lab in topk.index.labels(topk.sources[origin])], 10)
            if ranked != full:
                mismatches.append({
                    "block": block, "origin": origin, "sites": sites, "horizon": horizon,
                    "condition": condition, "topk": ranked, "allsite": full,
                })
            cert_sites = [lab.site for lab in labels[:10]]
            errors = certify_ranks(
                built["graph"], built["sources"][origin], full, cert_sites, 10, cache)
            if errors:
                mismatches.append({
                    "block": block, "origin": origin, "sites": sites, "horizon": horizon,
                    "condition": condition, "kind": "certificate", "errors": errors,
                })
            finite = [v for v in full if v is not None]
            rec = {
                "block": block,
                "seed": seed,
                "sites": sites,
                "horizon": horizon,
                "condition": condition,
                "origin": origin,
                "status": "ok",
                "n_reachable": len(site_map),
                "ranks": full,
                "site_ids": [lab.site for lab in labels[:10]],
                "hypothetical_sites": max(0, sites - 3),
                "curated_sites": 3,
                "fallback_r2_minus_r1": None if full[0] is None or full[1] is None else full[1] - full[0],
                "fallback_r3_minus_r1": None if full[0] is None or full[2] is None else full[2] - full[0],
                "fallback_r10_minus_r1": None if full[0] is None or full[9] is None else full[9] - full[0],
                "finite_ranks": len(finite),
                "states": len(holder.index.graph.states),
                "arcs": len(holder.index.graph.arcs),
            }
            for kk, ff in ((1, 0), (1, 1), (2, 0), (2, 1), (5, 1), (10, 1)):
                outage = outage_row_from_site_map(site_map, origin, kk, ff)
                rec[f"outage_k{kk}_f{ff}_status"] = outage["status"]
                rec[f"outage_k{kk}_f{ff}_delta"] = outage["Delta_R"]
            rows.append(rec)
        print(json.dumps({
            "block": block, "seed": seed, "sites": sites, "horizon": horizon,
            "condition": condition, "origins": len(origins),
        }), flush=True)
    payload = {
        "status": "ok" if not mismatches else "mismatch",
        "study": "flagship-final-eval",
        "run_id": run_id,
        "note": (
            "Post-freeze correction of the deposited accessibility job. "
            "All-site rows are read in full. Query mathematics are unchanged."
        ),
        "n_configs": len(configs),
        "n_rows": len(rows),
        "mismatches": mismatches,
        "rows": rows,
        "scale_ticks_per_wh": SCALE_TICKS_PER_WH,
    }
    run_dir = OUT_ROOT / run_id
    write_lf_json(run_dir / "accessibility_corrected.json", payload)
    table = run_dir / "tables" / "accessibility_corrected.csv"
    table.parent.mkdir(parents=True, exist_ok=True)
    keys = [
        "block", "seed", "sites", "horizon", "condition", "origin", "status",
        "n_reachable", "finite_ranks", "fallback_r2_minus_r1", "fallback_r3_minus_r1",
        "fallback_r10_minus_r1",
        "outage_k1_f0_status", "outage_k1_f0_delta",
        "outage_k1_f1_status", "outage_k1_f1_delta",
        "outage_k2_f0_status", "outage_k2_f0_delta",
        "outage_k2_f1_status", "outage_k2_f1_delta",
        "outage_k5_f1_status", "outage_k5_f1_delta",
        "outage_k10_f1_status", "outage_k10_f1_delta",
        "hypothetical_sites", "curated_sites",
    ]
    with table.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(",".join(keys) + "\n")
        for row in rows:
            handle.write(",".join("" if row.get(c) is None else str(row.get(c)) for c in keys) + "\n")
    return payload


def main():
    payload = run_corrected()
    print(json.dumps({
        "status": payload["status"],
        "n_rows": payload["n_rows"],
        "n_mismatch": len(payload["mismatches"]),
    }, indent=2))
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
