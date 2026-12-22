"""Prospective validation_v2: matched local/mixed workloads and direct caches."""

from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.direct_cache import SourceLRU, simulate_source_lru
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.v2_audit import digest_thresholds, verify_campaign_rows
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms, _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "validation_v2"
OUT_ROOT = ROOT / "results" / "flagship" / "validation_v2"
METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "cached-demand",
    "cached-topk",
]
SEED_NAMESPACE = 2026122311
SMOKE_SEED = 2026122399
N_BLOCKS = 8
REVISIONS = 100
REPEATS = 3
K = 2
BUDGET = 300
STEP = 5
ORIGINS_N = 4
SITES = 3
CACHE_ENTRIES = 32
WORKER_TIMEOUT_S = 600
LOW_TARGET = (10, 25)
HIGH_TARGET = (70, 90)


def _pad(values, k):
    out = list(values)
    while len(out) < k:
        out.append(None)
    return out[:k]


def _query_index(index, sources, k):
    return {origin: _pad([lab.need_wh for lab in index.labels(source)], k) for origin, source in sources.items()}


def fields_for_trace(trace, topo, ctx):
    issue = 900
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
    fields = []
    for spec in trace["events"]:
        if spec is None:
            fields.append(field0)
        elif spec.get("kind") == "rush":
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", issue))
        else:
            event = {"edges": list(spec["edges"]), "on": spec["on"], "off": spec["off"], "speed": spec["speed"]}
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue, (), event))
    return field0, fields


def _source_fingerprint():
    files = [
        ROOT / "src/dart_ev/flagship/validation_v2.py",
        ROOT / "src/dart_ev/flagship/direct_cache.py",
        ROOT / "src/dart_ev/flagship/scenario_fingerprint.py",
        ROOT / "src/dart_ev/flagship/independent_certificate.py",
        ROOT / "src/dart_ev/flagship/independent_forward.py",
        ROOT / "src/dart_ev/realism/online.py",
        ROOT / "src/dart_ev/incremental/index.py",
        ROOT / "src/dart_ev/comparators/selective_demand.py",
    ]
    listing = {}
    digest = hashlib.sha256()
    for path in files:
        value = sha256_file(path)
        listing[path.relative_to(ROOT).as_posix()] = value
        digest.update(value.encode())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT)).decode().strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT)).decode()
    return {
        "git_commit": commit,
        "dirty_tree": bool(dirty.strip()),
        "implementation_content_hash": digest.hexdigest(),
        "files": listing,
    }


def run_one_method(job: dict) -> dict:
    method = job["method"]
    trace = job["trace"]
    ctx = build_context()
    origins = list(trace["origins"])
    budget, step, k = BUDGET, STEP, K
    sites = int(trace.get("sites", SITES))
    base_topo, placement = _site_topology(
        ctx, sites, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = ctx["limits"]
    static = static_model_fingerprint(
        topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
    cache_entries = int(job.get("cache_entries", CACHE_ENTRIES))

    outer0 = perf_counter_ns()
    try:
        if method in {"index-topk", "index-rebuild", "cached-topk"}:
            holder = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
            sources = holder.sources
            selective = demand = maint = None
        else:
            maint = OnlineGraphMaintainer(
                footprint, field0, origins, budget, step, limits, traffic="historical")
            holder = maint
            sources = maint.sources
            selective = SelectiveDemandCache(maint.graph, k) if method == "selective-demand" else None
            demand = DemandDrivenBackward(maint.graph, k) if method in {"demand-maintained", "cached-demand"} else None
    except IndexLimit as err:
        return {"status": "resource_limit", "method": method, "trace_id": trace["trace_id"],
                "states": err.states, "arcs": err.arcs}

    cache = SourceLRU(cache_entries) if method in {"cached-demand", "cached-topk"} else None
    last_answers = None
    materialized_key = None
    broad_scans = 0
    direct_updates = 0
    skipped_hits = 0

    def scenario_key(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins, budget=budget, step=step, k=k)

    def query_live():
        nonlocal last_answers, demand
        if method in {"index-topk", "index-rebuild", "cached-topk"}:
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

    cold_key = scenario_key(field0)
    cold_out = query_live()
    if cache is not None:
        cache.store(cold_key, cold_out)
        materialized_key = cold_key
    cold_ms = _ms(outer0)
    phase_digests = [digest_thresholds(cold_out)]
    prefixes = []
    prefix_marks = {1, 5, 10, 25, 50, len(fields)}
    update_ms = query_ms = 0.0
    work = {
        "recomputed": 0, "changed_signatures": 0, "changed_arcs": 0, "noops": 0,
        "broad_scans": 0, "direct_updates": 0, "cache_hits_batches": 0, "cache_miss_batches": 0,
    }

    for i, field in enumerate(fields):
        key = scenario_key(field)
        t_upd = perf_counter_ns()
        st = {"changed_arcs": 0, "changed_terminals": 0, "recomputed": 0,
              "changed_signatures": 0, "dirty": [], "added_states": 0, "mode": None}
        hit = False
        if method in {"cached-topk", "cached-demand"}:
            cached = cache.peek_all(key, origins)
            if cached is not None:
                hit = True
                skipped_hits += 1
                out_cached = {o: _pad(cached[o], k) for o in origins}
            else:
                st = holder.update(field, traffic="historical", rebuild=False) if method == "cached-topk" else holder.update(field, traffic="historical")
                direct_updates += 1
                if st.get("mode") == "scan":
                    broad_scans += 1
                materialized_key = key
                if method == "cached-demand":
                    dirty = set(st.get("dirty") or [])
                    effective = bool(dirty) or (st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
                    if effective or demand is None:
                        demand = DemandDrivenBackward(holder.graph, k)
        elif method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            st = holder.update(field, traffic="historical", rebuild=True)
        else:
            st = holder.update(field, traffic="historical")
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or (st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained" and effective:
                demand = DemandDrivenBackward(holder.graph, k)
            if st.get("mode") == "scan":
                broad_scans += 1
        update_ms += _ms(t_upd)
        t_q = perf_counter_ns()
        if hit:
            out = out_cached
            last_answers = out
            work["cache_hits_batches"] += 1
        elif method == "demand-maintained" and last_answers is not None:
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or (st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0)
            out = last_answers if not effective else query_live()
        else:
            out = query_live()
            if cache is not None:
                cache.store(key, out)
                work["cache_miss_batches"] += 1
        query_ms += _ms(t_q)
        phase_digests.append(digest_thresholds(out))
        if not hit:
            work["recomputed"] += int(st.get("recomputed") or 0)
            work["changed_signatures"] += int(st.get("changed_signatures") or 0)
            work["changed_arcs"] += int(st.get("changed_arcs") or 0)
            if not ((st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)):
                work["noops"] += 1
        if (i + 1) in prefix_marks:
            prefixes.append({"prefix": i + 1, "lifecycle_ms": round(cold_ms + update_ms + query_ms, 3)})

    work["broad_scans"] = broad_scans
    work["direct_updates"] = direct_updates
    life = cold_ms + update_ms + query_ms
    peak = None
    if job.get("measure_memory"):
        peak = round(_memory() / 2**20, 3)
    return {
        "status": "ok",
        "method": method,
        "trace_id": trace["trace_id"],
        "family": trace["family"],
        "role": trace["role"],
        "block_id": trace.get("block_id"),
        "road": trace.get("road"),
        "timing_repeat": job["timing_repeat"],
        "sites": sites,
        "origins": origins,
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "prefixes": prefixes,
        "thresholds_cold": cold_out,
        "thresholds_final": last_answers,
        "phase_digests": phase_digests,
        "work": work,
        "cache_costs": None if cache is None else {
            "hits": cache.hits, "misses": cache.misses, "evictions": cache.evictions,
            "entries": cache.entries, "skipped_hits": skipped_hits,
            "materialized_key": materialized_key,
        },
        "measure_memory": bool(job.get("measure_memory")),
        "peak_rss_mib": peak,
        "rss_scope": "isolated_worker_after_timed_lifecycle" if peak is not None else None,
        "placement": placement,
        "timer": "outer_perf_counter_ns_through_materialization",
        "units": "milliseconds",
    }


def spawn_method_job(job: dict, timeout_s: int = WORKER_TIMEOUT_S) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "dart_ev.flagship.validation_v2", "--worker"],
        input=json.dumps(job).encode("utf-8"),
        capture_output=True,
        timeout=timeout_s,
        cwd=str(ROOT),
        env=env,
    )
    if proc.returncode != 0:
        return {
            "status": "worker_failed",
            "method": job["method"],
            "trace_id": job["trace"]["trace_id"],
            "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:],
            "returncode": proc.returncode,
        }
    return json.loads(proc.stdout.decode("utf-8"))


def _origin_pool(ctx):
    samples = ctx["samples"]
    if 8 in samples:
        return list(samples[8])
    return list(samples[4] if 4 in samples else samples[list(samples)[0]])


def _reachable_edges(footprint, field, origins, limits):
    view = CostView(footprint, field, STEP, BUDGET, "historical")
    states, _, _ = view.expand({("start:" + edge, 0) for edge in origins}, limits)
    edges = set()
    for state in states:
        node = state[0]
        if node.startswith("start:"):
            edges.add(node[6:])
        elif not node.startswith("site:"):
            edges.add(node)
    return edges, states


def _occupancy(states, edge):
    layers = sorted({s[1] for s in states if s[0] == edge or s[0] == "start:" + edge})
    if not layers:
        return 915, 990
    return 900 + STEP * min(layers), 900 + STEP * (max(layers) + 1)


def _event(edge, on, off, speed):
    return {"edges": [edge], "on": int(on), "off": int(off), "speed": float(speed), "kind": "local"}


def _unique_event(rng, edge, t_lo, t_hi, used, *, hit: bool):
    span = max(STEP, t_hi - t_lo)
    for _ in range(40):
        if hit:
            on = t_lo - rng.randint(0, 4)
            off = t_hi + rng.randint(0, 8)
            speed = round(1.0 + 0.1 * rng.randint(1, 12), 3)
        else:
            # Windows after occupancy, still unique inputs.
            on = t_hi + 5 + rng.randint(0, 20)
            off = on + STEP * rng.randint(1, 6)
            speed = round(1.0 + 0.1 * rng.randint(1, 12), 3)
        spec = _event(edge, on, off, speed)
        key = (tuple(spec["edges"]), spec["on"], spec["off"], spec["speed"])
        if key not in used:
            used.add(key)
            return spec
    # deterministic bump
    bump = len(used) + 1
    spec = _event(edge, t_lo - bump, t_hi + bump, 1.0 + 0.01 * bump)
    used.add((tuple(spec["edges"]), spec["on"], spec["off"], spec["speed"]))
    return spec


def probe_effective(trace, ctx) -> dict:
    origins = list(trace["origins"])
    base, _ = _site_topology(ctx, int(trace.get("sites", SITES)), ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    maint = OnlineGraphMaintainer(footprint, field0, origins, BUDGET, STEP, ctx["limits"], traffic="historical")
    effective = 0
    signatures = []
    for field in fields:
        st = maint.update(field, traffic="historical")
        changed = (st.get("changed_arcs") or 0) + (st.get("changed_terminals") or 0) + (st.get("added_states") or 0)
        if changed:
            effective += 1
        signatures.append((st.get("changed_arcs") or 0, st.get("changed_terminals") or 0, st.get("mode")))
    keys = []
    for spec in trace["events"]:
        keys.append(json.dumps(spec, sort_keys=True, default=str))
    return {
        "effective": effective,
        "unique_keys": len(set(keys)),
        "n": len(fields),
        "modes": signatures,
    }


def _schedule_from_pool(pool, n, rng):
    events = []
    i = 0
    while len(events) < n:
        events.append(pool[i % len(pool)])
        i += 1
        if i > 0 and i % len(pool) == 0:
            rng.shuffle(pool)
    return events[:n]


def design_traces(*, smoke: bool = False, n_blocks: int | None = None) -> dict:
    ctx = build_context()
    pool = _origin_pool(ctx)
    n_blocks = 2 if smoke else (n_blocks or N_BLOCKS)
    n_rev = 12 if smoke else REVISIONS
    seed0 = SMOKE_SEED if smoke else SEED_NAMESPACE
    ledger = []
    traces = []
    used_blocks = set()
    roads_used = set()
    for b in range(n_blocks):
        rng = random.Random(seed0 + 7919 * (b + 1))
        origins = rng.sample(pool, ORIGINS_N) if len(pool) >= ORIGINS_N else list(pool)[:ORIGINS_N]
        base, placement = _site_topology(ctx, SITES, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        footprint = OnlineFootprint(topo)
        field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
        reachable, states = _reachable_edges(footprint, field0, origins, ctx["limits"])
        corridor = []
        for name in ("U1", "U2"):
            corridor.extend(ctx["topology"]["corridors"][name]["edges"])
        eligible = [e for e in corridor if e in reachable]
        if len(eligible) < 2:
            eligible = sorted(reachable)
        n_hit_grid = [2, 4] if smoke else [8, 12, 16, 20, 24, 30, 36]
        road_candidates = []
        for cand_road in eligible:
            t_lo, t_hi = _occupancy(states, cand_road)
            used = set()
            hit_pool = [_unique_event(rng, cand_road, t_lo, t_hi, used, hit=True) for _ in range(n_rev)]
            miss_pool = [_unique_event(rng, cand_road, t_lo, t_hi, used, hit=False) for _ in range(n_rev)]
            high_events = list(hit_pool)
            high_probe = probe_effective(
                {"origins": origins, "events": high_events, "sites": SITES}, ctx)
            low_options = []
            for n_hit in n_hit_grid:
                n_hit = min(n_hit, n_rev)
                low_events = list(miss_pool[: n_rev - n_hit] + hit_pool[:n_hit])
                rng.shuffle(low_events)
                low_probe = probe_effective(
                    {"origins": origins, "events": low_events, "sites": SITES}, ctx)
                low_options.append({
                    "n_hit": n_hit, "low": low_probe, "low_events": low_events,
                })
            road_candidates.append({
                "road": cand_road,
                "occupancy": [t_lo, t_hi],
                "high": high_probe,
                "high_events": high_events,
                "low_options": low_options,
            })

        def score_low(item):
            e = item["low"]["effective"]
            lo, hi = LOW_TARGET if not smoke else (1, 6)
            if lo <= e <= hi:
                return (0, abs(e - ((lo + hi) / 2)))
            return (1, min(abs(e - lo), abs(e - hi)), abs(e - lo))

        def score_road(item):
            high_e = item["high"]["effective"]
            lo_h, hi_h = HIGH_TARGET if not smoke else (6, 12)
            best_low = sorted(item["low_options"], key=score_low)[0]
            low_e = best_low["low"]["effective"]
            high_ok = lo_h <= high_e <= hi_h
            low_ok = (LOW_TARGET[0] if not smoke else 1) <= low_e <= (LOW_TARGET[1] if not smoke else 6)
            unused_penalty = 0 if len(roads_used) >= 4 or item["road"] not in roads_used else 1
            identity_penalty = 1 if (tuple(origins), item["road"]) in used_blocks else 0
            return (
                identity_penalty,
                0 if high_ok and low_ok else 1,
                unused_penalty,
                0 if high_ok else min(abs(high_e - lo_h), abs(high_e - hi_h)),
                0 if low_ok else min(abs(low_e - (LOW_TARGET[0] if not smoke else 1)),
                                     abs(low_e - (LOW_TARGET[1] if not smoke else 6))),
                -(high_e - low_e),
            )

        chosen_road = sorted(road_candidates, key=score_road)[0]
        road = chosen_road["road"]
        identity = (tuple(origins), road)
        used_blocks.add(identity)
        roads_used.add(road)
        chosen_low = sorted(chosen_road["low_options"], key=score_low)[0]
        chosen_high = {"high": chosen_road["high"], "high_events": chosen_road["high_events"]}
        candidates = road_candidates
        t_lo, t_hi = chosen_road["occupancy"]
        mixed_events = []
        local_cycle = chosen_high["high_events"]
        for r in range(n_rev):
            mod = r % 4
            if mod == 0:
                mixed_events.append(local_cycle[r % len(local_cycle)])
            elif mod == 2:
                mixed_events.append({"kind": "rush"})
            else:
                mixed_events.append(None)
        block_id = f"{'smoke' if smoke else 'val2'}-b{b:02d}"
        ledger.append({
            "block_id": block_id,
            "origins": origins,
            "road": road,
            "eligible_roads": eligible,
            "occupancy": [t_lo, t_hi],
            "candidates": [
                {
                    "road": c["road"],
                    "high_effective": c["high"]["effective"],
                    "high_unique": c["high"]["unique_keys"],
                    "low_options": [
                        {"n_hit": opt["n_hit"], "effective": opt["low"]["effective"],
                         "unique_keys": opt["low"]["unique_keys"]}
                        for opt in c["low_options"]
                    ],
                }
                for c in candidates
            ],
            "selected_low_n_hit": chosen_low["n_hit"],
            "selected_high_n_hit": n_rev,
            "selected_low_effective": chosen_low["low"]["effective"],
            "selected_high_effective": chosen_high["high"]["effective"],
            "targets": {"low": list(LOW_TARGET), "high": list(HIGH_TARGET)},
            "selection_rule": "timing-blind graph-difference probe; closest achieved contrast to the predeclared bands",
        })
        for family, events, probe in (
            ("local_low", chosen_low["low_events"], chosen_low["low"]),
            ("local_high", chosen_high["high_events"], chosen_high["high"]),
            ("mixed", mixed_events, None),
        ):
            traces.append({
                "trace_id": f"{block_id}-{family}",
                "block_id": block_id,
                "role": "primary" if family != "mixed" else "mixed",
                "family": family,
                "seed": seed0 + 7919 * (b + 1),
                "origins": origins,
                "road": road,
                "sites": SITES,
                "revisions": n_rev,
                "events": events,
                "probe_effective": None if probe is None else probe["effective"],
                "unique_keys": len({json.dumps(e, sort_keys=True, default=str) for e in events}),
            })
    return {
        "n_blocks": n_blocks,
        "roads": sorted(roads_used),
        "placement": placement,
        "traces": traces,
        "ledger": ledger,
        "smoke": smoke,
    }


def _methods_for_trace(trace):
    return list(METHODS)


def _revisions(trace):
    return int(trace.get("revisions") or len(trace.get("events") or []))


def freeze_study(*, n_blocks: int | None = None, reduced: bool = False) -> dict:
    if (CFG_DIR / "manifest.json").exists():
        raise RuntimeError("validation_v2 is already frozen; refuse to overwrite")
    design = design_traces(smoke=False, n_blocks=n_blocks)
    mixed_probe = []
    ctx = build_context()
    for trace in design["traces"]:
        if trace["family"] == "mixed":
            mixed_probe.append({"trace_id": trace["trace_id"], **probe_effective(trace, ctx)})
    protocol = {
        "id": "flagship-validation-v2",
        "status": "frozen",
        "study": "matched_after_validation_v1_review",
        "does_not_relabel_v1": True,
        "seed_namespace": SEED_NAMESPACE,
        "budget_s": BUDGET,
        "step_s": STEP,
        "k": K,
        "origins": ORIGINS_N,
        "sites_primary": SITES,
        "revisions": REVISIONS,
        "timing_repeats": REPEATS,
        "methods": METHODS,
        "cache_source_entries": CACHE_ENTRIES,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "wall_budget_s": 6 * 3600,
        "n_blocks": design["n_blocks"],
        "roads": design["roads"],
        "primary_mixed_endpoint": "median_over_blocks(median_cached_demand / median_cached_topk)",
        "mechanism_endpoint": "within_block_change_in_log(rebuild/uncached_topk) from low to high",
        "low_target_effective": list(LOW_TARGET),
        "high_target_effective": list(HIGH_TARGET),
        "reduced": reduced or design["n_blocks"] < N_BLOCKS,
        "line_endings": "LF",
        "hypotheses": [
            "High-change local revisions favor uncached top-k repair over rebuild more than low-change revisions in the same block.",
            "Direct exact answer reuse can reduce mixed recurring-scenario cost for both demand and repair.",
            "Cached repair is not assumed to beat equally cached demand.",
        ],
        "failure_rules": [
            "stop_on_threshold_mismatch",
            "retain_timeouts_and_failures",
            "no_post_timing_trace_replacement",
        ],
    }
    proto_sha = write_lf_json(CFG_DIR / "protocol.json", protocol)
    traces_sha = write_lf_json(CFG_DIR / "traces.json", {
        "traces": design["traces"],
        "roads": design["roads"],
        "n_blocks": design["n_blocks"],
        "placement": design["placement"],
    })
    write_lf_json(CFG_DIR / "candidate_ledger.json", {"ledger": design["ledger"], "mixed_probe": mixed_probe})
    jobs = []
    for trace in design["traces"]:
        for rep in range(REPEATS):
            rng = random.Random(trace["seed"] + 19 * rep)
            order = list(METHODS)
            rng.shuffle(order)
            for method in order:
                jobs.append({
                    "job_id": f"{trace['trace_id']}__{method}__r{rep}",
                    "method": method,
                    "trace_id": trace["trace_id"],
                    "timing_repeat": rep,
                })
    analysis_sha = sha256_file(ROOT / "src/dart_ev/flagship/validation_v2.py")
    manifest = {
        "protocol_sha256": proto_sha,
        "traces_sha256": traces_sha,
        "n_jobs": len(jobs),
        "jobs": jobs,
        "source": _source_fingerprint(),
        "analysis_script_sha256": analysis_sha,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "line_endings": "LF",
    }
    write_lf_json(CFG_DIR / "manifest.json", manifest)
    write_lf_json(OUT_ROOT / "freeze_record.json", {
        "manifest": manifest,
        "n_traces": len(design["traces"]),
        "roads": design["roads"],
    })
    return {"protocol": protocol, "design": design, "jobs": jobs, "manifest": manifest}


def _load_frozen():
    protocol = json.loads((CFG_DIR / "protocol.json").read_text(encoding="utf-8"))
    design = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    manifest = json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8"))
    traces = {t["trace_id"]: t for t in design["traces"]}
    jobs = []
    for item in manifest["jobs"]:
        jobs.append({
            "job_id": item["job_id"],
            "method": item["method"],
            "trace": traces[item["trace_id"]],
            "timing_repeat": item["timing_repeat"],
            "measure_memory": item["timing_repeat"] == 0,
            "cache_entries": CACHE_ENTRIES,
        })
    return protocol, design, manifest, jobs


def analyze_rows(rows, *, jobs, traces):
    verify = verify_campaign_rows(
        rows, jobs=jobs, traces=traces,
        methods_for_trace=_methods_for_trace, expected_revisions=_revisions,
    )
    ok = [r for r in rows if r.get("status") == "ok"]
    life = defaultdict(list)
    prefixes = defaultdict(lambda: defaultdict(list))
    for row in ok:
        life[(row["trace_id"], row["method"])].append(row["lifecycle_ms"])
        for pref in row.get("prefixes") or []:
            prefixes[(row["trace_id"], row["method"])][pref["prefix"]].append(pref["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    blocks = sorted({t["block_id"] for t in traces})
    block_rows = []
    for block in blocks:
        members = [t for t in traces if t["block_id"] == block]
        by_fam = {t["family"]: t for t in members}
        rec = {"block_id": block, "road": members[0]["road"], "complete": True}
        for family in ("local_low", "local_high", "mixed"):
            trace = by_fam.get(family)
            if trace is None:
                rec["complete"] = False
                continue
            tid = trace["trace_id"]
            if any((tid, m) not in life_med for m in METHODS):
                rec["complete"] = False
                continue
            times = {m: life_med[(tid, m)] for m in METHODS}
            rec[family] = {
                "trace_id": tid,
                "times_ms": times,
                "rebuild_over_topk": times["index-rebuild"] / times["index-topk"],
                "cached_demand_over_cached_topk": times["cached-demand"] / times["cached-topk"],
                "cached_topk_over_uncached_topk": times["cached-topk"] / times["index-topk"],
                "cached_demand_over_uncached_topk": times["cached-demand"] / times["index-topk"],
                "probe_effective": trace.get("probe_effective"),
            }
            sample = next(r for r in ok if r["trace_id"] == tid and r["method"] == "index-topk")
            rec[family]["effective"] = (len(sample["phase_digests"]) - 1) - int(sample["work"]["noops"])
            rec[family]["answer_changes"] = sum(
                1 for a, b in zip(sample["phase_digests"], sample["phase_digests"][1:]) if a != b)
        if rec.get("local_low") and rec.get("local_high"):
            rec["log_ratio_change"] = math.log(rec["local_high"]["rebuild_over_topk"]) - math.log(rec["local_low"]["rebuild_over_topk"])
        block_rows.append(rec)

    complete = [b for b in block_rows if b.get("complete") and b.get("mixed") and b.get("local_low") and b.get("local_high")]
    mixed_ratios = [b["mixed"]["cached_demand_over_cached_topk"] for b in complete]
    mixed_vs_repair = [b["mixed"]["cached_topk_over_uncached_topk"] for b in complete]
    log_changes = [b["log_ratio_change"] for b in complete if "log_ratio_change" in b]

    def wins(values):
        return {
            "n": len(values),
            "wins": sum(1 for x in values if x > 1),
            "losses": sum(1 for x in values if x < 1),
            "ties": sum(1 for x in values if x == 1),
            "median": statistics.median(values) if values else None,
            "range": [min(values), max(values)] if values else None,
        }

    loo_block = []
    for i, block in enumerate(complete):
        rest = [b["mixed"]["cached_demand_over_cached_topk"] for j, b in enumerate(complete) if j != i]
        loo_block.append({"left_out": block["block_id"], "median": statistics.median(rest) if rest else None})
    roads = sorted({b["road"] for b in complete})
    loo_road = []
    for road in roads:
        rest = [b["mixed"]["cached_demand_over_cached_topk"] for b in complete if b["road"] != road]
        loo_road.append({"left_out_road": road, "median": statistics.median(rest) if rest else None, "n": len(rest)})

    prefix_stats = []
    for family in ("local_low", "local_high", "mixed"):
        family_traces = [t["trace_id"] for t in traces if t["family"] == family]
        for pref in (1, 5, 10, 25, 50, 100):
            ratios = []
            for tid in family_traces:
                series = {}
                ok_pref = True
                for method in ("cached-demand", "cached-topk", "index-topk"):
                    vals = prefixes[(tid, method)].get(pref)
                    if not vals:
                        ok_pref = False
                        break
                    series[method] = statistics.median(vals)
                if ok_pref and series["cached-topk"] > 0:
                    ratios.append(series["cached-demand"] / series["cached-topk"])
            prefix_stats.append({
                "family": family, "prefix": pref,
                "median_cached_demand_over_cached_topk": statistics.median(ratios) if ratios else None,
                "n": len(ratios),
                "range": [min(ratios), max(ratios)] if ratios else None,
            })

    return {
        "status": "OK" if verify["status"] == "VERIFIED" else "FAIL_CLOSED",
        "verify": verify,
        "n_rows": len(rows),
        "n_ok": len(ok),
        "blocks": block_rows,
        "primary_mixed_cached_demand_over_cached_topk": wins(mixed_ratios),
        "mixed_cached_topk_over_uncached_topk": wins(mixed_vs_repair),
        "mechanism_log_ratio_change": {
            "n": len(log_changes),
            "median": statistics.median(log_changes) if log_changes else None,
            "range": [min(log_changes), max(log_changes)] if log_changes else None,
            "values": log_changes,
        },
        "leave_one_block_out": loo_block,
        "leave_one_road_out": loo_road,
        "prefixes": prefix_stats,
        "life_medians": {f"{tid}|{method}": value for (tid, method), value in life_med.items()},
    }


def run_study(*, resume: bool = False, run_id: str | None = None, wall_budget_s: float = 6 * 3600):
    protocol, design, manifest, jobs = _load_frozen()
    if sha256_file(CFG_DIR / "protocol.json") != manifest["protocol_sha256"]:
        raise RuntimeError("protocol hash mismatch")
    if sha256_file(CFG_DIR / "traces.json") != manifest["traces_sha256"]:
        raise RuntimeError("traces hash mismatch")
    source_now = _source_fingerprint()
    run_id = run_id or "run_validation_v2"
    out = OUT_ROOT / run_id
    out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "rows.jsonl"
    done = set()
    rows = []
    if resume and rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows.append(row)
                if row.get("status") == "ok":
                    done.add((row["trace_id"], row["method"], row["timing_repeat"]))
    prov_path = out / "provenance.json"
    if resume and prov_path.exists() and rows_path.exists():
        prior = json.loads(prov_path.read_text(encoding="utf-8"))
        if prior.get("source", {}).get("implementation_content_hash") != source_now["implementation_content_hash"]:
            raise RuntimeError("implementation hash changed; start a new run ID")
    write_lf_json(prov_path, {
        "run_id": run_id,
        "source": source_now,
        "environment": {
            "os": platform.platform(),
            "python": sys.version,
            "processor": platform.processor(),
            "machine": platform.machine(),
            "command": " ".join(sys.argv),
        },
        "protocol_sha256": manifest["protocol_sha256"],
        "traces_sha256": manifest["traces_sha256"],
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "resume": resume,
        "cache_policy": "direct_reconciliation_on_miss",
    })
    t0 = perf_counter_ns()
    fail_closed = False
    for i, job in enumerate(jobs):
        key = (job["trace"]["trace_id"], job["method"], job["timing_repeat"])
        if key in done:
            continue
        if (perf_counter_ns() - t0) / 1e9 > wall_budget_s:
            print("WALL BUDGET", flush=True)
            fail_closed = True
            break
        print(f"[{i+1}/{len(jobs)}] {job['job_id']}", flush=True)
        try:
            row = spawn_method_job(job)
        except subprocess.TimeoutExpired:
            row = {"status": "timeout", "method": job["method"], "trace_id": job["trace"]["trace_id"],
                   "timing_repeat": job["timing_repeat"]}
        rows.append(row)
        with rows_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(row) + "\n")
        if row.get("status") not in {"ok", "resource_limit", "timeout"}:
            print(" FAIL", row.get("status"), str(row.get("stderr", ""))[:300], flush=True)
            fail_closed = True
            break
        if row.get("status") == "ok":
            peers = [r for r in rows if r.get("status") == "ok" and r.get("trace_id") == row["trace_id"]
                     and r.get("timing_repeat") == row["timing_repeat"]]
            ref = next((r for r in peers if r["method"] == "index-rebuild"), peers[0])
            if row["phase_digests"] != ref["phase_digests"] or row["thresholds_final"] != ref["thresholds_final"]:
                print(" FAIL threshold mismatch", row["trace_id"], row["method"], flush=True)
                fail_closed = True
                break
    summary = analyze_rows(rows, jobs=manifest["jobs"], traces=design["traces"])
    summary["fail_closed"] = fail_closed or summary["status"] != "OK"
    summary["run_id"] = run_id
    write_lf_json(out / "summary.json", summary)
    return summary


def smoke():
    design = design_traces(smoke=True)
    results = []
    for trace in design["traces"][:3]:
        for method in METHODS:
            job = {"method": method, "trace": trace, "timing_repeat": 0,
                   "measure_memory": False, "cache_entries": CACHE_ENTRIES}
            print("SMOKE", trace["trace_id"], method, flush=True)
            row = spawn_method_job(job)
            results.append(row)
            print(" ", row.get("status"), row.get("lifecycle_ms"), flush=True)
    by_trace = defaultdict(list)
    for row in results:
        by_trace[row.get("trace_id")].append(row)
    agree = True
    for tid, grp in by_trace.items():
        finals = [r.get("thresholds_final") for r in grp if r.get("status") == "ok"]
        if len(finals) != len(METHODS) or any(f != finals[0] for f in finals):
            agree = False
    payload = {"agree": agree, "rows": results, "ledger": design["ledger"]}
    write_lf_json(OUT_ROOT / "smoke" / "summary.json", payload)
    return payload


def development_mixed_check():
    """Untimed development check on the four v1 mixed schedules. Not production timing."""
    design = json.loads((ROOT / "configs/flagship/validation_v1/traces.json").read_text(encoding="utf-8"))
    mixed = [t for t in design["traces"] if t["family"] == "mixed_local_broad"]
    ctx = build_context()
    rows = []
    for trace in mixed:
        origins = list(trace["origins"])
        base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        footprint = OnlineFootprint(topo)
        field0, fields = fields_for_trace(trace, topo, ctx)
        static = static_model_fingerprint(topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])

        def key_of(field):
            return complete_scenario_digest(static_digest=static, field=field, origins=origins, budget=BUDGET, step=STEP, k=K)

        # Direct demand
        maint = OnlineGraphMaintainer(footprint, field0, origins, BUDGET, STEP, ctx["limits"])
        cache = SourceLRU(32)
        demand = DemandDrivenBackward(maint.graph, K)
        answers = {o: _pad([lab.need_wh for lab in demand.labels(s)], K) for o, s in maint.sources.items()}
        cache.store(key_of(field0), answers)
        batch_hits = batch_misses = 1
        batch_misses = 1
        batch_hits = 0
        direct_updates = 0
        broad = 0
        skipped = 0
        direct_final = answers
        keys = [key_of(field0)]
        for field in fields:
            key = key_of(field)
            keys.append(key)
            cached = cache.peek_all(key, origins)
            if cached is not None:
                batch_hits += 1
                direct_final = cached
                continue
            batch_misses += 1
            st = maint.update(field, traffic="historical")
            direct_updates += 1
            if st.get("mode") == "scan":
                broad += 1
            demand = DemandDrivenBackward(maint.graph, K)
            direct_final = {o: _pad([lab.need_wh for lab in demand.labels(s)], K) for o, s in maint.sources.items()}
            cache.store(key, direct_final)
            skipped += 0
        # Queued demand reference
        maint_q = OnlineGraphMaintainer(footprint, field0, origins, BUDGET, STEP, ctx["limits"])
        cache_q = SourceLRU(32)
        demand_q = DemandDrivenBackward(maint_q.graph, K)
        answers_q = {o: _pad([lab.need_wh for lab in demand_q.labels(s)], K) for o, s in maint_q.sources.items()}
        cache_q.store(key_of(field0), answers_q)
        pending = []
        queued_final = answers_q
        q_hits = q_misses = 0
        q_updates = 0
        current = field0
        for field in fields:
            pending.append(field)
            key = key_of(field)
            cached = cache_q.peek_all(key, origins)
            if cached is not None:
                q_hits += 1
                queued_final = cached
                continue
            q_misses += 1
            for fld in pending:
                maint_q.update(fld, traffic="historical")
                q_updates += 1
            pending.clear()
            demand_q = DemandDrivenBackward(maint_q.graph, K)
            queued_final = {o: _pad([lab.need_wh for lab in demand_q.labels(s)], K) for o, s in maint_q.sources.items()}
            cache_q.store(key, queued_final)
        rows.append({
            "trace_id": trace["trace_id"],
            "direct_batch_hits_including_cold_store": batch_hits,
            "direct_source_hits": cache.hits,
            "direct_source_misses": cache.misses,
            "direct_updates": direct_updates,
            "direct_broad_scans": broad,
            "queued_source_hits": cache_q.hits,
            "queued_source_misses": cache_q.misses,
            "queued_updates": q_updates,
            "outputs_agree": direct_final == queued_final,
            "v1_expected_source_hits": 296,
            "v1_expected_source_misses": 108,
        })
    payload = {"status": "OK" if all(r["outputs_agree"] for r in rows) else "FAIL", "rows": rows,
               "note": "Development check only. Not mixed with production timings."}
    write_lf_json(OUT_ROOT / "development_mixed_check.json", payload)
    return payload


def cache_capacity_replay(run_dir: Path | None = None):
    design = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    # Fixed cycle whose working set straddles 8/32/128/256 source entries.
    # 4 origins => capacities correspond to 2, 8, 32, 64 complete snapshots.
    mixed = [t for t in design["traces"] if t["family"] == "mixed"]
    ctx = build_context()
    rows = []
    for trace in mixed:
        origins = list(trace["origins"])
        base, _ = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
        topo = topology_with_origins(base, origins)
        field0, fields = fields_for_trace(trace, topo, ctx)
        static = static_model_fingerprint(topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
        keys = [complete_scenario_digest(static_digest=static, field=field0, origins=origins, budget=BUDGET, step=STEP, k=K)]
        for field in fields:
            keys.append(complete_scenario_digest(static_digest=static, field=field, origins=origins, budget=BUDGET, step=STEP, k=K))
        unique = len(set(keys))
        for cap in (8, 32, 128, 256):
            sim = simulate_source_lru(keys, origins, cap)
            sim.update({"trace_id": trace["trace_id"], "unique_keys": unique, "n_requests": len(keys)})
            rows.append(sim)
    informative = len({(r["capacity"], r["batch_hits"]) for r in rows}) > 1
    payload = {
        "status": "OK",
        "simulated": True,
        "timed": False,
        "informative": informative,
        "rows": rows,
        "note": "Hit rates are simulated from exact request keys, not timed.",
    }
    write_lf_json(OUT_ROOT / "cache_capacity_replay.json", payload)
    return payload


def worker_main():
    job = json.loads(sys.stdin.read())
    row = run_one_method(job)
    sys.stdout.write(json.dumps(row))


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker_main()
    else:
        print(json.dumps({"module": "validation_v2"}, indent=2))
