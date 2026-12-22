"""Prospective validation_v1 campaign: freeze, smoke, isolated timed runs."""

from __future__ import annotations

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
from dart_ev.flagship.scenario_fingerprint import complete_scenario_digest, static_model_fingerprint
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms, _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
CFG_DIR = ROOT / "configs" / "flagship" / "validation_v1"
OUT_ROOT = ROOT / "results" / "flagship" / "validation_v1"
METHODS = [
    "index-topk",
    "index-rebuild",
    "demand-maintained",
    "selective-demand",
    "snapshot-cache",
]
SEED_NAMESPACE = 2026122217
PRIMARY_N = 16
CONTROL_N = 4
REVISIONS = 100
REPEATS = 3
K = 2
BUDGET = 300
STEP = 5
ORIGINS_N = 4
SITES = 3
CACHE_ENTRIES = 32
WORKER_TIMEOUT_S = 600


class OriginSnapshotCache:
    """Exact scenario-key memoization with a bounded source-entry budget.

    A hit is decided from the complete scenario fingerprint and origin identity.
    Graph reconciliation is deferred until a miss. Capacity counts source entries,
    not complete multi-origin snapshots.
    """

    def __init__(self, max_entries: int = CACHE_ENTRIES):
        if int(max_entries) < 1:
            raise ValueError("max_entries must be >= 1")
        self.max_entries = int(max_entries)
        self._store = {}
        self._order = []
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def peek_all(self, scenario_key: str, origins) -> dict | None:
        out = {}
        for origin in origins:
            key = (scenario_key, str(origin))
            hit = self._store.get(key)
            if hit is None:
                return None
            out[origin] = list(hit)
        for origin in origins:
            key = (scenario_key, str(origin))
            if key in self._order:
                self._order.remove(key)
            self._order.append(key)
        self.hits += len(out)
        return out

    def store(self, scenario_key: str, answers: dict) -> None:
        for origin, values in answers.items():
            key = (scenario_key, str(origin))
            if key in self._store:
                self._order.remove(key)
            self._store[key] = list(values)
            self._order.append(key)
            self.misses += 1
            while len(self._order) > self.max_entries:
                old = self._order.pop(0)
                self._store.pop(old, None)
                self.evictions += 1

    @property
    def entries(self) -> int:
        return len(self._store)


def _sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha_file(path: Path) -> str:
    return _sha_bytes(path.read_bytes())


def _source_fingerprint() -> dict:
    files = [
        ROOT / "src/dart_ev/flagship/validation_campaign.py",
        ROOT / "src/dart_ev/flagship/scenario_fingerprint.py",
        ROOT / "src/dart_ev/flagship/independent_forward.py",
        ROOT / "src/dart_ev/realism/online.py",
        ROOT / "src/dart_ev/incremental/index.py",
        ROOT / "src/dart_ev/comparators/snapshot_cache.py",
        ROOT / "src/dart_ev/comparators/selective_demand.py",
    ]
    h = hashlib.sha256()
    listing = {}
    for path in files:
        digest = _sha_file(path)
        listing[path.relative_to(ROOT).as_posix()] = digest
        h.update(digest.encode())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT)).decode().strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(ROOT)).decode()
    return {
        "git_commit": commit,
        "dirty_tree": bool(dirty.strip()),
        "implementation_content_hash": h.hexdigest(),
        "files": listing,
    }


def _reachable_edges(footprint, field, origins, budget, step, limits):
    view = CostView(footprint, field, step, budget, "historical")
    roots = {("start:" + edge, 0) for edge in origins}
    states, arcs, _ = view.expand(roots, limits)
    edges = set()
    for state in states:
        node = state[0]
        if node.startswith("start:"):
            edges.add(node[6:])
        elif not node.startswith("site:"):
            edges.add(node)
    return edges


def _pad_thresholds(values, k):
    out = list(values)
    while len(out) < k:
        out.append(None)
    return out[:k]


def _query_index(index, sources, k):
    out = {}
    for origin, source in sources.items():
        labs = index.labels(source)
        out[origin] = _pad_thresholds([lab.need_wh for lab in labs], k)
    return out


def run_one_method(job: dict) -> dict:
    method = job["method"]
    trace = job["trace"]
    measure_memory = bool(job.get("measure_memory"))
    ctx = build_context()
    samples = ctx["samples"]
    origins = list(trace["origins"])
    budget, step, k = BUDGET, STEP, K
    S = int(trace.get("sites", SITES))
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    issue = 900
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
    fields = []
    for spec in trace["events"]:
        if spec is None:
            fields.append(field0)
        elif spec.get("kind") == "rush":
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", issue))
        else:
            event = {
                "edges": list(spec["edges"]),
                "on": spec["on"],
                "off": spec["off"],
                "speed": spec["speed"],
            }
            fields.append(make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue, (), event))
    limits = ctx["limits"]
    static = static_model_fingerprint(
        topology=topo, fit=ctx["fit"], config=ctx["config"], vehicle=ctx["vehicle"])
    cache_entries = int(job.get("cache_entries", CACHE_ENTRIES))

    outer0 = perf_counter_ns()
    try:
        if method in {"index-topk", "index-rebuild"}:
            holder = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
            sources = holder.sources
            selective = snapshot = demand = None
        else:
            holder = OnlineGraphMaintainer(
                footprint, field0, origins, budget, step, limits, traffic="historical")
            sources = holder.sources
            selective = SelectiveDemandCache(holder.graph, k) if method == "selective-demand" else None
            snapshot = OriginSnapshotCache(max_entries=cache_entries) if method == "snapshot-cache" else None
            demand = DemandDrivenBackward(holder.graph, k) if method == "demand-maintained" else None
    except IndexLimit as err:
        return {"status": "resource_limit", "method": method, "trace_id": trace["trace_id"],
                "states": err.states, "arcs": err.arcs}

    last_answers = None
    current_field = field0
    pending_fields = []
    snapshot_hits = snapshot_misses = snapshot_evict = 0

    def digest_now(field):
        return complete_scenario_digest(
            static_digest=static, field=field, origins=origins,
            budget=budget, step=step, k=k,
        )

    def query():
        nonlocal last_answers, demand, snapshot_hits, snapshot_misses, snapshot_evict
        if method in {"index-topk", "index-rebuild"}:
            out = _query_index(holder.index, sources, k)
            last_answers = out
            return out
        if method == "demand-maintained":
            out = {o: _pad_thresholds([lab.need_wh for lab in demand.labels(s)], k)
                   for o, s in sources.items()}
            last_answers = out
            return out
        if method == "selective-demand":
            selective.sync_from_graph()
            out = {o: _pad_thresholds([lab.need_wh for lab in selective.labels(s)], k)
                   for o, s in sources.items()}
            last_answers = out
            return out
        # snapshot: a complete scenario key is sufficient for a hit.
        scenario_key = digest_now(current_field)
        cached = snapshot.peek_all(scenario_key, origins)
        if cached is not None:
            snapshot_hits = snapshot.hits
            snapshot_misses = snapshot.misses
            snapshot_evict = snapshot.evictions
            out = {o: _pad_thresholds(cached[o], k) for o in origins}
            last_answers = out
            return out
        if pending_fields:
            for fld in pending_fields:
                holder.update(fld, traffic="historical")
            pending_fields.clear()
        backend = DemandDrivenBackward(holder.graph, k)
        out = {}
        for origin, source in sources.items():
            out[origin] = _pad_thresholds([lab.need_wh for lab in backend.labels(source)], k)
        snapshot.store(scenario_key, out)
        snapshot_hits = snapshot.hits
        snapshot_misses = snapshot.misses
        snapshot_evict = snapshot.evictions
        last_answers = out
        return out

    cold_out = query()
    cold_ms = _ms(outer0)
    phase_digests = [_digest_thresholds(cold_out)]
    prefixes = []
    prefix_marks = {1, 5, 10, 25, 50, len(fields)}
    update_ms = query_ms = 0.0
    work = {"recomputed": 0, "changed_signatures": 0, "changed_arcs": 0, "noops": 0}

    for i, field in enumerate(fields):
        current_field = field
        t_upd = perf_counter_ns()
        if method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            st = holder.update(field, traffic="historical", rebuild=True)
        elif method == "snapshot-cache":
            # Defer graph work until a miss requires the current graph.
            pending_fields.append(field)
            st = {"changed_arcs": None, "changed_terminals": None, "recomputed": None,
                  "changed_signatures": None, "dirty": []}
        else:
            st = holder.update(field, traffic="historical")
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or (st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained":
                if effective:
                    demand = DemandDrivenBackward(holder.graph, k)
        update_ms += _ms(t_upd)
        t_q = perf_counter_ns()
        if method == "demand-maintained" and last_answers is not None:
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or (st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0)
            if not effective:
                out = last_answers
            else:
                out = query()
        else:
            out = query()
        query_ms += _ms(t_q)
        phase_digests.append(_digest_thresholds(out))
        if method != "snapshot-cache":
            work["recomputed"] += int(st.get("recomputed") or 0)
            work["changed_signatures"] += int(st.get("changed_signatures") or 0)
            work["changed_arcs"] += int(st.get("changed_arcs") or 0)
            if not ((st.get("changed_arcs") or 0) or (st.get("changed_terminals") or 0) or (st.get("added_states") or 0)):
                work["noops"] += 1
        if (i + 1) in prefix_marks:
            prefixes.append({"prefix": i + 1, "lifecycle_ms": round(cold_ms + update_ms + query_ms, 3)})

    life = cold_ms + update_ms + query_ms
    return {
        "status": "ok",
        "method": method,
        "trace_id": trace["trace_id"],
        "family": trace["family"],
        "role": trace["role"],
        "timing_repeat": job["timing_repeat"],
        "sites": S,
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
        "snapshot_costs": (
            {"hits": snapshot.hits, "misses": snapshot.misses,
             "evictions": snapshot.evictions, "entries": snapshot.entries}
            if method == "snapshot-cache" else None
        ),
        "measure_memory": measure_memory,
        "peak_rss_mib": round(_memory() / 2**20, 3) if measure_memory else None,
        "placement": placement,
        "cache_entries": cache_entries if method == "snapshot-cache" else None,
        "timer": "outer_perf_counter_ns_through_materialization",
    }


def _digest_thresholds(thresholds: dict) -> str:
    blob = json.dumps(
        {str(o): list(v) for o, v in sorted(thresholds.items(), key=lambda x: str(x[0]))},
        separators=(",", ":"),
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def spawn_method_job(job: dict, timeout_s: int = WORKER_TIMEOUT_S) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "dart_ev.flagship.validation_campaign", "--worker"],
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


def _origin_sets():
    ctx = build_context()
    pool = list(ctx["samples"][8] if 8 in ctx["samples"] else ctx["samples"][4])
    sets = []
    for i in range(PRIMARY_N):
        rot = pool[i % len(pool):] + pool[: i % len(pool)]
        sets.append(rot[:ORIGINS_N])
    return sets


def design_traces(*, smoke: bool = False) -> dict:
    ctx = build_context()
    samples = ctx["samples"]
    origin_sets = _origin_sets()
    # Timing-blind eligibility from the first origin set on the unperturbed field.
    origins0 = origin_sets[0]
    base_topo, placement = _site_topology(
        ctx, SITES, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins0)
    footprint = OnlineFootprint(topo)
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    reachable = sorted(_reachable_edges(footprint, field0, origins0, BUDGET, STEP, ctx["limits"]))
    # Prefer named corridor edges if reachable, else other reachable roads.
    corridor_edges = []
    for name in ("U1", "U2"):
        corridor_edges.extend(ctx["topology"]["corridors"][name]["edges"])
    eligible = [e for e in corridor_edges if e in reachable] or reachable[:8]
    if len(eligible) < 2:
        eligible = reachable[:8]
    traces = []
    n_primary = 2 if smoke else PRIMARY_N
    for i in range(n_primary):
        rng = random.Random(SEED_NAMESPACE + 1009 * (i + 1))
        origins = origin_sets[i % len(origin_sets)] if not smoke else origins0
        edge = eligible[i % len(eligible)]
        events = []
        used = set()
        n_rev = 12 if smoke else REVISIONS
        # Timing-blind occupancy: restrict windows to times when the edge is reachable.
        topo_i = topology_with_origins(
            _site_topology(ctx, SITES, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])[0],
            origins,
        )
        fp_i = OnlineFootprint(topo_i)
        field_i = make_field(topo_i, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
        view = CostView(fp_i, field_i, STEP, BUDGET, "historical")
        states, _, _ = view.expand({("start:" + e, 0) for e in origins}, ctx["limits"])
        layers = sorted({s[1] for s in states if s[0] == edge or s[0] == "start:" + edge})
        if layers:
            t_lo = 900 + STEP * min(layers)
            t_hi = 900 + STEP * (max(layers) + 1)
        else:
            t_lo, t_hi = 900 + 15, 900 + 90
        span = max(STEP, t_hi - t_lo)
        for r in range(n_rev):
            # Unique inputs whose windows intersect reachable occupancy.
            on = t_lo - (r % 5)
            off = t_hi + ((r * 3 + i) % 7)
            speed = round(1.0 + 0.1 * ((r + i) % 8), 3)
            spec = {"edges": [edge], "on": int(on), "off": int(off), "speed": speed, "kind": "local"}
            key = (tuple(spec["edges"]), spec["on"], spec["off"], spec["speed"])
            bump = 0
            while key in used:
                bump += 1
                spec["off"] = int(off + bump)
                key = (tuple(spec["edges"]), spec["on"], spec["off"], spec["speed"])
            used.add(key)
            events.append(spec)
        traces.append({
            "trace_id": f"val1-primary-{i:02d}",
            "role": "primary",
            "family": "unique_local",
            "seed": SEED_NAMESPACE + 1009 * (i + 1),
            "origins": origins,
            "sites": SITES,
            "revisions": n_rev,
            "eligible_edge": edge,
            "events": events,
        })
    if not smoke:
        control_ids = [t["trace_id"] for t in traces[:CONTROL_N]]
        for j, base in enumerate(traces[:CONTROL_N]):
            # repeated-input control: two alternating unique local events
            a, b = base["events"][0], base["events"][1]
            events = [a if r % 2 == 0 else b for r in range(REVISIONS)]
            traces.append({
                "trace_id": f"val1-repeat-{j:02d}",
                "role": "control",
                "family": "repeated_input",
                "seed": base["seed"],
                "origins": base["origins"],
                "sites": SITES,
                "revisions": REVISIONS,
                "matched_primary": base["trace_id"],
                "events": events,
            })
            mixed = []
            for r in range(REVISIONS):
                mod = r % 4
                if mod == 0:
                    mixed.append(base["events"][r % len(base["events"])])
                elif mod == 2:
                    mixed.append({"kind": "rush"})
                else:
                    mixed.append(None)
            traces.append({
                "trace_id": f"val1-mixed-{j:02d}",
                "role": "control",
                "family": "mixed_local_broad",
                "seed": base["seed"],
                "origins": base["origins"],
                "sites": SITES,
                "revisions": REVISIONS,
                "matched_primary": base["trace_id"],
                "events": mixed,
            })
        traces.append({
            "trace_id": "val1-noop-smoke",
            "role": "control",
            "family": "noop",
            "seed": SEED_NAMESPACE,
            "origins": origin_sets[0],
            "sites": SITES,
            "revisions": 10,
            "events": [None] * 10,
        })
        # sensitivity inventory on matched controls (repeated family)
        for j, base in enumerate(traces[:CONTROL_N]):
            a, b = base["events"][0], base["events"][1]
            events = [a if r % 2 == 0 else b for r in range(REVISIONS)]
            traces.append({
                "trace_id": f"val1-sites10-{j:02d}",
                "role": "sensitivity",
                "family": "inventory_10",
                "seed": base["seed"],
                "origins": base["origins"],
                "sites": 10,
                "revisions": REVISIONS,
                "matched_primary": base["trace_id"],
                "events": events,
            })
    return {
        "eligible_edges": eligible,
        "reachable_edge_count": len(reachable),
        "placement": placement,
        "traces": traces,
        "control_primary_ids": [t["trace_id"] for t in traces if t["role"] == "primary"][:CONTROL_N],
    }


def freeze_study(*, reduced: bool = False) -> dict:
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    design = design_traces(smoke=False)
    protocol = {
        "id": "flagship-validation-v1",
        "status": "frozen",
        "study": "prospective_after_historical_review",
        "not_a_relabel_of_phase2_holdout": True,
        "seed_namespace": SEED_NAMESPACE,
        "budget_s": BUDGET,
        "step_s": STEP,
        "k": K,
        "origins": ORIGINS_N,
        "sites_primary": SITES,
        "revisions": REVISIONS,
        "timing_repeats": REPEATS,
        "methods": METHODS,
        "snapshot_source_entries": CACHE_ENTRIES,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "wall_budget_s": 6 * 3600,
        "primary_endpoint": "median_over_primary_traces(min_competitor_median_time / index_median_time)",
        "primary_target_effective_transitions": 50,
        "reduced": reduced,
        "hypotheses": [
            "Unique local revisions with many effective graph edits favor incremental repair over rebuild.",
            "Repeated identical inputs favor snapshot reuse; larger cache capacity can erase local gaps.",
            "Mixed local/broad revisions can favor snapshot or rebuild.",
        ],
        "failure_rules": [
            "stop_on_threshold_mismatch",
            "retain_timeouts_and_failures",
            "no_post_timing_trace_replacement",
        ],
        "n_traces": len(design["traces"]),
    }
    proto_path = CFG_DIR / "protocol.json"
    traces_path = CFG_DIR / "traces.json"
    proto_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    traces_path.write_text(json.dumps(design, indent=2) + "\n", encoding="utf-8")
    jobs = []
    for trace in design["traces"]:
        methods = list(METHODS)
        if trace["role"] == "sensitivity":
            methods = ["index-topk", "index-rebuild"]
        repeats = 1 if trace["family"] == "noop" else REPEATS
        for rep in range(repeats):
            rng = random.Random(trace["seed"] + 19 * rep)
            order = list(methods)
            rng.shuffle(order)
            for method in order:
                jobs.append({
                    "job_id": f"{trace['trace_id']}__{method}__r{rep}",
                    "method": method,
                    "trace": trace,
                    "timing_repeat": rep,
                    "measure_memory": rep == 0,
                    "cache_entries": CACHE_ENTRIES,
                })
    manifest = {
        "protocol_sha256": _sha_file(proto_path),
        "traces_sha256": _sha_file(traces_path),
        "n_jobs": len(jobs),
        "jobs": [{"job_id": j["job_id"], "method": j["method"], "trace_id": j["trace"]["trace_id"],
                  "timing_repeat": j["timing_repeat"]} for j in jobs],
        "source": _source_fingerprint(),
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "analysis_script": "src/dart_ev/flagship/validation_campaign.py",
    }
    (CFG_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"protocol": protocol, "design": design, "jobs": jobs, "manifest": manifest}


def _env_record():
    return {
        "os": platform.platform(),
        "python": sys.version,
        "processor": platform.processor(),
        "machine": platform.machine(),
        "command": " ".join(sys.argv),
    }


def run_study(*, resume: bool = False, run_id: str | None = None, max_jobs: int | None = None,
              wall_budget_s: float = 6 * 3600):
    frozen = freeze_study() if not (CFG_DIR / "manifest.json").exists() else {
        "protocol": json.loads((CFG_DIR / "protocol.json").read_text(encoding="utf-8")),
        "design": json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8")),
        "manifest": json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8")),
        "jobs": None,
    }
    if frozen["jobs"] is None:
        # rebuild jobs from frozen traces
        jobs = []
        for trace in frozen["design"]["traces"]:
            methods = list(METHODS) if trace["role"] != "sensitivity" else ["index-topk", "index-rebuild"]
            repeats = 1 if trace["family"] == "noop" else REPEATS
            for rep in range(repeats):
                rng = random.Random(trace["seed"] + 19 * rep)
                order = list(methods)
                rng.shuffle(order)
                for method in order:
                    jobs.append({
                        "job_id": f"{trace['trace_id']}__{method}__r{rep}",
                        "method": method,
                        "trace": trace,
                        "timing_repeat": rep,
                        "measure_memory": rep == 0,
                        "cache_entries": CACHE_ENTRIES,
                    })
        frozen["jobs"] = jobs
    run_id = run_id or datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")
    out = OUT_ROOT / run_id
    out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "rows.jsonl"
    done = set()
    rows = []
    if resume and rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            rows.append(row)
            if row.get("status") == "ok":
                done.add((row["trace_id"], row["method"], row["timing_repeat"]))
    source_now = _source_fingerprint()
    protocol_sha = _sha_file(CFG_DIR / "protocol.json")
    traces_sha = _sha_file(CFG_DIR / "traces.json")
    if protocol_sha != frozen["manifest"]["protocol_sha256"] or traces_sha != frozen["manifest"]["traces_sha256"]:
        raise RuntimeError("frozen protocol or traces hash mismatch; refuse to run")
    prov_path = out / "provenance.json"
    if resume and prov_path.exists() and rows_path.exists():
        prior = json.loads(prov_path.read_text(encoding="utf-8"))
        if prior.get("source", {}).get("implementation_content_hash") != source_now["implementation_content_hash"]:
            raise RuntimeError("implementation hash changed; start a new run ID")
        if prior.get("protocol_sha256") != protocol_sha or prior.get("traces_sha256") != traces_sha:
            raise RuntimeError("resume refused: protocol or traces hash mismatch")
    prov_path.write_text(json.dumps({
        "run_id": run_id,
        "source": source_now,
        "environment": _env_record(),
        "protocol_sha256": protocol_sha,
        "traces_sha256": traces_sha,
        "worker_timeout_s": WORKER_TIMEOUT_S,
        "resume": resume,
        "snapshot_policy": "complete_scenario_key_hit_without_graph_update",
    }, indent=2) + "\n", encoding="utf-8")
    t0 = perf_counter_ns()
    fail_closed = False
    jobs = frozen["jobs"]
    if max_jobs is not None:
        jobs = jobs[:max_jobs]
    for i, job in enumerate(jobs):
        key = (job["trace"]["trace_id"], job["method"], job["timing_repeat"])
        if key in done:
            continue
        if (perf_counter_ns() - t0) / 1e9 > wall_budget_s:
            print("WALL BUDGET", flush=True)
            break
        print(f"[{i+1}/{len(jobs)}] {job['job_id']}", flush=True)
        try:
            row = spawn_method_job(job)
        except subprocess.TimeoutExpired:
            row = {"status": "timeout", "method": job["method"], "trace_id": job["trace"]["trace_id"],
                   "timing_repeat": job["timing_repeat"]}
        rows.append(row)
        with rows_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        if row.get("status") not in {"ok", "resource_limit", "timeout"}:
            print(" FAIL", row.get("status"), str(row.get("stderr", ""))[:200], flush=True)
            fail_closed = True
            break
        if row.get("status") == "ok":
            peers = [
                r for r in rows
                if r.get("status") == "ok"
                and r.get("trace_id") == row["trace_id"]
                and r.get("timing_repeat") == row["timing_repeat"]
            ]
            ref = next((r for r in peers if r["method"] == "index-rebuild"), peers[0])
            if row["phase_digests"] != ref["phase_digests"] or row["thresholds_final"] != ref["thresholds_final"]:
                print(" FAIL threshold mismatch", row["trace_id"], row["method"], flush=True)
                fail_closed = True
                break
    summary = analyze_rows(rows, expected_jobs=frozen["manifest"]["jobs"], traces=frozen["design"]["traces"])
    summary["fail_closed"] = fail_closed or summary.get("status") != "OK"
    summary["run_id"] = run_id
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def analyze_rows(rows, expected_jobs=None, traces=None):
    from dart_ev.flagship.v2_audit import verify_campaign_rows

    if expected_jobs is None and (CFG_DIR / "manifest.json").is_file():
        expected_jobs = json.loads((CFG_DIR / "manifest.json").read_text(encoding="utf-8"))["jobs"]
    if traces is None and (CFG_DIR / "traces.json").is_file():
        traces = json.loads((CFG_DIR / "traces.json").read_text(encoding="utf-8"))["traces"]
    verify = None
    if expected_jobs is not None and traces is not None:
        verify = verify_campaign_rows(
            rows,
            jobs=expected_jobs,
            traces=traces,
            methods_for_trace=lambda trace: (
                ["index-topk", "index-rebuild"] if trace.get("role") == "sensitivity" else list(METHODS)
            ),
            expected_revisions=lambda trace: int(trace.get("revisions") or len(trace.get("events") or [])),
        )
    ok = [r for r in rows if r.get("status") == "ok"]
    # cross-check finals
    groups = defaultdict(list)
    for r in ok:
        groups[(r["trace_id"], r["timing_repeat"])].append(r)
    mismatches = []
    for key, grp in groups.items():
        by_m = {r["method"]: r for r in grp}
        if "index-rebuild" not in by_m:
            mismatches.append({"trace_id": key[0], "rep": key[1], "method": "missing-rebuild"})
            continue
        ref = by_m["index-rebuild"]
        for m, row in by_m.items():
            if row["thresholds_final"] != ref["thresholds_final"] or row.get("phase_digests") != ref.get("phase_digests"):
                mismatches.append({"trace_id": key[0], "rep": key[1], "method": m})
    life = defaultdict(list)
    for r in ok:
        life[(r["trace_id"], r["method"])].append(r["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    families = {}
    per_trace = []
    traces = sorted({r["trace_id"] for r in ok})
    for tid in traces:
        sample = next(r for r in ok if r["trace_id"] == tid)
        if (tid, "index-topk") not in life_med:
            continue
        t_idx = life_med[(tid, "index-topk")]
        expected_methods = METHODS if sample.get("role") != "sensitivity" else ["index-topk", "index-rebuild"]
        if any((tid, m) not in life_med for m in expected_methods):
            continue
        others = {m: life_med[(tid, m)] for m in expected_methods if m != "index-topk"}
        if not others:
            continue
        fastest_m = min(others, key=others.get)
        ratio = others[fastest_m] / t_idx
        rec = {
            "trace_id": tid,
            "family": sample["family"],
            "role": sample["role"],
            "index_ms": t_idx,
            "fastest_method": fastest_m,
            "fastest_over_index": ratio,
            "named": {m: others[m] / t_idx for m in others},
            "method_ms": {**others, "index-topk": t_idx},
        }
        per_trace.append(rec)
        families.setdefault(sample["family"], []).append(rec)
    family_stats = []
    for fam, recs in families.items():
        ratios = [r["fastest_over_index"] for r in recs]
        wins = sum(1 for x in ratios if x > 1)
        losses = sum(1 for x in ratios if x < 1)
        family_stats.append({
            "family": fam,
            "n": len(recs),
            "median_fastest_over_index": statistics.median(ratios),
            "wins": wins,
            "losses": losses,
            "ties": len(recs) - wins - losses,
            "range": [min(ratios), max(ratios)],
        })
        if fam == "unique_local" and len(ratios) >= 2:
            rng = random.Random(SEED_NAMESPACE)
            boots = []
            for _ in range(10000):
                sample = [ratios[rng.randrange(len(ratios))] for _ in ratios]
                boots.append(statistics.median(sample))
            boots.sort()
            family_stats[-1]["bootstrap_median_95"] = [boots[249], boots[9749]]
            family_stats[-1]["bootstrap_note"] = (
                "Paired trace-level resample of the primary ratio. "
                "Traces share corridors and origin pools; interval is descriptive."
            )
            loo = []
            for i in range(len(ratios)):
                rest = ratios[:i] + ratios[i + 1:]
                loo.append(statistics.median(rest))
            family_stats[-1]["leave_one_trace_out_median_range"] = [min(loo), max(loo)]
    verify_failed = bool(verify and verify["status"] != "VERIFIED")
    return {
        "n_rows": len(rows),
        "n_ok": len(ok),
        "mismatches": mismatches,
        "status": "FAIL_CLOSED" if mismatches or verify_failed else "OK",
        "verify": None if verify is None else {"status": verify["status"], "errors": verify["errors"][:20]},
        "family_stats": family_stats,
        "per_trace": per_trace,
    }


def smoke():
    design = design_traces(smoke=True)
    trace = design["traces"][0]
    results = []
    for method in METHODS:
        job = {
            "method": method,
            "trace": trace,
            "timing_repeat": 0,
            "measure_memory": False,
            "cache_entries": CACHE_ENTRIES,
        }
        print("SMOKE", method, flush=True)
        row = spawn_method_job(job, timeout_s=WORKER_TIMEOUT_S)
        results.append(row)
        print(" ", row.get("status"), row.get("lifecycle_ms"), flush=True)
    finals = [r.get("thresholds_final") for r in results if r.get("status") == "ok"]
    agree = len(finals) == len(METHODS) and all(f == finals[0] for f in finals)
    out = OUT_ROOT / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    payload = {"agree": agree, "rows": results, "eligible_edges": design["eligible_edges"]}
    (out / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def worker_main():
    job = json.loads(sys.stdin.read())
    row = run_one_method(job)
    sys.stdout.write(json.dumps(row))


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker_main()
    else:
        print(json.dumps(smoke(), indent=2)[:500])
