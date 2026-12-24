"""Scalability and full per-site baseline study.

The core DART-EV recurrence is unchanged. This module adds a sparse all-site
DP comparator, matched scalability panels, isolated memory measurements, and
fail-closed result analysis. Historical validation_v2 and final_audit evidence
are never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.benchmark_design import origin_request_sets
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "scale_v1"
OUT_ROOT = ROOT / "results" / "flagship" / "scale_v1"
V2_TRACES = ROOT / "configs" / "flagship" / "validation_v2" / "traces.json"

SEED = 2026122411
PLACEMENT_SEED = 2026120401
ORIGIN_SEED = 2026122410
STEP = 5
ISSUE = 900
CACHE_ENTRIES = 32
WORKER_TIMEOUT_S = 300
B00_ORIGINS = ["1499532548", "1499522986", "1499518741", "392582856"]
B00_ROAD = "1499532894"
CORE_METHODS = ["allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair"]
SIX_METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "cached-demand",
    "cached-topk",
]
LIMITS = {
    "max_index_states": 600000,
    "max_index_arcs": 1500000,
    "max_peak_mib": 2400,
    "worker_s": 150,
    "minimum_disk_gib": 5,
}


def _ms(start_ns: int) -> float:
    return (perf_counter_ns() - start_ns) / 1e6


def _pad(values, k):
    out = list(values)
    while len(out) < k:
        out.append(None)
    return out[:k]


def _query_index(index, sources, k):
    return {
        origin: _pad([lab.need_wh for lab in index.labels(source)], k)
        for origin, source in sources.items()
    }


def _label_count(index) -> int:
    return sum(len(row) for row in index.rows)


def _reachable_sites(index, sources) -> dict:
    out = {}
    for origin, source in sources.items():
        # All-site rows store every reachable site. Truncated rows store at most k.
        out[str(origin)] = sorted(index.rows[index.graph.state(source)])
    return out


def _percentile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1 - frac) + ordered[hi] * frac


def _host():
    ram = None
    cpu = platform.processor()
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        ram = int(stat.ullTotalPhys)
    except Exception:
        ram = None
    return {
        "os": platform.platform(),
        "python": sys.version,
        "cpu": cpu or "13th Gen Intel(R) Core(TM) i7-13700",
        "logical_processors": os.cpu_count(),
        "ram_bytes": ram,
        "hostname": platform.node(),
    }


def _v2_local_high_prefix(n=20):
    design = json.loads(V2_TRACES.read_text(encoding="utf-8"))
    trace = next(t for t in design["traces"] if t["trace_id"] == "val2-b00-local_high")
    events = list(trace["events"][:n])
    return {
        "source_trace_id": trace["trace_id"],
        "prefix_revisions": n,
        "origins": list(trace["origins"]),
        "road": trace["road"],
        "events": events,
        "note": "Prefix of the frozen validation_v2 B00 local-high trace. Not resampled.",
    }


def _cache_events(target_hit_rate: float, revisions: int, seed: int):
    """Deterministic absolute-field schedule with a target post-cold hit fraction.

    ``None`` repeats the cold normal field. Unique local events are constructed
    so that a 0% target has no repeated post-cold key if the road event changes
    the scenario identity. Achieved hit rates are measured, not assumed.
    """
    del seed
    speeds = [1.1, 1.3, 1.5, 1.7, 1.9, 2.1]
    unique = []
    for i in range(revisions):
        unique.append({
            "kind": "local",
            "edges": [B00_ROAD],
            "on": 1040 + 3 * i,
            "off": 1055 + 3 * i,
            "speed": speeds[i % len(speeds)],
            "tag": f"u{i}",
        })
    if target_hit_rate >= 1.0:
        return [None] * revisions
    if target_hit_rate <= 0.0:
        return unique
    n_hits = int(round(target_hit_rate * revisions))
    n_miss = revisions - n_hits
    events = []
    miss_i = 0
    hits_left = n_hits
    misses_left = n_miss
    seen = [None]
    for i in range(revisions):
        remaining = revisions - i
        prefer_hit = hits_left > 0 and (misses_left == 0 or (i > 0 and hits_left / remaining >= target_hit_rate))
        if prefer_hit:
            events.append(seen[i % len(seen)])
            hits_left -= 1
        else:
            event = unique[miss_i]
            miss_i += 1
            events.append(event)
            seen.append(event)
            misses_left -= 1
    return events


def freeze_study():
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    ctx_origins = origin_request_sets(
        OnlineFootprint(build_context()["topology"]), (1, 4, 16, 32), ORIGIN_SEED)
    traces = {
        "lifecycle_local_high_prefix": _v2_local_high_prefix(20),
        "cache": {},
        "origin_sets": {str(k): v for k, v in ctx_origins.items()},
        "b00_origins": B00_ORIGINS,
    }
    for rate in (0.0, 0.25, 0.50, 0.75, 1.0):
        traces["cache"][f"{rate:.2f}"] = {
            "target_hit_rate": rate,
            "revisions": 20,
            "events": _cache_events(rate, 20, SEED),
        }
    jobs = []

    def add(job):
        job["job_id"] = (
            f"{job['panel']}__{job.get('sites', 'na')}__k{job.get('k', 'na')}__"
            f"h{job.get('horizon', 'na')}__o{job.get('n_origins', 'na')}__"
            f"{job.get('method', job.get('memory_mode', 'na'))}__r{job.get('repeat', 0)}"
            f"__{job.get('cache_target', 'na')}"
        )
        jobs.append(job)

    for sites in (3, 10, 25, 50, 100):
        for method in CORE_METHODS:
            for repeat in range(3):
                add({
                    "panel": "core_inventory",
                    "kind": "lifecycle",
                    "sites": sites,
                    "k": 2,
                    "horizon": 300,
                    "origins": B00_ORIGINS,
                    "n_origins": 4,
                    "method": method,
                    "repeat": repeat,
                    "trace": "lifecycle_local_high_prefix",
                    "revisions": 20,
                })
    k_levels = {
        3: (1, 2, 3),
        10: (1, 2, 3, 5, 10),
        25: (1, 2, 3, 5, 10),
        50: (1, 2, 3, 5, 10),
        100: (1, 2, 3, 5, 10),
    }
    for sites, ks in k_levels.items():
        for k in ks:
            for method in ("allsite-rebuild", "topk-rebuild"):
                repeats = 3 if sites <= 25 else 1
                for repeat in range(repeats):
                    add({
                        "panel": "rank",
                        "kind": "cold",
                        "sites": sites,
                        "k": k,
                        "horizon": 300,
                        "origins": B00_ORIGINS,
                        "n_origins": 4,
                        "method": method,
                        "repeat": repeat,
                    })
    for horizon, sites, origins, n_origins in (
        (300, 3, B00_ORIGINS, 4),
        (300, 25, B00_ORIGINS, 4),
        (600, 3, B00_ORIGINS, 4),
        (600, 25, B00_ORIGINS, 4),
        (900, 3, None, 1),
        (1800, 3, None, 1),
    ):
        origin_list = origins if origins is not None else traces["origin_sets"]["1"]
        for method in ("allsite-rebuild", "topk-rebuild"):
            for repeat in range(3):
                add({
                    "panel": "horizon",
                    "kind": "cold",
                    "sites": sites,
                    "k": 2,
                    "horizon": horizon,
                    "origins": origin_list,
                    "n_origins": n_origins,
                    "method": method,
                    "repeat": repeat,
                })
    for n_origins in (1, 4, 16, 32):
        for sites in (3, 25):
            for method in ("allsite-rebuild", "topk-rebuild", "topk-repair"):
                for repeat in range(3):
                    add({
                        "panel": "origin_batch",
                        "kind": "lifecycle",
                        "sites": sites,
                        "k": 2,
                        "horizon": 300,
                        "origins": traces["origin_sets"][str(n_origins)],
                        "n_origins": n_origins,
                        "method": method,
                        "repeat": repeat,
                        "trace": "lifecycle_local_high_prefix",
                        "revisions": 8,
                    })
    for rate in ("0.00", "0.25", "0.50", "0.75", "1.00"):
        for method in SIX_METHODS:
            for repeat in range(3):
                add({
                    "panel": "cache",
                    "kind": "lifecycle",
                    "sites": 3,
                    "k": 2,
                    "horizon": 300,
                    "origins": B00_ORIGINS,
                    "n_origins": 4,
                    "method": method,
                    "repeat": repeat,
                    "trace": f"cache:{rate}",
                    "cache_target": rate,
                    "revisions": 20,
                })
    for sites in (3, 25, 50, 100):
        for mode in ("graph-only", "topk", "allsite"):
            for repeat in range(3):
                add({
                    "panel": "memory",
                    "kind": "memory",
                    "sites": sites,
                    "k": 2,
                    "horizon": 300,
                    "origins": B00_ORIGINS,
                    "n_origins": 4,
                    "memory_mode": mode,
                    "repeat": repeat,
                })
    add({
        "panel": "network_correctness",
        "kind": "validate",
        "sites": 3,
        "k": 2,
        "horizon": 300,
        "origins": B00_ORIGINS,
        "n_origins": 4,
        "method": "validate",
        "repeat": 0,
        "trace": "lifecycle_local_high_prefix",
        "revisions": 5,
    })
    add({
        "panel": "network_correctness",
        "kind": "validate",
        "sites": 10,
        "k": 2,
        "horizon": 300,
        "origins": B00_ORIGINS,
        "n_origins": 4,
        "method": "validate",
        "repeat": 0,
        "trace": "lifecycle_local_high_prefix",
        "revisions": 5,
    })

    protocol = {
        "id": "flagship-scale-v1",
        "status": "frozen",
        "algorithm_unchanged": True,
        "seed_namespace": SEED,
        "placement_seed": PLACEMENT_SEED,
        "origin_sample_seed": ORIGIN_SEED,
        "step_s": STEP,
        "issue_s": ISSUE,
        "limits": LIMITS,
        "cache_source_entries": CACHE_ENTRIES,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "timing_repeats_default": 3,
        "rank_repeats_sites_ge_50": 1,
        "core_methods": CORE_METHODS,
        "six_methods": SIX_METHODS,
        "hypothetical_sites_above": 3,
        "panels": [
            "core_inventory",
            "rank",
            "horizon",
            "origin_batch",
            "cache",
            "memory",
            "network_correctness",
        ],
        "primary_contrasts": {
            "compression": "allsite-rebuild vs topk-rebuild, same k thresholds",
            "repair": "topk-rebuild vs topk-repair",
            "cache": "cached-demand vs cached-topk on identical traces",
        },
        "horizon_policy": (
            "900 s is scheduled only for one origin and three sites under historical "
            "expansion caps. 1800 s is scheduled as an attempted cell and is expected "
            "to hit the historical state/arc cap. Caps are not raised after the pilot."
        ),
        "failure_rules": [
            "stop_panel_analysis_on_threshold_mismatch",
            "retain_timeouts_resource_limits_and_failures",
            "no_post_timing_trace_replacement",
            "do_not_overwrite_historical_results",
        ],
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
            "scale_v1.py": sha256_file(Path(__file__)),
            "index.py": sha256_file(ROOT / "src/dart_ev/incremental/index.py"),
            "online.py": sha256_file(ROOT / "src/dart_ev/realism/online.py"),
            "direct_cache.py": sha256_file(ROOT / "src/dart_ev/flagship/direct_cache.py"),
        },
        "v2_traces_sha256": sha256_file(V2_TRACES),
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    write_lf_json(CFG_DIR / "manifest.json", manifest)
    return {"protocol": protocol, "manifest": manifest, "traces": traces}


def _load_frozen():
    protocol = json.loads((CFG_DIR / "protocol.json").read_text(encoding="utf-8"))
    traces = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    manifest = json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8"))
    if sha256_file(CFG_DIR / "protocol.json") != manifest["protocol_sha256"]:
        raise SystemExit("protocol hash mismatch")
    if sha256_file(CFG_DIR / "traces.json") != manifest["traces_sha256"]:
        raise SystemExit("traces hash mismatch")
    current = sha256_file(Path(__file__))
    if current != manifest["source_sha256"]["scale_v1.py"]:
        raise SystemExit("scale_v1.py changed after freeze; create a new study ID")
    return protocol, traces, manifest


def _fields_from_events(topo, ctx, events):
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
    fields = []
    for spec in events:
        if spec is None:
            fields.append(field0)
        elif spec.get("kind") == "rush":
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", ISSUE))
        else:
            event = {"edges": list(spec["edges"]), "on": spec["on"], "off": spec["off"], "speed": spec["speed"]}
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE, (), event))
    return field0, fields


def _trace_events(job, traces):
    name = job.get("trace")
    if not name:
        return []
    if name.startswith("cache:"):
        return traces["cache"][name.split(":", 1)[1]]["events"][: job.get("revisions", 20)]
    return traces[name]["events"][: job.get("revisions", 20)]


def _prepare(job, ctx):
    origins = list(job["origins"])
    base, placement = _site_topology(ctx, int(job["sites"]), PLACEMENT_SEED)
    topo = topology_with_origins(base, origins)
    return topo, origins, placement, OnlineFootprint(topo)


def run_memory_job(job):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
    peak_before = _memory()
    try:
        if job["memory_mode"] == "graph-only":
            holder = OnlineGraphMaintainer(
                footprint, field0, origins, job["horizon"], STEP, LIMITS, traffic="historical")
            labels = 0
            states = len(holder.graph.states)
            arcs = len(holder.graph.arcs)
        else:
            holder = OnlineIndex(
                footprint, field0, origins, job["horizon"], STEP, LIMITS,
                k=job["k"], all_sites=(job["memory_mode"] == "allsite"))
            labels = _label_count(holder.index)
            states = len(holder.index.graph.states)
            arcs = len(holder.index.graph.arcs)
    except IndexLimit as err:
        return {
            "status": "resource_limit",
            "job_id": job["job_id"],
            "states": err.states,
            "arcs": err.arcs,
            "panel": job["panel"],
        }
    peak = _memory()
    return {
        "status": "ok",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "kind": "memory",
        "sites": job["sites"],
        "k": job["k"],
        "horizon": job["horizon"],
        "n_origins": job["n_origins"],
        "memory_mode": job["memory_mode"],
        "repeat": job["repeat"],
        "states": states,
        "arcs": arcs,
        "retained_labels": labels,
        "peak_rss_bytes": peak,
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "peak_rss_mib_before": None if peak_before is None else round(peak_before / (1024 * 1024), 3),
        "rss_scope": "isolated_worker_peak_working_set_after_cold_construction",
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
    }


def run_validate_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces)
    field0, fields = _fields_from_events(topo, ctx, events)
    holder = OnlineIndex(
        footprint, field0, origins, job["horizon"], STEP, LIMITS, k=job["k"], all_sites=False)
    allsite = OnlineIndex(
        footprint, field0, origins, job["horizon"], STEP, LIMITS, k=job["k"], all_sites=True)
    phases = [("cold", field0)] + [(f"rev{i}", field) for i, field in enumerate(fields, start=1)]
    mismatches = []
    checked = 0
    for i, (label, field) in enumerate(phases):
        if i:
            holder.update(field, traffic="historical", rebuild=False)
            allsite.update(field, traffic="historical", rebuild=False)
        built, fresh_rep = expand_fresh(footprint, field, origins, job["horizon"], STEP, LIMITS)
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
            fresh_source = built["sources"][origin]
            errors = certify_ranks(built["graph"], fresh_source, ranks, sites, job["k"], cache)
            if errors:
                mismatches.append({
                    "phase": label, "kind": "certificate", "origin": origin, "errors": errors,
                })
            checked += 1
    return {
        "status": "ok" if not mismatches else "mismatch",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "sites": job["sites"],
        "checked_origin_phases": checked,
        "mismatches": mismatches,
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
    }


def run_method_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces) if job["kind"] == "lifecycle" else []
    field0, fields = _fields_from_events(topo, ctx, events)
    method = job["method"]
    k = int(job["k"])
    horizon = int(job["horizon"])
    all_sites = method.startswith("allsite")
    rebuild = method.endswith("rebuild")
    cached = method in {"cached-demand", "cached-topk"}
    index_method = method in {
        "allsite-rebuild", "allsite-repair", "topk-rebuild", "topk-repair",
        "index-topk", "index-rebuild", "cached-topk",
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
                footprint, field0, origins, horizon, STEP, LIMITS, k=k, all_sites=all_sites)
            sources = holder.sources
            selective = demand = None
        else:
            maint = OnlineGraphMaintainer(
                footprint, field0, origins, horizon, STEP, LIMITS, traffic="historical")
            holder = maint
            sources = maint.sources
            selective = SelectiveDemandCache(maint.graph, k) if method == "selective-demand" else None
            demand = DemandDrivenBackward(maint.graph, k) if method in {"demand-maintained", "cached-demand"} else None
    except IndexLimit as err:
        return {
            "status": "resource_limit",
            "job_id": job["job_id"],
            "panel": job["panel"],
            "method": method,
            "sites": job["sites"],
            "k": k,
            "horizon": horizon,
            "n_origins": job["n_origins"],
            "repeat": job["repeat"],
            "states": err.states,
            "arcs": err.arcs,
        }

    cache = SourceLRU(CACHE_ENTRIES) if cached else None
    last_answers = None
    materialized_key = None

    def scenario_key(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=horizon, step=STEP, k=k)

    def query_live():
        nonlocal last_answers, demand
        if index_method:
            out = _query_index(holder.index, sources, k)
        elif method == "selective-demand":
            selective.sync_from_graph()
            out = {o: _pad([lab.need_wh for lab in selective.labels(s)], k) for o, s in sources.items()}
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
        materialized_key = cold_key
    cold_ms = _ms(t_cold)
    update_times = []
    query_times = []
    request_latencies = []
    work = {
        "recomputed": 0,
        "changed_signatures": 0,
        "changed_arcs": 0,
        "graph_noops": 0,
        "answer_changes": 0,
        "broad_scans": 0,
        "local_updates": 0,
        "cache_hits_batches": 0,
        "cache_miss_batches": 0,
        "materialized_updates": 0,
    }
    prev = digest_thresholds(cold_out)
    phase_digests = [prev]
    update_ms = query_ms = 0.0
    for field in fields:
        t_req = perf_counter_ns()
        t_upd = perf_counter_ns()
        st = {"changed_arcs": 0, "changed_terminals": 0, "recomputed": 0, "changed_signatures": 0, "mode": None}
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
                work["materialized_updates"] += 1
                materialized_key = key
                if method == "cached-demand":
                    dirty = set(st.get("dirty") or [])
                    effective = bool(dirty) or (st.get("changed_arcs") or 0) or (
                        st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
                    if effective or demand is None:
                        demand = DemandDrivenBackward(holder.graph, k)
        elif method in {"topk-repair", "allsite-repair", "index-topk"}:
            st = holder.update(field, traffic="historical", rebuild=False)
            work["materialized_updates"] += 1
        elif method in {"topk-rebuild", "allsite-rebuild", "index-rebuild"}:
            st = holder.update(field, traffic="historical", rebuild=True)
            work["materialized_updates"] += 1
        else:
            st = holder.update(field, traffic="historical")
            work["materialized_updates"] += 1
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or (st.get("changed_arcs") or 0) or (
                st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained" and effective:
                demand = DemandDrivenBackward(holder.graph, k)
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
        phase_digests.append(digest)
        if digest != prev:
            work["answer_changes"] += 1
        prev = digest
        work["recomputed"] += int(st.get("recomputed") or 0)
        work["changed_signatures"] += int(st.get("changed_signatures") or 0)
        work["changed_arcs"] += int(st.get("changed_arcs") or 0)
        if not hit and not ((st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)):
            work["graph_noops"] += 1
        if not hit and st.get("mode") == "scan":
            work["broad_scans"] += 1
        elif not hit and st.get("mode") == "local":
            work["local_updates"] += 1

    life = _ms(t_life)
    graph = holder.index.graph if index_method else holder.graph
    labels = _label_count(holder.index) if index_method else None
    # Untimed exactness check against a fresh all-site rebuild of the last field.
    last_field = fields[-1] if fields else field0
    agree = None
    if job["kind"] in {"cold", "lifecycle"}:
        check = OnlineIndex(
            footprint, last_field, origins, horizon, STEP, LIMITS, k=k, all_sites=True)
        expected = _query_index(check.index, check.sources, k)
        agree = last_answers == expected
    peak = _memory()
    status = "ok" if agree is not False else "mismatch"
    n_post = max(1, len(fields))
    hits = work["cache_hits_batches"]
    return {
        "status": status,
        "job_id": job["job_id"],
        "panel": job["panel"],
        "kind": job["kind"],
        "method": method,
        "sites": job["sites"],
        "k": k,
        "horizon": horizon,
        "n_origins": job["n_origins"],
        "repeat": job["repeat"],
        "cache_target": job.get("cache_target"),
        "revisions": len(fields),
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "identity_ms": round(identity_ms, 3),
        "update_ms_median": None if not update_times else round(statistics.median(update_times), 3),
        "update_ms_p95": None if not update_times else round(_percentile(update_times, 0.95), 3),
        "query_ms_median": None if not query_times else round(statistics.median(query_times), 3),
        "query_ms_p95": None if not query_times else round(_percentile(query_times, 0.95), 3),
        "request_ms_median": None if not request_latencies else round(statistics.median(request_latencies), 3),
        "request_ms_p95": None if not request_latencies else round(_percentile(request_latencies, 0.95), 3),
        "thresholds_cold": cold_out,
        "thresholds_final": last_answers,
        "phase_digests": phase_digests,
        "agree_with_allsite": agree,
        "retained_labels": labels,
        "states": len(graph.states),
        "arcs": len(graph.arcs),
        "work": work,
        "achieved_hit_rate": None if not fields else round(hits / len(fields), 4),
        "cache_costs": None if cache is None else {
            "hits": cache.hits,
            "misses": cache.misses,
            "evictions": cache.evictions,
            "entries": cache.entries,
            "materialized_key": materialized_key,
        },
        "peak_rss_bytes": peak,
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "rss_scope": "timing_worker_peak_including_interpreter_and_graph",
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
        "timer": "outer_perf_counter_ns_through_materialization",
        "units": "milliseconds",
        "n_post_cold": n_post if fields else 0,
    }


def spawn_job(job, traces_path: Path, timeout_s=WORKER_TIMEOUT_S):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    payload = {"job": job, "traces_path": str(traces_path)}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "dart_ev.flagship.scale_v1", "--worker"],
            input=json.dumps(payload).encode("utf-8"),
            capture_output=True,
            timeout=timeout_s,
            cwd=str(ROOT),
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "job_id": job["job_id"],
            "panel": job["panel"],
            "method": job.get("method"),
            "timeout_s": timeout_s,
        }
    if proc.returncode != 0:
        return {
            "status": "worker_failed",
            "job_id": job["job_id"],
            "panel": job["panel"],
            "method": job.get("method"),
            "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:],
            "returncode": proc.returncode,
        }
    return json.loads(proc.stdout.decode("utf-8"))


def run_study(run_id: str, resume: bool = False, panels=None, smoke=False):
    protocol, traces, manifest = _load_frozen()
    run_dir = OUT_ROOT / run_id
    jobs_dir = run_dir / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    jobs = list(manifest["jobs"])
    if smoke:
        jobs = [j for j in jobs if j["panel"] == "core_inventory" and j["sites"] == 3 and j["repeat"] == 0]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "network_correctness" and j["sites"] == 3]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "memory" and j["sites"] == 3 and j["repeat"] == 0]
        run_dir = OUT_ROOT / f"{run_id}_smoke"
        jobs_dir = run_dir / "jobs"
        jobs_dir.mkdir(parents=True, exist_ok=True)
    if panels:
        jobs = [j for j in jobs if j["panel"] in panels]
    provenance = {
        "run_id": run_dir.name,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "host": _host(),
        "protocol_sha256": manifest["protocol_sha256"],
        "traces_sha256": manifest["traces_sha256"],
        "source_sha256": manifest["source_sha256"],
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=str(ROOT), text=True),
        "network_sha256": sha256_file(
            Path(os.environ.get("LOCALAPPDATA", "")) / "DART-EV-archives/realism-correction-31218479fe16/raw/network.json"
        ) if not os.environ.get("DART_EV_ARCHIVES") else sha256_file(Path(os.environ["DART_EV_ARCHIVES"]) / "network.json"),
        "command": "python -m dart_ev.flagship.scale_v1 run",
        "smoke": smoke,
    }
    write_lf_json(run_dir / "provenance.json", provenance)
    rows = []
    for job in jobs:
        out = jobs_dir / f"{job['job_id']}.json"
        if resume and out.is_file():
            row = json.loads(out.read_text(encoding="utf-8"))
        else:
            row = spawn_job(job, CFG_DIR / "traces.json", timeout_s=protocol["worker_timeout_s"])
            write_lf_json(out, row)
        rows.append(row)
        print(json.dumps({
            "job_id": job["job_id"],
            "status": row.get("status"),
            "lifecycle_ms": row.get("lifecycle_ms"),
            "peak_rss_mib": row.get("peak_rss_mib"),
        }), flush=True)
        if row.get("status") == "mismatch":
            break
    rows_path = run_dir / "rows.jsonl"
    with rows_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = analyze_run(run_dir)
    write_lf_json(run_dir / "summary.json", summary)
    return summary


def analyze_run(run_dir: Path):
    rows = []
    jsonl = run_dir / "rows.jsonl"
    if jsonl.is_file():
        for line in jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    else:
        for path in sorted((run_dir / "jobs").glob("*.json")):
            rows.append(json.loads(path.read_text(encoding="utf-8")))
    by_status = defaultdict(int)
    for row in rows:
        by_status[row.get("status", "missing")] += 1
    mismatches = [r for r in rows if r.get("status") == "mismatch" or r.get("agree_with_allsite") is False]
    core = [r for r in rows if r.get("panel") == "core_inventory" and r.get("status") == "ok"]
    core_table = []
    for sites in (3, 10, 25, 50, 100):
        cell = {"sites": sites, "methods": {}}
        for method in CORE_METHODS:
            vals = [r["lifecycle_ms"] for r in core if r["sites"] == sites and r["method"] == method]
            labels = [r["retained_labels"] for r in core if r["sites"] == sites and r["method"] == method]
            rss = [r["peak_rss_mib"] for r in core if r["sites"] == sites and r["method"] == method and r.get("peak_rss_mib") is not None]
            if not vals:
                continue
            cell["methods"][method] = {
                "n": len(vals),
                "lifecycle_ms_median": statistics.median(vals),
                "retained_labels_median": statistics.median(labels) if labels else None,
                "timing_worker_peak_rss_mib_median": statistics.median(rss) if rss else None,
            }
        methods = cell["methods"]
        if "allsite-rebuild" in methods and "topk-rebuild" in methods:
            cell["allsite_rebuild_over_topk_rebuild"] = (
                methods["allsite-rebuild"]["lifecycle_ms_median"] / methods["topk-rebuild"]["lifecycle_ms_median"]
            )
        if "topk-rebuild" in methods and "topk-repair" in methods:
            cell["topk_rebuild_over_topk_repair"] = (
                methods["topk-rebuild"]["lifecycle_ms_median"] / methods["topk-repair"]["lifecycle_ms_median"]
            )
        if "allsite-repair" in methods and "topk-repair" in methods:
            cell["allsite_repair_over_topk_repair"] = (
                methods["allsite-repair"]["lifecycle_ms_median"] / methods["topk-repair"]["lifecycle_ms_median"]
            )
        core_table.append(cell)
    memory = [r for r in rows if r.get("panel") == "memory" and r.get("status") == "ok"]
    cache_rows = [r for r in rows if r.get("panel") == "cache" and r.get("status") == "ok"]
    cache_table = []
    for rate in ("0.00", "0.25", "0.50", "0.75", "1.00"):
        item = {"target": rate, "methods": {}}
        for method in SIX_METHODS:
            vals = [r["lifecycle_ms"] for r in cache_rows if r.get("cache_target") == rate and r["method"] == method]
            hits = [r.get("achieved_hit_rate") for r in cache_rows if r.get("cache_target") == rate and r["method"] == method]
            if vals:
                item["methods"][method] = {
                    "lifecycle_ms_median": statistics.median(vals),
                    "achieved_hit_rate_median": statistics.median([h for h in hits if h is not None]) if any(h is not None for h in hits) else None,
                    "n": len(vals),
                }
        cache_table.append(item)
    return {
        "run_id": run_dir.name,
        "n_rows": len(rows),
        "status_counts": dict(by_status),
        "n_mismatch": len(mismatches),
        "core_inventory": core_table,
        "memory": [
            {
                "sites": r["sites"],
                "mode": r["memory_mode"],
                "repeat": r["repeat"],
                "peak_rss_mib": r.get("peak_rss_mib"),
                "retained_labels": r.get("retained_labels"),
                "states": r.get("states"),
                "arcs": r.get("arcs"),
            }
            for r in memory
        ],
        "cache": cache_table,
        "resource_limits": [r for r in rows if r.get("status") == "resource_limit"],
        "timeouts": [r for r in rows if r.get("status") == "timeout"],
        "failures": [r for r in rows if r.get("status") == "worker_failed"],
    }


def render_figures(run_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    fig_dir = run_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    core = summary.get("core_inventory") or []
    if core:
        fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))
        xs = [c["sites"] for c in core if c.get("methods")]
        for method, marker in (
            ("allsite-rebuild", "o"),
            ("topk-rebuild", "s"),
            ("allsite-repair", "^"),
            ("topk-repair", "D"),
        ):
            ys = []
            xx = []
            for cell in core:
                if method in cell.get("methods", {}):
                    xx.append(cell["sites"])
                    ys.append(cell["methods"][method]["lifecycle_ms_median"] / 1000.0)
            if xx:
                axes[0].plot(xx, ys, marker=marker, label=method)
        axes[0].set_xlabel("Charging sites")
        axes[0].set_ylabel("Lifecycle time (s)")
        axes[0].legend(fontsize=8)
        axes[0].set_title("Core inventory lifecycle")
        for method, marker in (("allsite-rebuild", "o"), ("topk-rebuild", "s")):
            xx, ys = [], []
            for cell in core:
                if method in cell.get("methods", {}):
                    xx.append(cell["sites"])
                    ys.append(cell["methods"][method]["retained_labels_median"])
            if xx:
                axes[1].plot(xx, ys, marker=marker, label=method)
        axes[1].set_xlabel("Charging sites")
        axes[1].set_ylabel("Retained labels")
        axes[1].legend(fontsize=8)
        axes[1].set_title("Label retention")
        mem = summary.get("memory") or []
        for mode, marker in (("graph-only", "o"), ("topk", "s"), ("allsite", "^")):
            by_s = defaultdict(list)
            for row in mem:
                if row["mode"] == mode and row.get("peak_rss_mib") is not None:
                    by_s[row["sites"]].append(row["peak_rss_mib"])
            xx = sorted(by_s)
            ys = [statistics.median(by_s[s]) for s in xx]
            if xx:
                axes[2].plot(xx, ys, marker=marker, label=mode)
        axes[2].set_xlabel("Charging sites")
        axes[2].set_ylabel("Peak RSS (MiB)")
        axes[2].legend(fontsize=8)
        axes[2].set_title("Isolated cold memory")
        fig.tight_layout()
        fig.savefig(fig_dir / "core_inventory.png", dpi=160)
        plt.close(fig)
    cache = summary.get("cache") or []
    if cache and any(item.get("methods") for item in cache):
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        for method, marker in (("cached-demand", "o"), ("cached-topk", "s"), ("index-topk", "^"), ("demand-maintained", "D")):
            xx, ys = [], []
            for item in cache:
                if method in item.get("methods", {}):
                    xx.append(float(item["target"]))
                    ys.append(item["methods"][method]["lifecycle_ms_median"] / 1000.0)
            if xx:
                ax.plot(xx, ys, marker=marker, label=method)
        ax.set_xlabel("Target post-cold hit rate")
        ax.set_ylabel("Lifecycle time (s)")
        ax.legend(fontsize=8)
        ax.set_title("Cache-hit sensitivity, three sites")
        fig.tight_layout()
        fig.savefig(fig_dir / "cache_sensitivity.png", dpi=160)
        plt.close(fig)
    return {"figures": sorted(p.name for p in fig_dir.glob("*.png"))}


def worker_main():
    payload = json.loads(sys.stdin.read())
    job = payload["job"]
    traces = json.loads(Path(payload["traces_path"]).read_text(encoding="utf-8"))
    if job["kind"] == "memory":
        row = run_memory_job(job)
    elif job["kind"] == "validate":
        row = run_validate_job(job, traces)
    else:
        row = run_method_job(job, traces)
    sys.stdout.write(json.dumps(row, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dart_ev.flagship.scale_v1")
    parser.add_argument("cmd", nargs="?", default="help")
    parser.add_argument("--run-id", default="run_scale_v1")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--panel", action="append")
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
        print(json.dumps(summary, indent=2, default=str)[:4000])
        return 0 if summary.get("n_mismatch", 0) == 0 else 1
    if args.cmd == "run":
        summary = run_study(args.run_id, resume=args.resume, panels=args.panel)
        print(json.dumps({k: summary[k] for k in ("run_id", "n_rows", "status_counts", "n_mismatch")}, indent=2))
        return 0 if summary.get("n_mismatch", 0) == 0 else 1
    if args.cmd == "analyze":
        summary = analyze_run(OUT_ROOT / args.run_id)
        write_lf_json(OUT_ROOT / args.run_id / "summary.json", summary)
        print(json.dumps(summary, indent=2, default=str)[:4000])
        return 0
    if args.cmd == "render":
        print(json.dumps(render_figures(OUT_ROOT / args.run_id), indent=2))
        return 0
    print("commands: freeze, smoke, run, analyze, render")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
