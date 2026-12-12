"""Package 2 corrected confirmatory campaign (compression + lifecycle).

Frozen protocol: configs/package2_corrected_campaign.yaml
Lock: configs/package2_corrected_campaign.lock.json
Timing contract: package1-corrected-v1 (independent lifecycles; no imputed costs).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.index import Index
from dart_ev.incremental.schema import read
from dart_ev.realism.benchmark_boundaries import paired_ratio
from dart_ev.realism.benchmark_design import (
    digest_origins, origin_request_sets, place_hypothetical_sites)
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import (
    _query_maintained, _revision_sequence, _run_demand_maintained_lifecycle,
    _run_index_lifecycle, _run_ondemand_lifecycle, make_field, topology_with_origins)
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex, build_graph_only
from dart_ev.realism.release_study import inputs, prepared
from dart_ev.realism.service_adapters import ExactAdapter, equivalent_thresholds

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL_PATH = ROOT / "configs/package2_corrected_campaign.yaml"
LOCK_PATH = ROOT / "configs/package2_corrected_campaign.lock.json"
OUT_DIR = ROOT / "results/source/package2_campaign"
SCRATCH = ROOT / "tmp/package2_campaign"
RECEIPT = ROOT / "results/verification/package2_campaign_receipt.json"


def _ms(started):
    return round((perf_counter_ns() - started) / 1e6, 3)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _peak_mib():
    return round(_memory() / 2**20, 3)


def verify_lock():
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    errors = []
    for name, expected in lock["files"].items():
        path = ROOT / name
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        if _sha(path) != expected["sha256"]:
            errors.append(f"hash drift: {name}")
    return lock, errors


def load_protocol():
    return yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))


def label_stats(index):
    lengths = [len(row) for row in index.rows]
    nonempty = [n for n in lengths if n]
    total = sum(lengths)
    return {
        "total_labels": total,
        "nonempty_rows": len(nonempty),
        "registered_states": len(index.rows),
        "S_x": {
            "min": min(nonempty) if nonempty else 0,
            "median": int(statistics.median(nonempty)) if nonempty else 0,
            "p90": sorted(nonempty)[min(len(nonempty) - 1, int(0.9 * len(nonempty)))] if nonempty else 0,
            "max": max(nonempty) if nonempty else 0,
            "mean": round(statistics.mean(nonempty), 4) if nonempty else 0.0,
        },
    }


def build_context():
    lock, errors = verify_lock()
    if errors:
        raise SystemExit("package2 lock verification failed: " + "; ".join(errors))
    protocol = load_protocol()
    if protocol["status"] not in {"frozen-awaiting-execution", "executed"}:
        raise SystemExit(f"unexpected protocol status {protocol['status']}")
    inp = inputs()
    release, archive, topology = inp[0], inp[2], inp[3]
    fit, config, vehicle = prepared(inp)
    observations = []
    for i in range(4):
        path = Path(archive) / f"tune/control/tune-0{i + 1}-R/movements.json"
        observations.append(read(path)["movements"])
    footprint = OnlineFootprint(topology)
    samples = origin_request_sets(
        footprint, tuple(protocol["origin_sampling"]["counts"]),
        seed=protocol["origin_sampling"]["seed"])
    far_edge = next(e for e in sorted(topology["roads"]) if e not in topology["origins"])
    return {
        "lock": lock, "protocol": protocol, "topology": topology, "limits": release["limits"],
        "fit": fit, "config": config, "vehicle": vehicle, "observations": observations,
        "obs_i": 0, "samples": samples, "far_edge": far_edge,
        "input_hashes": {name: meta["sha256"] for name, meta in lock["files"].items()},
    }


def _site_topology(ctx, S, placement_seed):
    topo, meta = place_hypothetical_sites(ctx["topology"], S, placement_seed)
    return topo, meta


def compression_profile_job(ctx, S, placement_seed, origins, budget, step, k_values, repeat):
    base_topo, placement = _site_topology(ctx, S, placement_seed)
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    limits = ctx["limits"]
    peak0 = _peak_mib()
    started = perf_counter_ns()
    try:
        built = build_graph_only(footprint, field, origins, budget, step, limits)
    except IndexLimit as error:
        return {"status": "resource_limit", "job": "compression_profile",
                "S": S, "placement_seed": placement_seed, "states": error.states,
                "arcs": error.arcs, "elapsed_ms": _ms(started), "repeat": repeat}
    graph_ms = _ms(started)
    graph = built["graph"]
    sources = built["sources"]
    by_k = {}
    mismatches = []
    for k in k_values:
        if k > S:
            continue
        started = perf_counter_ns()
        topk = Index(graph, k, all_sites=False)
        topk_ms = _ms(started)
        started = perf_counter_ns()
        allsite = Index(graph, k, all_sites=True)
        allsite_ms = _ms(started)
        st_k = label_stats(topk)
        st_a = label_stats(allsite)
        reduction = None if st_a["total_labels"] == 0 else round(
            1.0 - st_k["total_labels"] / st_a["total_labels"], 6)
        # Threshold agreement (all-site truncated to k vs top-k).
        adapter_k = ExactAdapter.wrap_index("index-topk", topk, k)
        adapter_a = ExactAdapter.wrap_index("index-allsite", allsite, k, all_sites=True)
        q_ms = {}
        for name, adapter in (("index-topk", adapter_k), ("index-allsite", adapter_a)):
            started = perf_counter_ns()
            for source in sources.values():
                adapter.rank_thresholds(source, witnesses=False)
            q_ms[name] = _ms(started)
        for origin, source in sources.items():
            tk = adapter_k.rank_thresholds(source, witnesses=False).thresholds
            ta = adapter_a.rank_thresholds(source, witnesses=False).thresholds
            if not equivalent_thresholds(tk, ta):
                mismatches.append({"k": k, "origin": origin, "topk": tk, "allsite": ta})
        by_k[str(k)] = {
            "cold_label_ms": {"index-topk": topk_ms, "index-allsite": allsite_ms},
            "query_batch_ms": q_ms,
            "labels": {"index-topk": st_k, "index-allsite": st_a},
            "label_reduction_1_minus_Lk_over_La": reduction,
        }
    # Local + broad repair at principal k=2 (or k=1 if S==1).
    k_edit = 2 if S >= 2 else 1
    corridor = ctx["topology"]["corridors"]["U1"]
    event = corridor | {"on": 915, "off": 1185}
    restricted = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                            "normal", 900, (), event)
    broad = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", 900)
    edits = {}
    for mode, all_sites in (("index-topk", False), ("index-allsite", True)):
        started = perf_counter_ns()
        active = OnlineIndex(footprint, field, origins, budget, step, limits,
                             k=k_edit, all_sites=all_sites)
        cold_ms = _ms(started)
        started = perf_counter_ns()
        local_stats = active.update(restricted, traffic="historical", rebuild=False)
        local_ms = _ms(started)
        started = perf_counter_ns()
        broad_stats = active.update(broad, traffic="historical", rebuild=False)
        broad_ms = _ms(started)
        edits[mode] = {
            "cold_ms": cold_ms, "local_repair_ms": local_ms, "broad_repair_ms": broad_ms,
            "local_changed_arcs": local_stats.get("changed_arcs"),
            "broad_changed_arcs": broad_stats.get("changed_arcs"),
            "labels_after": label_stats(active.index),
            "states": len(active.index.graph.states),
            "arcs": len(active.index.graph.arcs),
        }
    return {
        "status": "ok", "job": "compression_profile", "repeat": repeat,
        "S": S, "placement": placement, "origins": len(origins),
        "origins_digest": digest_origins(origins), "budget_s": budget, "step_s": step,
        "graph_only_ms": graph_ms, "states": built["states"], "arcs": built["arcs"],
        "by_k": by_k, "edits_at_k": k_edit, "edits": edits,
        "mismatches": mismatches, "peak_rss_mib": _peak_mib(), "peak_rss_mib_before": peak0,
        "boundary": "shared_preconstructed_graph",
        "note": "hypothetical sites are geometry-only, not field-validated chargers",
    }


def lifecycle_design_job(ctx, design_id, origins, budget, step, k, repeat):
    protocol = ctx["protocol"]
    kinds = protocol["lifecycle_panel"]["revision_kinds"]
    conditions = protocol["lifecycle_panel"]["traffic_conditions"]
    issues = protocol["lifecycle_panel"]["issue_s"]
    corridors = protocol["lifecycle_panel"]["corridors"]
    kind = kinds[design_id % len(kinds)]
    condition = conditions[(design_id // len(kinds)) % len(conditions)]
    issue = issues[(design_id // (len(kinds) * len(conditions))) % len(issues)]
    corridor_name = corridors[design_id % len(corridors)]
    S = protocol["lifecycle_panel"]["S"]
    base_topo, placement = _site_topology(ctx, S, protocol["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    phases = _revision_sequence(ctx, topo, condition, issue, kind, corridor_name)
    limits = ctx["limits"]
    mismatches = []
    try:
        repair = _run_index_lifecycle(
            footprint, phases, origins, budget, step, limits, k, rebuild=False)
        rebuild = _run_index_lifecycle(
            footprint, phases, origins, budget, step, limits, k, rebuild=True)
        # Maintained all-site isolates compression under repair.
        allsite_phases = phases
        started = perf_counter_ns()
        all_active = OnlineIndex(footprint, phases[0][2], origins, budget, step, limits,
                                 k=k, all_sites=True)
        all_cold = _ms(started)
        all_total = all_cold
        all_service = 0.0
        all_rows = []
        q_out, q_ms, _ = _query_maintained(all_active.index, all_active.sources, "index-allsite", k)
        all_total += q_ms
        all_service += q_ms
        all_rows.append({"phase": phases[0][0], "update_ms": 0.0, "query_ms": q_ms,
                         "thresholds": q_out, "changed_arcs": None})
        for label, traffic, field in phases[1:]:
            started = perf_counter_ns()
            stats = all_active.update(field, traffic=traffic, rebuild=False)
            upd = _ms(started)
            q_out, q_ms, _ = _query_maintained(
                all_active.index, all_active.sources, "index-allsite", k)
            all_total += upd + q_ms
            all_service += q_ms
            all_rows.append({"phase": label, "update_ms": upd, "query_ms": q_ms,
                             "thresholds": q_out,
                             "changed_arcs": None if stats is None else stats.get("changed_arcs")})
        allsite = {
            "lifecycle_total_ms": round(all_total, 3),
            "service_only_ms": round(all_service, 3),
            "rows": all_rows,
        }
        demand = _run_ondemand_lifecycle(
            footprint, phases, origins, budget, step, limits, k, "demand-driven")
        demand_maintained = _run_demand_maintained_lifecycle(
            footprint, phases, origins, budget, step, limits, k)
        forward = _run_ondemand_lifecycle(
            footprint, phases, origins, budget, step, limits, k, "forward")
    except IndexLimit as error:
        return {"status": "resource_limit", "job": "lifecycle_design",
                "design_id": design_id, "states": error.states, "arcs": error.arcs,
                "kind": kind, "repeat": repeat}

    for phase_i, (label, _, _) in enumerate(phases):
        for origin in repair["rows"][phase_i]["thresholds"]:
            vals = [
                repair["rows"][phase_i]["thresholds"][origin],
                rebuild["rows"][phase_i]["thresholds"][origin],
                allsite["rows"][phase_i]["thresholds"][origin],
                demand["rows"][phase_i]["thresholds"][origin],
                demand_maintained["rows"][phase_i]["thresholds"][origin],
                forward["rows"][phase_i]["thresholds"][origin],
            ]
            if not all(v == vals[0] for v in vals):
                mismatches.append({"phase": label, "origin": origin, "values": vals})

    lifecycle = {
        "index-topk": repair["lifecycle_total_ms"],
        "index-rebuild": rebuild["lifecycle_total_ms"],
        "index-allsite": allsite["lifecycle_total_ms"],
        "demand-driven": demand["lifecycle_total_ms"],
        "demand-maintained": demand_maintained["lifecycle_total_ms"],
        "forward": forward["lifecycle_total_ms"],
    }
    # Empirical break-even vs demand/rebuild from cumulative phase totals.
    break_even = {"vs_demand": False, "vs_demand_maintained": False, "vs_rebuild": False, "vs_allsite": False}
    if lifecycle["index-topk"] < lifecycle["demand-driven"]:
        break_even["vs_demand"] = True
    if lifecycle["index-topk"] < lifecycle["demand-maintained"]:
        break_even["vs_demand_maintained"] = True
    if lifecycle["index-topk"] < lifecycle["index-rebuild"]:
        break_even["vs_rebuild"] = True
    if lifecycle["index-topk"] < lifecycle["index-allsite"]:
        break_even["vs_allsite"] = True

    return {
        "status": "ok", "job": "lifecycle_design", "design_id": design_id,
        "repeat": repeat, "kind": kind, "condition": condition, "issue_s": issue,
        "corridor": corridor_name, "origins": len(origins), "budget_s": budget,
        "step_s": step, "k": k, "S": S, "placement": placement,
        "origins_digest": digest_origins(origins),
        "traffic_independence": "scenario_on_shared_historical_model",
        "timing_contract_version": "package1-corrected-v1",
        "lifecycle_total_ms": lifecycle,
        "service_only_ms": {
            "index-topk": repair["service_only_ms"],
            "index-rebuild": rebuild["service_only_ms"],
            "index-allsite": allsite["service_only_ms"],
            "demand-driven": demand["service_only_ms"],
            "demand-maintained": demand_maintained["service_only_ms"],
            "forward": forward["service_only_ms"],
        },
        "ratios_vs_index_topk": {
            m: round(paired_ratio(lifecycle[m], lifecycle["index-topk"]), 4)
            for m in lifecycle if m != "index-topk"
        },
        "break_even_observed": break_even,
        "phase_changed_arcs": [
            None if row.get("stats") is None else row["stats"].get("changed_arcs")
            for row in repair["rows"]
        ],
        "mismatches": mismatches,
        "peak_rss_mib": _peak_mib(),
        "boundary": "end_to_end_lifecycle",
        "memo_policy": demand_maintained.get(
            "memo_policy", "shared_batch_conservative_revision_invalidation"),
    }


def long_revision_job(ctx, workload_id, pattern, origins, budget, step, k, revisions, repeat):
    """100-revision matched comparison: repair, rebuild, demand-maintained.

    Amendment long-revision-demand-maintained-v1: each revision pays its own
    graph/index update and an equivalent threshold-only query batch. Update-only
    and full update+query lifecycle totals are reported separately.
    """
    S = ctx["protocol"]["long_revision_panel"]["S"]
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    condition, issue = "normal", 900
    limits = ctx["limits"]
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, issue)
    corridor_u1 = ctx["topology"]["corridors"]["U1"]
    corridor_u2 = ctx["topology"]["corridors"]["U2"]
    far = {"edges": [ctx["far_edge"]], "on": issue + 15, "off": issue + 60, "speed": 1.0}

    def field_for(i):
        if pattern == "alternate_restriction_U1":
            if i % 2 == 0:
                event = corridor_u1 | {"on": issue + 15, "off": issue + budget - 15}
                return make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                                  condition, issue, (), event)
            return field0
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
        raise ValueError(pattern)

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
    except IndexLimit as error:
        return {"status": "resource_limit", "job": "long_revision",
                "workload_id": workload_id, "states": error.states, "arcs": error.arcs}

    demand_solver = DemandDrivenBackward(demand_graph.graph, k)
    repair_update = rebuild_update = demand_update = 0.0
    repair_query = rebuild_query = demand_query = 0.0
    states = []
    nonempty = 0
    mismatches = []
    per_rev = []

    # Initial equivalent query batch (cold service).
    out_r, q_r, _ = _query_maintained(repair_idx.index, repair_idx.sources, "index-topk", k)
    out_b, q_b, _ = _query_maintained(rebuild_idx.index, rebuild_idx.sources, "index-rebuild", k)
    started = perf_counter_ns()
    out_d = {
        origin: [lab.need_wh for lab in demand_solver.labels(source)]
        for origin, source in demand_graph.sources.items()
    }
    q_d = _ms(started)
    repair_query += q_r
    rebuild_query += q_b
    demand_query += q_d
    for origin in out_r:
        if not (out_r[origin] == out_b[origin] == out_d[origin]):
            mismatches.append({"phase": "cold", "origin": origin})

    for i in range(revisions):
        field = field_for(i)
        started = perf_counter_ns()
        st_r = repair_idx.update(field, traffic="historical", rebuild=False)
        r_ms = _ms(started)
        started = perf_counter_ns()
        st_b = rebuild_idx.update(field, traffic="historical", rebuild=True)
        b_ms = _ms(started)
        started = perf_counter_ns()
        st_d = demand_graph.update(field, traffic="historical")
        d_ms = _ms(started)
        repair_update += r_ms
        rebuild_update += b_ms
        demand_update += d_ms
        if (st_r.get("changed_arcs") or 0) > 0:
            nonempty += 1
        states.append(len(repair_idx.index.graph.states))

        out_r, q_r, _ = _query_maintained(repair_idx.index, repair_idx.sources, "index-topk", k)
        out_b, q_b, _ = _query_maintained(rebuild_idx.index, rebuild_idx.sources, "index-rebuild", k)
        started = perf_counter_ns()
        out_d = {
            origin: [lab.need_wh for lab in demand_solver.labels(source)]
            for origin, source in demand_graph.sources.items()
        }
        q_d = _ms(started)
        repair_query += q_r
        rebuild_query += q_b
        demand_query += q_d
        for origin in out_r:
            if not (out_r[origin] == out_b[origin] == out_d[origin]):
                mismatches.append({"phase": i, "origin": origin})
        if i % 10 == 0 or i + 1 == revisions:
            per_rev.append({
                "i": i,
                "repair_update_ms": r_ms, "rebuild_update_ms": b_ms, "demand_update_ms": d_ms,
                "repair_query_ms": q_r, "rebuild_query_ms": q_b, "demand_query_ms": q_d,
                "changed_arcs": st_r.get("changed_arcs"),
                "demand_changed_arcs": st_d.get("changed_arcs"),
                "states": states[-1],
            })

    repair_life = repair_cold + repair_update + repair_query
    rebuild_life = rebuild_cold + rebuild_update + rebuild_query
    demand_life = demand_cold + demand_update + demand_query
    return {
        "status": "ok", "job": "long_revision", "workload_id": workload_id,
        "pattern": pattern, "repeat": repeat, "revisions": revisions,
        "origins": len(origins), "budget_s": budget, "step_s": step, "k": k, "S": S,
        "placement": placement,
        "amendment": "long-revision-demand-maintained-v1",
        "query_policy": "threshold_batch_after_cold_and_every_revision",
        "memo_policy": "shared_batch_conservative_revision_invalidation",
        # Historical update-only endpoints retained.
        "repair_total_update_ms": round(repair_update, 3),
        "rebuild_total_update_ms": round(rebuild_update, 3),
        "demand_maintained_total_update_ms": round(demand_update, 3),
        "ratio_rebuild_over_repair_update_only": round(
            paired_ratio(rebuild_update, repair_update), 4),
        "ratio_demand_maintained_over_repair_update_only": round(
            paired_ratio(demand_update, repair_update), 4),
        # Full lifecycle with equivalent queries.
        "cold_ms": {
            "index-topk": repair_cold, "index-rebuild": rebuild_cold,
            "demand-maintained": demand_cold,
        },
        "query_total_ms": {
            "index-topk": round(repair_query, 3),
            "index-rebuild": round(rebuild_query, 3),
            "demand-maintained": round(demand_query, 3),
        },
        "lifecycle_total_ms": {
            "index-topk": round(repair_life, 3),
            "index-rebuild": round(rebuild_life, 3),
            "demand-maintained": round(demand_life, 3),
        },
        "ratios_vs_index_topk_lifecycle": {
            "index-rebuild": round(paired_ratio(rebuild_life, repair_life), 4),
            "demand-maintained": round(paired_ratio(demand_life, repair_life), 4),
        },
        "repair_lifecycle_with_final_query_ms": round(repair_life, 3),
        "rebuild_lifecycle_with_final_query_ms": round(rebuild_life, 3),
        "demand_maintained_lifecycle_ms": round(demand_life, 3),
        "nonempty_edits": nonempty,
        "states_first": states[0], "states_last": states[-1], "states_max": max(states),
        "threshold_mismatch_spots": len(mismatches),
        "mismatches": mismatches[:20],
        "per_revision_sample": per_rev,
        "peak_rss_mib": _peak_mib(),
        "boundary": "end_to_end_lifecycle",
        "accounting_note": (
            "Independent cold starts. Each revision pays actual update cost plus one "
            "threshold-only query batch for every method. Demand-maintained never builds Index."
        ),
    }


def origin_scaling_job(ctx, origins, budget, step, k, repeat):
    S = 3
    base_topo, placement = _site_topology(
        ctx, S, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base_topo, origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    limits = ctx["limits"]
    started = perf_counter_ns()
    try:
        repair = OnlineIndex(footprint, field, origins, budget, step, limits, k=k)
    except IndexLimit as error:
        return {"status": "resource_limit", "job": "origin_scaling",
                "origins": len(origins), "budget_s": budget, "step_s": step,
                "states": error.states, "arcs": error.arcs, "elapsed_ms": _ms(started)}
    cold_ms = _ms(started)
    index_thresholds, q_ms, _ = _query_maintained(repair.index, repair.sources, "index-topk", k)
    started = perf_counter_ns()
    built = build_graph_only(footprint, field, origins, budget, step, limits)
    graph_ms = _ms(started)
    # ExactAdapter.__init__ records preparation in ``_prep_ms``. Wall time from
    # construction through queries already includes that preparation; do NOT add
    # ``_prep_ms`` again (historical double-count defect; sealed timings REQUIRES_RERUN).
    demand = ExactAdapter("demand-driven", built["graph"], k)
    prep_ms = demand._prep_ms
    started_q = perf_counter_ns()
    demand_thresholds = {}
    for origin, source in built["sources"].items():
        demand_thresholds[origin] = [
            row["threshold_wh"] for row in demand.rank_thresholds(source, witnesses=False).thresholds]
    query_ms = _ms(started_q)
    demand_prep_query_ms = prep_ms + query_ms
    comparisons = 0
    mismatches = []
    for origin, index_vals in index_thresholds.items():
        if origin not in demand_thresholds:
            mismatches.append({"origin": origin, "reason": "missing_demand_origin"})
            continue
        comparisons += 1
        demand_vals = demand_thresholds[origin]
        if list(index_vals) != list(demand_vals):
            mismatches.append({
                "origin": origin, "index_topk": list(index_vals), "demand_driven": list(demand_vals)})
    return {
        "status": "ok", "job": "origin_scaling", "repeat": repeat,
        "origins": len(origins), "budget_s": budget, "step_s": step, "k": k, "S": S,
        "placement": placement, "origins_digest": digest_origins(origins),
        "index_topk_cold_ms": cold_ms, "index_topk_query_ms": q_ms,
        "index_topk_lifecycle_ms": round(cold_ms + q_ms, 3),
        "demand_graph_only_ms": graph_ms,
        "demand_prep_ms": round(prep_ms, 3),
        "demand_query_ms": round(query_ms, 3),
        "demand_prep_query_ms": round(demand_prep_query_ms, 3),
        "demand_standalone_ms": round(graph_ms + demand_prep_query_ms, 3),
        "threshold_comparisons_executed": comparisons,
        "threshold_mismatch_spots": len(mismatches),
        "mismatches": mismatches,
        "states": len(repair.index.graph.states), "arcs": len(repair.index.graph.arcs),
        "labels": label_stats(repair.index), "peak_rss_mib": _peak_mib(),
        "boundary": "end_to_end_lifecycle",
        "timing_note": (
            "demand_prep_query_ms = ExactAdapter prep + query wall; prep is not added twice. "
            "Historical deposited demand_* timings before this fix are REQUIRES_RERUN."
        ),
    }


def enumerate_jobs(ctx):
    protocol = ctx["protocol"]
    samples = ctx["samples"]
    jobs = []
    # Compression profiles (two placements × S × principal k set).
    for placement_seed in protocol["hypothetical_sites"]["placement_seeds"]:
        for S in protocol["hypothetical_sites"]["counts"]:
            k_values = [k for k in protocol["compression_panel"]["k_values"] if k <= S]
            if S in protocol["compression_panel"]["include_k_equals_S_control_for"]:
                if S not in k_values:
                    k_values.append(S)
            for rep in range(3):
                jobs.append(("compression_profile", {
                    "S": S, "placement_seed": placement_seed,
                    "origins": samples[protocol["compression_panel"]["origins"]],
                    "budget": protocol["compression_panel"]["budget_s"],
                    "step": protocol["compression_panel"]["step_s"],
                    "k_values": k_values, "repeat": rep,
                }))
    # 600/5 compression sensitivity (placement A only).
    sens = protocol["compression_panel"]["sensitivity_600_5"]
    for S in sens["S"]:
        for rep in range(3):
            jobs.append(("compression_profile", {
                "S": S, "placement_seed": protocol["hypothetical_sites"]["placement_seeds"][0],
                "origins": samples[sens["origins"]], "budget": 600, "step": 5,
                "k_values": sens["k"], "repeat": rep, "tag": "sensitivity_600_5",
            }))
    # Lifecycle designs: 16 designs × 3 reps, cycling origin counts.
    origin_cycle = protocol["lifecycle_panel"]["origin_counts_cycled"]
    for design_id in range(protocol["lifecycle_panel"]["target_designs"]):
        count = origin_cycle[design_id % len(origin_cycle)]
        for rep in range(protocol["lifecycle_panel"]["repetitions"]):
            jobs.append(("lifecycle_design", {
                "design_id": design_id, "origins": samples[count],
                "budget": protocol["lifecycle_panel"]["budget_s"],
                "step": protocol["lifecycle_panel"]["step_s"],
                "k": protocol["lifecycle_panel"]["k"], "repeat": rep,
            }))
    # Long revisions.
    for work in protocol["long_revision_panel"]["workloads"]:
        for rep in range(protocol["long_revision_panel"]["repetitions"]):
            jobs.append(("long_revision", {
                "workload_id": work["id"], "pattern": work["pattern"],
                "origins": samples[protocol["long_revision_panel"]["origins"]],
                "budget": protocol["long_revision_panel"]["budget_s"],
                "step": protocol["long_revision_panel"]["step_s"],
                "k": protocol["long_revision_panel"]["k"],
                "revisions": protocol["long_revision_panel"]["revisions"],
                "repeat": rep,
            }))
    # Origin scaling.
    for cell in protocol["origin_scaling_panel"]["cells"]:
        for count in cell["origins"]:
            for rep in range(protocol["origin_scaling_panel"]["repetitions"]):
                jobs.append(("origin_scaling", {
                    "origins": samples[count], "budget": cell["budget_s"],
                    "step": cell["step_s"], "k": cell["k"], "repeat": rep,
                }))
    return jobs


def run_one(kind, params, ctx):
    if kind == "compression_profile":
        return compression_profile_job(
            ctx, params["S"], params["placement_seed"], params["origins"],
            params["budget"], params["step"], params["k_values"], params["repeat"])
    if kind == "lifecycle_design":
        return lifecycle_design_job(
            ctx, params["design_id"], params["origins"], params["budget"],
            params["step"], params["k"], params["repeat"])
    if kind == "long_revision":
        return long_revision_job(
            ctx, params["workload_id"], params["pattern"], params["origins"],
            params["budget"], params["step"], params["k"], params["revisions"],
            params["repeat"])
    if kind == "origin_scaling":
        return origin_scaling_job(
            ctx, params["origins"], params["budget"], params["step"],
            params["k"], params["repeat"])
    raise ValueError(kind)


def job_path(index, kind):
    return SCRATCH / f"{index:04d}_{kind}.json"


def run_all():
    ctx = build_context()
    jobs = enumerate_jobs(ctx)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"package2 jobs: {len(jobs)}; lock ok at {ctx['lock']['sealed_utc']}", flush=True)
    results = []
    for i, (kind, params) in enumerate(jobs):
        path = job_path(i, kind)
        ctx["obs_i"] = params.get("design_id", i)
        stale_resume = False
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if kind == "lifecycle_design":
                totals = payload.get("lifecycle_total_ms") or {}
                # Force refresh when the maintained comparator or memo policy is absent.
                stale_resume = (
                    "demand-maintained" not in totals
                    or payload.get("memo_policy")
                    != "shared_batch_conservative_revision_invalidation"
                )
            elif kind == "long_revision":
                stale_resume = (
                    payload.get("amendment") != "long-revision-demand-maintained-v1"
                    or "demand-maintained" not in (payload.get("lifecycle_total_ms") or {})
                )
            if stale_resume:
                payload = run_one(kind, params, ctx)
                payload["job_index"] = i
                payload["kind_name"] = kind
                payload["input_hashes"] = ctx["input_hashes"]
                if "tag" in params:
                    payload["tag"] = params["tag"]
                path.write_bytes((json.dumps(payload) + "\n").encode("utf-8"))
                print(f"job {i + 1}/{len(jobs)} rerun {kind} status={payload.get('status')}", flush=True)
            else:
                print(f"job {i + 1}/{len(jobs)} resume {kind} status={payload.get('status')}", flush=True)
        else:
            payload = run_one(kind, params, ctx)
            payload["job_index"] = i
            payload["kind_name"] = kind
            payload["input_hashes"] = ctx["input_hashes"]
            if "tag" in params:
                payload["tag"] = params["tag"]
            path.write_bytes((json.dumps(payload) + "\n").encode("utf-8"))
            print(f"job {i + 1}/{len(jobs)} {kind} status={payload.get('status')}", flush=True)
        results.append(payload)
    assembled = {
        "protocol": "configs/package2_corrected_campaign.yaml",
        "lock_sealed_utc": ctx["lock"]["sealed_utc"],
        "timing_contract": "package1-corrected-v1",
        "jobs": len(results),
        "records": results,
    }
    out = OUT_DIR / "rows.json"
    out.write_bytes((json.dumps(assembled) + "\n").encode("utf-8"))
    print("wrote", out)
    return assembled


def _median(values):
    return None if not values else statistics.median(values)


def analyze(assembled=None):
    if assembled is None:
        assembled = json.loads((OUT_DIR / "rows.json").read_text(encoding="utf-8"))
    records = assembled["records"]
    by = defaultdict(list)
    for row in records:
        by[row.get("kind_name") or row.get("job")].append(row)
    mismatches = [m for row in records for m in row.get("mismatches") or []]
    caps = [row for row in records if row.get("status") == "resource_limit"]
    oks = [row for row in records if row.get("status") == "ok"]

    # Compression summary: label reduction vs S at k=2, separated by horizon.
    # Historical sealed summary.json mixed horizons; that file is immutable.
    # New analyses must use by_budget_s (and results/v2/baseline_corrected/).
    comp_rows = [r for r in by.get("compression_profile", []) if r["status"] == "ok"]
    compression = {
        "by_S_k2": {},  # legacy mixed key retained for structural compatibility
        "by_budget_s": {},
        "placements": sorted({r["placement"]["placement_seed"] for r in comp_rows}),
        "aggregation_note": (
            "by_budget_s is the corrected single-horizon aggregation. by_S_k2 remains "
            "the historical mixed-horizon view only for comparison with the sealed receipt."
        ),
    }
    for S in sorted({r["S"] for r in comp_rows}):
        subset = [r for r in comp_rows if r["S"] == S and "2" in (r.get("by_k") or {})]
        if not subset:
            continue
        reds = [r["by_k"]["2"]["label_reduction_1_minus_Lk_over_La"] for r in subset
                if r["by_k"]["2"]["label_reduction_1_minus_Lk_over_La"] is not None]
        sx = [r["by_k"]["2"]["labels"]["index-allsite"]["S_x"]["median"] for r in subset]
        compression["by_S_k2"][str(S)] = {
            "n": len(subset),
            "label_reduction_median": _median(reds),
            "S_x_median_of_medians": _median(sx),
            "Lk_median": _median([r["by_k"]["2"]["labels"]["index-topk"]["total_labels"] for r in subset]),
            "La_median": _median([r["by_k"]["2"]["labels"]["index-allsite"]["total_labels"] for r in subset]),
            "cold_topk_ms_median": _median([r["by_k"]["2"]["cold_label_ms"]["index-topk"] for r in subset]),
            "cold_allsite_ms_median": _median([r["by_k"]["2"]["cold_label_ms"]["index-allsite"] for r in subset]),
            "aggregation": "legacy_mixed_horizons",
        }
    for budget in sorted({r["budget_s"] for r in comp_rows}):
        block = {}
        for S in sorted({r["S"] for r in comp_rows if r["budget_s"] == budget}):
            subset = [r for r in comp_rows
                      if r["budget_s"] == budget and r["S"] == S and "2" in (r.get("by_k") or {})]
            if not subset:
                continue
            reds = [r["by_k"]["2"]["label_reduction_1_minus_Lk_over_La"] for r in subset
                    if r["by_k"]["2"]["label_reduction_1_minus_Lk_over_La"] is not None]
            sx = [r["by_k"]["2"]["labels"]["index-allsite"]["S_x"]["median"] for r in subset]
            block[str(S)] = {
                "n": len(subset),
                "placements": len({r["placement"]["placement_seed"] for r in subset}),
                "repeats": sorted({r.get("repeat") for r in subset}),
                "label_reduction_median": _median(reds),
                "S_x_median_of_medians": _median(sx),
                "Lk_median": _median([r["by_k"]["2"]["labels"]["index-topk"]["total_labels"] for r in subset]),
                "La_median": _median([r["by_k"]["2"]["labels"]["index-allsite"]["total_labels"] for r in subset]),
                "cold_topk_ms_median": _median([r["by_k"]["2"]["cold_label_ms"]["index-topk"] for r in subset]),
                "cold_allsite_ms_median": _median([r["by_k"]["2"]["cold_label_ms"]["index-allsite"] for r in subset]),
                "aggregation": "single_horizon",
            }
        compression["by_budget_s"][str(budget)] = block

    life_rows = [r for r in by.get("lifecycle_design", []) if r["status"] == "ok"]
    life_ratios = defaultdict(list)
    wins = defaultdict(int)
    break_even = {
        "vs_demand": 0, "vs_demand_maintained": 0, "vs_rebuild": 0, "vs_allsite": 0, "n": len(life_rows)
    }
    for row in life_rows:
        for method, ratio in row["ratios_vs_index_topk"].items():
            life_ratios[method].append(ratio)
            if ratio > 1:
                wins[method] += 1
            elif ratio < 1:
                wins[f"{method}_loss"] += 1
            else:
                wins[f"{method}_tie"] += 1
        be = row.get("break_even_observed") or {}
        for key in ("vs_demand", "vs_demand_maintained", "vs_rebuild", "vs_allsite"):
            if be.get(key):
                break_even[key] += 1

    # Design-level aggregation: median across 3 repeats within each of 16 designs,
    # then summary across designs (repeats are not independent traffic draws).
    design_groups = defaultdict(list)
    for row in life_rows:
        design_groups[row["design_id"]].append(row)
    design_level_ratios = defaultdict(list)
    design_wins = defaultdict(int)
    for design_id, rows in sorted(design_groups.items()):
        methods = sorted({m for r in rows for m in r["ratios_vs_index_topk"]})
        for method in methods:
            vals = [r["ratios_vs_index_topk"][method] for r in rows if method in r["ratios_vs_index_topk"]]
            if not vals:
                continue
            med = _median(vals)
            design_level_ratios[method].append(med)
            if med > 1:
                design_wins[method] += 1
            elif med < 1:
                design_wins[f"{method}_loss"] += 1
            else:
                design_wins[f"{method}_tie"] += 1

    def ratio_block(store, wins_map=None):
        wins_map = wins if wins_map is None else wins_map
        out = {}
        for m, v in store.items():
            out[m] = {
                "median": _median(v),
                "p90": None if not v else sorted(v)[min(len(v) - 1, int(0.9 * len(v)))],
                "n": len(v),
                "wins_gt1": wins_map[m],
                "losses": wins_map[f"{m}_loss"],
                "ties": wins_map[f"{m}_tie"],
            }
        return out

    long_rows = [r for r in by.get("long_revision", []) if r["status"] == "ok"]
    long_summary = {}
    long_life_ratios = defaultdict(list)
    for wid in sorted({r["workload_id"] for r in long_rows}):
        subset = [r for r in long_rows if r["workload_id"] == wid]
        long_summary[wid] = {
            "n": len(subset),
            "repair_update_ms_median": _median([r["repair_total_update_ms"] for r in subset]),
            "rebuild_update_ms_median": _median([r["rebuild_total_update_ms"] for r in subset]),
            "demand_maintained_update_ms_median": _median([
                r.get("demand_maintained_total_update_ms") for r in subset
                if r.get("demand_maintained_total_update_ms") is not None]),
            "ratio_rebuild_over_repair_median": _median(
                [r["ratio_rebuild_over_repair_update_only"] for r in subset]),
            "ratio_demand_maintained_over_repair_update_only_median": _median([
                r.get("ratio_demand_maintained_over_repair_update_only") for r in subset
                if r.get("ratio_demand_maintained_over_repair_update_only") is not None]),
            "lifecycle_ms_median": {
                "index-topk": _median([
                    (r.get("lifecycle_total_ms") or {}).get("index-topk") for r in subset]),
                "index-rebuild": _median([
                    (r.get("lifecycle_total_ms") or {}).get("index-rebuild") for r in subset]),
                "demand-maintained": _median([
                    (r.get("lifecycle_total_ms") or {}).get("demand-maintained") for r in subset]),
            },
            "lifecycle_ratio_vs_index_topk_median": {
                "index-rebuild": _median([
                    (r.get("ratios_vs_index_topk_lifecycle") or {}).get("index-rebuild")
                    for r in subset]),
                "demand-maintained": _median([
                    (r.get("ratios_vs_index_topk_lifecycle") or {}).get("demand-maintained")
                    for r in subset]),
            },
            "nonempty_edits_median": _median([r["nonempty_edits"] for r in subset]),
            "threshold_mismatch_spots": sum(r["threshold_mismatch_spots"] for r in subset),
            "amendment": subset[0].get("amendment"),
        }
        for r in subset:
            for method, ratio in (r.get("ratios_vs_index_topk_lifecycle") or {}).items():
                long_life_ratios[method].append(ratio)

    scale_rows = [r for r in by.get("origin_scaling", []) if r["status"] == "ok"]
    scaling = {}
    for key in sorted({(r["origins"], r["budget_s"], r["step_s"]) for r in scale_rows}):
        o, b, s = key
        subset = [r for r in scale_rows if (r["origins"], r["budget_s"], r["step_s"]) == key]
        scaling[f"o{o}_b{b}_s{s}"] = {
            "n": len(subset),
            "index_lifecycle_ms_median": _median([r["index_topk_lifecycle_ms"] for r in subset]),
            "demand_standalone_ms_median": _median([r["demand_standalone_ms"] for r in subset]),
            "ratio_demand_over_index_median": _median([
                paired_ratio(r["demand_standalone_ms"], r["index_topk_lifecycle_ms"]) for r in subset]),
            "states_median": _median([r["states"] for r in subset]),
        }

    # Honest verdict from corrected lifecycle panel (primary = demand-maintained).
    ratios = ratio_block(life_ratios)
    life_demand = ratios.get("demand-driven", {})
    life_demand_maintained = ratios.get("demand-maintained", {})
    med_demand = life_demand.get("median")
    med_demand_maintained = life_demand_maintained.get("median")
    p90_demand_maintained = life_demand_maintained.get("p90")
    if mismatches:
        verdict = "VALIDATION_INCOMPLETE"
        conclusion = "Unresolved exact-output mismatches stop a performance claim."
    elif (
        med_demand_maintained is not None
        and med_demand_maintained > 1
        and (p90_demand_maintained or 0) > 1
    ):
        verdict = "EXACT_METHOD_DEMONSTRATED_CONDITIONAL_BENEFIT"
        conclusion = (
            f"Under package1-corrected timing, maintained top-k beat demand-maintained on "
            f"lifecycle totals (median ratio {med_demand_maintained}, p90 {p90_demand_maintained}, "
            f"wins {life_demand_maintained.get('wins_gt1')}/{life_demand_maintained.get('n')}). "
            f"Against independent demand-driven rebuilds, median ratio is {med_demand}. "
            "Benefit is conditional on this scenario panel; not a general real-time claim."
        )
    elif med_demand_maintained is not None and med_demand_maintained <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE"
        conclusion = (
            f"No clear lifecycle advantage vs demand-maintained (median ratio {med_demand_maintained}) "
            "under corrected equal-service accounting."
        )
    else:
        verdict = "VALIDATION_INCOMPLETE"
        conclusion = "Lifecycle evidence inconclusive."
    if verdict == "EXACT_METHOD_DEMONSTRATED_CONDITIONAL_BENEFIT" and (p90_demand_maintained or 0) <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE"
        conclusion = (
            f"Point median vs demand-maintained is {med_demand_maintained}, but p90 spans parity; "
            "no success declared from an interval that includes equality."
        )

    receipt = {
        "kind": "package2 corrected campaign receipt",
        "protocol": assembled["protocol"],
        "lock_sealed_utc": assembled["lock_sealed_utc"],
        "timing_contract": "package1-corrected-v1",
        "jobs_total": assembled["jobs"],
        "jobs_ok": len(oks),
        "jobs_resource_limit": len(caps),
        "mismatch_total": len(mismatches),
        "mismatches_sample": mismatches[:10],
        "compression": compression,
        "lifecycle_designs": {
            "designs_ok": len(life_rows),
            "unique_designs": len(design_groups),
            "traffic_independence": "scenario_on_shared_historical_model",
            "aggregation": {
                "run_level": "48 timed runs = 16 designs x 3 process repeats",
                "design_level": "median of 3 repeats per design, then median/wins across 16 designs",
            },
            "ratios_vs_index_topk": ratios,
            "design_level_ratios_vs_index_topk": ratio_block(
                design_level_ratios, design_wins),
            "break_even_counts": break_even,
        },
        "long_revision": long_summary,
        "long_revision_lifecycle_ratios_vs_index_topk": {
            m: {
                "median": _median(v),
                "p90": None if not v else sorted(v)[min(len(v) - 1, int(0.9 * len(v)))],
                "n": len(v),
                "wins_gt1": sum(1 for x in v if x > 1),
                "losses": sum(1 for x in v if x < 1),
            }
            for m, v in long_life_ratios.items()
        },
        "origin_scaling": scaling,
        "historical_1_5x_goal": "missed (1.02 [0.85, 94.80]); retained separately",
        "superseded_step7_equal_service_ratios": "INVALID_AS_EQUAL_SERVICE_EVIDENCE",
        "ratio_direction": "baseline_elapsed / dart_ev_elapsed (larger favors DART-EV)",
        "verdict": verdict,
        "conclusion": conclusion,
    }
    RECEIPT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    (OUT_DIR / "summary.json").write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    conclusion_md = OUT_DIR / "scientific_conclusion.md"
    long_dm = (receipt.get("long_revision_lifecycle_ratios_vs_index_topk") or {}).get(
        "demand-maintained") or {}
    conclusion_md.write_text(
        f"# Package 2 scientific conclusion\n\n"
        f"**Short-panel verdict:** `{verdict}`\n\n"
        f"{conclusion}\n\n"
        f"**Long-revision amendment** `long-revision-demand-maintained-v1`: "
        f"full lifecycle maintained-demand/repair median "
        f"{long_dm.get('median')} "
        f"(wins {long_dm.get('wins_gt1')}/{long_dm.get('n')}) with equivalent queries "
        f"after every revision. Update-only rebuild/repair remains separately valuable "
        f"on localized workloads.\n\n"
        f"Timing contract: package1-corrected-v1. "
        f"Step 7 1.239×/2.119× remain invalid as equal-service evidence. "
        f"Historical 1.5× goal miss retained. "
        f"Compression label reduction is reported vs effective S_x, not as total-memory savings.\n",
        encoding="utf-8")
    print(json.dumps({
        "jobs_ok": receipt["jobs_ok"], "caps": receipt["jobs_resource_limit"],
        "mismatches": receipt["mismatch_total"], "verdict": verdict,
        "lifecycle_ratios": receipt["lifecycle_designs"]["ratios_vs_index_topk"],
        "compression_k2": compression["by_S_k2"],
    }, indent=1))
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "analyze", "count", "plan"])
    args = parser.parse_args(argv)
    if args.command == "count":
        ctx = build_context()
        jobs = enumerate_jobs(ctx)
        kinds = defaultdict(int)
        for k, _ in jobs:
            kinds[k] += 1
        print(json.dumps({"jobs": len(jobs), "kinds": dict(kinds)}, indent=1))
        return 0
    if args.command == "plan":
        ctx = build_context()
        jobs = enumerate_jobs(ctx)
        plan = [{"index": i, "kind": k, "params": {
            key: (len(val) if key == "origins" else val)
            for key, val in p.items() if key != "origins"
        } | {"origins_count": len(p["origins"])} } for i, (k, p) in enumerate(jobs)]
        path = OUT_DIR
        path.mkdir(parents=True, exist_ok=True)
        (path / "planned_jobs.json").write_bytes(
            (json.dumps({"jobs": len(plan), "plan": plan}, indent=1) + "\n").encode("utf-8"))
        print("wrote", path / "planned_jobs.json", "jobs", len(plan))
        return 0
    if args.command == "run":
        # Do not mutate the frozen protocol file (lock hashes must remain valid).
        assembled = run_all()
        analyze(assembled)
        return 0
    analyze()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
