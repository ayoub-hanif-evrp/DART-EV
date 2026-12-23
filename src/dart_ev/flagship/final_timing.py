"""Corrected validation_v2 clocks and counters on the frozen workload.

The original algorithm, cache policy, traces, methods, and job order are
unchanged. Only the timed region and diagnostic counters differ from
``validation_v2.run_one_method``. Results are written under
``results/flagship/final_audit/`` and are never pooled with the original timer.
"""

from __future__ import annotations

import hashlib
import json
import math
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
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.flagship.v2_audit import digest_thresholds, verify_campaign_rows
from dart_ev.flagship.validation_v2 import (
    BUDGET,
    CACHE_ENTRIES,
    CFG_DIR,
    K,
    METHODS,
    REPEATS,
    STEP,
    WORKER_TIMEOUT_S,
    _load_frozen,
    _methods_for_trace,
    _pad,
    _query_index,
    _revisions,
    fields_for_trace,
)
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms, _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
OUT_ROOT = ROOT / "results" / "flagship" / "final_audit"
DEFAULT_RUN_ID = "run_corrected_timing"
CACHED = {"cached-demand", "cached-topk"}
WALL_BUDGET_S = 6 * 3600
RATIO_ATOL = 1e-9
MS_ATOL = 0.05


def _source_fingerprint():
    files = [
        "src/dart_ev/flagship/final_timing.py",
        "src/dart_ev/flagship/validation_v2.py",
        "src/dart_ev/flagship/direct_cache.py",
        "src/dart_ev/flagship/scenario_fingerprint.py",
        "src/dart_ev/flagship/v2_audit.py",
        "src/dart_ev/realism/online.py",
        "src/dart_ev/incremental/index.py",
        "src/dart_ev/comparators/selective_demand.py",
    ]
    listing = {}
    digest = hashlib.sha256()
    for rel in files:
        value = sha256_file(ROOT / rel)
        listing[rel] = value
        digest.update(value.encode())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT)).decode().strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT)).decode()
    diff = subprocess.check_output(["git", "diff", "HEAD"], cwd=str(ROOT))
    return {
        "git_commit": commit,
        "dirty_tree": bool(dirty.strip()),
        "porcelain": dirty,
        "uncommitted_diff_sha256": hashlib.sha256(diff).hexdigest(),
        "implementation_content_hash": digest.hexdigest(),
        "files": listing,
    }


def _environment():
    return {
        "os": platform.platform(),
        "python": sys.version,
        "executable": sys.executable,
        "processor": platform.processor(),
        "machine": platform.machine(),
        "command": " ".join(sys.argv),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
    }


def _input_fingerprint(manifest):
    archive = None
    try:
        from dart_ev.realism.release_study import archive_root
        net = archive_root() / "network.json"
        archive = {"network_json": str(net), "sha256": sha256_file(net)}
    except Exception as err:  # noqa: BLE001 — record unavailability, do not invent inputs
        archive = {"available": False, "error": str(err)}
    return {
        "protocol_sha256": manifest["protocol_sha256"],
        "traces_sha256": manifest["traces_sha256"],
        "protocol_file_sha256": sha256_file(CFG_DIR / "protocol.json"),
        "traces_file_sha256": sha256_file(CFG_DIR / "traces.json"),
        "manifest_file_sha256": sha256_file(CFG_DIR / "manifest.json"),
        "archive": archive,
    }


def run_one_method_corrected(job: dict) -> dict:
    """Timed lifecycle with identity, keys, and cache work inside the clocks."""
    method = job["method"]
    trace = job["trace"]
    ctx = build_context()
    origins = list(trace["origins"])
    budget, step, k = BUDGET, STEP, K
    sites = int(trace.get("sites", 3))
    base_topo, placement = _site_topology(
        ctx, sites, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = ctx["limits"]
    cache_entries = int(job.get("cache_entries", CACHE_ENTRIES))
    cached = method in CACHED

    excluded = {
        "build_context": True,
        "topology_and_fields": True,
        "output_digests": True,
        "rank_replay": True,
        "memory_sample": True,
    }
    enclosing0 = perf_counter_ns()
    identity_ms = 0.0
    static = None
    cold0 = perf_counter_ns()
    if cached:
        t_id = perf_counter_ns()
        static = static_model_fingerprint(
            topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
        identity_ms = _ms(t_id)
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
        return {
            "status": "resource_limit",
            "method": method,
            "trace_id": trace["trace_id"],
            "timing_repeat": job["timing_repeat"],
            "states": err.states,
            "arcs": err.arcs,
        }

    cache = SourceLRU(cache_entries) if cached else None
    last_answers = None
    materialized_key = None
    key_computations = 0

    def scenario_key(field):
        nonlocal key_computations
        key_computations += 1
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

    cold_key = scenario_key(field0) if cached else None
    cold_out = query_live()
    if cache is not None:
        cache.store(cold_key, cold_out)
        materialized_key = cold_key
    cold_ms = _ms(cold0)
    cold_digest = digest_thresholds(cold_out)
    phase_digests = [cold_digest]
    prefixes = []
    prefix_marks = {1, 5, 10, 25, 50, len(fields)}
    update_ms = query_ms = 0.0
    work = {
        "recomputed": 0,
        "changed_signatures": 0,
        "changed_arcs": 0,
        "graph_noops": 0,
        "unchanged_answers": 0,
        "answer_changes": 0,
        "broad_scans": 0,
        "local_updates": 0,
        "direct_updates": 0,
        "cache_hits_batches": 0,
        "cache_miss_batches": 0,
        "materialized_updates": 0,
        "key_computations": 0,
    }
    prev_digest = cold_digest

    for i, field in enumerate(fields):
        t_upd = perf_counter_ns()
        st = {
            "changed_arcs": 0, "changed_terminals": 0, "recomputed": 0,
            "changed_signatures": 0, "dirty": [], "added_states": 0, "mode": None,
        }
        hit = False
        key = None
        if cached:
            key = scenario_key(field)
            cached_ans = cache.peek_all(key, origins)
            if cached_ans is not None:
                hit = True
                out_cached = {o: _pad(cached_ans[o], k) for o in origins}
            else:
                if method == "cached-topk":
                    st = holder.update(field, traffic="historical", rebuild=False)
                else:
                    st = holder.update(field, traffic="historical")
                work["direct_updates"] += 1
                work["materialized_updates"] += 1
                materialized_key = key
                if method == "cached-demand":
                    dirty = set(st.get("dirty") or [])
                    effective = bool(dirty) or (st.get("changed_arcs") or 0) or (
                        st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
                    if effective or demand is None:
                        demand = DemandDrivenBackward(holder.graph, k)
        elif method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
            work["materialized_updates"] += 1
        elif method == "index-rebuild":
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
        if not hit and st.get("mode") == "scan":
            work["broad_scans"] += 1
        elif not hit and st.get("mode") == "local":
            work["local_updates"] += 1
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
        digest = digest_thresholds(out)
        phase_digests.append(digest)
        if digest == prev_digest:
            work["unchanged_answers"] += 1
        else:
            work["answer_changes"] += 1
        prev_digest = digest
        if not hit:
            work["recomputed"] += int(st.get("recomputed") or 0)
            work["changed_signatures"] += int(st.get("changed_signatures") or 0)
            work["changed_arcs"] += int(st.get("changed_arcs") or 0)
            if not ((st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)):
                work["graph_noops"] += 1
        if (i + 1) in prefix_marks:
            prefixes.append({"prefix": i + 1, "lifecycle_ms": round(cold_ms + update_ms + query_ms, 3)})

    work["key_computations"] = key_computations
    life = cold_ms + update_ms + query_ms
    enclosing_ms = _ms(enclosing0)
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
        "seed": trace.get("seed"),
        "sites": sites,
        "origins": origins,
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "enclosing_ms": round(enclosing_ms, 3),
        "identity_ms": round(identity_ms, 3),
        "identity_in_cold": cached,
        "excluded_from_clocks": excluded,
        "prefixes": prefixes,
        "thresholds_cold": cold_out,
        "thresholds_final": last_answers,
        "phase_digests": phase_digests,
        "work": work,
        "cache_costs": None if cache is None else {
            "hits": cache.hits,
            "misses": cache.misses,
            "evictions": cache.evictions,
            "entries": cache.entries,
            "materialized_key": materialized_key,
        },
        "measure_memory": bool(job.get("measure_memory")),
        "peak_rss_mib": peak,
        "rss_scope": "isolated_worker_after_timed_lifecycle" if peak is not None else None,
        "placement": placement,
        "timer": "corrected_outer_perf_counter_ns_including_identity_and_keys",
        "units": "milliseconds",
        "cache_keys_computed": cached,
    }


def spawn_method_job(job: dict, timeout_s: int = WORKER_TIMEOUT_S) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "dart_ev.flagship.final_timing", "--worker"],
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
            "timing_repeat": job["timing_repeat"],
            "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:],
            "returncode": proc.returncode,
        }
    return json.loads(proc.stdout.decode("utf-8"))


def _median_map(rows):
    life = defaultdict(list)
    prefixes = defaultdict(lambda: defaultdict(list))
    components = defaultdict(lambda: defaultdict(list))
    repeats = defaultdict(list)
    for row in rows:
        if row.get("status") != "ok":
            continue
        key = (row["trace_id"], row["method"])
        life[key].append(row["lifecycle_ms"])
        repeats[key].append(row["lifecycle_ms"])
        for field in ("cold_ms", "update_ms", "query_ms"):
            components[key][field].append(row[field])
        for pref in row.get("prefixes") or []:
            prefixes[key][pref["prefix"]].append(pref["lifecycle_ms"])
    return {
        "life": {k: statistics.median(v) for k, v in life.items()},
        "repeats": repeats,
        "components": {
            k: {f: statistics.median(vs) for f, vs in fields.items()}
            for k, fields in components.items()
        },
        "prefixes": {
            k: {p: statistics.median(vs) for p, vs in marks.items()}
            for k, marks in prefixes.items()
        },
    }


def _wins(values):
    return {
        "n": len(values),
        "wins": sum(1 for x in values if x > 1),
        "losses": sum(1 for x in values if x < 1),
        "ties": sum(1 for x in values if x == 1),
        "median": statistics.median(values) if values else None,
        "range": [min(values), max(values)] if values else None,
    }


def analyze_corrected(rows, *, jobs, traces):
    verify = verify_campaign_rows(
        rows, jobs=jobs, traces=traces,
        methods_for_trace=_methods_for_trace, expected_revisions=_revisions,
    )
    extra_errors = []
    for row in rows:
        if row.get("status") != "ok":
            continue
        if row.get("units") != "milliseconds":
            extra_errors.append(f"units {row.get('trace_id')} {row.get('method')}")
        parts = float(row["cold_ms"]) + float(row["update_ms"]) + float(row["query_ms"])
        if abs(parts - float(row["lifecycle_ms"])) > MS_ATOL:
            extra_errors.append(f"component sum {row['trace_id']} {row['method']}")
        if float(row["lifecycle_ms"]) - float(row.get("enclosing_ms") or 0) > MS_ATOL:
            extra_errors.append(f"lifecycle exceeds enclosing {row['trace_id']} {row['method']}")
        prefixes = row.get("prefixes") or []
        if prefixes and abs(float(prefixes[-1]["lifecycle_ms"]) - float(row["lifecycle_ms"])) > MS_ATOL:
            extra_errors.append(f"final prefix {row['trace_id']} {row['method']}")
        if row["method"] in CACHED and not row.get("cache_keys_computed"):
            extra_errors.append(f"cached method omitted keys {row['trace_id']}")
        if row["method"] not in CACHED and row.get("cache_keys_computed"):
            extra_errors.append(f"uncached method computed keys {row['trace_id']}")
        if row["method"] not in CACHED and int((row.get("work") or {}).get("key_computations") or 0) != 0:
            extra_errors.append(f"uncached key count {row['trace_id']} {row['method']}")
    if extra_errors:
        verify = dict(verify)
        verify["errors"] = list(verify.get("errors") or []) + extra_errors
        verify["status"] = "FAILED"

    ok = [r for r in rows if r.get("status") == "ok"]
    stats = _median_map(ok)
    life_med = stats["life"]
    blocks = sorted({t["block_id"] for t in traces})
    block_rows = []
    for block in blocks:
        members = [t for t in traces if t["block_id"] == block]
        by_fam = {t["family"]: t for t in members}
        rec = {
            "block_id": block,
            "display_id": "B" + block[-2:],
            "road": members[0]["road"],
            "origins": list(members[0]["origins"]),
            "complete": True,
        }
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
                "times_s": {m: times[m] / 1000.0 for m in METHODS},
                "rebuild_over_topk": times["index-rebuild"] / times["index-topk"],
                "cached_demand_over_cached_topk": times["cached-demand"] / times["cached-topk"],
                "cached_topk_over_cached_demand": times["cached-topk"] / times["cached-demand"],
                "cached_topk_over_uncached_topk": times["cached-topk"] / times["index-topk"],
                "uncached_topk_over_cached_topk": times["index-topk"] / times["cached-topk"],
                "demand_over_cached_demand": times["demand-maintained"] / times["cached-demand"],
                "topk_over_cached_topk": times["index-topk"] / times["cached-topk"],
                "probe_effective": trace.get("probe_effective"),
            }
            rivals = {m: times[m] for m in METHODS if m != "cached-topk"}
            fastest_m = min(rivals, key=rivals.get)
            rec[family]["fastest_rival"] = fastest_m
            rec[family]["fastest_rival_over_cached_topk"] = rivals[fastest_m] / times["cached-topk"]
            sample = next(r for r in ok if r["trace_id"] == tid and r["method"] == "index-topk")
            work = sample["work"]
            n_rev = len(sample["phase_digests"]) - 1
            if "graph_noops" in work:
                rec[family]["effective"] = n_rev - int(work["graph_noops"])
            else:
                rec[family]["effective"] = n_rev - int(work.get("noops") or 0)
            rec[family]["answer_changes"] = sum(
                1 for a, b in zip(sample["phase_digests"], sample["phase_digests"][1:]) if a != b)
            rec[family]["work_index_topk"] = work
            cached_row = next(r for r in ok if r["trace_id"] == tid and r["method"] == "cached-topk" and r["timing_repeat"] == 0)
            rec[family]["cached_topk_work"] = cached_row["work"]
            rec[family]["cached_demand_work"] = next(
                r for r in ok if r["trace_id"] == tid and r["method"] == "cached-demand" and r["timing_repeat"] == 0
            )["work"]
        if rec.get("local_low") and rec.get("local_high"):
            rec["log_ratio_change"] = (
                math.log(rec["local_high"]["rebuild_over_topk"])
                - math.log(rec["local_low"]["rebuild_over_topk"])
            )
        block_rows.append(rec)

    complete = [b for b in block_rows if b.get("complete") and b.get("mixed") and b.get("local_low") and b.get("local_high")]
    mixed_ratios = [b["mixed"]["cached_demand_over_cached_topk"] for b in complete]
    mixed_recip = [b["mixed"]["cached_topk_over_cached_demand"] for b in complete]
    log_changes = [b["log_ratio_change"] for b in complete if "log_ratio_change" in b]
    low_ratios = [b["local_low"]["rebuild_over_topk"] for b in complete]
    high_ratios = [b["local_high"]["rebuild_over_topk"] for b in complete]

    def leave(values_by_block, drop):
        rest = [values_by_block[b["block_id"]] for b in complete if b["block_id"] not in drop]
        return {
            "dropped": sorted(drop),
            "n": len(rest),
            "median": statistics.median(rest) if rest else None,
        }

    mixed_by = {b["block_id"]: b["mixed"]["cached_demand_over_cached_topk"] for b in complete}
    loo_block = [{"left_out": b["block_id"], **leave(mixed_by, {b["block_id"]})} for b in complete]
    roads = sorted({b["road"] for b in complete})
    loo_road = []
    for road in roads:
        drop = {b["block_id"] for b in complete if b["road"] == road}
        loo_road.append({"left_out_road": road, **leave(mixed_by, drop)})
    joint = leave(mixed_by, {"val2-b03", "val2-b06"})

    prefix_stats = []
    for family in ("local_low", "local_high", "mixed"):
        family_traces = [t for t in traces if t["family"] == family]
        for pref in (1, 5, 10, 25, 50, 100):
            ratios = []
            abs_num = []
            abs_den = []
            rebuild_ratios = []
            for trace in family_traces:
                tid = trace["trace_id"]
                series = {}
                ok_pref = True
                for method in METHODS:
                    val = stats["prefixes"].get((tid, method), {}).get(pref)
                    if val is None:
                        ok_pref = False
                        break
                    series[method] = val
                if not ok_pref:
                    continue
                if series["cached-topk"] > 0:
                    ratios.append(series["cached-demand"] / series["cached-topk"])
                    abs_num.append(series["cached-demand"] / 1000.0)
                    abs_den.append(series["cached-topk"] / 1000.0)
                if series["index-topk"] > 0:
                    rebuild_ratios.append(series["index-rebuild"] / series["index-topk"])
            prefix_stats.append({
                "family": family,
                "prefix": pref,
                "median_cached_demand_over_cached_topk": statistics.median(ratios) if ratios else None,
                "median_rebuild_over_topk": statistics.median(rebuild_ratios) if rebuild_ratios else None,
                "median_cached_demand_s": statistics.median(abs_num) if abs_num else None,
                "median_cached_topk_s": statistics.median(abs_den) if abs_den else None,
                "n": len(ratios),
                "cached_demand_over_cached_topk": ratios,
                "rebuild_over_topk": rebuild_ratios,
            })

    return {
        "status": "OK" if verify["status"] == "VERIFIED" else "FAIL_CLOSED",
        "verify": verify,
        "n_rows": len(rows),
        "n_ok": len(ok),
        "blocks": block_rows,
        "primary_mixed_cached_demand_over_cached_topk": _wins(mixed_ratios),
        "primary_reciprocal_cached_topk_over_cached_demand": _wins(mixed_recip),
        "local_low_rebuild_over_topk": _wins(low_ratios),
        "local_high_rebuild_over_topk": _wins(high_ratios),
        "mechanism_log_ratio_change": {
            "n": len(log_changes),
            "median": statistics.median(log_changes) if log_changes else None,
            "range": [min(log_changes), max(log_changes)] if log_changes else None,
            "values": log_changes,
            "all_positive": all(x > 0 for x in log_changes) if log_changes else False,
        },
        "leave_one_block_out": loo_block,
        "leave_one_road_out": loo_road,
        "leave_b03_b06_out": joint,
        "prefixes": prefix_stats,
        "life_medians": {f"{tid}|{method}": value for (tid, method), value in life_med.items()},
        "repeat_values": {f"{tid}|{method}": vals for (tid, method), vals in stats["repeats"].items()},
        "component_medians": {
            f"{tid}|{method}": vals for (tid, method), vals in stats["components"].items()
        },
        "aggregation": "median over repetitions, then named ratio within block, then median across blocks",
        "timer": "corrected",
    }


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\n")
    os.replace(tmp, path)


def _job_path(run_dir: Path, job) -> Path:
    return run_dir / "jobs" / f"{job['job_id']}.json"


def run_corrected(*, resume: bool = False, run_id: str | None = None, wall_budget_s: float = WALL_BUDGET_S,
                  max_jobs: int | None = None):
    protocol, design, manifest, jobs = _load_frozen()
    inputs = _input_fingerprint(manifest)
    if inputs["protocol_file_sha256"] != manifest["protocol_sha256"]:
        raise RuntimeError("protocol hash mismatch")
    if inputs["traces_file_sha256"] != manifest["traces_sha256"]:
        raise RuntimeError("traces hash mismatch")
    source_now = _source_fingerprint()
    env_now = _environment()
    run_id = run_id or DEFAULT_RUN_ID
    out = OUT_ROOT / run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "jobs").mkdir(parents=True, exist_ok=True)
    prov_path = out / "provenance.json"
    if resume and prov_path.exists():
        prior = json.loads(prov_path.read_text(encoding="utf-8"))
        checks = {
            "source": prior.get("source", {}).get("implementation_content_hash") == source_now["implementation_content_hash"],
            "protocol": prior.get("inputs", {}).get("protocol_sha256") == inputs["protocol_sha256"],
            "traces": prior.get("inputs", {}).get("traces_sha256") == inputs["traces_sha256"],
            "python": prior.get("environment", {}).get("python") == env_now["python"],
        }
        if not all(checks.values()):
            raise RuntimeError(f"resume refused: {checks}")
    write_lf_json(prov_path, {
        "run_id": run_id,
        "study": "final_audit_corrected_timing",
        "frozen_workload": "configs/flagship/validation_v2",
        "does_not_overwrite_validation_v2": True,
        "source": source_now,
        "environment": env_now,
        "inputs": inputs,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "wall_budget_s": wall_budget_s,
        "resume": resume,
        "cache_policy": "direct_reconciliation_on_miss",
        "timer_correction": [
            "static identity timed once for cached methods",
            "dynamic scenario keys timed inside update",
            "uncached methods do not compute cache keys",
            "broad scans counted from update mode for every backend",
            "cache hit, graph no-op, and unchanged answer recorded separately",
            "output digests computed outside clocks",
        ],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "protocol_id": protocol.get("id"),
        "n_jobs": len(jobs),
        "repeats": REPEATS,
    })
    rows = []
    done = set()
    for job in jobs:
        path = _job_path(out, job)
        if resume and path.exists():
            row = json.loads(path.read_text(encoding="utf-8"))
            rows.append(row)
            if row.get("status") == "ok":
                done.add((row["trace_id"], row["method"], row["timing_repeat"]))
    t0 = perf_counter_ns()
    fail_closed = False
    launched = 0
    for i, job in enumerate(jobs):
        key = (job["trace"]["trace_id"], job["method"], job["timing_repeat"])
        if key in done:
            continue
        if max_jobs is not None and launched >= max_jobs:
            break
        if (perf_counter_ns() - t0) / 1e9 > wall_budget_s:
            print("WALL BUDGET", flush=True)
            fail_closed = True
            break
        print(f"[{i+1}/{len(jobs)}] {job['job_id']}", flush=True)
        try:
            row = spawn_method_job(job)
        except subprocess.TimeoutExpired:
            row = {
                "status": "timeout",
                "method": job["method"],
                "trace_id": job["trace"]["trace_id"],
                "timing_repeat": job["timing_repeat"],
            }
        row["job_id"] = job["job_id"]
        row["worker_timeout_s"] = WORKER_TIMEOUT_S
        _atomic_write_json(_job_path(out, job), row)
        rows.append(row)
        launched += 1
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
    rows_path = out / "rows.jsonl"
    tmp = rows_path.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    os.replace(tmp, rows_path)
    summary = analyze_corrected(rows, jobs=manifest["jobs"], traces=design["traces"])
    summary["fail_closed"] = fail_closed or summary["status"] != "OK"
    summary["run_id"] = run_id
    summary["n_jobs_expected"] = len(jobs)
    write_lf_json(out / "summary.json", summary)
    return summary


def smoke_corrected():
    from dart_ev.flagship.validation_v2 import design_traces
    design = design_traces(smoke=True)
    results = []
    for trace in design["traces"][:2]:
        for method in METHODS:
            job = {
                "method": method,
                "trace": trace,
                "timing_repeat": 0,
                "measure_memory": False,
                "cache_entries": CACHE_ENTRIES,
            }
            print("SMOKE", trace["trace_id"], method, flush=True)
            row = spawn_method_job(job)
            results.append(row)
            print(" ", row.get("status"), row.get("lifecycle_ms"), row.get("work"), flush=True)
    by_trace = defaultdict(list)
    for row in results:
        by_trace[row.get("trace_id")].append(row)
    agree = True
    errors = []
    for tid, grp in by_trace.items():
        finals = [r.get("thresholds_final") for r in grp if r.get("status") == "ok"]
        if len(finals) != len(METHODS) or any(f != finals[0] for f in finals):
            agree = False
            errors.append(f"threshold disagreement {tid}")
        for row in grp:
            if row.get("status") != "ok":
                agree = False
                errors.append(f"status {tid} {row.get('method')} {row.get('status')}")
                continue
            if row["method"] not in CACHED and row.get("cache_keys_computed"):
                agree = False
                errors.append(f"uncached keys {tid} {row['method']}")
            if row["lifecycle_ms"] > row["enclosing_ms"] + MS_ATOL:
                agree = False
                errors.append(f"enclosing {tid} {row['method']}")
    payload = {
        "agree": agree,
        "errors": errors,
        "n": len(results),
        "rows": results,
        "note": "Disjoint smoke design. Not pooled with production timings.",
    }
    write_lf_json(OUT_ROOT / "smoke_corrected" / "summary.json", payload)
    return payload


def worker_main():
    job = json.loads(sys.stdin.read())
    row = run_one_method_corrected(job)
    sys.stdout.write(json.dumps(row))


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker_main()
    else:
        print(json.dumps({"module": "final_timing", "run_id": DEFAULT_RUN_ID}, indent=2))
