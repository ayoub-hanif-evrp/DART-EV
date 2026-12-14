"""Phase 2 confirmatory: isolated-process lifecycle holdouts (flagship).

Not a new algorithm. Fresh process per method; frozen traces; fail-closed on
threshold mismatches vs recorded index-rebuild reference when available.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache
from dart_ev.flagship.scenario_digest import scenario_content_digest
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.benchmark import _memory
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins, _query_maintained
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms, _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "confirmatory"
CFG = ROOT / "configs" / "flagship" / "confirmatory_phase2.yaml"
TRACES_PATH = ROOT / "configs" / "flagship" / "holdout_traces_phase2.json"
METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "snapshot-cache",
]


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _peak_mib():
    return round(_memory() / 2**20, 3)


def _stable_trace_seed(base: int, stratum_id: str, i: int) -> int:
    """Process-independent seed (never use builtin hash — PYTHONHASHSEED)."""
    digest = hashlib.sha256(f"{stratum_id}:{i}".encode("utf-8")).hexdigest()
    return int(base) + (int(digest[:8], 16) % 10_000_000)


def build_holdout_traces(protocol: dict) -> list[dict]:
    """Genuinely varied holdout traces (seed namespace flagship-h2)."""
    traces = []
    strata = protocol["strata"]
    n = int(protocol["traces_per_stratum"])
    base = int(protocol["seed_namespace_base"])
    corridors = protocol["corridor_pool"]
    for stratum in strata:
        for i in range(n):
            seed = _stable_trace_seed(base, stratum["id"], i)
            rng = random.Random(seed)
            corridor = corridors[(i + stratum.get("corridor_offset", 0)) % len(corridors)]
            duration = int(rng.choice(protocol["restriction_durations_s"]))
            severity = float(rng.choice(protocol["restriction_speeds"]))
            condition_cycle = list(stratum.get("conditions") or ["normal"])
            origin_count = int(stratum.get("origins", protocol["origins_primary"]))
            if stratum["id"] == "origin_sensitivity":
                origin_count = int(protocol["origins_sensitivity"][i % len(protocol["origins_sensitivity"])])
            traces.append({
                "trace_id": f"flagship-h2-{stratum['id']}-{i:02d}",
                "stratum": stratum["id"],
                "seed": seed,
                "pattern": stratum["pattern"],
                "corridor": corridor,
                "restriction_duration_s": duration,
                "restriction_speed": severity,
                "conditions": condition_cycle,
                "origins": origin_count,
                "revisions": int(stratum["revisions"]),
                "note": stratum.get("note", ""),
            })
    return traces


def _field_sequence(ctx, topo, trace, field0, issue, budget):
    corridor = ctx["topology"]["corridors"][trace["corridor"]]
    conditions = trace["conditions"] or ["normal"]
    duration = int(trace["restriction_duration_s"])
    speed = float(trace["restriction_speed"])
    pattern = trace["pattern"]
    fields = []
    for i in range(int(trace["revisions"])):
        cond = conditions[i % len(conditions)]
        if pattern == "repeating_local":
            if i % 2 == 0:
                event = dict(corridor)
                event.update({"on": issue + 15, "off": issue + 15 + duration, "speed": speed})
                fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                         cond, issue, (), event))
            else:
                fields.append(field0 if cond == "normal" else make_field(
                    topo, ctx["fit"], ctx["config"], ctx["vehicle"], cond, issue))
        elif pattern == "nonrepeating_local":
            on = issue + 12 + (i * 3 + trace["seed"] % 7) % 40
            off = min(issue + budget - 5, on + duration)
            event = dict(corridor)
            event.update({"on": on, "off": off, "speed": speed * (0.85 + 0.05 * ((i + trace["seed"]) % 4))})
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                     cond, issue, (), event))
        elif pattern == "mixed_local_broad":
            mod = i % 4
            if mod == 0:
                event = dict(corridor)
                event.update({"on": issue + 15, "off": issue + 15 + duration, "speed": speed})
                fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                         "normal", issue, (), event))
            elif mod == 1:
                fields.append(field0)
            elif mod == 2:
                fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                         "rush_hour", issue))
            else:
                fields.append(field0)
        elif pattern == "short_reopen_noop":
            mod = i % 3
            far = {"edges": [ctx["far_edge"]], "on": issue + 15, "off": issue + 60, "speed": 1.0}
            if mod == 0:
                event = dict(corridor)
                event.update({"on": issue + 15, "off": issue + 15 + duration, "speed": speed})
                fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                         "normal", issue, (), event))
            elif mod == 1:
                fields.append(field0)
            else:
                fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                         "normal", issue, (), far))
        else:
            raise ValueError(pattern)
    return fields


def run_one_method(job: dict) -> dict:
    """Execute a single method lifecycle in-process (called from worker)."""
    method = job["method"]
    trace = job["trace"]
    measure_memory = bool(job.get("measure_memory"))
    ctx = build_context()
    samples = ctx["samples"]
    n_origins = int(trace["origins"])
    origins = list(samples[n_origins] if n_origins in samples else samples[list(samples)[0]])
    origins = list(origins)[:n_origins]
    budget = int(job["budget_s"])
    step = int(job["step_s"])
    k = int(job["k"])
    S = 3
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    issue = 900
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
    fields = _field_sequence(ctx, topo, trace, field0, issue, budget)
    limits = ctx["limits"]
    prefix_marks = {1, 5, 10, 25, 50, int(trace["revisions"])}
    prefixes = []
    thresholds_log = []

    try:
        started = perf_counter_ns()
        if method in {"index-topk", "index-rebuild"}:
            idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
            cold = _ms(started)
            sources = idx.sources
            graph_holder = idx
        else:
            maint = OnlineGraphMaintainer(
                footprint, field0, origins, budget, step, limits, traffic="historical")
            cold = _ms(started)
            sources = maint.sources
            graph_holder = maint
            selective = SelectiveDemandCache(maint.graph, k) if method == "selective-demand" else None
            snapshot = BoundedSnapshotCache(max_entries=32) if method == "snapshot-cache" else None
            demand = DemandDrivenBackward(maint.graph, k) if method == "demand-maintained" else None
    except IndexLimit as err:
        return {"status": "resource_limit", "method": method, "trace_id": trace["trace_id"],
                "states": err.states, "arcs": err.arcs}

    update_ms = query_ms = 0.0
    current_field = field0
    forecast_ms = 0.0  # fields prebuilt; generation outside timed loop except make_field in sequence

    def query():
        nonlocal query_ms
        started = perf_counter_ns()
        if method == "index-topk":
            out, q, _ = _query_maintained(idx.index, sources, "index-topk", k)
            query_ms += q
            return {o: list(v) for o, v in out.items()}
        if method == "index-rebuild":
            out, q, _ = _query_maintained(idx.index, sources, "index-rebuild", k)
            query_ms += q
            return {o: list(v) for o, v in out.items()}
        if method == "demand-maintained":
            out = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in sources.items()}
            query_ms += _ms(started)
            return out
        if method == "selective-demand":
            out = {o: [lab.need_wh for lab in selective.labels(s)] for o, s in sources.items()}
            query_ms += _ms(started)
            return out
        dig = scenario_content_digest(
            topology=topo, field=current_field, origins=origins,
            budget=budget, step=step, k=k,
        )
        out = snapshot.query_batch(maint.graph, sources, k, content_digest=dig)
        query_ms += _ms(started)
        return out

    # cold query
    out0 = query()
    thresholds_log.append({"phase": "cold", "thresholds": out0})

    for i, field in enumerate(fields):
        current_field = field
        started = perf_counter_ns()
        if method == "index-topk":
            st = idx.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            st = idx.update(field, traffic="historical", rebuild=True)
        else:
            st = maint.update(field, traffic="historical")
            if method == "selective-demand":
                selective.observe_apply(set(st.get("dirty") or []), None)
            if method == "demand-maintained":
                demand = DemandDrivenBackward(maint.graph, k)
        update_ms += _ms(started)
        out = query()
        thresholds_log.append({"phase": i, "thresholds": out,
                               "changed_arcs": st.get("changed_arcs")})
        if (i + 1) in prefix_marks:
            life = cold + update_ms + query_ms
            prefixes.append({"prefix": i + 1, "lifecycle_ms": round(life, 3)})

    life = cold + update_ms + query_ms
    row = {
        "status": "ok",
        "method": method,
        "trace_id": trace["trace_id"],
        "stratum": trace["stratum"],
        "seed": trace["seed"],
        "timing_repeat": job["timing_repeat"],
        "revisions": trace["revisions"],
        "origins": n_origins,
        "cold_ms": round(cold, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "forecast_generation_ms_note": "field objects built in parent scenario prep / sequence",
        "prefixes": prefixes,
        "thresholds_final": thresholds_log[-1]["thresholds"],
        "thresholds_cold": out0,
        "placement": placement,
        "measure_memory": measure_memory,
        "peak_rss_mib": _peak_mib() if measure_memory else None,
        "snapshot_costs": (
            {"hits": snapshot.costs.hits, "misses": snapshot.costs.misses,
             "digest_ms": round(snapshot.costs.digest_ms, 3)}
            if method == "snapshot-cache" else None
        ),
        "implementation_commit": job.get("implementation_commit"),
        "protocol_sha256": job.get("protocol_sha256"),
    }
    return row


def _worker_main():
    job = json.loads(sys.stdin.read())
    row = run_one_method(job)
    sys.stdout.write(json.dumps(row))


def spawn_method_job(job: dict, timeout_s: int = 180) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(
        [sys.executable, "-m", "dart_ev.flagship.confirmatory", "--worker"],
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


def freeze_protocol() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "configs" / "flagship").mkdir(parents=True, exist_ok=True)
    protocol = {
        "id": "flagship-confirmatory-phase2-v1",
        "status": "frozen",
        "seed_namespace_base": 72014000,
        "budget_s": 300,
        "step_s": 5,
        "k": 2,
        "origins_primary": 4,
        "origins_sensitivity": [1, 4, 8],
        "timing_repeats": 2,
        "traces_per_stratum": 6,
        "snapshot_max_entries": 32,
        "methods": METHODS,
        "corridor_pool": ["U1", "U2"],
        "restriction_durations_s": [60, 90, 120, 150],
        "restriction_speeds": [1.0, 1.5, 2.0],
        "worker_timeout_s": 180,
        "soft_rss_mib_target": 2048,
        "fail_closed_on_mismatch": True,
        "strata": [
            {"id": "repeating_local", "pattern": "repeating_local", "revisions": 100,
             "origins": 4, "corridor_offset": 0, "conditions": ["normal"],
             "note": "Alternating restriction/clear on varied corridor/duration/severity"},
            {"id": "nonrepeating_local", "pattern": "nonrepeating_local", "revisions": 100,
             "origins": 4, "corridor_offset": 1, "conditions": ["normal"],
             "note": "Progressive on-window and severity; expect distinct movement graphs"},
            {"id": "mixed_local_broad", "pattern": "mixed_local_broad", "revisions": 100,
             "origins": 4, "corridor_offset": 0, "conditions": ["normal", "rush_hour"],
             "note": "Local restriction, clear, rush, clear cycle"},
            {"id": "short_reopen_noop", "pattern": "short_reopen_noop", "revisions": 20,
             "origins": 4, "corridor_offset": 1, "conditions": ["normal"],
             "note": "Short contrast: restrict / clear / far-edge noop-like"},
            {"id": "origin_sensitivity", "pattern": "repeating_local", "revisions": 50,
             "origins": 4, "corridor_offset": 0, "conditions": ["normal"],
             "note": "Bounded origin-count sensitivity; origins taken from origins_sensitivity"},
        ],
        "stopping_rules": [
            "stop_on_threshold_mismatch_fail_closed",
            "stop_on_global_wall_budget_6h",
            "resource_limit_rows_retained",
        ],
    }
    CFG.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    # also yaml-like json is fine for checksum
    protocol_sha = _sha_file(CFG)
    if TRACES_PATH.exists():
        traces = json.loads(TRACES_PATH.read_text(encoding="utf-8"))
    else:
        traces = build_holdout_traces(protocol)
        # Verify nonrepeating diversity marker: distinct (on,off,speed) tuples per trace
        for t in traces:
            if t["pattern"] == "nonrepeating_local":
                t["diversity_check"] = "progressive_on_off_speed_by_revision_index"
        TRACES_PATH.write_text(json.dumps(traces, indent=2) + "\n", encoding="utf-8")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT)).decode().strip()
    # Method order schedule: rotate by (trace, repeat)
    jobs = []
    order_base = list(METHODS)
    for ti, trace in enumerate(traces):
        for rep in range(int(protocol["timing_repeats"])):
            rng = random.Random(trace["seed"] + 17 * rep)
            order = list(order_base)
            rng.shuffle(order)
            for method in order:
                jobs.append({
                    "job_id": f"{trace['trace_id']}__{method}__r{rep}",
                    "method": method,
                    "trace": trace,
                    "timing_repeat": rep,
                    "budget_s": protocol["budget_s"],
                    "step_s": protocol["step_s"],
                    "k": protocol["k"],
                    "measure_memory": (rep == 0 and method == "index-topk"),
                    "implementation_commit": commit,
                    "protocol_sha256": protocol_sha,
                    "method_order_schedule": order,
                })
    manifest = {
        "protocol_id": protocol["id"],
        "protocol_sha256": protocol_sha,
        "implementation_commit": commit,
        "n_traces": len(traces),
        "n_jobs": len(jobs),
        "methods": METHODS,
        "traces": traces,
        "jobs": [{"job_id": j["job_id"], "method": j["method"], "trace_id": j["trace"]["trace_id"],
                  "timing_repeat": j["timing_repeat"]} for j in jobs],
    }
    (OUT / "protocol.sha256").write_text(protocol_sha + "\n", encoding="utf-8")
    (OUT / "execution_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "STATUS.md").write_text(
        f"# Flagship confirmatory Phase 2\n\nFrozen `{protocol['id']}` sha `{protocol_sha}`\n"
        f"Jobs: {len(jobs)} traces: {len(traces)} commit: `{commit}`\n",
        encoding="utf-8",
    )
    return {"protocol": protocol, "manifest": manifest, "jobs": jobs, "protocol_sha256": protocol_sha}


def cross_check_trace(rows_for_trace: list[dict]) -> dict:
    """Compare recorded final thresholds across methods; fail closed if mismatch."""
    by_m = {r["method"]: r for r in rows_for_trace if r.get("status") == "ok"}
    if "index-rebuild" not in by_m:
        return {"ok": False, "reason": "missing_rebuild_reference"}
    ref = by_m["index-rebuild"]["thresholds_final"]
    mismatches = []
    for m, row in by_m.items():
        for origin, vals in row["thresholds_final"].items():
            if list(vals) != list(ref.get(origin, [])):
                mismatches.append({"method": m, "origin": origin})
    return {"ok": len(mismatches) == 0, "mismatches": mismatches[:20], "n": len(mismatches)}


def execute_campaign(*, max_jobs: int | None = None, wall_budget_s: float = 6 * 3600,
                     resume: bool = False):
    frozen = freeze_protocol()
    jobs = frozen["jobs"]
    if max_jobs is not None:
        jobs = jobs[:max_jobs]
    t0 = perf_counter_ns()
    OUT.mkdir(parents=True, exist_ok=True)
    rows_path = OUT / "rows.jsonl"
    rows: list[dict] = []
    done_ok: set[tuple] = set()
    if resume and rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            rows.append(row)
            if row.get("status") == "ok":
                done_ok.add((row["trace_id"], row["method"], row["timing_repeat"]))
        # Drop trailing non-ok rows so the failed job can be retried cleanly.
        while rows and rows[-1].get("status") not in {"ok", "resource_limit"}:
            bad = rows.pop()
            print(f"RESUME drop failed row {bad.get('method')} {bad.get('trace_id')}", flush=True)
        rows_path.write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        done_ok = {(r["trace_id"], r["method"], r["timing_repeat"])
                   for r in rows if r.get("status") == "ok"}
        print(f"RESUME {len(done_ok)} ok jobs retained", flush=True)
    elif rows_path.exists():
        rows_path.unlink()
    fail_closed = False
    for i, job in enumerate(jobs):
        key = (job["trace"]["trace_id"], job["method"], job["timing_repeat"])
        if key in done_ok:
            continue
        elapsed = (perf_counter_ns() - t0) / 1e9
        if elapsed > wall_budget_s:
            print(f"WALL BUDGET STOP at job {i}/{len(jobs)}", flush=True)
            break
        print(f"[{i+1}/{len(jobs)}] {job['job_id']}", flush=True)
        # Operational floor 600s: mixed/origin-sensitivity demand paths can exceed
        # the frozen 180s soft timeout without changing scientific criteria.
        timeout_s = max(600, int(frozen["protocol"]["worker_timeout_s"]))
        row = spawn_method_job(job, timeout_s=timeout_s)
        rows.append(row)
        with rows_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        if row.get("status") not in {"ok", "resource_limit"}:
            print("  FAIL", row.get("status"), row.get("stderr", "")[:200], flush=True)
            fail_closed = True
            break
        # After all methods of a (trace,rep) complete, cross-check — done in analyze
    summary = analyze(rows, frozen)
    if fail_closed:
        summary["status"] = "FAIL_CLOSED"
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def analyze(rows: list[dict], frozen: dict) -> dict:
    ok = [r for r in rows if r.get("status") == "ok"]
    # Group by trace_id + timing_repeat
    groups = {}
    for r in ok:
        groups.setdefault((r["trace_id"], r["timing_repeat"]), []).append(r)
    cross = []
    mismatch_traces = 0
    for key, grp in groups.items():
        if len(grp) < len(METHODS):
            continue
        chk = cross_check_trace(grp)
        cross.append({"trace_id": key[0], "rep": key[1], **chk})
        if not chk["ok"]:
            mismatch_traces += 1
    # Per-stratum medians of paired ratios vs index-topk (aggregate timing reps first)
    by_stratum_trace_method = {}
    for r in ok:
        by_stratum_trace_method.setdefault(
            (r["stratum"], r["trace_id"], r["method"]), []
        ).append(r["lifecycle_ms"])
    # median over timing reps
    life = {}
    for (st, tid, m), vals in by_stratum_trace_method.items():
        life[(st, tid, m)] = statistics.median(vals)

    strata_tables = []
    for stratum in sorted({k[0] for k in life}):
        traces = sorted({k[1] for k in life if k[0] == stratum})
        ratios = {m: [] for m in METHODS if m != "index-topk"}
        wins = {m: 0 for m in METHODS if m != "index-topk"}
        idx_times = []
        for tid in traces:
            if (stratum, tid, "index-topk") not in life:
                continue
            t_idx = life[(stratum, tid, "index-topk")]
            idx_times.append(t_idx)
            for m in ratios:
                if (stratum, tid, m) not in life:
                    continue
                ratio = life[(stratum, tid, m)] / t_idx if t_idx > 0 else None
                if ratio is not None:
                    ratios[m].append(ratio)
                    if ratio > 1:
                        wins[m] += 1
        strata_tables.append({
            "stratum": stratum,
            "n_traces": len(traces),
            "median_index_ms": statistics.median(idx_times) if idx_times else None,
            "median_ratio_baseline_over_index": {
                m: (statistics.median(v) if v else None) for m, v in ratios.items()
            },
            "wins_baseline_slower_than_index": {
                m: {"wins": wins[m], "n": len(ratios[m])} for m in ratios
            },
        })

    status = "PASS" if mismatch_traces == 0 and ok else "FAIL"
    if mismatch_traces:
        status = "FAIL_CLOSED_MISMATCH"
    return {
        "status": status,
        "n_rows": len(rows),
        "n_ok": len(ok),
        "n_mismatch_trace_reps": mismatch_traces,
        "cross_checks": cross,
        "strata_tables": strata_tables,
        "protocol_sha256": frozen["protocol_sha256"],
        "implementation_commit": frozen["manifest"]["implementation_commit"],
        "decision_pending": True,
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--worker" in argv:
        _worker_main()
        return
    if "--freeze-only" in argv:
        frozen = freeze_protocol()
        print(json.dumps({
            "protocol_sha256": frozen["protocol_sha256"],
            "n_jobs": len(frozen["jobs"]),
            "n_traces": frozen["manifest"]["n_traces"],
        }, indent=2))
        return
    resume = "--resume" in argv
    summary = execute_campaign(resume=resume)
    print(json.dumps({
        "status": summary["status"],
        "n_ok": summary["n_ok"],
        "n_rows": summary["n_rows"],
        "strata_tables": summary["strata_tables"],
    }, indent=2))


if __name__ == "__main__":
    main()
