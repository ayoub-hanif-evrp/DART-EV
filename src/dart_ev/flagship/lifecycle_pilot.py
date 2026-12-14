"""Phase 1 development pilot: long-revision lifecycle vs strong exact baselines.

Development diagnostic only — not a confirmatory holdout.
Reuses Package2 Casablanca context and long_revision field patterns.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache  # query_batch preferred
from dart_ev.flagship.scenario_digest import scenario_content_digest
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.benchmark_boundaries import paired_ratio
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins, _query_maintained
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import (
    _ms,
    _peak_mib,
    _site_topology,
    build_context,
)

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "pilot"


def _field_for(ctx, topo, pattern, i, field0, condition, issue, budget):
    corridor_u1 = ctx["topology"]["corridors"]["U1"]
    corridor_u2 = ctx["topology"]["corridors"]["U2"]
    far = {"edges": [ctx["far_edge"]], "on": issue + 15, "off": issue + 60, "speed": 1.0}
    if pattern == "alternate_restriction_U2":
        if i % 2 == 0:
            event = corridor_u2 | {"on": issue + 15, "off": issue + budget - 15}
            return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                              condition, issue, (), event)
        return field0
    if pattern == "cycle_restriction_U1_then_broad":
        mod = i % 4
        if mod == 0:
            event = corridor_u1 | {"on": issue + 15, "off": issue + budget - 15}
            return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                              condition, issue, (), event)
        if mod == 1:
            return field0
        if mod == 2:
            return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                              "rush_hour", issue)
        return field0
    if pattern == "restrict_reopen_noop_cycle":
        mod = i % 3
        if mod == 0:
            event = corridor_u1 | {"on": issue + 15, "off": issue + budget - 15}
            return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                              condition, issue, (), event)
        if mod == 1:
            return field0
        return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                          condition, issue, (), far)
    if pattern == "nonrepeating_local_U1":
        # Progressive on-window shifts: content rarely repeats exactly.
        on = issue + 15 + (i % 17)
        off = min(issue + budget - 5, on + 40 + (i % 11))
        event = corridor_u1 | {"on": on, "off": off}
        return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                          condition, issue, (), event)
    raise ValueError(pattern)


def _thresholds_map(out_lists):
    """Normalize origin -> list[need] comparisons."""
    return {o: list(v) for o, v in out_lists.items()}


def run_strong_baseline_long_revision(
    *,
    workload_id: str,
    pattern: str,
    revisions: int = 100,
    repeat: int = 0,
    snapshot_budget: int = 8,
    budget: int = 300,
    step: int = 5,
    k: int = 2,
    n_origins: int = 4,
):
    ctx = build_context()
    samples = ctx["samples"]
    if n_origins in samples:
        origins = list(samples[n_origins])
    elif str(n_origins) in samples:
        origins = list(samples[str(n_origins)])
    else:
        origins = list(next(iter(samples.values())))[:n_origins]
    S = 3
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    condition, issue = "normal", 900
    limits = ctx["limits"]
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, issue)

    try:
        started = perf_counter_ns()
        repair_idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
        repair_cold = _ms(started)
        started = perf_counter_ns()
        rebuild_idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
        rebuild_cold = _ms(started)
        started = perf_counter_ns()
        demand_graph = OnlineGraphMaintainer(
            footprint, field0, origins, budget, step, limits, traffic="historical")
        demand_cold = _ms(started)
        started = perf_counter_ns()
        sel_graph = OnlineGraphMaintainer(
            footprint, field0, origins, budget, step, limits, traffic="historical")
        selective = SelectiveDemandCache(sel_graph.graph, k)
        selective_cold = _ms(started)
        started = perf_counter_ns()
        snap_graph = OnlineGraphMaintainer(
            footprint, field0, origins, budget, step, limits, traffic="historical")
        snapshot = BoundedSnapshotCache(max_entries=max(32, int(snapshot_budget)))
        snapshot_cold = _ms(started)
    except IndexLimit as error:
        return {"status": "resource_limit", "workload_id": workload_id,
                "states": error.states, "arcs": error.arcs}

    demand_solver = DemandDrivenBackward(demand_graph.graph, k)
    totals = {m: {"update": 0.0, "query": 0.0} for m in (
        "index-topk", "index-rebuild", "demand-maintained", "selective-demand", "snapshot-cache")}
    totals["index-topk"]["cold"] = repair_cold
    totals["index-rebuild"]["cold"] = rebuild_cold
    totals["demand-maintained"]["cold"] = demand_cold
    totals["selective-demand"]["cold"] = selective_cold
    totals["snapshot-cache"]["cold"] = snapshot_cold

    mismatches = []
    prefix_marks = {1, 5, 10, 25, 50, revisions}
    prefix_rows = []
    snap_hits = snap_misses = 0
    current_field = field0

    def _content_digest(field):
        return scenario_content_digest(
            topology=topo, field=field, origins=origins,
            budget=budget, step=step, k=k, traffic="historical",
        )

    def query_all():
        nonlocal snap_hits, snap_misses
        out = {}
        # repair / rebuild
        out["index-topk"], q_r, _ = _query_maintained(
            repair_idx.index, repair_idx.sources, "index-topk", k)
        out["index-rebuild"], q_b, _ = _query_maintained(
            rebuild_idx.index, rebuild_idx.sources, "index-rebuild", k)
        started = perf_counter_ns()
        out["demand-maintained"] = {
            origin: [lab.need_wh for lab in demand_solver.labels(source)]
            for origin, source in demand_graph.sources.items()
        }
        q_d = _ms(started)
        started = perf_counter_ns()
        out["selective-demand"] = {
            origin: [lab.need_wh for lab in selective.labels(source)]
            for origin, source in sel_graph.sources.items()
        }
        q_s = _ms(started)
        started = perf_counter_ns()
        snap_out = snapshot.query_batch(
            snap_graph.graph, snap_graph.sources, k,
            content_digest=_content_digest(current_field),
        )
        q_snap = _ms(started)
        snap_hits = snapshot.costs.hits
        snap_misses = snapshot.costs.misses
        out["snapshot-cache"] = snap_out
        qtimes = {
            "index-topk": q_r, "index-rebuild": q_b, "demand-maintained": q_d,
            "selective-demand": q_s, "snapshot-cache": q_snap,
        }
        return out, qtimes

    out0, q0 = query_all()
    for m, q in q0.items():
        totals[m]["query"] += q
    ref = out0["index-topk"]
    for m, vals in out0.items():
        for origin in ref:
            if list(vals[origin]) != list(ref[origin]):
                mismatches.append({"phase": "cold", "method": m, "origin": origin})

    cum = {m: totals[m]["cold"] + totals[m]["query"] for m in totals}

    for i in range(revisions):
        field = _field_for(ctx, topo, pattern, i, field0, condition, issue, budget)
        current_field = field
        started = perf_counter_ns()
        st_r = repair_idx.update(field, traffic="historical", rebuild=False)
        totals["index-topk"]["update"] += _ms(started)
        started = perf_counter_ns()
        rebuild_idx.update(field, traffic="historical", rebuild=True)
        totals["index-rebuild"]["update"] += _ms(started)
        started = perf_counter_ns()
        demand_graph.update(field, traffic="historical")
        totals["demand-maintained"]["update"] += _ms(started)
        # demand solver sees same graph; DemandDrivenBackward uses live rows cleared on revision
        demand_solver = DemandDrivenBackward(demand_graph.graph, k)

        started = perf_counter_ns()
        st_sel = sel_graph.update(field, traffic="historical")
        selective.observe_apply(set(st_sel.get("dirty") or []), None)
        totals["selective-demand"]["update"] += _ms(started)

        started = perf_counter_ns()
        snap_graph.update(field, traffic="historical")
        totals["snapshot-cache"]["update"] += _ms(started)

        outs, qtimes = query_all()
        for m, q in qtimes.items():
            totals[m]["query"] += q
            cum[m] = totals[m]["cold"] + totals[m]["update"] + totals[m]["query"]
        ref = outs["index-topk"]
        for m, vals in outs.items():
            for origin in ref:
                if list(vals[origin]) != list(ref[origin]):
                    mismatches.append({"phase": i, "method": m, "origin": origin})
                    break
        if (i + 1) in prefix_marks:
            prefix_rows.append({
                "prefix": i + 1,
                "lifecycle_ms": {m: round(cum[m], 3) for m in cum},
                "ratios_vs_index_topk": {
                    m: round(paired_ratio(cum[m], cum["index-topk"]), 4)
                    for m in cum if m != "index-topk"
                },
                "changed_arcs": st_r.get("changed_arcs"),
                "snapshot_hits": snap_hits,
                "snapshot_misses": snap_misses,
            })

    life = {m: round(totals[m]["cold"] + totals[m]["update"] + totals[m]["query"], 3)
            for m in totals}
    return {
        "status": "ok",
        "panel": "flagship_phase1_strong_baseline_pilot",
        "development_only": True,
        "not_holdout": True,
        "workload_id": workload_id,
        "pattern": pattern,
        "repeat": repeat,
        "revisions": revisions,
        "origins": len(origins),
        "budget_s": budget,
        "step_s": step,
        "k": k,
        "S": S,
        "snapshot_max_entries": snapshot_budget,
        "placement": placement,
        "lifecycle_total_ms": life,
        "cold_ms": {m: round(totals[m]["cold"], 3) for m in totals},
        "update_total_ms": {m: round(totals[m]["update"], 3) for m in totals},
        "query_total_ms": {m: round(totals[m]["query"], 3) for m in totals},
        "ratios_vs_index_topk_lifecycle": {
            m: round(paired_ratio(life[m], life["index-topk"]), 4)
            for m in life if m != "index-topk"
        },
        "threshold_mismatch_count": len(mismatches),
        "mismatches": mismatches[:30],
        "prefix_curves": prefix_rows,
        "snapshot_costs": {
            "hits": snapshot.costs.hits,
            "misses": snapshot.costs.misses,
            "evictions": snapshot.costs.eviction_count,
            "digest_ms": round(snapshot.costs.digest_ms, 3),
        },
        "selective_costs": {
            "cache_hits": selective.costs.cache_hits,
            "lazy_recomputes": selective.costs.lazy_recomputes,
            "full_clears": selective.costs.full_clears,
            "dirty_marks": selective.costs.dirty_marks,
        },
        "peak_rss_mib": _peak_mib(),
        "digest_fix": (
            "scenario_content_digest(field,topology,origins,budget,step) for snapshot; "
            "graph.revision excluded from semantic graph digest"
        ),
    }


def run_pilot_suite(*, revisions: int = 100, repeats: int = 2, snapshot_budget: int = 8):
    OUT.mkdir(parents=True, exist_ok=True)
    workloads = [
        ("larger_exposed_U2", "alternate_restriction_U2"),
        ("mixed_local_broad", "cycle_restriction_U1_then_broad"),
        ("nonrepeating_local_U1", "nonrepeating_local_U1"),
        ("reopen_and_noop_short", "restrict_reopen_noop_cycle"),
    ]
    # Short case: fewer revisions
    rows = []
    wall0 = perf_counter_ns()
    for wid, pattern in workloads:
        revs = 20 if wid.endswith("_short") else revisions
        for rep in range(repeats):
            print(f"RUN {wid} rep={rep} revs={revs}", flush=True)
            row = run_strong_baseline_long_revision(
                workload_id=wid, pattern=pattern, revisions=revs,
                repeat=rep, snapshot_budget=snapshot_budget,
            )
            rows.append(row)
            (OUT / f"row_{wid}_r{rep}.json").write_text(
                json.dumps(row, indent=2) + "\n", encoding="utf-8")
            if row.get("status") != "ok":
                print("  STATUS", row.get("status"), flush=True)
            else:
                print("  life", row["lifecycle_total_ms"], "mismatches",
                      row["threshold_mismatch_count"], flush=True)
    wall_s = (perf_counter_ns() - wall0) / 1e9
    ok = [r for r in rows if r.get("status") == "ok"]
    summary = {
        "status": "PASS" if ok and all(r["threshold_mismatch_count"] == 0 for r in ok) else "FAIL",
        "n_rows": len(rows),
        "n_ok": len(ok),
        "wall_seconds": round(wall_s, 2),
        "repeats": repeats,
        "revisions_long": revisions,
        "snapshot_budget_primary": snapshot_budget,
        "methods": [
            "index-topk", "index-rebuild", "demand-maintained",
            "selective-demand", "snapshot-cache",
        ],
        "rows": rows,
    }
    # Aggregate medians per workload
    by_w = {}
    for r in ok:
        by_w.setdefault(r["workload_id"], []).append(r)
    table = []
    for wid, group in by_w.items():
        med = {}
        for m in summary["methods"]:
            med[m] = statistics.median(g["lifecycle_total_ms"][m] for g in group)
        ratios = {
            m: statistics.median(g["ratios_vs_index_topk_lifecycle"][m] for g in group)
            for m in summary["methods"] if m != "index-topk"
        }
        table.append({
            "workload_id": wid,
            "n_repeats": len(group),
            "median_lifecycle_ms": med,
            "median_ratio_baseline_over_index": ratios,
            "mismatches_total": sum(g["threshold_mismatch_count"] for g in group),
        })
    summary["table"] = table
    (OUT / "rows.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    _write_table_md(table, OUT / "T_pilot_strong_baselines.md")
    return summary


def _write_table_md(table, path: Path):
    lines = [
        "# Flagship Phase 1 pilot — strong baselines (development)",
        "",
        "Median lifecycle ms and median paired ratios (baseline ÷ index-topk). Not holdouts.",
        "",
        "| Workload | index-topk | rebuild | demand-maint | selective | snapshot | rebuild/idx | demand/idx | selective/idx | snapshot/idx |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in table:
        m = row["median_lifecycle_ms"]
        r = row["median_ratio_baseline_over_index"]
        lines.append(
            f"| {row['workload_id']} | {m['index-topk']:.0f} | {m['index-rebuild']:.0f} | "
            f"{m['demand-maintained']:.0f} | {m['selective-demand']:.0f} | {m['snapshot-cache']:.0f} | "
            f"{r['index-rebuild']:.3f}× | {r['demand-maintained']:.3f}× | "
            f"{r['selective-demand']:.3f}× | {r['snapshot-cache']:.3f}× |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys
    revs = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    reps = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    summary = run_pilot_suite(revisions=revs, repeats=reps)
    print(json.dumps({
        "status": summary["status"],
        "wall_seconds": summary["wall_seconds"],
        "table": summary["table"],
    }, indent=2))
