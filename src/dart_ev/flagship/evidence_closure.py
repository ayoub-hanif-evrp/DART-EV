"""Phase 3 Part A — bounded evidence closure (correctness, characterization, provenance).

Does not modify Phase 2 timing records. Fail-closed on intermediate threshold mismatch.
"""

from __future__ import annotations

import hashlib
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.comparators.snapshot_cache import BoundedSnapshotCache, semantic_graph_digest
from dart_ev.flagship.confirmatory import (
    METHODS,
    TRACES_PATH,
    _field_sequence,
    _peak_mib,
    _sha_file,
    spawn_method_job,
)
from dart_ev.flagship.scenario_digest import scenario_content_digest, topology_token
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins, _query_maintained
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _ms, _site_topology, build_context

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "flagship" / "evidence_closure"
CFG = ROOT / "configs" / "flagship" / "confirmatory_phase2.yaml"
ROWS = ROOT / "results" / "flagship" / "confirmatory" / "rows.jsonl"

# Predeclared tractable oracle subset (short stratum + first nonrepeating).
ORACLE_TRACE_IDS = [
    "flagship-h2-short_reopen_noop-00",
    "flagship-h2-short_reopen_noop-01",
    "flagship-h2-short_reopen_noop-02",
    "flagship-h2-nonrepeating_local-00",
]

# Predeclared memory panel traces (rep 0 only, all methods isolated).
MEMORY_TRACE_IDS = [
    "flagship-h2-repeating_local-00",
    "flagship-h2-nonrepeating_local-00",
    "flagship-h2-short_reopen_noop-00",
]


def _digest_thresholds(thresholds: dict) -> str:
    blob = json.dumps(
        {str(o): list(v) for o, v in sorted(thresholds.items(), key=lambda x: str(x[0]))},
        separators=(",", ":"),
    )
    return hashlib.sha256(blob.encode()).hexdigest()


def _load_traces():
    return json.loads(TRACES_PATH.read_text(encoding="utf-8"))


def _setup(trace):
    ctx = build_context()
    samples = ctx["samples"]
    n_origins = int(trace["origins"])
    origins = list(samples[n_origins] if n_origins in samples else samples[list(samples)[0]])
    origins = list(origins)[:n_origins]
    budget, step, k = 300, 5, 2
    S = 3
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0]
    )
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    issue = 900
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", issue)
    fields = _field_sequence(ctx, topo, trace, field0, issue, budget)
    return {
        "ctx": ctx,
        "topo": topo,
        "footprint": footprint,
        "origins": origins,
        "budget": budget,
        "step": step,
        "k": k,
        "field0": field0,
        "fields": fields,
        "limits": ctx["limits"],
        "placement": placement,
        "issue": issue,
    }


def replay_trace_correctness(trace: dict, *, collect_char: bool = True) -> dict:
    """Replay one frozen trace; record per-revision thresholds for all methods."""
    env = _setup(trace)
    topo, origins, budget, step, k = env["topo"], env["origins"], env["budget"], env["step"], env["k"]
    field0, fields, limits = env["field0"], env["fields"], env["limits"]
    footprint = env["footprint"]

    sequences = {}
    digests = {}
    char = []
    scenario_keys = []
    graph_digests_idx = []

    for method in METHODS:
        try:
            if method in {"index-topk", "index-rebuild"}:
                holder = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
                sources = holder.sources
            else:
                holder = OnlineGraphMaintainer(
                    footprint, field0, origins, budget, step, limits, traffic="historical"
                )
                sources = holder.sources
                selective = SelectiveDemandCache(holder.graph, k) if method == "selective-demand" else None
                snapshot = BoundedSnapshotCache(max_entries=32) if method == "snapshot-cache" else None
                demand = DemandDrivenBackward(holder.graph, k) if method == "demand-maintained" else None
        except IndexLimit as err:
            return {"status": "resource_limit", "trace_id": trace["trace_id"], "method": method,
                    "states": err.states, "arcs": err.arcs}

        current_field = field0
        seq = []

        def query():
            if method == "index-topk":
                out, _, _ = _query_maintained(holder.index, sources, "index-topk", k)
                return {o: list(v) for o, v in out.items()}
            if method == "index-rebuild":
                out, _, _ = _query_maintained(holder.index, sources, "index-rebuild", k)
                return {o: list(v) for o, v in out.items()}
            if method == "demand-maintained":
                return {o: [lab.need_wh for lab in demand.labels(s)] for o, s in sources.items()}
            if method == "selective-demand":
                return {o: [lab.need_wh for lab in selective.labels(s)] for o, s in sources.items()}
            dig = scenario_content_digest(
                topology=topo, field=current_field, origins=origins,
                budget=budget, step=step, k=k,
            )
            return snapshot.query_batch(holder.graph, sources, k, content_digest=dig)

        out0 = query()
        seq.append({"phase": "cold", "thresholds": out0, "digest": _digest_thresholds(out0)})
        for i, field in enumerate(fields):
            current_field = field
            if method == "index-topk":
                st = holder.update(field, traffic="historical", rebuild=False)
            elif method == "index-rebuild":
                st = holder.update(field, traffic="historical", rebuild=True)
            else:
                st = holder.update(field, traffic="historical")
                if method == "selective-demand":
                    selective.observe_apply(set(st.get("dirty") or []), None)
                if method == "demand-maintained":
                    demand = DemandDrivenBackward(holder.graph, k)
            out = query()
            entry = {
                "phase": i,
                "thresholds": out,
                "digest": _digest_thresholds(out),
                "changed_arcs": st.get("changed_arcs"),
                "changed_terminals": st.get("changed_terminals"),
                "recomputed": st.get("recomputed"),
                "changed_signatures": st.get("changed_signatures"),
                "added_states": st.get("added_states"),
                "mode": st.get("mode"),
            }
            seq.append(entry)
            if collect_char and method == "index-topk":
                sk = scenario_content_digest(
                    topology=topo, field=field, origins=origins,
                    budget=budget, step=step, k=k,
                )
                scenario_keys.append(sk)
                try:
                    gd = semantic_graph_digest(holder.index.graph)
                except Exception:
                    gd = None
                graph_digests_idx.append(gd)
                char.append({
                    "revision": i,
                    "scenario_key": sk,
                    "graph_digest": gd,
                    "changed_arcs": st.get("changed_arcs") or 0,
                    "changed_terminals": st.get("changed_terminals") or 0,
                    "recomputed": st.get("recomputed") or 0,
                    "changed_signatures": st.get("changed_signatures") or 0,
                    "added_states": st.get("added_states") or 0,
                    "mode": st.get("mode"),
                    "noop": (
                        (st.get("changed_arcs") or 0) == 0
                        and (st.get("changed_terminals") or 0) == 0
                        and (st.get("added_states") or 0) == 0
                    ),
                })
        sequences[method] = seq
        digests[method] = [e["digest"] for e in seq]

    # Cross-method equality of digests vs rebuild
    ref = digests["index-rebuild"]
    mismatches = []
    for method, digs in digests.items():
        if method == "index-rebuild":
            continue
        for i, (a, b) in enumerate(zip(digs, ref)):
            if a != b:
                mismatches.append({
                    "method": method,
                    "phase": "cold" if i == 0 else i - 1,
                    "digest_method": a,
                    "digest_rebuild": b,
                    "thresholds_method": sequences[method][i]["thresholds"],
                    "thresholds_rebuild": sequences["index-rebuild"][i]["thresholds"],
                })
                break  # first mismatch per method

    distinct_scenario = len(set(scenario_keys))
    distinct_graph = len(set(g for g in graph_digests_idx if g is not None))
    n_noop = sum(1 for c in char if c["noop"])
    n_changed_samples = sum(1 for c in char if (c["changed_arcs"] or 0) > 0 or (c["changed_terminals"] or 0) > 0)

    return {
        "status": "ok" if not mismatches else "MISMATCH",
        "trace_id": trace["trace_id"],
        "stratum": trace["stratum"],
        "seed": trace["seed"],
        "n_revisions": len(fields),
        "digest_sequences": digests,
        "mismatches": mismatches,
        "characterization": {
            "nominal_revisions": len(fields),
            "distinct_scenario_keys": distinct_scenario,
            "distinct_graph_digests": distinct_graph,
            "revisions_with_arc_or_terminal_change": n_changed_samples,
            "noop_revisions": n_noop,
            "sum_changed_arcs": sum(c["changed_arcs"] for c in char),
            "sum_added_states": sum(c["added_states"] for c in char),
            "sum_recomputed": sum(c["recomputed"] for c in char),
            "sum_changed_signatures": sum(c["changed_signatures"] for c in char),
            "per_revision": char,
        } if collect_char else None,
        # omit full threshold tables in summary path; stored separately when needed
    }


def oracle_check(trace: dict) -> dict:
    """Independent demand-driven all-sites-style check on current maintained graph vs rebuild."""
    env = _setup(trace)
    field0, fields = env["field0"], env["fields"]
    footprint, origins = env["footprint"], env["origins"]
    budget, step, k, limits = env["budget"], env["step"], env["k"], env["limits"]
    idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
    maint = OnlineGraphMaintainer(footprint, field0, origins, budget, step, limits)
    demand = DemandDrivenBackward(maint.graph, k)
    mismatches = []
    phases = ["cold"] + list(range(len(fields)))
    # cold
    out_idx, _, _ = _query_maintained(idx.index, idx.sources, "index-topk", k)
    out_dem = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in maint.sources.items()}
    if {o: list(v) for o, v in out_idx.items()} != out_dem:
        mismatches.append({"phase": "cold", "index": out_idx, "demand": out_dem})
    for i, field in enumerate(fields):
        idx.update(field, traffic="historical", rebuild=True)
        maint.update(field, traffic="historical")
        demand = DemandDrivenBackward(maint.graph, k)
        out_idx, _, _ = _query_maintained(idx.index, idx.sources, "index-rebuild", k)
        out_dem = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in maint.sources.items()}
        a = {o: list(v) for o, v in out_idx.items()}
        if a != out_dem:
            mismatches.append({"phase": i, "index": a, "demand": out_dem})
            break
    return {
        "trace_id": trace["trace_id"],
        "ok": len(mismatches) == 0,
        "n_phases_checked": 1 + len(fields),
        "mismatches": mismatches[:3],
        "oracle": "DemandDrivenBackward on independently maintained graph vs index-rebuild queries",
    }


def audit_scenario_digest() -> dict:
    """Document validity assumptions and strengthen topology token if needed."""
    from dart_ev.flagship import scenario_digest as sd

    omissions = [
        "topology_token hashes only n_roads, road_ids_head[:32], and station (edge,site,arrival); "
        "not full road geometry, speeds, turns, corridors, or connectors",
        "field payload uses recent meta (n, head keys) not full recent aggregates",
        "fit/calibration object not hashed beyond what Field.condition/event encode",
        "vehicle dynamics beyond capacity_wh omitted (mass, drag, etc.)",
        "energy model coefficients (distance_wh_per_m, ticks_per_wh) omitted",
    ]
    assumptions = [
        "Within a frozen confirmatory campaign, topology is fixed except origin attachment",
        "Vehicle, config, fit, budget, step, k, traffic mode are campaign constants",
        "Only Field.condition / Field.event (restriction) vary across revisions of a trace",
        "Under those restrictions, scenario_content_digest distinguishes forecast inputs that "
        "deterministically induce the reachable CostView graph for the campaign",
        "Outside those restrictions, scenario keys may collide; use semantic_graph_digest",
    ]
    # Cross-check on one setup: equal scenario keys ⇒ equal graph digests across a repeating cycle
    traces = _load_traces()
    t = next(x for x in traces if x["trace_id"] == "flagship-h2-repeating_local-00")
    env = _setup(t)
    keys, graphs, outs = [], [], []
    footprint = env["footprint"]
    maint = OnlineGraphMaintainer(
        footprint, env["field0"], env["origins"], env["budget"], env["step"], env["limits"]
    )
    demand = DemandDrivenBackward(maint.graph, env["k"])
    current = env["field0"]
    for i, field in enumerate(env["fields"][:20]):
        current = field
        maint.update(field, traffic="historical")
        demand = DemandDrivenBackward(maint.graph, env["k"])
        sk = scenario_content_digest(
            topology=env["topo"], field=field, origins=env["origins"],
            budget=env["budget"], step=env["step"], k=env["k"],
        )
        gd = semantic_graph_digest(maint.graph)
        out = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in maint.sources.items()}
        keys.append(sk)
        graphs.append(gd)
        outs.append(_digest_thresholds(out))
    by_key = defaultdict(set)
    for sk, gd, od in zip(keys, graphs, outs):
        by_key[sk].add((gd, od))
    collisions = {k: list(v) for k, v in by_key.items() if len(v) > 1}

    # Minimal correction: include full sorted road id list length already; add turns count + station full
    # Deposit strengthened digest function as supplementary — implemented in scenario_digest_v2
    return {
        "omissions": omissions,
        "validity_assumptions": assumptions,
        "cross_check_repeating_local_00_first_20": {
            "distinct_scenario_keys": len(set(keys)),
            "distinct_graph_digests": len(set(graphs)),
            "distinct_output_digests": len(set(outs)),
            "scenario_key_collisions_with_divergent_graph_or_output": collisions,
            "ok": len(collisions) == 0,
        },
        "correction": (
            "topology_token_v2 adds n_turns, full sorted road_ids (not head-only), "
            "and station list; campaign constants remain external. "
            "Phase 2 timing rows unchanged; supplementary snapshot timing optional."
        ),
    }


def strengthen_topology_token(topology: dict) -> str:
    roads = topology.get("roads") or {}
    turns = topology.get("turns") or {}
    stations = topology.get("stations") or []
    payload = {
        "road_ids": sorted(roads),
        "n_turns": len(turns),
        "stations": [
            (s.get("edge"), s.get("site"), s.get("arrival_pos_m"))
            for s in stations
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def provenance() -> dict:
    protocol_sha = _sha_file(CFG)
    traces_sha = _sha_file(TRACES_PATH)
    rows_sha = _sha_file(ROWS)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT)).decode().strip()
    # Reconstruct execution tree: Phase 2 clean restart used f8e0fd9 tree + uncommitted
    # OnlineIndex._append revision sync and confirmatory seed/hash stability fixes.
    online = (ROOT / "src/dart_ev/realism/online.py").read_bytes()
    conf = (ROOT / "src/dart_ev/flagship/confirmatory.py").read_bytes()
    snap = (ROOT / "src/dart_ev/comparators/snapshot_cache.py").read_bytes()
    scen = (ROOT / "src/dart_ev/flagship/scenario_digest.py").read_bytes()
    exec_blob = online + conf + snap + scen
    exec_hash = hashlib.sha256(exec_blob).hexdigest()
    # Sample implementation_commit from rows
    row0 = json.loads(ROWS.read_text(encoding="utf-8").splitlines()[0])
    return {
        "protocol_freeze_commit": "f8e0fd9 (preflight runner + protocol YAML content)",
        "deposited_implementation_commit_in_rows": row0.get("implementation_commit"),
        "results_publication_commit": commit,
        "execution_note": (
            "Clean Phase 2 restart ran after the OnlineIndex._append revision-sync repair "
            "and SHA-256 seed stability fix, which were not yet committed when "
            "implementation_commit was stamped as f8e0fd9 by freeze_protocol. "
            "Timing semantics match the repaired tree; do not equate stamp with exclusive "
            "f8e0fd9 source."
        ),
        "executing_source_hash_sha256": exec_hash,
        "executing_source_hash_covers": [
            "src/dart_ev/realism/online.py",
            "src/dart_ev/flagship/confirmatory.py",
            "src/dart_ev/comparators/snapshot_cache.py",
            "src/dart_ev/flagship/scenario_digest.py",
        ],
        "protocol_sha256": protocol_sha,
        "holdout_traces_sha256": traces_sha,
        "rows_jsonl_sha256": rows_sha,
        "worker_timeout_configured_s": 180,
        "worker_timeout_operational_floor_s": 600,
        "timeout_disclosure": (
            "Frozen protocol lists worker_timeout_s=180; clean restart used "
            "max(600, protocol) operational floor. Do not claim 180s was strictly enforced."
        ),
        "incidents_preserved": [
            "results/flagship/confirmatory/CORRECTNESS_INCIDENT_mixed_revision.md",
            "results/flagship/confirmatory/archive_partial_hash_incident/",
        ],
    }


def memory_panel() -> dict:
    traces = {t["trace_id"]: t for t in _load_traces()}
    rows = []
    for tid in MEMORY_TRACE_IDS:
        trace = traces[tid]
        for method in METHODS:
            job = {
                "job_id": f"mem__{tid}__{method}",
                "method": method,
                "trace": trace,
                "timing_repeat": 0,
                "budget_s": 300,
                "step_s": 5,
                "k": 2,
                "measure_memory": True,
                "implementation_commit": "evidence_closure_memory",
                "protocol_sha256": _sha_file(CFG),
            }
            print(f"MEM {tid} {method}", flush=True)
            row = spawn_method_job(job, timeout_s=600)
            # Enrich with graph size from a lightweight in-process probe for index methods
            enrich = {}
            if row.get("status") == "ok":
                env = _setup(trace)
                try:
                    if method in {"index-topk", "index-rebuild"}:
                        idx = OnlineIndex(
                            env["footprint"], env["field0"], env["origins"],
                            env["budget"], env["step"], env["limits"], k=env["k"],
                        )
                        for field in env["fields"]:
                            idx.update(field, traffic="historical", rebuild=(method == "index-rebuild"))
                        enrich = {
                            "states": len(idx.index.graph.states),
                            "arcs": len(idx.index.graph.arcs),
                            "retained_labels": sum(len(r) for r in idx.index.rows),
                            "cache_entries": None,
                        }
                    else:
                        maint = OnlineGraphMaintainer(
                            env["footprint"], env["field0"], env["origins"],
                            env["budget"], env["step"], env["limits"],
                        )
                        snap = BoundedSnapshotCache(max_entries=32) if method == "snapshot-cache" else None
                        sel = SelectiveDemandCache(maint.graph, env["k"]) if method == "selective-demand" else None
                        for field in env["fields"]:
                            st = maint.update(field, traffic="historical")
                            if sel is not None:
                                sel.observe_apply(set(st.get("dirty") or []), None)
                            if snap is not None:
                                dig = scenario_content_digest(
                                    topology=env["topo"], field=field, origins=env["origins"],
                                    budget=env["budget"], step=env["step"], k=env["k"],
                                )
                                snap.query_batch(maint.graph, maint.sources, env["k"], content_digest=dig)
                        enrich = {
                            "states": len(maint.graph.states),
                            "arcs": len(maint.graph.arcs),
                            "retained_labels": None,
                            "cache_entries": (len(snap._store) if snap is not None else None),
                        }
                except Exception as exc:
                    enrich = {"enrich_error": str(exc)[:200]}
            rows.append({
                "trace_id": tid,
                "method": method,
                "status": row.get("status"),
                "peak_rss_mib": row.get("peak_rss_mib"),
                "lifecycle_ms_note": "supplementary memory run; not Phase-2 timing",
                **enrich,
            })
    return {
        "status": "ok",
        "disclosure": (
            "Peak RSS from isolated workers with measure_memory; retained_labels are "
            "index row cardinalities; cache_entries are snapshot map sizes; not interchangeable."
        ),
        "rows": rows,
    }


def intas_supplementary() -> dict:
    """Separately timed complete lifecycles on InTAS (cold+update+query per method)."""
    from dart_ev.flagship.intas_lifecycle import (
        TOPO, _minimal_fit, _config, _vehicle, OUT as INTAS_OUT,
    )
    from dart_ev.realism.models import Field

    topology = json.loads(TOPO.read_text(encoding="utf-8"))
    origins = list(topology["origins"])[:4]
    topo = topology_with_origins(topology, origins)
    fit, config, vehicle = _minimal_fit(topo), _config(), _vehicle()
    issue, budget, step, k = 0, 300, 5, 2
    limits = {"max_index_states": 200_000, "max_index_arcs": 800_000}
    corridor = topo["corridors"]["I1"]
    field0 = Field(topo, config, vehicle, fit, (), "normal", issue, None)

    def make_trace(pattern: str, revisions: int):
        fields = []
        for i in range(revisions):
            if pattern == "repeating":
                if i % 2 == 0:
                    event = dict(corridor)
                    event.update({"on": issue + 10, "off": issue + 100, "speed": 1.5})
                    fields.append(Field(topo, config, vehicle, fit, (), "normal", issue, event))
                else:
                    fields.append(field0)
            elif pattern == "nonrepeating":
                on = issue + 10 + (i * 5) % 40
                event = dict(corridor)
                event.update({"on": on, "off": on + 80, "speed": 1.2 + 0.1 * (i % 3)})
                fields.append(Field(topo, config, vehicle, fit, (), "normal", issue, event))
            else:  # mixed
                mod = i % 4
                if mod == 0:
                    event = dict(corridor)
                    event.update({"on": issue + 10, "off": issue + 100, "speed": 1.5})
                    fields.append(Field(topo, config, vehicle, fit, (), "normal", issue, event))
                elif mod == 2:
                    fields.append(Field(topo, config, vehicle, fit, (), "rush_hour", issue, None))
                else:
                    fields.append(field0)
        return fields

    specs = [
        ("intas-supp-repeating", "repeating", 30),
        ("intas-supp-nonrepeating", "nonrepeating", 30),
        ("intas-supp-mixed", "mixed", 30),
    ]
    rows = []
    for tid, pattern, revs in specs:
        fields = make_trace(pattern, revs)
        for rep in (0, 1):
            for method in METHODS:
                t0 = perf_counter_ns()
                footprint = OnlineFootprint(topo)
                if method in {"index-topk", "index-rebuild"}:
                    holder = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
                    sources = holder.sources
                else:
                    holder = OnlineGraphMaintainer(
                        footprint, field0, origins, budget, step, limits, traffic="historical"
                    )
                    sources = holder.sources
                    selective = SelectiveDemandCache(holder.graph, k) if method == "selective-demand" else None
                    snapshot = BoundedSnapshotCache(max_entries=32) if method == "snapshot-cache" else None
                    demand = DemandDrivenBackward(holder.graph, k) if method == "demand-maintained" else None
                cold_ms = _ms(t0)
                update_ms = query_ms = 0.0
                current = field0

                def query():
                    nonlocal query_ms, demand
                    started = perf_counter_ns()
                    if method == "index-topk":
                        out, q, _ = _query_maintained(holder.index, sources, "index-topk", k)
                        query_ms += q
                        return out
                    if method == "index-rebuild":
                        out, q, _ = _query_maintained(holder.index, sources, "index-rebuild", k)
                        query_ms += q
                        return out
                    if method == "demand-maintained":
                        out = {o: [lab.need_wh for lab in demand.labels(s)] for o, s in sources.items()}
                        query_ms += _ms(started)
                        return out
                    if method == "selective-demand":
                        out = {o: [lab.need_wh for lab in selective.labels(s)] for o, s in sources.items()}
                        query_ms += _ms(started)
                        return out
                    dig = scenario_content_digest(
                        topology=topo, field=current, origins=origins,
                        budget=budget, step=step, k=k,
                    )
                    out = snapshot.query_batch(holder.graph, sources, k, content_digest=dig)
                    query_ms += _ms(started)
                    return out

                query()
                for field in fields:
                    current = field
                    started = perf_counter_ns()
                    if method == "index-topk":
                        st = holder.update(field, traffic="historical", rebuild=False)
                    elif method == "index-rebuild":
                        st = holder.update(field, traffic="historical", rebuild=True)
                    else:
                        st = holder.update(field, traffic="historical")
                        if method == "selective-demand":
                            selective.observe_apply(set(st.get("dirty") or []), None)
                        if method == "demand-maintained":
                            demand = DemandDrivenBackward(holder.graph, k)
                    update_ms += _ms(started)
                    query()
                life = cold_ms + update_ms + query_ms
                rows.append({
                    "trace_id": tid,
                    "pattern": pattern,
                    "timing_repeat": rep,
                    "method": method,
                    "revisions": revs,
                    "cold_ms": round(cold_ms, 3),
                    "update_ms": round(update_ms, 3),
                    "query_ms": round(query_ms, 3),
                    "lifecycle_ms": round(life, 3),
                })
                print(f"INTAS {tid} r{rep} {method} {life:.1f}ms", flush=True)

    # Aggregate median ratios vs index
    life = defaultdict(list)
    for r in rows:
        life[(r["trace_id"], r["method"])].append(r["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    tables = []
    for tid, _, _ in specs:
        t_idx = life_med[(tid, "index-topk")]
        ratios = {}
        for m in METHODS:
            if m == "index-topk":
                continue
            ratios[m] = life_med[(tid, m)] / t_idx if t_idx else None
        tables.append({"trace_id": tid, "median_index_ms": t_idx, "ratios": ratios})

    n_roads = len(topology.get("roads") or {})
    summary = {
        "status": "ok",
        "disclosure": (
            "Supplementary separately timed complete lifecycles. Prior intas/summary.json "
            "retained as compatibility evidence (shared query attribution). "
            f"Bounded network n_roads={n_roads}; synthetic stations; free-flow fit; "
            "legal-turn topology; no Casablanca calibration transfer; not field validation."
        ),
        "network": topology.get("id") or "intas_ingolstadt_bounded_v1",
        "n_roads": n_roads,
        "rows": rows,
        "per_trace_ratios": tables,
        "compatibility_panel": "results/flagship/confirmatory/intas/summary.json",
    }
    INTAS_OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "intas_supplementary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def stats_from_rows() -> dict:
    rows = [json.loads(l) for l in ROWS.read_text(encoding="utf-8").splitlines() if l.strip()]
    ok = [r for r in rows if r.get("status") == "ok"]
    life = defaultdict(list)
    for r in ok:
        life[(r["stratum"], r["trace_id"], r["method"])].append(r["lifecycle_ms"])
    life_med = {k: statistics.median(v) for k, v in life.items()}
    traces = _load_traces()
    # Diversity audit
    diversity = defaultdict(list)
    for t in traces:
        key = (
            t["stratum"], t["pattern"], t["corridor"],
            t["restriction_duration_s"], t["restriction_speed"],
            t["origins"], tuple(t.get("conditions") or []),
        )
        diversity[t["stratum"]].append({"trace_id": t["trace_id"], "param_key": key, "seed": t["seed"]})
    diversity_report = {}
    for st, items in diversity.items():
        keys = [i["param_key"] for i in items]
        diversity_report[st] = {
            "n_trace_ids": len(items),
            "n_distinct_param_keys": len(set(keys)),
            "duplicate_param_groups": [
                [i["trace_id"] for i in items if i["param_key"] == k]
                for k in set(keys) if keys.count(k) > 1
            ],
        }

    strata_tables = []
    per_trace = []
    for stratum in sorted({k[0] for k in life_med}):
        tids = sorted({k[1] for k in life_med if k[0] == stratum})
        ratios = {m: [] for m in METHODS if m != "index-topk"}
        fastest_ratios = []
        wins_fast = losses_fast = 0
        wins = {m: 0 for m in ratios}
        losses = {m: 0 for m in ratios}
        idx_times = []
        for tid in tids:
            if (stratum, tid, "index-topk") not in life_med:
                continue
            t_idx = life_med[(stratum, tid, "index-topk")]
            idx_times.append(t_idx)
            others = {
                m: life_med[(stratum, tid, m)]
                for m in METHODS if m != "index-topk" and (stratum, tid, m) in life_med
            }
            fastest_m = min(others, key=others.get) if others else None
            fastest_t = others[fastest_m] if fastest_m else None
            fr = (fastest_t / t_idx) if (fastest_t and t_idx) else None
            if fr is not None:
                fastest_ratios.append(fr)
                if fr > 1:
                    wins_fast += 1
                elif fr < 1:
                    losses_fast += 1
            trace_ratios = {}
            for m, t_m in others.items():
                ratio = t_m / t_idx if t_idx else None
                trace_ratios[m] = ratio
                if ratio is not None:
                    ratios[m].append(ratio)
                    if ratio > 1:
                        wins[m] += 1
                    elif ratio < 1:
                        losses[m] += 1
            per_trace.append({
                "stratum": stratum,
                "trace_id": tid,
                "index_ms": t_idx,
                "ratios_baseline_over_index": trace_ratios,
                "fastest_baseline": fastest_m,
                "fastest_baseline_over_index": fr,
            })
        def med(xs):
            return statistics.median(xs) if xs else None
        strata_tables.append({
            "stratum": stratum,
            "n_traces": len(idx_times),
            "median_index_ms": med(idx_times),
            "median_ratio_baseline_over_index": {m: med(v) for m, v in ratios.items()},
            "ratio_ranges": {
                m: {"min": min(v), "max": max(v)} if v else None for m, v in ratios.items()
            },
            "wins_losses": {
                m: {"wins": wins[m], "losses": losses[m], "n": len(ratios[m])} for m in ratios
            },
            "median_fastest_baseline_over_index": med(fastest_ratios),
            "wins_vs_fastest": {"wins": wins_fast, "losses": losses_fast, "n": len(fastest_ratios)},
        })

    # Principal positive result check
    nr = next(s for s in strata_tables if s["stratum"] == "nonrepeating_local")
    r = nr["median_ratio_baseline_over_index"]
    principal = {
        "stratum": "nonrepeating_local",
        "median_vs_rebuild": r["index-rebuild"],
        "median_vs_demand": r["demand-maintained"],
        "median_vs_selective": r["selective-demand"],
        "median_vs_snapshot": r["snapshot-cache"],
        "median_vs_fastest": nr["median_fastest_baseline_over_index"],
        "wins_vs_fastest": nr["wins_vs_fastest"],
        "wins_vs_selective": nr["wins_losses"]["selective-demand"],
        "matches_phase2_approx": (
            abs(r["index-rebuild"] - 2.293) < 0.01
            and abs(r["demand-maintained"] - 19.474) < 0.01
            and abs(r["selective-demand"] - 1.831) < 0.01
            and abs(r["snapshot-cache"] - 19.284) < 0.01
            and abs(nr["median_fastest_baseline_over_index"] - 1.595) < 0.01
            and nr["wins_vs_fastest"]["wins"] == 5
            and nr["wins_losses"]["selective-demand"]["wins"] == 6
        ),
    }
    return {
        "strata_tables": strata_tables,
        "per_trace": per_trace,
        "diversity": diversity_report,
        "principal_positive_result": principal,
        "notes": [
            "Timing repetitions are not independent experimental units; medians over reps then paired by trace.",
            "Fastest baseline = min competitor time per trace, then median of those ratios.",
            "Do not present ~20× demand ratios as universal advantages.",
        ],
    }


def run_all(*, skip_memory: bool = False, skip_intas: bool = False):
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = perf_counter_ns()
    traces = _load_traces()
    correctness_rows = []
    fail = None
    for t in traces:
        print(f"CORRECT {t['trace_id']}", flush=True)
        row = replay_trace_correctness(t)
        # Store digest sequences; drop bulky per-revision char detail to side file later
        slim = {
            "status": row["status"],
            "trace_id": row["trace_id"],
            "stratum": row["stratum"],
            "seed": row["seed"],
            "n_revisions": row["n_revisions"],
            "digest_sequences": row["digest_sequences"],
            "mismatches": row["mismatches"],
            "characterization_summary": (
                {k: v for k, v in (row.get("characterization") or {}).items() if k != "per_revision"}
                if row.get("characterization") else None
            ),
        }
        # Full characterization per revision
        if row.get("characterization"):
            char_path = OUT / "characterization" / f"{t['trace_id']}.json"
            char_path.parent.mkdir(parents=True, exist_ok=True)
            char_path.write_text(json.dumps(row["characterization"], indent=2) + "\n", encoding="utf-8")
        dig_path = OUT / "digest_sequences" / f"{t['trace_id']}.json"
        dig_path.parent.mkdir(parents=True, exist_ok=True)
        dig_path.write_text(json.dumps({
            "trace_id": t["trace_id"],
            "digest_sequences": row["digest_sequences"],
            "mismatches": row["mismatches"],
        }, indent=2) + "\n", encoding="utf-8")
        correctness_rows.append(slim)
        if row["status"] != "ok":
            fail = slim
            break

    if fail:
        summary = {"status": "BLOCKED_BY_CORRECTNESS", "failure": fail}
        (OUT / "SUMMARY.md").write_text(
            f"# Evidence closure STOP\n\nMismatch on `{fail['trace_id']}`\n\n"
            + json.dumps(fail["mismatches"], indent=2),
            encoding="utf-8",
        )
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return summary

    oracle_rows = []
    for tid in ORACLE_TRACE_IDS:
        t = next(x for x in traces if x["trace_id"] == tid)
        print(f"ORACLE {tid}", flush=True)
        oracle_rows.append(oracle_check(t))
        if not oracle_rows[-1]["ok"]:
            summary = {"status": "BLOCKED_BY_CORRECTNESS", "oracle_failure": oracle_rows[-1]}
            (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            return summary

    digest_audit = audit_scenario_digest()
    prov = provenance()
    stats = stats_from_rows()
    mem = None if skip_memory else memory_panel()
    intas = None if skip_intas else intas_supplementary()

    elapsed = (perf_counter_ns() - t0) / 1e9
    deposit = {
        "status": "PASS",
        "elapsed_s": round(elapsed, 1),
        "correctness": {
            "n_traces": len(correctness_rows),
            "all_ok": True,
            "oracle": oracle_rows,
        },
        "characterization_index": [
            {"trace_id": r["trace_id"], "stratum": r["stratum"], **(r["characterization_summary"] or {})}
            for r in correctness_rows
        ],
        "scenario_digest_audit": digest_audit,
        "provenance": prov,
        "stats": stats,
        "memory_panel": mem,
        "intas_supplementary": {
            "status": intas.get("status") if intas else None,
            "disclosure": intas.get("disclosure") if intas else None,
            "per_trace_ratios": intas.get("per_trace_ratios") if intas else None,
        },
    }
    (OUT / "summary.json").write_text(json.dumps(deposit, indent=2) + "\n", encoding="utf-8")
    (OUT / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n", encoding="utf-8")
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    (OUT / "scenario_digest_audit.json").write_text(json.dumps(digest_audit, indent=2) + "\n", encoding="utf-8")
    if mem:
        (OUT / "memory_panel.json").write_text(json.dumps(mem, indent=2) + "\n", encoding="utf-8")

    # Characterization explanation markdown
    chars = deposit["characterization_index"]
    lines = [
        "# Effective revision characterization",
        "",
        "| Trace | Stratum | Nominal | Distinct scenarios | Distinct graphs | Arc/term changes | No-ops | Σ recomputed | Σ sig changes |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in chars:
        lines.append(
            f"| {c['trace_id']} | {c['stratum']} | {c.get('nominal_revisions')} | "
            f"{c.get('distinct_scenario_keys')} | {c.get('distinct_graph_digests')} | "
            f"{c.get('revisions_with_arc_or_terminal_change')} | {c.get('noop_revisions')} | "
            f"{c.get('sum_recomputed')} | {c.get('sum_changed_signatures')} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "- Non-repeating local: progressive on/off/severity should yield many distinct scenario keys "
        "and graph digests if genuinely non-repeating at graph level.",
        "- Repeating/short parity with rebuild: few distinct effective snapshots and localized or "
        "alternating edits; cold-start dominates; incremental repair saves little vs full rebuild.",
        "- Forecast/condition changes that do not alter reachable samples appear as no-ops.",
        "",
    ]
    (OUT / "CHARACTERIZATION.md").write_text("\n".join(lines), encoding="utf-8")

    md = [
        "# Evidence closure summary",
        "",
        f"**Status:** PASS (elapsed {elapsed:.0f}s)",
        "",
        f"- Correctness: {len(correctness_rows)}/30 traces; 0 cross-method digest mismatches",
        f"- Oracle subset: {sum(1 for o in oracle_rows if o['ok'])}/{len(oracle_rows)} ok",
        f"- Principal nonrepeating matches Phase 2 approx: "
        f"{stats['principal_positive_result']['matches_phase2_approx']}",
        f"- Scenario digest collisions (restricted audit): "
        f"{digest_audit['cross_check_repeating_local_00_first_20']['ok']}",
        "",
        "See provenance.json, stats.json, CHARACTERIZATION.md, memory_panel.json, "
        "intas_supplementary.json.",
        "",
    ]
    (OUT / "SUMMARY.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "elapsed_s": round(elapsed, 1),
        "principal_match": stats["principal_positive_result"]["matches_phase2_approx"],
    }, indent=2))
    return deposit


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    skip_memory = "--skip-memory" in argv
    skip_intas = "--skip-intas" in argv
    if "--stats-only" in argv:
        OUT.mkdir(parents=True, exist_ok=True)
        stats = stats_from_rows()
        (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(stats["principal_positive_result"], indent=2))
        return
    if "--provenance-only" in argv:
        OUT.mkdir(parents=True, exist_ok=True)
        p = provenance()
        (OUT / "provenance.json").write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(p, indent=2))
        return
    run_all(skip_memory=skip_memory, skip_intas=skip_intas)


if __name__ == "__main__":
    main()
