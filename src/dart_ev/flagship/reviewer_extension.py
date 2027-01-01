"""Reviewer-extension campaign: query volume, independent disruptions, mechanism.

The core algorithm is unchanged. Previous result directories are read only.
Scenarios are frozen before any timed comparison.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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
from dart_ev.flagship.fresh_graph import compare_representations, expand_fresh, reachable_representation
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import sha256_file, sha256_lf_normalized, write_lf_json
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.index import Index
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex, graph_signature
from dart_ev.realism.package2_campaign import _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "reviewer_extension"
OUT_ROOT = ROOT / "results" / "flagship" / "reviewer_extension"

STUDY = "flagship-reviewer-extension"
SEED0 = 2026122911
SMOKE_SEED = 2026122999
N_BLOCKS = 8
N_ORIGINS = 32
REVISIONS = 30
REPEATS = 3
K = 2
BUDGET = 300
STEP = 5
SITES = 3
ISSUE = 900
METHODS = ("index-topk", "index-rebuild", "demand-maintained", "selective-demand")
ORIGIN_VOLUMES = (1, 4, 16, 32)
COMPLEMENT_BLOCKS = ("rx-b00", "rx-b01", "rx-b02", "rx-b03")
COMPLEMENT_QUERIES = (1, 4, 32)
FORWARD_BLOCKS = ("rx-b00", "rx-b01")
FORWARD_QUERIES = (1, 4)
WORKER_TIMEOUT_S = 600
WALL_BUDGET_S = 8 * 3600

# Frozen 30-revision template. Parameters are filled from the block seed.
# None = restore the undisturbed normal forecast. "rush" = broad condition change.
TEMPLATE = (
    ("single", "local", 2.5, 60, 930),
    ("reopen",),
    ("single", "arterial", 1.0, 90, 940),
    ("single", "collector", 1.5, 40, 950),
    ("reopen",),
    ("multi", ("local", "arterial"), 1.2, 70, 960),
    ("multi", ("arterial", "collector"), 1.8, 50, 970),
    ("reopen",),
    ("single", "local", 1.0, 10, 1185),
    ("single", "arterial", 1.0, 180, 910),
    ("reopen",),
    ("rush",),
    ("reopen",),
    ("rush",),
    ("reopen",),
    ("single", "opposite", 1.2, 80, 980),
    ("reopen",),
    ("single", "opposite", 2.0, 45, 990),
    ("reopen",),
    ("multi", ("local", "collector", "arterial"), 1.4, 55, 1000),
    ("reopen",),
    ("single", "local", 1.0, 45, 1010),
    ("single", "collector", 3.5, 35, 1020),
    ("reopen",),
    ("single", "arterial", 1.5, 30, 1160),
    ("reopen",),
    ("multi", ("local", "opposite"), 2.2, 25, 1030),
    ("reopen",),
    ("rush",),
    ("reopen",),
)

CLASS_OF = {3: "local", 10: "collector", 11: "collector", 12: "arterial", 13: "arterial"}


def _ms(start):
    return (perf_counter_ns() - start) / 1e6


def _pad(values, k):
    out = list(values)
    while len(out) < k:
        out.append(None)
    return out[:k]


def _midpoint(road):
    geom = road[2]
    return geom[len(geom) // 2]


def design_traces(*, smoke=False):
    """Select origins and disruptions from seeds and road attributes only."""
    ctx = build_context()
    roads = ctx["topology"]["roads"]
    pool = list(ctx["samples"][64])
    n_blocks = 1 if smoke else N_BLOCKS
    n_rev = 6 if smoke else REVISIONS
    seed0 = SMOKE_SEED if smoke else SEED0
    xs = [_midpoint(v)[0] for v in roads.values()]
    x_cut = statistics.median(xs)
    by_class = defaultdict(list)
    for edge, road in roads.items():
        by_class[CLASS_OF.get(road[3], "local")].append(edge)
    for key in by_class:
        by_class[key].sort()
    traces = []
    ledger = []
    for b in range(n_blocks):
        seed = seed0 + 104729 * (b + 1)
        rng = random.Random(seed)
        origins = rng.sample(pool, N_ORIGINS)
        chosen = {}
        for role in ("local", "collector", "arterial"):
            chosen[role] = rng.choice(by_class[role])
        west = [e for e in sorted(roads) if _midpoint(roads[e])[0] < x_cut]
        east = [e for e in sorted(roads) if _midpoint(roads[e])[0] >= x_cut]
        # Opposite half from the arterial midpoint, so the block covers both halves.
        arterial_x = _midpoint(roads[chosen["arterial"]])[0]
        opposite_pool = west if arterial_x >= x_cut else east
        chosen["opposite"] = rng.choice(opposite_pool)
        events = []
        for step in TEMPLATE[:n_rev]:
            kind = step[0]
            if kind == "reopen":
                events.append(None)
            elif kind == "rush":
                events.append({"kind": "rush"})
            else:
                roles = step[1] if kind == "multi" else (step[1],)
                speed, duration, on = step[2], step[3], step[4]
                # Small seed jitter keeps windows distinct without using outcomes.
                on = int(on + rng.randint(0, 4))
                events.append({
                    "kind": "local",
                    "edges": [chosen[r] for r in roles],
                    "on": on,
                    "off": on + int(duration),
                    "speed": float(speed),
                    "roles": list(roles),
                })
        block_id = f"{'smoke' if smoke else 'rx'}-b{b:02d}"
        ledger.append({
            "block_id": block_id,
            "seed": seed,
            "origins_ordered": origins,
            "roads": {
                role: {
                    "edge": edge,
                    "class": roads[edge][3],
                    "length_m": roads[edge][0],
                    "mid_x": _midpoint(roads[edge])[0],
                    "mid_y": _midpoint(roads[edge])[1],
                }
                for role, edge in chosen.items()
            },
            "selection_rule": (
                "Origins sampled from the frozen 64-edge pool. Roads drawn by class "
                "and by the half-plane opposite the arterial midpoint. No graph-effect, "
                "label, answer, or timing probe."
            ),
        })
        traces.append({
            "trace_id": f"{block_id}-independent",
            "block_id": block_id,
            "seed": seed,
            "origins_ordered": origins,
            "sites": SITES,
            "revisions": n_rev,
            "events": events,
            "family": "independent",
        })
    return {"traces": traces, "ledger": ledger, "smoke": smoke, "x_cut": x_cut}


def fields_for_trace(trace, topo, ctx):
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
    fields = []
    for spec in trace["events"]:
        if spec is None:
            fields.append(field0)
        elif spec.get("kind") == "rush":
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", ISSUE))
        else:
            event = {"edges": list(spec["edges"]), "on": spec["on"], "off": spec["off"], "speed": spec["speed"]}
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE, (), event))
    return field0, fields


def freeze_study():
    if (CFG_DIR / "manifest.json").exists():
        raise RuntimeError("reviewer_extension is already frozen")
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    design = design_traces(smoke=False)
    protocol = {
        "study": STUDY,
        "status": "frozen-before-timing",
        "k": K,
        "budget_s": BUDGET,
        "step_s": STEP,
        "sites": SITES,
        "origin_volumes": list(ORIGIN_VOLUMES),
        "nested_origins": "prefix of the block's ordered 32-origin list",
        "blocks": N_BLOCKS,
        "revisions": REVISIONS,
        "repeats": REPEATS,
        "methods": list(METHODS),
        "snapshot_cache": False,
        "complement_blocks": list(COMPLEMENT_BLOCKS),
        "complement_materialized_origins": 32,
        "complement_queries": list(COMPLEMENT_QUERIES),
        "forward_blocks": list(FORWARD_BLOCKS),
        "forward_queries": list(FORWARD_QUERIES),
        "forward_method": "raw-sample forward propagation with shared integer binary search",
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "experimental_unit": "scenario block",
        "no_replacement": True,
        "selection_forbidden": [
            "speedup", "recomputed labels", "repair footprint",
            "changed answers", "whether a scenario favors the index",
        ],
    }
    write_lf_json(CFG_DIR / "protocol.json", protocol)
    write_lf_json(CFG_DIR / "traces.json", design)
    manifest = {
        "study": STUDY,
        "frozen_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "protocol_sha256": sha256_file(CFG_DIR / "protocol.json"),
        "traces_sha256": sha256_file(CFG_DIR / "traces.json"),
        "runner_sha256": sha256_file(Path(__file__)),
    }
    write_lf_json(CFG_DIR / "manifest.json", manifest)
    return manifest


def _load_frozen():
    manifest = json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8"))
    if sha256_lf_normalized(CFG_DIR / "protocol.json") != manifest["protocol_sha256"]:
        raise RuntimeError("protocol hash mismatch")
    if sha256_lf_normalized(CFG_DIR / "traces.json") != manifest["traces_sha256"]:
        raise RuntimeError("traces hash mismatch")
    design = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))
    return manifest, design


def _reachable_count(graph, sources):
    start = set(sources.values()) if isinstance(sources, dict) else set(sources)
    seen = set(start)
    stack = list(start)
    while stack:
        state = stack.pop()
        for movement in graph.outgoing[state].values():
            target = movement.arc.target
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return len(seen)


def _forward_ranks(graph, source, k, cache):
    reserve = int(graph.grid.reserve_wh)
    capacity = int(graph.grid.capacity_wh)
    ranks = []
    for rank in range(1, k + 1):
        if len(cache.sites_at(source, capacity)) < rank:
            ranks.append(None)
            continue
        lo, hi = reserve, capacity
        while lo < hi:
            mid = (lo + hi) // 2
            if len(cache.sites_at(source, mid)) >= rank:
                hi = mid
            else:
                lo = mid + 1
        ranks.append(lo)
    return ranks


def run_one(job):
    method = job["method"]
    trace = job["trace"]
    queried = list(job["queried_origins"])
    materialized = list(job["materialized_origins"])
    ctx = build_context()
    base, placement = _site_topology(ctx, SITES, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, materialized)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = dict(ctx["limits"])
    limits["worker_s"] = WORKER_TIMEOUT_S

    enclosing0 = perf_counter_ns()
    cold0 = perf_counter_ns()
    try:
        if method in {"index-topk", "index-rebuild"}:
            holder = OnlineIndex(footprint, field0, materialized, BUDGET, STEP, limits, k=K)
            graph_of = lambda: holder.index.graph
            sources = holder.sources
            selective = demand = None
        else:
            holder = OnlineGraphMaintainer(footprint, field0, materialized, BUDGET, STEP, limits, traffic="historical")
            graph_of = lambda: holder.graph
            sources = holder.sources
            selective = SelectiveDemandCache(holder.graph, K) if method == "selective-demand" else None
            demand = DemandDrivenBackward(holder.graph, K) if method == "demand-maintained" else None
            forward_cache = ProbeCache(holder.graph) if method == "forward-binary" else None
    except IndexLimit as err:
        return {
            "status": "resource_limit", "method": method, "job_id": job["job_id"],
            "states": err.states, "arcs": err.arcs,
        }

    query_sources = {o: sources[o] for o in queried}

    def query_live():
        nonlocal demand, forward_cache
        graph = graph_of()
        if method in {"index-topk", "index-rebuild"}:
            return {o: _pad([lab.need_wh for lab in holder.index.labels(s)], K) for o, s in query_sources.items()}
        if method == "selective-demand":
            selective.sync_from_graph()
            return {o: _pad([lab.need_wh for lab in selective.labels(s)], K) for o, s in query_sources.items()}
        if method == "forward-binary":
            if forward_cache is None or forward_cache.graph is not graph:
                forward_cache = ProbeCache(graph)
            return {o: _forward_ranks(graph, s, K, forward_cache) for o, s in query_sources.items()}
        if demand is None:
            demand = DemandDrivenBackward(graph, K)
        return {o: _pad([lab.need_wh for lab in demand.labels(s)], K) for o, s in query_sources.items()}

    cold_out = query_live()
    cold_ms = _ms(cold0)
    last = cold_out
    revisions = []
    update_ms = query_ms = 0.0
    prev_digest = digest_thresholds(cold_out)
    graph = graph_of()
    cold_states = len(graph.states)
    cold_arcs = len(graph.arcs)

    for i, field in enumerate(fields):
        t_upd = perf_counter_ns()
        if method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            st = holder.update(field, traffic="historical", rebuild=True)
        else:
            st = holder.update(field, traffic="historical")
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained" and effective:
                demand = DemandDrivenBackward(holder.graph, K)
            if method == "forward-binary" and effective:
                forward_cache = None
        upd = _ms(t_upd)
        update_ms += upd
        t_q = perf_counter_ns()
        graph = graph_of()
        changed = bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
        if method in {"demand-maintained", "forward-binary"} and last is not None and not changed:
            out = last
        else:
            out = query_live()
        qms = _ms(t_q)
        query_ms += qms
        digest = digest_thresholds(out)
        # Diagnostics after the clocks.
        reachable = _reachable_count(graph, sources)
        revisions.append({
            "revision": i + 1,
            "update_ms": round(upd, 3),
            "query_ms": round(qms, 3),
            "reconcile_ms": round(
                float(st.get("field_ms") or 0) + float(st.get("discovery_ms") or 0)
                + float(st.get("mapping_ms") or 0) + float(st.get("mutation_ms") or 0), 3),
            "label_ms": None if st.get("label_ms") is None else round(float(st.get("label_ms") or 0), 3),
            "states": int(st.get("states") or len(graph.states)),
            "arcs": int(st.get("arcs") or len(graph.arcs)),
            "reachable_states": reachable,
            "retained_unreachable": int(st.get("states") or len(graph.states)) - reachable,
            "added_states": int(st.get("added_states") or 0),
            "changed_arcs": int(st.get("changed_arcs") or 0),
            "changed_terminals": int(st.get("changed_terminals") or 0),
            "scanned_states": int(st.get("scanned_states") or 0),
            "recomputed": None if method not in {"index-topk", "index-rebuild"} else int(st.get("recomputed") or 0),
            "changed_signatures": None if method != "index-topk" else int(st.get("changed_signatures") or 0),
            "mode": st.get("mode"),
            "graph_noop": not changed,
            "answer_changed": digest != prev_digest,
            "digest": digest,
        })
        prev_digest = digest
        last = out

    life = cold_ms + update_ms + query_ms
    return {
        "status": "ok",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "method": method,
        "block_id": trace["block_id"],
        "trace_id": trace["trace_id"],
        "timing_repeat": job["timing_repeat"],
        "n_queried": len(queried),
        "n_materialized": len(materialized),
        "queried_origins": queried,
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "enclosing_ms": round(_ms(enclosing0), 3),
        "cold_states": cold_states,
        "cold_arcs": cold_arcs,
        "thresholds_cold": cold_out,
        "thresholds_final": last,
        "phase_digests": [digest_thresholds(cold_out)] + [r["digest"] for r in revisions],
        "revisions": revisions,
        "placement_seed": ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0],
        "placement": placement,
        "timer": "corrected_outer_perf_counter_ns",
        "units": "milliseconds",
        "snapshot_cache": False,
    }


def spawn(job, timeout_s=WORKER_TIMEOUT_S):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "dart_ev.flagship.reviewer_extension", "--worker"],
            input=json.dumps(job).encode("utf-8"),
            capture_output=True,
            timeout=timeout_s,
            cwd=str(ROOT),
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "job_id": job["job_id"], "method": job["method"], "worker_timeout_s": timeout_s}
    if proc.returncode != 0:
        return {
            "status": "worker_failed",
            "job_id": job["job_id"],
            "method": job["method"],
            "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:],
            "returncode": proc.returncode,
        }
    return json.loads(proc.stdout.decode("utf-8"))


def _job_id(panel, block, n_query, method, repeat):
    return f"{panel}__{block}__q{n_query}__{method}__r{repeat}"


def build_jobs(design, *, smoke=False):
    jobs = []
    traces = {t["block_id"]: t for t in design["traces"]}
    repeats = 1 if smoke else REPEATS
    volumes = (1, 4) if smoke else ORIGIN_VOLUMES
    for trace in design["traces"]:
        for n in volumes:
            queried = trace["origins_ordered"][:n]
            for repeat in range(repeats):
                order = list(METHODS)
                random.Random(trace["seed"] + 17 * n + repeat).shuffle(order)
                for method in order:
                    jobs.append({
                        "job_id": _job_id("primary", trace["block_id"], n, method, repeat),
                        "panel": "primary",
                        "method": method,
                        "trace": trace,
                        "queried_origins": queried,
                        "materialized_origins": queried,
                        "timing_repeat": repeat,
                    })
    if not smoke:
        for block in COMPLEMENT_BLOCKS:
            trace = traces[block]
            materialized = trace["origins_ordered"][:32]
            for n in COMPLEMENT_QUERIES:
                for repeat in range(REPEATS):
                    order = list(METHODS)
                    random.Random(trace["seed"] + 31 * n + repeat).shuffle(order)
                    for method in order:
                        jobs.append({
                            "job_id": _job_id("complement", block, n, method, repeat),
                            "panel": "complement",
                            "method": method,
                            "trace": trace,
                            "queried_origins": materialized[:n],
                            "materialized_origins": materialized,
                            "timing_repeat": repeat,
                        })
        for block in FORWARD_BLOCKS:
            trace = traces[block]
            for n in FORWARD_QUERIES:
                for repeat in range(REPEATS):
                    jobs.append({
                        "job_id": _job_id("forward", block, n, "forward-binary", repeat),
                        "panel": "forward",
                        "method": "forward-binary",
                        "trace": trace,
                        "queried_origins": trace["origins_ordered"][:n],
                        "materialized_origins": trace["origins_ordered"][:n],
                        "timing_repeat": repeat,
                    })
    else:
        trace = design["traces"][0]
        jobs.append({
            "job_id": _job_id("forward", trace["block_id"], 1, "forward-binary", 0),
            "panel": "forward",
            "method": "forward-binary",
            "trace": trace,
            "queried_origins": trace["origins_ordered"][:1],
            "materialized_origins": trace["origins_ordered"][:1],
            "timing_repeat": 0,
        })
        jobs.append({
            "job_id": _job_id("complement", trace["block_id"], 1, "index-topk", 0),
            "panel": "complement",
            "method": "index-topk",
            "trace": {**trace, "events": trace["events"][:4], "revisions": 4},
            "queried_origins": trace["origins_ordered"][:1],
            "materialized_origins": trace["origins_ordered"][:32],
            "timing_repeat": 0,
        })
    return jobs


def _write_row(out, row):
    jobs_dir = out / "jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    path = jobs_dir / f"{row['job_id']}.json"
    path.write_text(json.dumps(row), encoding="utf-8")


def run_campaign(*, smoke=False, run_id=None):
    if smoke:
        design = design_traces(smoke=True)
        out = OUT_ROOT / (run_id or "run_smoke")
    else:
        _, design = _load_frozen()
        out = OUT_ROOT / (run_id or "run_production")
    out.mkdir(parents=True, exist_ok=True)
    jobs = build_jobs(design, smoke=smoke)
    rows = []
    started = perf_counter_ns()
    fail = False
    for i, job in enumerate(jobs, 1):
        existing = out / "jobs" / f"{job['job_id']}.json"
        if existing.exists():
            row = json.loads(existing.read_text(encoding="utf-8"))
        else:
            print(f"[{i}/{len(jobs)}] {job['job_id']}", flush=True)
            row = spawn(job)
            row.setdefault("job_id", job["job_id"])
            _write_row(out, row)
        rows.append(row)
        if row.get("status") != "ok":
            print("  FAIL", row.get("status"), str(row.get("stderr", ""))[:400], flush=True)
            if row.get("status") in {"worker_failed"}:
                fail = True
                break
        elif (perf_counter_ns() - started) / 1e9 > WALL_BUDGET_S:
            fail = True
            print("wall budget exceeded", flush=True)
            break
    # Pairwise threshold agreement within each matched cell and repeat.
    mismatches = []
    groups = defaultdict(list)
    for row in rows:
        if row.get("status") == "ok":
            groups[(row["panel"], row["block_id"], row["n_queried"], row["timing_repeat"])].append(row)
    for key, grp in groups.items():
        ref = next((r for r in grp if r["method"] == "index-rebuild"), grp[0])
        for row in grp:
            if row["phase_digests"] != ref["phase_digests"]:
                mismatches.append({"cell": list(key), "method": row["method"], "ref": ref["method"]})
    summary = {
        "study": STUDY,
        "smoke": smoke,
        "n_jobs": len(jobs),
        "n_rows": len(rows),
        "n_ok": sum(1 for r in rows if r.get("status") == "ok"),
        "failures": [r for r in rows if r.get("status") != "ok"],
        "mismatches": mismatches,
        "fail_closed": fail or bool(mismatches),
        "elapsed_s": round((perf_counter_ns() - started) / 1e9, 1),
    }
    write_lf_json(out / "summary.json", summary)
    with (out / "rows.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            slim = {k: v for k, v in row.items() if k != "revisions"}
            fh.write(json.dumps(slim) + "\n")
    with (out / "revisions.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            if row.get("status") != "ok":
                continue
            for rev in row["revisions"]:
                fh.write(json.dumps({
                    "job_id": row["job_id"], "panel": row["panel"], "method": row["method"],
                    "block_id": row["block_id"], "n_queried": row["n_queried"],
                    "timing_repeat": row["timing_repeat"], **rev,
                }) + "\n")
    return summary


def verify_correctness(run_dir):
    """Untimed replay of predetermined phases against a fresh graph and oracles."""
    _, design = _load_frozen()
    traces = {t["block_id"]: t for t in design["traces"]}
    ctx = build_context()
    checks = []
    phases = (0, 10, 20, 30)
    for block in FORWARD_BLOCKS:
        trace = traces[block]
        for n in (1, 4):
            origins = trace["origins_ordered"][:n]
            base, _ = _site_topology(ctx, SITES, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
            topo = topology_with_origins(base, origins)
            footprint = OnlineFootprint(topo)
            field0, fields = fields_for_trace(trace, topo, ctx)
            holder = OnlineIndex(footprint, field0, origins, BUDGET, STEP, ctx["limits"], k=K)
            seq = [field0] + fields
            job_path = Path(run_dir) / "jobs" / f"{_job_id('primary', block, n, 'index-topk', 0)}.json"
            stored = json.loads(job_path.read_text(encoding="utf-8")) if job_path.exists() else None
            previous = None
            for phase in range(0, len(fields) + 1):
                if phase:
                    holder.update(fields[phase - 1], traffic="historical", rebuild=False)
                if phase not in phases:
                    built, fresh_rep = expand_fresh(footprint, seq[phase], origins, BUDGET, STEP, ctx["limits"])
                    previous = {
                        "states": set(map(tuple, fresh_rep["states"])),
                        "arcs": set(tuple(a) for a in fresh_rep["arcs"]),
                        "terminals": set(tuple(t) for t in fresh_rep["terminals"]),
                    }
                    continue
                field = seq[phase]
                built, fresh_rep = expand_fresh(footprint, field, origins, BUDGET, STEP, ctx["limits"])
                live_rep = reachable_representation(holder.index.graph, holder.sources)
                graph_mismatches = compare_representations(live_rep, fresh_rep)
                sig_ok = graph_signature(holder.index.graph) == graph_signature(built["graph"])
                fresh_states = set(map(tuple, fresh_rep["states"]))
                live_states = set(map(tuple, live_rep["states"]))
                fresh_arcs = set(tuple(a) if not isinstance(a, tuple) else a for a in fresh_rep["arcs"])
                live_arcs = set(tuple(a) if not isinstance(a, tuple) else a for a in live_rep["arcs"])
                fresh_terms = set(tuple(t) if not isinstance(t, tuple) else t for t in fresh_rep["terminals"])
                live_terms = set(tuple(t) if not isinstance(t, tuple) else t for t in live_rep["terminals"])
                if previous is None:
                    newly = fresh_states
                    deleted = set()
                    term_changed = fresh_terms
                else:
                    newly = fresh_states - previous["states"]
                    deleted = previous["arcs"] - fresh_arcs
                    term_changed = fresh_terms.symmetric_difference(previous["terminals"])
                delta = {
                    "newly_reachable_states": len(newly),
                    "deleted_arcs": len(deleted),
                    "changed_terminal_records": len(term_changed),
                    "newly_reachable_match": newly <= live_states,
                    "deleted_arcs_absent": deleted.isdisjoint(live_arcs),
                    "terminal_records_match": live_terms == fresh_terms,
                }
                previous = {"states": fresh_states, "arcs": fresh_arcs, "terminals": fresh_terms}
                allsite = Index(built["graph"], K, all_sites=True)
                cache = ProbeCache(built["graph"])
                phase_errors = []
                answers = {}
                for origin, source in holder.sources.items():
                    labs = holder.index.labels(source)
                    thr = _pad([lab.need_wh for lab in labs], K)
                    answers[origin] = thr
                    ref = _pad([lab.need_wh for lab in allsite.labels(built["sources"][origin])], K)
                    if thr != ref:
                        phase_errors.append({"origin": origin, "kind": "allsite", "got": thr, "ref": ref})
                    sites = [lab.site for lab in labs]
                    cert = certify_ranks(built["graph"], built["sources"][origin], thr, sites, K, cache)
                    if cert:
                        phase_errors.append({"origin": origin, "kind": "certificate", "errors": cert})
                digest_ok = True
                if stored is not None:
                    digest_ok = stored["phase_digests"][phase] == digest_thresholds(answers)
                checks.append({
                    "block": block, "n_queried": n, "phase": phase,
                    "fresh_graph_match": not graph_mismatches,
                    "graph_mismatches": graph_mismatches,
                    "signature_match": sig_ok,
                    "stored_digest_match": digest_ok,
                    "errors": phase_errors,
                    "added_states_live": len(holder.index.graph.states),
                    **delta,
                })
    ok = all(
        c["signature_match"] and c["fresh_graph_match"] and c["stored_digest_match"] and not c["errors"]
        and c["newly_reachable_match"] and c["deleted_arcs_absent"] and c["terminal_records_match"]
        for c in checks
    )
    payload = {"status": "ok" if ok else "mismatch", "n": len(checks), "checks": checks}
    write_lf_json(Path(run_dir) / "correctness.json", payload)
    return payload


def worker_main():
    job = json.loads(sys.stdin.read())
    row = run_one(job)
    sys.stdout.write(json.dumps(row))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    if args.worker:
        worker_main()
    elif args.freeze:
        print(json.dumps(freeze_study(), indent=2))
    elif args.smoke:
        print(json.dumps(run_campaign(smoke=True, run_id=args.run_id), indent=2))
    elif args.run:
        print(json.dumps(run_campaign(smoke=False, run_id=args.run_id), indent=2))
    elif args.verify:
        print(json.dumps({"status": verify_correctness(OUT_ROOT / (args.run_id or "run_production"))["status"]}))
    else:
        parser.error("choose --freeze, --smoke, --run, or --verify")


if __name__ == "__main__":
    main()
