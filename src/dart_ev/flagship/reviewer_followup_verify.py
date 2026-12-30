"""Untimed correctness checks and lost-rank padding replay."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.flagship.final_scientific_experiments import _context, _path_padding
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.flagship.optimized_forward import OptimizedForward
from dart_ev.flagship.reviewer_extension import K, STEP, _load_frozen, fields_for_trace
from dart_ev.flagship.reviewer_followup import ISSUE, OUT, _read_jsonl
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]


def _pad(values, k):
    out = list(values)[:k]
    while len(out) < k:
        out.append(None)
    return out


def verify_timing_subset():
    _, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    ctx = build_context()
    checks = []
    jobs = []
    for block, volumes, extent in (
        ("rx-b00", (1, 32), 32),
        ("rx-b00", (1, 4), None),
    ):
        trace = traces[block]
        for volume in volumes:
            jobs.append((block, volume, extent if extent is not None else volume, trace))
    # The first pair uses the constant 32-origin graph. The second uses the
    # original query-dependent forward extent.
    seen = set()
    for block, volume, materialized_n, trace in jobs:
        key = (block, volume, materialized_n)
        if key in seen:
            continue
        seen.add(key)
        materialized = trace["origins_ordered"][:materialized_n]
        queried = materialized[:volume]
        base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, materialized)
        footprint = OnlineFootprint(topo)
        field0, fields = fields_for_trace(trace, topo, ctx)
        holder = OnlineIndex(footprint, field0, materialized, 300, STEP, ctx["limits"], k=K)
        seq = [field0] + fields
        for phase in (0, 10, 20, 30):
            if phase:
                # Advance from the previous checked phase.
                start = 0 if phase == 10 or phase == 0 else (10 if phase == 20 else 20)
                # Rebuild the live index from scratch up to this phase for a clean check.
            live = OnlineIndex(footprint, field0, materialized, 300, STEP, ctx["limits"], k=K)
            for field in fields[:phase]:
                live.update(field, traffic="historical", rebuild=False)
            cache = ProbeCache(live.index.graph)
            opt = OptimizedForward(live.index.graph)
            errors = []
            for origin in queried:
                source = live.sources[origin]
                labels = live.index.labels(source)
                ranks = _pad([lab.need_wh for lab in labels], K)
                sites = _pad([lab.site for lab in labels], K)
                cert = certify_ranks(live.index.graph, source, ranks, sites, K, cache)
                if cert:
                    errors.append({"origin": origin, "certificate": cert})
                if opt.ranks(source, K) != ranks:
                    errors.append({"origin": origin, "optimized": opt.ranks(source, K), "index": ranks})
            checks.append({
                "block": block,
                "n_queried": volume,
                "n_materialized": materialized_n,
                "phase": phase,
                "errors": errors,
            })
            print(block, volume, materialized_n, phase, "errors", len(errors), flush=True)
    ok = all(not check["errors"] for check in checks)
    payload = {"status": "ok" if ok else "mismatch", "n": len(checks), "checks": checks}
    write_lf_json(OUT / "correctness.json", payload)
    return payload


def replay_lost_ranks():
    rows = _read_jsonl(OUT / "grids" / "rows.jsonl")
    index = {(row["panel"], row["origin"], row["condition"], row["step_s"]): row
             for row in rows if row.get("status") == "ok"}
    ctx, base, _ = _context()
    out = []
    for panel in ("primary", "new_stratified"):
        origins = sorted({row["origin"] for row in rows if row.get("panel") == panel})
        for origin in origins:
            for condition in ("normal", "rush_hour"):
                fine = index.get((panel, origin, condition, 1))
                coarse = index.get((panel, origin, condition, 5))
                if not fine or not coarse:
                    continue
                for rank in (1, 2):
                    if len(fine.get("ranks") or []) < rank:
                        continue
                    if len(coarse.get("ranks") or []) >= rank:
                        continue
                    witness = fine["ranks"][rank - 1]
                    topo = topology_with_origins(base, [origin])
                    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
                    pad = _path_padding(field, witness["edges"], witness["arrival_pos_m"], 5)
                    out.append({
                        "panel": panel,
                        "origin": origin,
                        "condition": condition,
                        "rank": rank,
                        "fine_threshold_wh": witness["threshold_wh"],
                        "fine_arrival_s": witness["arrival_s"],
                        "movements": max(0, len(witness["edges"]) - 1),
                        "coarse_padding_s": pad["padding_s"],
                        "coarse_unrounded_s": pad["unrounded_s"],
                        "coarse_elapsed_s": pad["rounded_elapsed_s"],
                        "coarse_path_threshold_wh": pad["threshold_wh_on_path"],
                        "exceeds_300s_after_padding": pad["rounded_elapsed_s"] > 300,
                    })
                    print(panel, origin, condition, rank, pad["rounded_elapsed_s"], flush=True)
    write_lf_json(OUT / "grids" / "lost_rank_padding.json", {"n": len(out), "rows": out})
    return out


def main():
    verify_timing_subset()
    replay_lost_ranks()


if __name__ == "__main__":
    main()
