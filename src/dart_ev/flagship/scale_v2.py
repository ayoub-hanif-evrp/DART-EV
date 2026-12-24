"""Necessary follow-up study for scale-v1 evidence gaps.

The core DART-EV recurrence is unchanged. Scale v1 remains frozen. This study
adds an answer-changing large-inventory trace, full per-revision certificates,
achieved cache-hit and capacity panels, split memory measurements, and horizon
cells under the historical expansion caps.
"""

from __future__ import annotations

import argparse
import ctypes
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

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.direct_cache import SourceLRU
from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.scale_v1 import (
    B00_ORIGINS,
    B00_ROAD,
    CORE_METHODS,
    ISSUE,
    LIMITS,
    PLACEMENT_SEED,
    SIX_METHODS,
    STEP,
    _fields_from_events,
    _host,
    _label_count,
    _ms,
    _pad,
    _percentile,
    _prepare,
    _query_index,
)
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field
from dart_ev.realism.online import OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "scale_v2"
OUT_ROOT = ROOT / "results" / "flagship" / "scale_v2"
V2_TRACES = ROOT / "configs" / "flagship" / "validation_v2" / "traces.json"

SEED = 2026122422
CACHE_ENTRIES = 32
WORKER_TIMEOUT_S = 300
VALIDATE_TIMEOUT_S = 900
HORIZON_TIMEOUT_S = 600


def _current_ws():
    if os.name != "nt":
        return _memory()
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in
            ("peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.ws


def deep_size(obj, seen=None) -> int:
    if seen is None:
        seen = set()
    ident = id(obj)
    if ident in seen:
        return 0
    seen.add(ident)
    size = sys.getsizeof(obj)
    if isinstance(obj, dict):
        size += sum(deep_size(k, seen) + deep_size(v, seen) for k, v in obj.items())
    elif isinstance(obj, (list, tuple, set, frozenset)):
        size += sum(deep_size(item, seen) for item in obj)
    elif hasattr(obj, "__dict__"):
        size += deep_size(vars(obj), seen)
    elif hasattr(obj, "__slots__"):
        for slot in obj.__slots__:
            if hasattr(obj, slot):
                size += deep_size(getattr(obj, slot), seen)
    return size


def cache_events(target_hit_rate: float, revisions: int, capacity: int = CACHE_ENTRIES, n_origins: int = 4):
    """Build a recurrence schedule whose intended hits stay inside the live LRU window."""
    speeds = [1.1, 1.3, 1.5, 1.7, 1.9, 2.1]
    unique = [{
        "kind": "local",
        "edges": [B00_ROAD],
        "on": 1040 + 3 * i,
        "off": 1055 + 3 * i,
        "speed": speeds[i % len(speeds)],
        "tag": f"u{i}",
    } for i in range(revisions)]
    if target_hit_rate >= 1.0:
        return [None] * revisions
    if target_hit_rate <= 0.0:
        return unique
    n_hits = int(round(target_hit_rate * revisions))
    cache = SourceLRU(capacity)
    origins = [f"o{i}" for i in range(n_origins)]
    cache.store("cold", {o: [0] for o in origins})
    resident = ["cold"]
    events = []
    hits_left = n_hits
    misses_left = revisions - n_hits
    miss_i = 0
    tag_to_event = {"cold": None}
    for i in range(revisions):
        remaining = revisions - i
        prefer_hit = hits_left > 0 and (
            misses_left == 0 or (i > 0 and hits_left / remaining >= target_hit_rate)
        )
        if prefer_hit:
            live = [tag for tag in resident if cache.contains_all(tag, origins)]
            tag = live[i % len(live)]
            events.append(tag_to_event[tag])
            cache.peek_all(tag, origins)
            hits_left -= 1
        else:
            event = unique[miss_i]
            miss_i += 1
            events.append(event)
            tag = event["tag"]
            tag_to_event[tag] = event
            cache.store(tag, {o: [0] for o in origins})
            resident.append(tag)
            misses_left -= 1
    return events


def _mixed_prefix(n=20):
    design = json.loads(V2_TRACES.read_text(encoding="utf-8"))
    trace = next(t for t in design["traces"] if t["trace_id"] == "val2-b00-mixed")
    return {
        "source_trace_id": trace["trace_id"],
        "prefix_revisions": n,
        "origins": list(trace["origins"]),
        "road": trace["road"],
        "events": list(trace["events"][:n]),
        "note": (
            "Prefix of the frozen validation_v2 B00 mixed trace. Selected before "
            "production timing because a timing-blind pilot found 10/20 k=2 answer "
            "changes at 25, 50 and 100 sites. Not resampled."
        ),
    }


def _job_id(job):
    return (
        f"{job['panel']}__{job.get('sites', 'na')}__k{job.get('k', 'na')}__"
        f"h{job.get('horizon', 'na')}__o{job.get('n_origins', 'na')}__"
        f"{job.get('method', job.get('memory_mode', 'na'))}__r{job.get('repeat', 0)}"
        f"__{job.get('cache_target', 'na')}__c{job.get('cache_entries', 'na')}"
    )


def freeze_study():
    if (OUT_ROOT / "run_scale_v2").is_dir():
        raise SystemExit("scale_v2 already has a production run; create a new study ID")
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    traces = {
        "lifecycle_mixed_prefix": _mixed_prefix(20),
        "cache": {},
        "b00_origins": B00_ORIGINS,
        "pilot_answer_changes": {
            "local_high_20_sites_25_50_100": 0,
            "mixed_20_sites_25_50_100": 10,
            "rush_toggle_20_sites_25_50_100": 20,
            "selection_rule": "use the frozen mixed prefix because it changes answers and is not a pure broad toggle",
        },
    }
    for rate in (0.0, 0.25, 0.50, 0.75, 1.0):
        traces["cache"][f"{rate:.2f}"] = {
            "target_hit_rate": rate,
            "revisions": 20,
            "events": cache_events(rate, 20),
        }
    jobs = []

    def add(job):
        job.setdefault("cache_entries", CACHE_ENTRIES)
        job["job_id"] = _job_id(job)
        jobs.append(job)

    for sites in (3, 25, 50, 100):
        for method in CORE_METHODS:
            for repeat in range(3):
                add({
                    "panel": "answer_churn",
                    "kind": "lifecycle",
                    "sites": sites,
                    "k": 2,
                    "horizon": 300,
                    "origins": B00_ORIGINS,
                    "n_origins": 4,
                    "method": method,
                    "repeat": repeat,
                    "trace": "lifecycle_mixed_prefix",
                    "revisions": 20,
                })
        add({
            "panel": "network_correctness",
            "kind": "validate",
            "sites": sites,
            "k": 2,
            "horizon": 300,
            "origins": B00_ORIGINS,
            "n_origins": 4,
            "method": "validate",
            "repeat": 0,
            "trace": "lifecycle_mixed_prefix",
            "revisions": 20,
        })
    for rate in ("0.00", "0.25", "0.50", "0.75", "1.00"):
        for method in SIX_METHODS:
            for repeat in range(3):
                add({
                    "panel": "cache_hit",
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
        add({
            "panel": "cache_certificate",
            "kind": "cache_validate",
            "sites": 3,
            "k": 2,
            "horizon": 300,
            "origins": B00_ORIGINS,
            "n_origins": 4,
            "method": "cached-topk",
            "repeat": 0,
            "trace": f"cache:{rate}",
            "cache_target": rate,
            "revisions": 20,
        })
    for capacity in (8, 32, 128, 256):
        for method in ("cached-demand", "cached-topk"):
            for repeat in range(3):
                add({
                    "panel": "cache_capacity",
                    "kind": "lifecycle",
                    "sites": 3,
                    "k": 2,
                    "horizon": 300,
                    "origins": B00_ORIGINS,
                    "n_origins": 4,
                    "method": method,
                    "repeat": repeat,
                    "trace": "lifecycle_mixed_prefix",
                    "revisions": 20,
                    "cache_entries": capacity,
                    "cache_target": f"cap{capacity}",
                })
    for sites in (3, 25, 50, 100):
        for mode in ("graph-only", "topk", "allsite", "cache-filled"):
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
                    "trace": "lifecycle_mixed_prefix",
                    "revisions": 20,
                })
    origin1 = B00_ORIGINS[:1]
    for horizon, sites, origins, n_origins, repeats in (
        (600, 50, B00_ORIGINS, 4, 3),
        (600, 100, B00_ORIGINS, 4, 3),
        (900, 3, B00_ORIGINS, 4, 1),
        (900, 25, origin1, 1, 1),
        (1800, 3, B00_ORIGINS, 4, 1),
    ):
        for method in ("allsite-rebuild", "topk-rebuild"):
            for repeat in range(repeats):
                add({
                    "panel": "horizon",
                    "kind": "cold",
                    "sites": sites,
                    "k": 2,
                    "horizon": horizon,
                    "origins": origins,
                    "n_origins": n_origins,
                    "method": method,
                    "repeat": repeat,
                })

    protocol = {
        "id": "flagship-scale-v2",
        "status": "frozen",
        "algorithm_unchanged": True,
        "predecessor": "flagship-scale-v1",
        "seed_namespace": SEED,
        "placement_seed": PLACEMENT_SEED,
        "step_s": STEP,
        "issue_s": ISSUE,
        "limits": LIMITS,
        "cache_source_entries_primary": CACHE_ENTRIES,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "validate_timeout_s": VALIDATE_TIMEOUT_S,
        "horizon_timeout_s": HORIZON_TIMEOUT_S,
        "timing_repeats_default": 3,
        "core_methods": CORE_METHODS,
        "six_methods": SIX_METHODS,
        "hypothetical_sites_above": 3,
        "panels": [
            "answer_churn",
            "network_correctness",
            "cache_hit",
            "cache_certificate",
            "cache_capacity",
            "memory",
            "horizon",
        ],
        "trace_selection": (
            "Lifecycle uses the frozen validation_v2 B00 mixed prefix. A timing-blind "
            "pilot recorded 0/20 k=2 answer changes on the scale-v1 local-high prefix "
            "at 25+ sites and 10/20 on this mixed prefix. The mixed prefix was frozen "
            "before production timing."
        ),
        "cache_policy": (
            "Hit-rate traces repeat only identities that remain inside the live 32-entry "
            "LRU window. Target rates are 0, 0.25, 0.50, 0.75 and 1.00. Achieved rates "
            "are measured from complete scenario keys. Capacity panel uses 8, 32, 128 "
            "and 256 source entries on the same mixed prefix."
        ),
        "horizon_policy": (
            "Historical caps stay at 600000 states and 1500000 arcs. 600 s with four "
            "origins is feasible at 50 and 100 sites. 900 s with four origins, 900 s "
            "with one origin and 25 sites, and 1800 s with four origins are scheduled "
            "as attempted cells and are expected to hit the arc cap."
        ),
        "memory_policy": (
            "Isolated jobs report peak and current working set, retained labels, "
            "recursive Python sizes for index rows and cache stores, and graph size. "
            "RSS deltas are process measurements, not allocator-perfect partitions."
        ),
        "failure_rules": [
            "stop_panel_analysis_on_threshold_mismatch",
            "retain_timeouts_resource_limits_and_failures",
            "no_post_timing_trace_replacement",
            "do_not_overwrite_scale_v1_or_historical_results",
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
            "scale_v2.py": sha256_file(Path(__file__)),
            "scale_v1.py": sha256_file(ROOT / "src/dart_ev/flagship/scale_v1.py"),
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
    if sha256_file(Path(__file__)) != manifest["source_sha256"]["scale_v2.py"]:
        raise SystemExit("scale_v2.py changed after freeze; create a new study ID")
    return protocol, traces, manifest


def _trace_events(job, traces):
    name = job.get("trace")
    if not name:
        return []
    if name.startswith("cache:"):
        return traces["cache"][name.split(":", 1)[1]]["events"][: job.get("revisions", 20)]
    return traces[name]["events"][: job.get("revisions", 20)]


def _timeout_for(job, protocol):
    if job["kind"] in {"validate", "cache_validate"}:
        return protocol["validate_timeout_s"]
    if job.get("panel") == "horizon" and int(job.get("horizon") or 0) >= 600:
        return protocol["horizon_timeout_s"]
    return protocol["worker_timeout_s"]


def run_memory_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
    gc.collect()
    before_peak = _memory()
    before_ws = _current_ws()
    cache_bytes = 0
    index_bytes = 0
    cache_entries = 0
    labels = 0
    try:
        if job["memory_mode"] == "graph-only":
            holder = OnlineGraphMaintainer(
                footprint, field0, origins, job["horizon"], STEP, LIMITS, traffic="historical")
            states = len(holder.graph.states)
            arcs = len(holder.graph.arcs)
        else:
            holder = OnlineIndex(
                footprint, field0, origins, job["horizon"], STEP, LIMITS,
                k=job["k"], all_sites=(job["memory_mode"] == "allsite"))
            labels = _label_count(holder.index)
            states = len(holder.index.graph.states)
            arcs = len(holder.index.graph.arcs)
            index_bytes = deep_size(holder.index.rows)
            if job["memory_mode"] == "cache-filled":
                static = static_model_fingerprint(
                    topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
                cache = SourceLRU(int(job.get("cache_entries") or CACHE_ENTRIES))
                events = _trace_events(job, traces)
                _, fields = _fields_from_events(topo, ctx, events)
                key = complete_scenario_digest(
                    static_digest=static, field=field0, origins=origins,
                    budget=job["horizon"], step=STEP, k=job["k"])
                answers = _query_index(holder.index, holder.sources, job["k"])
                cache.store(key, answers)
                for field in fields:
                    key = complete_scenario_digest(
                        static_digest=static, field=field, origins=origins,
                        budget=job["horizon"], step=STEP, k=job["k"])
                    hit = cache.peek_all(key, origins)
                    if hit is None:
                        holder.update(field, traffic="historical", rebuild=False)
                        answers = _query_index(holder.index, holder.sources, job["k"])
                        cache.store(key, answers)
                labels = _label_count(holder.index)
                states = len(holder.index.graph.states)
                arcs = len(holder.index.graph.arcs)
                index_bytes = deep_size(holder.index.rows)
                cache_bytes = deep_size(cache._store)
                cache_entries = cache.entries
    except IndexLimit as err:
        return {
            "status": "resource_limit",
            "job_id": job["job_id"],
            "states": err.states,
            "arcs": err.arcs,
            "panel": job["panel"],
        }
    peak = _memory()
    current = _current_ws()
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
        "index_rows_bytes": index_bytes,
        "cache_store_bytes": cache_bytes,
        "cache_entries": cache_entries,
        "peak_rss_bytes": peak,
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "current_ws_bytes": current,
        "current_ws_mib": None if current is None else round(current / (1024 * 1024), 3),
        "peak_rss_mib_before": None if before_peak is None else round(before_peak / (1024 * 1024), 3),
        "current_ws_mib_before": None if before_ws is None else round(before_ws / (1024 * 1024), 3),
        "rss_scope": "isolated_worker_working_set_after_construction",
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
    }


def certify_thresholds(graph, source, ranks, k, cache: ProbeCache):
    """Threshold-only certificate. Cache hits do not return site IDs or witnesses."""
    reserve = int(graph.grid.reserve_wh)
    capacity = int(graph.grid.capacity_wh)
    errors = []
    padded = _pad(ranks, k)
    finite = [(j, q) for j, q in enumerate(padded, start=1) if q is not None]
    for j, q in finite:
        q = int(q)
        reached = cache.sites_at(source, q)
        if len(reached) < j:
            errors.append({"kind": "rank_count", "rank": j, "q": q, "n_sites": len(reached)})
        if q - 1 >= reserve:
            below = cache.sites_at(source, q - 1)
            if len(below) >= j:
                errors.append({"kind": "rank_not_minimal", "rank": j, "q": q, "n_below": len(below)})
    missing_from = len(finite) + 1
    if missing_from <= k:
        at_cap = cache.sites_at(source, capacity)
        for j in range(missing_from, k + 1):
            if len(at_cap) >= j:
                errors.append({"kind": "missing_rank_available", "rank": j, "n_sites": len(at_cap)})
    return errors


def _certify_phase(holder, field, origins, horizon, k, footprint, label):
    built, fresh_rep = expand_fresh(footprint, field, origins, horizon, STEP, LIMITS)
    live_rep = reachable_representation(holder.index.graph, holder.sources)
    mismatches = []
    graph_mismatch = compare_representations(live_rep, fresh_rep)
    if graph_mismatch:
        mismatches.append({"phase": label, "kind": "graph", "fields": graph_mismatch})
    cache = ProbeCache(built["graph"])
    checked = 0
    for origin, source in holder.sources.items():
        ranks = _pad([lab.need_wh for lab in holder.index.labels(source)], k)
        sites = [lab.site for lab in holder.index.labels(source)]
        errors = certify_ranks(built["graph"], built["sources"][origin], ranks, sites, k, cache)
        if errors:
            mismatches.append({
                "phase": label, "kind": "certificate", "origin": origin, "errors": errors,
            })
        checked += 1
    return mismatches, checked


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
    answer_changes = 0
    prev = digest_thresholds(_query_index(holder.index, holder.sources, job["k"]))
    for i, (label, field) in enumerate(phases):
        if i:
            holder.update(field, traffic="historical", rebuild=False)
            allsite.update(field, traffic="historical", rebuild=False)
            now = digest_thresholds(_query_index(holder.index, holder.sources, job["k"]))
            if now != prev:
                answer_changes += 1
            prev = now
        phase_mismatch, n = _certify_phase(
            holder, field, origins, job["horizon"], job["k"], footprint, label)
        mismatches.extend(phase_mismatch)
        checked += n
        for origin, source in holder.sources.items():
            topk = [lab.need_wh for lab in holder.index.labels(source)]
            full = [lab.need_wh for lab in allsite.index.labels(source)]
            if topk != full:
                mismatches.append({
                    "phase": label, "kind": "rank", "origin": origin, "topk": topk, "allsite": full,
                })
    return {
        "status": "ok" if not mismatches else "mismatch",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "sites": job["sites"],
        "checked_origin_phases": checked,
        "n_phases": len(phases),
        "answer_changes": answer_changes,
        "mismatches": mismatches,
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
    }


def run_cache_validate_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces)
    field0, fields = _fields_from_events(topo, ctx, events)
    holder = OnlineIndex(
        footprint, field0, origins, job["horizon"], STEP, LIMITS, k=job["k"], all_sites=False)
    static = static_model_fingerprint(
        topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
    cache = SourceLRU(int(job.get("cache_entries") or CACHE_ENTRIES))

    def scenario_key(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins,
            budget=job["horizon"], step=STEP, k=job["k"])

    cold_key = scenario_key(field0)
    cold_out = _query_index(holder.index, holder.sources, job["k"])
    cache.store(cold_key, cold_out)
    materialized_key = cold_key
    mismatches = []
    checked = 0
    hits = 0
    phases = [("cold", field0, cold_out, False)]
    for i, field in enumerate(fields, start=1):
        key = scenario_key(field)
        cached_ans = cache.peek_all(key, origins)
        hit = cached_ans is not None
        if hit:
            out = {o: _pad(cached_ans[o], job["k"]) for o in origins}
            hits += 1
        else:
            holder.update(field, traffic="historical", rebuild=False)
            out = _query_index(holder.index, holder.sources, job["k"])
            cache.store(key, out)
            materialized_key = key
        phases.append((f"rev{i}", field, out, hit))
    for label, field, out, hit in phases:
        built, _fresh = expand_fresh(footprint, field, origins, job["horizon"], STEP, LIMITS)
        probe = ProbeCache(built["graph"])
        for origin in origins:
            ranks = _pad(out[origin], job["k"])
            errors = certify_thresholds(
                built["graph"], built["sources"][origin], ranks, job["k"], probe)
            if errors:
                mismatches.append({
                    "phase": label, "kind": "certificate", "origin": origin,
                    "hit": hit, "errors": errors,
                })
            checked += 1
    return {
        "status": "ok" if not mismatches else "mismatch",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "sites": job["sites"],
        "cache_target": job.get("cache_target"),
        "checked_origin_phases": checked,
        "achieved_hit_rate": None if not fields else round(hits / len(fields), 4),
        "mismatches": mismatches,
        "placement": placement,
        "note": "Cache-hit vectors are certified on an independently expanded requested field. No live witness is claimed.",
    }


def run_method_job(job, traces):
    ctx = build_context()
    topo, origins, placement, footprint = _prepare(job, ctx)
    events = _trace_events(job, traces) if job["kind"] == "lifecycle" else []
    field0, fields = _fields_from_events(topo, ctx, events)
    method = job["method"]
    k = int(job["k"])
    horizon = int(job["horizon"])
    cache_entries = int(job.get("cache_entries") or CACHE_ENTRIES)
    all_sites = method.startswith("allsite")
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

    cache = SourceLRU(cache_entries) if cached else None
    last_answers = None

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
    last_field = fields[-1] if fields else field0
    agree = None
    if job["kind"] in {"cold", "lifecycle"}:
        check = OnlineIndex(
            footprint, last_field, origins, horizon, STEP, LIMITS, k=k, all_sites=True)
        expected = _query_index(check.index, check.sources, k)
        agree = last_answers == expected
    peak = _memory()
    status = "ok" if agree is not False else "mismatch"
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
        "cache_entries_limit": cache_entries,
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
            "capacity": cache_entries,
        },
        "peak_rss_bytes": peak,
        "peak_rss_mib": None if peak is None else round(peak / (1024 * 1024), 3),
        "rss_scope": "timing_worker_peak_including_interpreter_and_graph",
        "placement": placement,
        "hypothetical_sites": max(0, int(job["sites"]) - 3),
        "timer": "outer_perf_counter_ns_through_materialization",
        "units": "milliseconds",
    }


def spawn_job(job, traces_path: Path, timeout_s):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    payload = {"job": job, "traces_path": str(traces_path)}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "dart_ev.flagship.scale_v2", "--worker"],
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

    def median_life(panel, **kwargs):
        vals = []
        for row in rows:
            if row.get("panel") != panel or row.get("status") != "ok":
                continue
            if all(row.get(key) == value for key, value in kwargs.items()):
                if row.get("lifecycle_ms") is not None:
                    vals.append(row["lifecycle_ms"])
        return None if not vals else statistics.median(vals)

    churn = []
    for sites in (3, 25, 50, 100):
        cell = {"sites": sites, "methods": {}}
        for method in CORE_METHODS:
            life = median_life("answer_churn", sites=sites, method=method)
            ok = [r for r in rows if r.get("panel") == "answer_churn" and r.get("status") == "ok"
                  and r.get("sites") == sites and r.get("method") == method]
            if life is None:
                continue
            cell["methods"][method] = {
                "n": len(ok),
                "lifecycle_ms_median": life,
                "answer_changes_median": statistics.median([r["work"]["answer_changes"] for r in ok]),
                "retained_labels_median": statistics.median([r["retained_labels"] for r in ok]),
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
        churn.append(cell)

    cache_hits = []
    for rate in ("0.00", "0.25", "0.50", "0.75", "1.00"):
        item = {"target": rate, "methods": {}}
        for method in SIX_METHODS:
            ok = [r for r in rows if r.get("panel") == "cache_hit" and r.get("status") == "ok"
                  and r.get("cache_target") == rate and r.get("method") == method]
            if not ok:
                continue
            item["methods"][method] = {
                "n": len(ok),
                "lifecycle_ms_median": statistics.median([r["lifecycle_ms"] for r in ok]),
                "achieved_hit_rate_median": statistics.median([r["achieved_hit_rate"] for r in ok]),
                "request_p95_median": statistics.median([r["request_ms_p95"] for r in ok]),
            }
        cache_hits.append(item)

    capacity = []
    for cap in (8, 32, 128, 256):
        item = {"capacity": cap, "methods": {}}
        for method in ("cached-demand", "cached-topk"):
            ok = [r for r in rows if r.get("panel") == "cache_capacity" and r.get("status") == "ok"
                  and r.get("cache_entries_limit") == cap and r.get("method") == method]
            if not ok:
                continue
            item["methods"][method] = {
                "n": len(ok),
                "lifecycle_ms_median": statistics.median([r["lifecycle_ms"] for r in ok]),
                "achieved_hit_rate_median": statistics.median([r["achieved_hit_rate"] for r in ok]),
                "evictions_median": statistics.median([r["cache_costs"]["evictions"] for r in ok]),
            }
        if "cached-demand" in item["methods"] and "cached-topk" in item["methods"]:
            item["cached_demand_over_cached_topk"] = (
                item["methods"]["cached-demand"]["lifecycle_ms_median"]
                / item["methods"]["cached-topk"]["lifecycle_ms_median"]
            )
        capacity.append(item)

    memory = []
    for sites in (3, 25, 50, 100):
        cell = {"sites": sites, "modes": {}}
        for mode in ("graph-only", "topk", "allsite", "cache-filled"):
            ok = [r for r in rows if r.get("panel") == "memory" and r.get("status") == "ok"
                  and r.get("sites") == sites and r.get("memory_mode") == mode]
            if not ok:
                continue
            cell["modes"][mode] = {
                "n": len(ok),
                "peak_rss_mib_median": statistics.median([r["peak_rss_mib"] for r in ok]),
                "current_ws_mib_median": statistics.median([r["current_ws_mib"] for r in ok]),
                "retained_labels_median": statistics.median([r["retained_labels"] for r in ok]),
                "index_rows_bytes_median": statistics.median([r["index_rows_bytes"] for r in ok]),
                "cache_store_bytes_median": statistics.median([r["cache_store_bytes"] for r in ok]),
            }
        memory.append(cell)

    correctness = [
        {
            "job_id": r.get("job_id"),
            "panel": r.get("panel"),
            "sites": r.get("sites"),
            "status": r.get("status"),
            "checked_origin_phases": r.get("checked_origin_phases"),
            "answer_changes": r.get("answer_changes"),
            "achieved_hit_rate": r.get("achieved_hit_rate"),
            "n_mismatches": len(r.get("mismatches") or []),
        }
        for r in rows if r.get("panel") in {"network_correctness", "cache_certificate"}
    ]
    horizon = [
        {
            "job_id": r.get("job_id"),
            "sites": r.get("sites"),
            "horizon": r.get("horizon"),
            "n_origins": r.get("n_origins"),
            "method": r.get("method"),
            "status": r.get("status"),
            "lifecycle_ms": r.get("lifecycle_ms"),
            "states": r.get("states"),
            "arcs": r.get("arcs"),
            "peak_rss_mib": r.get("peak_rss_mib"),
        }
        for r in rows if r.get("panel") == "horizon"
    ]
    return {
        "run_id": run_dir.name,
        "n_rows": len(rows),
        "status_counts": dict(by_status),
        "n_mismatch": len(mismatches),
        "answer_churn": churn,
        "cache_hit": cache_hits,
        "cache_capacity": capacity,
        "memory": memory,
        "correctness": correctness,
        "horizon": horizon,
        "resource_limits": [r.get("job_id") for r in rows if r.get("status") == "resource_limit"],
        "timeouts": [r.get("job_id") for r in rows if r.get("status") == "timeout"],
        "failures": [r.get("job_id") for r in rows if r.get("status") == "worker_failed"],
    }


def write_tables(run_dir: Path, summary: dict):
    tables = run_dir / "tables"
    tables.mkdir(parents=True, exist_ok=True)

    def dump(name, header, rows):
        path = tables / name
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(",".join(header) + "\n")
            for row in rows:
                handle.write(",".join("" if row.get(col) is None else str(row.get(col)) for col in header) + "\n")

    churn_rows = []
    for cell in summary.get("answer_churn") or []:
        row = {
            "sites": cell["sites"],
            "rebuild_ratio": cell.get("allsite_rebuild_over_topk_rebuild"),
            "repair_ratio": cell.get("topk_rebuild_over_topk_repair"),
        }
        for method, vals in cell.get("methods", {}).items():
            row[f"{method}_lifecycle_ms"] = vals["lifecycle_ms_median"]
            row[f"{method}_answer_changes"] = vals["answer_changes_median"]
            row[f"{method}_labels"] = vals["retained_labels_median"]
        churn_rows.append(row)
    if churn_rows:
        header = sorted({key for row in churn_rows for key in row})
        header = ["sites"] + [h for h in header if h != "sites"]
        dump("answer_churn.csv", header, churn_rows)

    hit_rows = []
    for item in summary.get("cache_hit") or []:
        row = {"target": item["target"]}
        for method, vals in item.get("methods", {}).items():
            row[f"{method}_lifecycle_ms"] = vals["lifecycle_ms_median"]
            row[f"{method}_hit_rate"] = vals["achieved_hit_rate_median"]
        hit_rows.append(row)
    if hit_rows:
        header = sorted({key for row in hit_rows for key in row})
        header = ["target"] + [h for h in header if h != "target"]
        dump("cache_hit.csv", header, hit_rows)

    cap_rows = []
    for item in summary.get("cache_capacity") or []:
        row = {
            "capacity": item["capacity"],
            "cached_demand_over_cached_topk": item.get("cached_demand_over_cached_topk"),
        }
        for method, vals in item.get("methods", {}).items():
            row[f"{method}_lifecycle_ms"] = vals["lifecycle_ms_median"]
            row[f"{method}_hit_rate"] = vals["achieved_hit_rate_median"]
            row[f"{method}_evictions"] = vals["evictions_median"]
        cap_rows.append(row)
    if cap_rows:
        header = sorted({key for row in cap_rows for key in row})
        header = ["capacity"] + [h for h in header if h != "capacity"]
        dump("cache_capacity.csv", header, cap_rows)

    mem_rows = []
    for cell in summary.get("memory") or []:
        row = {"sites": cell["sites"]}
        for mode, vals in cell.get("modes", {}).items():
            row[f"{mode}_peak_mib"] = vals["peak_rss_mib_median"]
            row[f"{mode}_ws_mib"] = vals["current_ws_mib_median"]
            row[f"{mode}_labels"] = vals["retained_labels_median"]
            row[f"{mode}_index_bytes"] = vals["index_rows_bytes_median"]
            row[f"{mode}_cache_bytes"] = vals["cache_store_bytes_median"]
        mem_rows.append(row)
    if mem_rows:
        header = sorted({key for row in mem_rows for key in row})
        header = ["sites"] + [h for h in header if h != "sites"]
        dump("memory.csv", header, mem_rows)
    dump(
        "horizon.csv",
        ["sites", "horizon", "n_origins", "method", "status", "lifecycle_ms", "states", "arcs", "peak_rss_mib"],
        summary.get("horizon") or [],
    )
    dump(
        "correctness.csv",
        ["job_id", "panel", "sites", "status", "checked_origin_phases", "answer_changes", "achieved_hit_rate", "n_mismatches"],
        summary.get("correctness") or [],
    )


def render_figures(run_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    fig_dir = run_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    churn = summary.get("answer_churn") or []
    if churn and any(cell.get("methods") for cell in churn):
        fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0))
        for method, marker in (
            ("allsite-rebuild", "o"),
            ("topk-rebuild", "s"),
            ("allsite-repair", "^"),
            ("topk-repair", "D"),
        ):
            xx, ys = [], []
            for cell in churn:
                if method in cell.get("methods", {}):
                    xx.append(cell["sites"])
                    ys.append(cell["methods"][method]["lifecycle_ms_median"] / 1000.0)
            if xx:
                axes[0].plot(xx, ys, marker=marker, label=method)
        axes[0].set_xlabel("Charging sites")
        axes[0].set_ylabel("Lifecycle time (s)")
        axes[0].legend(fontsize=8)
        axes[0].set_title("Answer-changing mixed lifecycle")
        mem = summary.get("memory") or []
        for mode, marker in (("graph-only", "o"), ("topk", "s"), ("allsite", "^"), ("cache-filled", "D")):
            xx, ys = [], []
            for cell in mem:
                if mode in cell.get("modes", {}):
                    xx.append(cell["sites"])
                    ys.append(cell["modes"][mode]["current_ws_mib_median"])
            if xx:
                axes[1].plot(xx, ys, marker=marker, label=mode)
        axes[1].set_xlabel("Charging sites")
        axes[1].set_ylabel("Current working set (MiB)")
        axes[1].legend(fontsize=8)
        axes[1].set_title("Isolated memory split")
        fig.tight_layout()
        fig.savefig(fig_dir / "answer_churn_and_memory.png", dpi=160)
        plt.close(fig)
    hits = summary.get("cache_hit") or []
    if hits and any(item.get("methods") for item in hits):
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        for method, marker in (("cached-demand", "o"), ("cached-topk", "s"), ("index-topk", "^")):
            xx, ys = [], []
            for item in hits:
                if method in item.get("methods", {}):
                    xx.append(item["methods"][method]["achieved_hit_rate_median"])
                    ys.append(item["methods"][method]["lifecycle_ms_median"] / 1000.0)
            if xx:
                ax.plot(xx, ys, marker=marker, label=method)
        ax.set_xlabel("Achieved post-cold hit rate")
        ax.set_ylabel("Lifecycle time (s)")
        ax.legend(fontsize=8)
        ax.set_title("Cache-hit sensitivity, achieved rates")
        fig.tight_layout()
        fig.savefig(fig_dir / "cache_hit_achieved.png", dpi=160)
        plt.close(fig)
    return {"figures": sorted(p.name for p in fig_dir.glob("*.png"))}


def run_study(run_id: str, resume: bool = False, panels=None, smoke=False):
    protocol, traces, manifest = _load_frozen()
    run_dir = OUT_ROOT / run_id
    jobs = list(manifest["jobs"])
    if smoke:
        jobs = [j for j in jobs if j["panel"] == "answer_churn" and j["sites"] == 3 and j["repeat"] == 0]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "memory" and j["sites"] == 3 and j["repeat"] == 0]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "cache_hit" and j.get("cache_target") == "0.25" and j["repeat"] == 0 and j["method"] == "cached-topk"]
        jobs += [j for j in manifest["jobs"] if j["panel"] == "network_correctness" and j["sites"] == 3]
        run_dir = OUT_ROOT / f"{run_id}_smoke"
    if panels:
        jobs = [j for j in jobs if j["panel"] in panels]
    jobs_dir = run_dir / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    provenance = {
        "run_id": run_dir.name,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "host": _host(),
        "protocol_sha256": manifest["protocol_sha256"],
        "traces_sha256": manifest["traces_sha256"],
        "source_sha256": manifest["source_sha256"],
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=str(ROOT), text=True),
        "command": "python -m dart_ev.flagship.scale_v2 run",
        "smoke": smoke,
    }
    write_lf_json(run_dir / "provenance.json", provenance)
    rows = []
    for job in jobs:
        out = jobs_dir / f"{job['job_id']}.json"
        if resume and out.is_file():
            row = json.loads(out.read_text(encoding="utf-8"))
        else:
            row = spawn_job(job, CFG_DIR / "traces.json", timeout_s=_timeout_for(job, protocol))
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
        row = run_memory_job(job, traces)
    elif job["kind"] == "validate":
        row = run_validate_job(job, traces)
    elif job["kind"] == "cache_validate":
        row = run_cache_validate_job(job, traces)
    else:
        row = run_method_job(job, traces)
    sys.stdout.write(json.dumps(row, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dart_ev.flagship.scale_v2")
    parser.add_argument("cmd", nargs="?", default="help")
    parser.add_argument("--run-id", default="run_scale_v2")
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
        print(json.dumps({k: summary[k] for k in ("run_id", "n_rows", "status_counts", "n_mismatch")}, indent=2))
        return 0 if summary.get("n_mismatch", 0) == 0 else 1
    if args.cmd == "run":
        summary = run_study(args.run_id, resume=args.resume, panels=args.panel)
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
