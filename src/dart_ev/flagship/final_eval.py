"""Final scientific evaluation for DART-EV.

The core algorithm is unchanged. Scale v1 and scale v2 remain frozen. This study
adds multi-block and multi-seed generalizability, longer horizons under
predeclared expansion budgets, repeated multi-rank cells, cache-length
sensitivity, accessibility analysis, and independent certificates.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from dart_ev.certified.outage_resilience import outage_row_from_site_map
from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.scale_v1 import (
    CORE_METHODS,
    ISSUE,
    LIMITS,
    STEP,
    _fields_from_events,
    _host,
    _label_count,
    _ms,
    _pad,
    _percentile,
    _query_index,
)
from dart_ev.flagship.scale_v2 import _current_ws, cache_events, certify_thresholds, deep_size
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "final_eval"
OUT_ROOT = ROOT / "results" / "flagship" / "final_eval"
V2_TRACES = ROOT / "configs" / "flagship" / "validation_v2" / "traces.json"

SEEDS = (2026120401, 2026120402, 2026120403)
PRIMARY_SEED = 2026120401
BLOCKS = tuple(f"val2-b0{i}" for i in range(8))
INVENTORIES = (3, 10, 25, 50, 100)
CACHE_METHODS = ("index-topk", "cached-topk", "cached-demand")
LIMITS_900 = {
    "max_index_states": 1200000,
    "max_index_arcs": 4000000,
    "max_peak_mib": 12000,
    "worker_s": 600,
    "minimum_disk_gib": 5,
}
LIMITS_1800 = {
    "max_index_states": 2500000,
    "max_index_arcs": 8000000,
    "max_peak_mib": 12000,
    "worker_s": 900,
    "minimum_disk_gib": 5,
}
CACHE_ENTRIES = 32


def _limits_for(job):
    horizon = int(job.get("horizon") or 300)
    if horizon >= 1800:
        return dict(LIMITS_1800)
    if horizon >= 900:
        return dict(LIMITS_900)
    return dict(LIMITS)


def _prepare(job, ctx):
    origins = list(job["origins"])
    seed = int(job.get("placement_seed") or PRIMARY_SEED)
    base, placement = _site_topology(ctx, int(job["sites"]), seed)
    topo = topology_with_origins(base, origins)
    return topo, origins, placement, OnlineFootprint(topo)


def _job_id(job):
    return (
        f"{job['panel']}__{job.get('block', 'na')}__s{job.get('placement_seed', PRIMARY_SEED)}__"
        f"{job.get('sites', 'na')}__k{job.get('k', 'na')}__h{job.get('horizon', 'na')}__"
        f"o{job.get('n_origins', 'na')}__{job.get('method', job.get('memory_mode', 'na'))}__"
        f"r{job.get('repeat', 0)}__{job.get('trace', 'na')}__c{job.get('cache_entries', CACHE_ENTRIES)}"
    ).replace(":", "-")


def _v2_trace(trace_id, n):
    design = json.loads(V2_TRACES.read_text(encoding="utf-8"))
    trace = next(t for t in design["traces"] if t["trace_id"] == trace_id)
    return {
        "source_trace_id": trace_id,
        "block_id": trace["block_id"],
        "road": trace["road"],
        "origins": list(trace["origins"]),
        "prefix_revisions": n,
        "events": list(trace["events"][:n]),
    }


def freeze_study():
    if (OUT_ROOT / "run_final_eval").is_dir():
        raise SystemExit("final_eval already has a production run; create a new study ID")
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    traces = {"blocks": {}, "cache": {}, "natural": {}}
    for block in BLOCKS:
        traces["blocks"][block] = {
            "mixed20": _v2_trace(f"{block}-mixed", 20),
            "local_high20": _v2_trace(f"{block}-local_high", 20),
        }
    for family in ("local_high", "mixed"):
        for n in (20, 50, 100, 200):
            traces["natural"][f"{family}:{n}"] = _v2_trace(f"val2-b00-{family}", n)
    for n in (20, 50, 100, 200):
        rates = (0.0, 0.50, 1.0) if n != 100 else (0.0, 0.25, 0.50, 0.75, 1.0)
        for rate in rates:
            traces["cache"][f"{n}:{rate:.2f}"] = {
                "revisions": n,
                "target_hit_rate": rate,
                "events": cache_events(rate, n),
            }

    jobs = []

    def add(job):
        job.setdefault("placement_seed", PRIMARY_SEED)
        job.setdefault("cache_entries", CACHE_ENTRIES)
        job.setdefault("k", 2)
        job.setdefault("horizon", 300)
        job["job_id"] = _job_id(job)
        jobs.append(job)

    for block in BLOCKS:
        origins = traces["blocks"][block]["mixed20"]["origins"]
        for sites in INVENTORIES:
            for method in CORE_METHODS:
                for repeat in range(3):
                    add({
                        "panel": "blocks",
                        "kind": "lifecycle",
                        "block": block,
                        "sites": sites,
                        "origins": origins,
                        "n_origins": len(origins),
                        "method": method,
                        "repeat": repeat,
                        "trace": f"block:{block}:mixed20",
                        "revisions": 20,
                    })
            add({
                "panel": "correctness",
                "kind": "validate",
                "block": block,
                "sites": 3 if sites == 3 else 25 if sites == 25 else None,
                "origins": origins,
                "n_origins": len(origins),
                "method": "validate",
                "repeat": 0,
                "trace": f"block:{block}:mixed20",
                "revisions": 5,
            })
    # The loop above would add correctness for every inventory; keep only 3 and 25.
    jobs[:] = [j for j in jobs if not (j["panel"] == "correctness" and j.get("sites") is None)]

    b00 = traces["blocks"]["val2-b00"]["mixed20"]["origins"]
    b04 = traces["blocks"]["val2-b04"]["mixed20"]["origins"]
    for seed in SEEDS[1:]:
        for sites in INVENTORIES:
            for method in CORE_METHODS:
                for repeat in range(3):
                    add({
                        "panel": "placements",
                        "kind": "lifecycle",
                        "block": "val2-b00",
                        "placement_seed": seed,
                        "sites": sites,
                        "origins": b00,
                        "n_origins": 4,
                        "method": method,
                        "repeat": repeat,
                        "trace": "block:val2-b00:mixed20",
                        "revisions": 20,
                    })
        for sites in (25, 100):
            for method in CORE_METHODS:
                for repeat in range(3):
                    add({
                        "panel": "placements",
                        "kind": "lifecycle",
                        "block": "val2-b04",
                        "placement_seed": seed,
                        "sites": sites,
                        "origins": b04,
                        "n_origins": 4,
                        "method": method,
                        "repeat": repeat,
                        "trace": "block:val2-b04:mixed20",
                        "revisions": 20,
                    })
        add({
            "panel": "correctness",
            "kind": "validate",
            "block": "val2-b00",
            "placement_seed": seed,
            "sites": 25,
            "origins": b00,
            "n_origins": 4,
            "method": "validate",
            "repeat": 0,
            "trace": "block:val2-b00:mixed20",
            "revisions": 5,
        })

    for seed in SEEDS:
        for sites in INVENTORIES:
            for mode in ("graph-only", "topk", "allsite"):
                for repeat in range(3):
                    add({
                        "panel": "memory",
                        "kind": "memory",
                        "block": "val2-b00",
                        "placement_seed": seed,
                        "sites": sites,
                        "origins": b00,
                        "n_origins": 4,
                        "memory_mode": mode,
                        "repeat": repeat,
                    })
    for block in BLOCKS[1:]:
        origins = traces["blocks"][block]["mixed20"]["origins"]
        for mode in ("graph-only", "topk", "allsite"):
            add({
                "panel": "memory",
                "kind": "memory",
                "block": block,
                "sites": 25,
                "origins": origins,
                "n_origins": 4,
                "memory_mode": mode,
                "repeat": 0,
            })

    for seed in SEEDS:
        for sites in (25, 50, 100):
            for k in (1, 2, 3, 5, 10):
                for method in ("allsite-rebuild", "topk-rebuild"):
                    for repeat in range(3):
                        add({
                            "panel": "rank",
                            "kind": "cold",
                            "block": "val2-b00",
                            "placement_seed": seed,
                            "sites": sites,
                            "k": k,
                            "origins": b00,
                            "n_origins": 4,
                            "method": method,
                            "repeat": repeat,
                        })

    for n in (20, 50, 100, 200):
        rates = ("0.00", "0.50", "1.00") if n != 100 else ("0.00", "0.25", "0.50", "0.75", "1.00")
        for rate in rates:
            for method in CACHE_METHODS:
                for repeat in range(3):
                    add({
                        "panel": "cache_controlled",
                        "kind": "lifecycle",
                        "block": "val2-b00",
                        "sites": 3,
                        "origins": b00,
                        "n_origins": 4,
                        "method": method,
                        "repeat": repeat,
                        "trace": f"cache:{n}:{rate}",
                        "cache_target": rate,
                        "revisions": n,
                    })
        for family in ("local_high", "mixed"):
            for method in CACHE_METHODS:
                for repeat in range(3):
                    add({
                        "panel": "cache_natural",
                        "kind": "lifecycle",
                        "block": "val2-b00",
                        "sites": 3,
                        "origins": b00,
                        "n_origins": 4,
                        "method": method,
                        "repeat": repeat,
                        "trace": f"natural:{family}:{n}",
                        "revisions": n,
                    })

    origin1 = b00[:1]
    horizon_cells = (
        (900, 3, b00, 4, 3),
        (900, 25, b00, 4, 3),
        (900, 50, origin1, 1, 1),
        (900, 100, origin1, 1, 1),
        (1800, 3, b00, 4, 3),
        (1800, 25, origin1, 1, 2),
    )
    for horizon, sites, origins, n_origins, repeats in horizon_cells:
        for method in ("allsite-rebuild", "topk-rebuild"):
            for repeat in range(repeats):
                add({
                    "panel": "horizon",
                    "kind": "cold",
                    "block": "val2-b00",
                    "sites": sites,
                    "horizon": horizon,
                    "origins": origins,
                    "n_origins": n_origins,
                    "method": method,
                    "repeat": repeat,
                })
        add({
            "panel": "correctness",
            "kind": "validate",
            "block": "val2-b00",
            "sites": sites,
            "horizon": horizon,
            "origins": origins,
            "n_origins": n_origins,
            "method": "validate",
            "repeat": 0,
            "trace": "block:val2-b00:mixed20",
            "revisions": 0,
        })

    add({
        "panel": "accessibility",
        "kind": "access",
        "block": "all",
        "sites": 0,
        "origins": b00,
        "n_origins": 4,
        "method": "access",
        "repeat": 0,
    })

    protocol = {
        "id": "flagship-final-eval",
        "status": "frozen",
        "algorithm_unchanged": True,
        "predecessors": ["flagship-scale-v1", "flagship-scale-v2"],
        "placement_seeds": list(SEEDS),
        "blocks": list(BLOCKS),
        "inventories": list(INVENTORIES),
        "limits_300_600": LIMITS,
        "limits_900": LIMITS_900,
        "limits_1800": LIMITS_1800,
        "cache_source_entries": CACHE_ENTRIES,
        "core_methods": list(CORE_METHODS),
        "cache_methods": list(CACHE_METHODS),
        "design": (
            "Matched rather than Cartesian. All eight blocks use seed 2026120401 and "
            "inventories 3/10/25/50/100. Additional seeds 2026120402 and 2026120403 "
            "are evaluated on B00 for all inventories and on B04 for 25 and 100 sites. "
            "Lifecycle traces are 20-revision mixed prefixes of the frozen validation_v2 "
            "schedules. Rank cells use three seeds, sites 25/50/100, k=1/2/3/5/10 and "
            "three repeats. Cache cells use lengths 20/50/100/200, controlled hit rates, "
            "and the frozen local-high and mixed prefixes."
        ),
        "horizon_policy": (
            "300 s and 600 s keep historical caps. A timing-blind expansion pilot found "
            "that 900 s and 1800 s exceed those caps. Caps were therefore raised before "
            "production timing to 1200000 states / 4000000 arcs at 900 s and 2500000 "
            "states / 8000000 arcs at 1800 s. The mathematical query is unchanged."
        ),
        "n_jobs": len(jobs),
    }
    write_lf_json(CFG_DIR / "protocol.json", protocol)
    write_lf_json(CFG_DIR / "traces.json", traces)
    manifest = {
        "n_jobs": len(jobs),
        "jobs": jobs,
        "protocol_sha256": sha256_file(CFG_DIR / "protocol.json"),
        "traces_sha256": sha256_file(CFG_DIR / "traces.json"),
        "source_sha256": {
            "final_eval.py": sha256_file(Path(__file__)),
            "index.py": sha256_file(ROOT / "src/dart_ev/incremental/index.py"),
            "scale_v2.py": sha256_file(ROOT / "src/dart_ev/flagship/scale_v2.py"),
        },
        "v2_traces_sha256": sha256_file(V2_TRACES),
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_lf_json(CFG_DIR / "manifest.json", manifest)
    return {"protocol": protocol, "manifest": manifest}


def _load_frozen():
    protocol = json.loads((CFG_DIR / "protocol.json").read_text(encoding="utf-8"))
    traces = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    manifest = json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8"))
    if sha256_file(CFG_DIR / "protocol.json") != manifest["protocol_sha256"]:
        raise SystemExit("protocol hash mismatch")
    if sha256_file(CFG_DIR / "traces.json") != manifest["traces_sha256"]:
        raise SystemExit("traces hash mismatch")
    if sha256_file(Path(__file__)) != manifest["source_sha256"]["final_eval.py"]:
        raise SystemExit("final_eval.py changed after freeze; create a new study ID")
    return protocol, traces, manifest


def _trace_events(job, traces):
    name = job.get("trace")
    if not name:
        return []
    n = int(job.get("revisions") or 0)
    if name.startswith("block:"):
        _, block, family = name.split(":")
        return traces["blocks"][block][family]["events"][:n]
    if name.startswith("cache:"):
        _, length, rate = name.split(":")
        return traces["cache"][f"{length}:{rate}"]["events"][:n]
    if name.startswith("natural:"):
        _, family, length = name.split(":")
        return traces["natural"][f"{family}:{length}"]["events"][:n]
    return []


def _timeout_for(job):
    if job["kind"] == "access":
        return 3600
    if job["kind"] == "validate":
        return 900
    if int(job.get("horizon") or 300) >= 1800:
        return 900
    if int(job.get("horizon") or 300) >= 900:
        return 600
    if int(job.get("revisions") or 0) >= 100:
        return 600
    return 300


def run_memory_job(job):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
    limits = _limits_for(job)
    gc.collect()
    try:
        if job["memory_mode"] == "graph-only":
            holder = OnlineGraphMaintainer(
                footprint, field0, origins, job["horizon"], STEP, limits, traffic="historical")
            labels = 0
            index_bytes = 0
            states = len(holder.graph.states)
            arcs = len(holder.graph.arcs)
        else:
            holder = OnlineIndex(
                footprint, field0, origins, job["horizon"], STEP, limits,
                k=job["k"], all_sites=(job["memory_mode"] == "allsite"))
            labels = _label_count(holder.index)
            index_bytes = deep_size(holder.index.rows)
            states = len(holder.index.graph.states)
            arcs = len(holder.index.graph.arcs)
    except IndexLimit as err:
        return {
            "status": "resource_limit", "job_id": job["job_id"], "panel": job["panel"],
            "states": err.states, "arcs": err.arcs,
        }
    peak = _memory()
    current = _current_ws()
    return {
        "status": "ok",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "block": job.get("block"),
        "placement_seed": job.get("placement_seed"),
        "sites": job["sites"],
        "memory_mode": job["memory_mode"],
        "repeat": job["repeat"],
        "states": states,
        "arcs": arcs,
        "retained_labels": labels,
        "index_rows_bytes": index_bytes,
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "current_ws_mib": None if current is None else round(current / (1024 * 1024), 3),
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
    }


def run_validate_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces)
    field0, fields = _fields_from_events(topo, ctx, events)
    limits = _limits_for(job)
    try:
        holder = OnlineIndex(
            footprint, field0, origins, job["horizon"], STEP, limits, k=job["k"], all_sites=False)
        allsite = OnlineIndex(
            footprint, field0, origins, job["horizon"], STEP, limits, k=job["k"], all_sites=True)
    except IndexLimit as err:
        return {
            "status": "resource_limit", "job_id": job["job_id"], "panel": job["panel"],
            "states": err.states, "arcs": err.arcs,
        }
    phases = [("cold", field0)] + [(f"rev{i}", field) for i, field in enumerate(fields, start=1)]
    mismatches = []
    checked = 0
    for i, (label, field) in enumerate(phases):
        if i:
            holder.update(field, traffic="historical", rebuild=False)
            allsite.update(field, traffic="historical", rebuild=False)
        built, fresh_rep = expand_fresh(footprint, field, origins, job["horizon"], STEP, limits)
        live_rep = reachable_representation(holder.index.graph, holder.sources)
        graph_mismatch = compare_representations(live_rep, fresh_rep)
        if graph_mismatch:
            mismatches.append({"phase": label, "kind": "graph", "fields": graph_mismatch})
        cache = ProbeCache(built["graph"])
        for origin, source in holder.sources.items():
            topk = [lab.need_wh for lab in holder.index.labels(source)]
            full = [lab.need_wh for lab in allsite.index.labels(source)]
            if topk != full:
                mismatches.append({
                    "phase": label, "kind": "rank", "origin": origin, "topk": topk, "allsite": full,
                })
            ranks = _pad(topk, job["k"])
            sites = [lab.site for lab in holder.index.labels(source)]
            errors = certify_ranks(built["graph"], built["sources"][origin], ranks, sites, job["k"], cache)
            if errors:
                mismatches.append({
                    "phase": label, "kind": "certificate", "origin": origin, "errors": errors,
                })
            checked += 1
    reachable = {
        origin: len(allsite.index.rows[allsite.index.graph.state(source)])
        for origin, source in allsite.sources.items()
    }
    return {
        "status": "ok" if not mismatches else "mismatch",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "block": job.get("block"),
        "sites": job["sites"],
        "horizon": job["horizon"],
        "placement_seed": job.get("placement_seed"),
        "checked_origin_phases": checked,
        "reachable_sites": reachable,
        "states": len(holder.index.graph.states),
        "arcs": len(holder.index.graph.arcs),
        "mismatches": mismatches,
        "placement": placement,
    }


def run_method_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces) if job["kind"] == "lifecycle" else []
    field0, fields = _fields_from_events(topo, ctx, events)
    method = job["method"]
    k = int(job["k"])
    horizon = int(job["horizon"])
    limits = _limits_for(job)
    cache_entries = int(job.get("cache_entries") or CACHE_ENTRIES)
    all_sites = method.startswith("allsite")
    cached = method in {"cached-demand", "cached-topk"}
    index_method = method in {
        "allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair",
        "index-topk", "cached-topk",
    }
    identity_ms = 0.0
    static = None
    t_life = perf_counter_ns()
    t_cold = perf_counter_ns()
    if cached:
        t_id = perf_counter_ns()
        static = static_model_fingerprint(
            topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
        identity_ms = _ms(t_id)
    try:
        if index_method:
            holder = OnlineIndex(
                footprint, field0, origins, horizon, STEP, limits, k=k, all_sites=all_sites)
            sources = holder.sources
            demand = None
        else:
            maint = OnlineGraphMaintainer(
                footprint, field0, origins, horizon, STEP, limits, traffic="historical")
            holder = maint
            sources = maint.sources
            demand = DemandDrivenBackward(maint.graph, k) if method == "cached-demand" else None
    except IndexLimit as err:
        return {
            "status": "resource_limit",
            "job_id": job["job_id"],
            "panel": job["panel"],
            "method": method,
            "block": job.get("block"),
            "sites": job["sites"],
            "k": k,
            "horizon": horizon,
            "states": err.states,
            "arcs": err.arcs,
        }

    cache = SourceLRU(cache_entries) if cached else None
    last_answers = None

    def scenario_key(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=horizon, step=STEP, k=k)

    def query_live():
        nonlocal last_answers, demand
        if index_method:
            out = _query_index(holder.index, sources, k)
        else:
            if demand is None:
                demand = DemandDrivenBackward(holder.graph, k)
            out = {o: _pad([lab.need_wh for lab in demand.labels(s)], k) for o, s in sources.items()}
        last_answers = out
        return out

    cold_key = scenario_key(field0) if cached else None
    cold_out = query_live()
    if cache is not None:
        cache.store(cold_key, cold_out)
    cold_ms = _ms(t_cold)
    update_times = []
    query_times = []
    request_latencies = []
    work = {
        "recomputed": 0, "changed_signatures": 0, "changed_arcs": 0,
        "answer_changes": 0, "cache_hits_batches": 0, "cache_miss_batches": 0,
    }
    prev = digest_thresholds(cold_out)
    update_ms = query_ms = 0.0
    finite_rank = {str(j): 0 for j in range(1, k + 1)}
    for origin, values in cold_out.items():
        for j, value in enumerate(values, start=1):
            if value is not None:
                finite_rank[str(j)] += 1
    for field in fields:
        t_req = perf_counter_ns()
        t_upd = perf_counter_ns()
        st = {"changed_arcs": 0, "changed_terminals": 0, "recomputed": 0, "changed_signatures": 0}
        hit = False
        out_cached = None
        key = scenario_key(field) if cached else None
        if cached:
            cached_ans = cache.peek_all(key, origins)
            if cached_ans is not None:
                hit = True
                out_cached = {o: _pad(cached_ans[o], k) for o in origins}
            else:
                if method == "cached-topk":
                    st = holder.update(field, traffic="historical", rebuild=False)
                else:
                    st = holder.update(field, traffic="historical")
                    dirty = set(st.get("dirty") or [])
                    effective = bool(dirty) or (st.get("changed_arcs") or 0) or (
                        st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
                    if effective or demand is None:
                        demand = DemandDrivenBackward(holder.graph, k)
        elif method in {"topk-repair", "allsite-repair", "index-topk"}:
            st = holder.update(field, traffic="historical", rebuild=False)
        else:
            st = holder.update(field, traffic="historical", rebuild=True)
        dt_upd = _ms(t_upd)
        update_ms += dt_upd
        update_times.append(dt_upd)
        t_q = perf_counter_ns()
        if hit:
            out = out_cached
            last_answers = out
            work["cache_hits_batches"] += 1
        else:
            if cached:
                work["cache_miss_batches"] += 1
            out = query_live()
            if cache is not None:
                cache.store(key, out)
        dt_q = _ms(t_q)
        query_ms += dt_q
        query_times.append(dt_q)
        request_latencies.append(_ms(t_req))
        digest = digest_thresholds(out)
        if digest != prev:
            work["answer_changes"] += 1
        prev = digest
        work["recomputed"] += int(st.get("recomputed") or 0)
        work["changed_signatures"] += int(st.get("changed_signatures") or 0)
        work["changed_arcs"] += int(st.get("changed_arcs") or 0)

    life = _ms(t_life)
    graph = holder.index.graph if index_method else holder.graph
    labels = _label_count(holder.index) if index_method else None
    last_field = fields[-1] if fields else field0
    agree = None
    reachable = None
    if job["kind"] in {"cold", "lifecycle"}:
        check = OnlineIndex(
            footprint, last_field, origins, horizon, STEP, limits, k=k, all_sites=True)
        expected = _query_index(check.index, check.sources, k)
        agree = last_answers == expected
        reachable = {
            origin: len(check.index.rows[check.index.graph.state(source)])
            for origin, source in check.sources.items()
        }
        if job["kind"] == "cold":
            finite_rank = {str(j): 0 for j in range(1, k + 1)}
            for values in last_answers.values():
                for j, value in enumerate(values, start=1):
                    if value is not None:
                        finite_rank[str(j)] += 1
    peak = _memory()
    hits = work["cache_hits_batches"]
    post = max(life - cold_ms, 0.0)
    return {
        "status": "ok" if agree is not False else "mismatch",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "kind": job["kind"],
        "method": method,
        "block": job.get("block"),
        "placement_seed": job.get("placement_seed"),
        "sites": job["sites"],
        "k": k,
        "horizon": horizon,
        "n_origins": job["n_origins"],
        "repeat": job["repeat"],
        "trace": job.get("trace"),
        "cache_target": job.get("cache_target"),
        "revisions": len(fields),
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "post_cold_ms": round(post, 3),
        "lifecycle_ms": round(life, 3),
        "identity_ms": round(identity_ms, 3),
        "cold_share": None if life <= 0 else round(cold_ms / life, 4),
        "request_ms_p95": None if not request_latencies else round(_percentile(request_latencies, 0.95), 3),
        "thresholds_cold": cold_out,
        "thresholds_final": last_answers,
        "agree_with_allsite": agree,
        "retained_labels": labels,
        "reachable_sites": reachable,
        "finite_rank_counts": finite_rank,
        "states": len(graph.states),
        "arcs": len(graph.arcs),
        "work": work,
        "achieved_hit_rate": None if not fields else round(hits / len(fields), 4),
        "cache_costs": None if cache is None else {
            "hits": cache.hits, "misses": cache.misses, "evictions": cache.evictions,
            "entries": cache.entries, "capacity": cache_entries,
        },
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
        "limits": limits,
    }


def run_access_job(job, traces):
    ctx = build_context()
    rows = []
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
    # Deduplicate identical B00 seed-1 300 s normal cells already covered by blocks.
    seen = set()
    unique = []
    for item in configs:
        key = (item[0], item[1], item[2], item[3], item[5])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)

    mismatches = []
    for block, seed, sites, horizon, origins, condition in unique:
        fake = {
            "origins": origins, "sites": sites, "placement_seed": seed, "horizon": horizon,
        }
        topo, origins, placement, footprint = _prepare(fake, ctx)
        field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
        limits = _limits_for(fake)
        try:
            holder = OnlineIndex(
                footprint, field, origins, horizon, STEP, limits, k=2, all_sites=True)
        except IndexLimit as err:
            rows.append({
                "block": block, "seed": seed, "sites": sites, "horizon": horizon,
                "condition": condition, "status": "resource_limit",
                "states": err.states, "arcs": err.arcs,
            })
            continue
        topk = OnlineIndex(
            footprint, field, origins, horizon, STEP, limits, k=10, all_sites=False)
        for origin, source in holder.sources.items():
            labels = holder.index.labels(source)
            site_map = {lab.site: lab.need_wh for lab in labels}
            ranked = _pad([lab.need_wh for lab in topk.index.labels(topk.sources[origin])], 10)
            full = _pad([lab.need_wh for lab in labels], 10)
            if ranked != full:
                mismatches.append({
                    "block": block, "origin": origin, "sites": sites, "horizon": horizon,
                    "topk": ranked, "allsite": full,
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
                "hypothetical_sites": max(0, sites - 3),
                "curated_sites": 3,
                "fallback_r2_minus_r1": None if full[0] is None or full[1] is None else full[1] - full[0],
            }
            for kk, ff in ((1, 1), (2, 1), (2, 0)):
                outage = outage_row_from_site_map(site_map, origin, kk, ff)
                rec[f"outage_k{kk}_f{ff}_status"] = outage["status"]
                rec[f"outage_k{kk}_f{ff}_delta"] = outage["Delta_R"]
            rec["finite_ranks"] = len(finite)
            rows.append(rec)
    return {
        "status": "ok" if not mismatches else "mismatch",
        "job_id": job["job_id"],
        "panel": "accessibility",
        "n_rows": len(rows),
        "mismatches": mismatches,
        "rows": rows,
        "scale_ticks_per_wh": 10,
    }


def spawn_job(job, traces_path, timeout_s):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    payload = {"job": job, "traces_path": str(traces_path)}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "dart_ev.flagship.final_eval", "--worker"],
            input=json.dumps(payload).encode("utf-8"),
            capture_output=True,
            timeout=timeout_s,
            cwd=str(ROOT),
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "job_id": job["job_id"], "panel": job["panel"], "timeout_s": timeout_s}
    if proc.returncode != 0:
        return {
            "status": "worker_failed",
            "job_id": job["job_id"],
            "panel": job["panel"],
            "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:],
            "returncode": proc.returncode,
        }
    return json.loads(proc.stdout.decode("utf-8"))


def _median(vals):
    return None if not vals else statistics.median(vals)


def analyze_run(run_dir: Path):
    rows = []
    jsonl = run_dir / "rows.jsonl"
    if jsonl.is_file():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    by_status = defaultdict(int)
    for row in rows:
        by_status[row.get("status", "missing")] += 1
    mismatches = [r.get("job_id") for r in rows if r.get("status") == "mismatch" or r.get("agree_with_allsite") is False]

    def life_rows(panel, **kwargs):
        out = []
        for row in rows:
            if row.get("panel") != panel or row.get("status") != "ok":
                continue
            if all(row.get(k) == v for k, v in kwargs.items()):
                out.append(row)
        return out

    blocks = []
    for sites in INVENTORIES:
        cell = {"sites": sites, "methods": {}, "blocks": {}}
        for method in CORE_METHODS:
            vals = [r["lifecycle_ms"] for r in life_rows("blocks", sites=sites, method=method)]
            labels = [r["retained_labels"] for r in life_rows("blocks", sites=sites, method=method)]
            cell["methods"][method] = {
                "n": len(vals),
                "lifecycle_ms_median": _median(vals),
                "lifecycle_ms_min": None if not vals else min(vals),
                "lifecycle_ms_max": None if not vals else max(vals),
                "retained_labels_median": _median(labels),
            }
        ratios = []
        repair_ratios = []
        for block in BLOCKS:
            a = _median([r["lifecycle_ms"] for r in life_rows("blocks", sites=sites, method="allsite-rebuild", block=block)])
            t = _median([r["lifecycle_ms"] for r in life_rows("blocks", sites=sites, method="topk-rebuild", block=block)])
            rb = _median([r["lifecycle_ms"] for r in life_rows("blocks", sites=sites, method="topk-rebuild", block=block)])
            rp = _median([r["lifecycle_ms"] for r in life_rows("blocks", sites=sites, method="topk-repair", block=block)])
            if a and t:
                ratios.append(a / t)
            if rb and rp:
                repair_ratios.append(rb / rp)
            cell["blocks"][block] = {
                "rebuild_ratio": None if not (a and t) else a / t,
                "repair_ratio": None if not (rb and rp) else rb / rp,
            }
        cell["rebuild_ratio_median"] = _median(ratios)
        cell["repair_ratio_median"] = _median(repair_ratios)
        cell["rebuild_ratio_range"] = None if not ratios else [min(ratios), max(ratios)]
        blocks.append(cell)

    placements = []
    for seed in SEEDS:
        for sites in INVENTORIES:
            panel = "blocks" if seed == PRIMARY_SEED else "placements"
            a = _median([r["lifecycle_ms"] for r in life_rows(panel, sites=sites, method="allsite-rebuild", block="val2-b00", placement_seed=seed)])
            t = _median([r["lifecycle_ms"] for r in life_rows(panel, sites=sites, method="topk-rebuild", block="val2-b00", placement_seed=seed)])
            placements.append({
                "seed": seed, "sites": sites, "block": "val2-b00",
                "allsite_rebuild_ms": a, "topk_rebuild_ms": t,
                "rebuild_ratio": None if not (a and t) else a / t,
            })

    rank = []
    for sites in (25, 50, 100):
        for k in (1, 2, 3, 5, 10):
            a = life_rows("rank", sites=sites, k=k, method="allsite-rebuild")
            t = life_rows("rank", sites=sites, k=k, method="topk-rebuild")
            if not a or not t:
                continue
            al = _median([r["retained_labels"] for r in a])
            tl = _median([r["retained_labels"] for r in t])
            rank.append({
                "sites": sites, "k": k,
                "allsite_cold_ms": _median([r["lifecycle_ms"] for r in a]),
                "topk_cold_ms": _median([r["lifecycle_ms"] for r in t]),
                "cold_ratio": _median([r["lifecycle_ms"] for r in a]) / _median([r["lifecycle_ms"] for r in t]),
                "label_reduction": None if not al else (al - tl) / al,
                "finite_rank_k_median": _median([r["finite_rank_counts"][str(k)] for r in t]),
                "n": len(t),
            })

    cache = []
    for panel in ("cache_controlled", "cache_natural"):
        groups = defaultdict(list)
        for row in rows:
            if row.get("panel") == panel and row.get("status") == "ok":
                key = (row.get("revisions"), row.get("cache_target"), row.get("trace"), row.get("method"))
                groups[key].append(row)
        for key, items in sorted(groups.items(), key=lambda kv: str(kv[0])):
            cache.append({
                "panel": panel,
                "revisions": key[0],
                "cache_target": key[1],
                "trace": key[2],
                "method": key[3],
                "n": len(items),
                "lifecycle_ms_median": _median([r["lifecycle_ms"] for r in items]),
                "cold_ms_median": _median([r["cold_ms"] for r in items]),
                "post_cold_ms_median": _median([r["post_cold_ms"] for r in items]),
                "identity_ms_median": _median([r["identity_ms"] for r in items]),
                "achieved_hit_rate_median": _median([r["achieved_hit_rate"] for r in items if r.get("achieved_hit_rate") is not None]),
            })

    memory = []
    for row in rows:
        if row.get("panel") == "memory" and row.get("status") == "ok":
            memory.append({
                "block": row.get("block"),
                "seed": row.get("placement_seed"),
                "sites": row.get("sites"),
                "mode": row.get("memory_mode"),
                "repeat": row.get("repeat"),
                "peak_rss_mib": row.get("peak_rss_mib"),
                "current_ws_mib": row.get("current_ws_mib"),
                "retained_labels": row.get("retained_labels"),
                "index_rows_bytes": row.get("index_rows_bytes"),
            })

    horizon = [r for r in rows if r.get("panel") == "horizon"]
    correctness = [
        {
            "job_id": r.get("job_id"), "status": r.get("status"), "block": r.get("block"),
            "sites": r.get("sites"), "horizon": r.get("horizon"),
            "checked_origin_phases": r.get("checked_origin_phases"),
            "n_mismatches": len(r.get("mismatches") or []),
        }
        for r in rows if r.get("panel") == "correctness"
    ]
    access = next((r for r in rows if r.get("panel") == "accessibility"), None)
    return {
        "run_id": run_dir.name,
        "n_rows": len(rows),
        "status_counts": dict(by_status),
        "n_mismatch": len(mismatches),
        "mismatch_jobs": mismatches,
        "blocks": blocks,
        "placements": placements,
        "rank": rank,
        "cache": cache,
        "memory": memory,
        "horizon": [
            {
                "job_id": r.get("job_id"), "status": r.get("status"), "sites": r.get("sites"),
                "horizon": r.get("horizon"), "n_origins": r.get("n_origins"), "method": r.get("method"),
                "lifecycle_ms": r.get("lifecycle_ms"), "states": r.get("states"), "arcs": r.get("arcs"),
                "peak_rss_mib": r.get("peak_rss_mib"), "reachable_sites": r.get("reachable_sites"),
            }
            for r in horizon
        ],
        "correctness": correctness,
        "accessibility_status": None if access is None else access.get("status"),
        "accessibility_rows": 0 if access is None else access.get("n_rows"),
        "resource_limits": [r.get("job_id") for r in rows if r.get("status") == "resource_limit"],
        "timeouts": [r.get("job_id") for r in rows if r.get("status") == "timeout"],
        "failures": [r.get("job_id") for r in rows if r.get("status") == "worker_failed"],
    }


def write_tables(run_dir: Path, summary: dict):
    tables = run_dir / "tables"
    tables.mkdir(parents=True, exist_ok=True)

    def dump(name, header, data):
        with (tables / name).open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(",".join(header) + "\n")
            for row in data:
                handle.write(",".join("" if row.get(c) is None else str(row.get(c)) for c in header) + "\n")

    dump(
        "blocks.csv",
        ["sites", "rebuild_ratio_median", "repair_ratio_median", "allsite-rebuild", "topk-rebuild", "allsite-repair", "topk-repair"],
        [
            {
                "sites": c["sites"],
                "rebuild_ratio_median": c.get("rebuild_ratio_median"),
                "repair_ratio_median": c.get("repair_ratio_median"),
                "allsite-rebuild": (c.get("methods") or {}).get("allsite-rebuild", {}).get("lifecycle_ms_median"),
                "topk-rebuild": (c.get("methods") or {}).get("topk-rebuild", {}).get("lifecycle_ms_median"),
                "allsite-repair": (c.get("methods") or {}).get("allsite-repair", {}).get("lifecycle_ms_median"),
                "topk-repair": (c.get("methods") or {}).get("topk-repair", {}).get("lifecycle_ms_median"),
            }
            for c in summary.get("blocks") or []
        ],
    )
    dump("placements.csv", ["seed", "sites", "block", "allsite_rebuild_ms", "topk_rebuild_ms", "rebuild_ratio"], summary.get("placements") or [])
    dump("rank.csv", ["sites", "k", "allsite_cold_ms", "topk_cold_ms", "cold_ratio", "label_reduction", "finite_rank_k_median", "n"], summary.get("rank") or [])
    dump("cache.csv", ["panel", "revisions", "cache_target", "trace", "method", "n", "lifecycle_ms_median", "cold_ms_median", "post_cold_ms_median", "identity_ms_median", "achieved_hit_rate_median"], summary.get("cache") or [])
    dump("horizon.csv", ["job_id", "status", "sites", "horizon", "n_origins", "method", "lifecycle_ms", "states", "arcs", "peak_rss_mib"], summary.get("horizon") or [])
    dump("correctness.csv", ["job_id", "status", "block", "sites", "horizon", "checked_origin_phases", "n_mismatches"], summary.get("correctness") or [])
    access_path = run_dir / "jobs"
    # Accessibility rows are stored in the access job JSON.
    for path in access_path.glob("accessibility__*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("rows") or []
        if rows:
            keys = [
                "block", "seed", "sites", "horizon", "condition", "origin", "status",
                "n_reachable", "finite_ranks", "fallback_r2_minus_r1",
                "outage_k1_f1_status", "outage_k1_f1_delta",
                "outage_k2_f1_status", "outage_k2_f1_delta", "hypothetical_sites",
            ]
            dump("accessibility.csv", keys, rows)


def render_figures(run_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    fig_dir = run_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    blocks = summary.get("blocks") or []
    if blocks:
        fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0))
        xs = [c["sites"] for c in blocks]
        axes[0].plot(xs, [c.get("rebuild_ratio_median") for c in blocks], marker="o")
        axes[0].axhline(1.0, color="0.4", linewidth=0.8)
        axes[0].set_xlabel("Charging sites")
        axes[0].set_ylabel("All-site rebuild / top-k rebuild")
        axes[0].set_title("Eight-block rebuild ratio")
        axes[1].plot(xs, [c.get("repair_ratio_median") for c in blocks], marker="s")
        axes[1].axhline(1.0, color="0.4", linewidth=0.8)
        axes[1].set_xlabel("Charging sites")
        axes[1].set_ylabel("Top-k rebuild / top-k repair")
        axes[1].set_title("Eight-block repair ratio")
        fig.tight_layout()
        fig.savefig(fig_dir / "blocks_ratios.png", dpi=160)
        plt.close(fig)
    rank = summary.get("rank") or []
    if rank:
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        for sites, marker in ((25, "o"), (50, "s"), (100, "^")):
            xx = [r["k"] for r in rank if r["sites"] == sites]
            ys = [r["label_reduction"] for r in rank if r["sites"] == sites]
            if xx:
                ax.plot(xx, ys, marker=marker, label=f"{sites} sites")
        ax.set_xlabel("Rank k")
        ax.set_ylabel("Label reduction")
        ax.legend()
        ax.set_title("Label compression versus rank")
        fig.tight_layout()
        fig.savefig(fig_dir / "rank_compression.png", dpi=160)
        plt.close(fig)
    cache = [r for r in summary.get("cache") or [] if r.get("panel") == "cache_controlled" and r.get("method") in {"cached-topk", "index-topk"}]
    if cache:
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        for method, marker in (("index-topk", "o"), ("cached-topk", "s")):
            pts = [r for r in cache if r["method"] == method and r.get("revisions") == 100]
            pts = sorted(pts, key=lambda r: float(r.get("cache_target") or 0))
            if pts:
                ax.plot([float(r["cache_target"]) for r in pts], [r["lifecycle_ms_median"] / 1000.0 for r in pts], marker=marker, label=method)
        ax.set_xlabel("Target hit rate")
        ax.set_ylabel("Lifecycle time (s)")
        ax.legend()
        ax.set_title("100-revision cache sensitivity")
        fig.tight_layout()
        fig.savefig(fig_dir / "cache_length.png", dpi=160)
        plt.close(fig)
    return {"figures": sorted(p.name for p in fig_dir.glob("*.png"))}


def run_study(run_id: str, resume: bool = False, smoke: bool = False):
    protocol, traces, manifest = _load_frozen()
    jobs = list(manifest["jobs"])
    run_dir = OUT_ROOT / run_id
    if smoke:
        jobs = [j for j in jobs if j["panel"] == "blocks" and j["block"] == "val2-b00" and j["sites"] == 3 and j["repeat"] == 0]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "correctness" and j["block"] == "val2-b00" and j["sites"] == 3 and j["horizon"] == 300]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "cache_controlled" and j["revisions"] == 20 and j.get("cache_target") == "0.50" and j["repeat"] == 0]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "memory" and j["sites"] == 3 and j["placement_seed"] == PRIMARY_SEED and j["repeat"] == 0]
        run_dir = OUT_ROOT / f"{run_id}_smoke"
    jobs_dir = run_dir / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    write_lf_json(run_dir / "provenance.json", {
        "run_id": run_dir.name,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "host": _host(),
        "protocol_sha256": manifest["protocol_sha256"],
        "traces_sha256": manifest["traces_sha256"],
        "source_sha256": manifest["source_sha256"],
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip(),
        "smoke": smoke,
    })
    rows = []
    for job in jobs:
        out = jobs_dir / f"{job['job_id']}.json"
        if resume and out.is_file():
            row = json.loads(out.read_text(encoding="utf-8"))
        else:
            row = spawn_job(job, CFG_DIR / "traces.json", _timeout_for(job))
            write_lf_json(out, row)
        rows.append(row)
        print(json.dumps({
            "job_id": job["job_id"], "status": row.get("status"),
            "lifecycle_ms": row.get("lifecycle_ms"), "peak_rss_mib": row.get("peak_rss_mib"),
        }), flush=True)
        if row.get("status") == "mismatch":
            break
    with (run_dir / "rows.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = analyze_run(run_dir)
    write_lf_json(run_dir / "summary.json", summary)
    write_tables(run_dir, summary)
    return summary


def worker_main():
    payload = json.loads(sys.stdin.read())
    job = payload["job"]
    traces = json.loads(Path(payload["traces_path"]).read_text(encoding="utf-8"))
    if job["kind"] == "memory":
        row = run_memory_job(job)
    elif job["kind"] == "validate":
        row = run_validate_job(job, traces)
    elif job["kind"] == "access":
        row = run_access_job(job, traces)
    else:
        row = run_method_job(job, traces)
    sys.stdout.write(json.dumps(row, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dart_ev.flagship.final_eval")
    parser.add_argument("cmd", nargs="?", default="help")
    parser.add_argument("--run-id", default="run_final_eval")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args(argv)
    if args.worker or (argv is None and "--worker" in sys.argv):
        worker_main()
        return 0
    if args.cmd == "freeze":
        frozen = freeze_study()
        print(json.dumps({"n_jobs": frozen["manifest"]["n_jobs"], "protocol": frozen["manifest"]["protocol_sha256"]}, indent=2))
        return 0
    if args.cmd == "smoke":
        summary = run_study(args.run_id, resume=args.resume, smoke=True)
        print(json.dumps({k: summary[k] for k in ("run_id", "n_rows", "status_counts", "n_mismatch")}, indent=2))
        return 0 if summary.get("n_mismatch", 0) == 0 else 1
    if args.cmd == "run":
        summary = run_study(args.run_id, resume=args.resume)
        print(json.dumps({k: summary[k] for k in ("run_id", "n_rows", "status_counts", "n_mismatch")}, indent=2))
        return 0 if summary.get("n_mismatch", 0) == 0 else 1
    if args.cmd == "analyze":
        summary = analyze_run(OUT_ROOT / args.run_id)
        write_lf_json(OUT_ROOT / args.run_id / "summary.json", summary)
        write_tables(OUT_ROOT / args.run_id, summary)
        print(json.dumps({k: summary[k] for k in ("run_id", "n_rows", "status_counts", "n_mismatch")}, indent=2))
        return 0
    if args.cmd == "render":
        print(json.dumps(render_figures(OUT_ROOT / args.run_id), indent=2))
        return 0
    print("commands: freeze, smoke, run, analyze, render")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
