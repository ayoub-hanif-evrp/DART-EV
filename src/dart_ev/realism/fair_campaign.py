"""Sealed fair-benchmark campaign (review step 7).

Executes configs/review_benchmark_protocol.yaml under the immutable lock
configs/review_benchmark.lock.json.  Does not alter the protocol from
observed performance.  Raw job records land in results/source/fair_campaign/;
the analysis receipt in results/verification/fair_campaign_receipt.json.

Workload clusters are scenario clusters on the sealed historical-motion
model (condition × issue × corridor × revision kind), not 24 independent
SUMO demand draws — labeled accordingly in every receipt.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter_ns

import yaml

from dart_ev.incremental.schema import digest, read
from dart_ev.realism.benchmark_boundaries import paired_ratio
from dart_ev.realism.benchmark_design import digest_origins, origin_request_sets
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.menu_replay import generate_menu, price_menu
from dart_ev.realism.models import Field
from dart_ev.realism.online import (
    CostView, OnlineFootprint, OnlineGraphMaintainer, OnlineIndex, build_graph_only, graph_signature)
from dart_ev.realism.release_study import inputs, prepared
from dart_ev.realism.service_adapters import ExactAdapter, equivalent_thresholds, valid_topk
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.forward_search import DemandDrivenBackward, ForwardModel
from dart_ev.incremental.units import ticks_to_wh

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL_PATH = ROOT / "configs/review_benchmark_protocol.yaml"
LOCK_PATH = ROOT / "configs/review_benchmark.lock.json"
OUT_DIR = ROOT / "results/source/fair_campaign"
SCRATCH = ROOT / "tmp/fair_campaign"
RECEIPT = ROOT / "results/verification/fair_campaign_receipt.json"
BATTERY_FRACTIONS = (0.06, 0.08, 0.10, 0.15, 0.20)


def _ms(started):
    return round((perf_counter_ns() - started) / 1e6, 3)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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


def topology_with_origins(base, origins):
    topo = dict(base)
    topo["origins"] = list(origins)
    return topo


def make_field(topology, fit, config, vehicle, condition, issue, data=(), disruption=None):
    return Field(topology, config, vehicle, fit, data, condition, issue, disruption)


def _thresholds(adapter_or_labels):
    if isinstance(adapter_or_labels, list):
        return [{"site": r.site, "threshold_wh": r.need_wh} for r in adapter_or_labels]
    return adapter_or_labels


def check_exact_agreement(graph, sources, k):
    """All exact methods agree with the direct inverse on every origin."""
    direct = full_direct(graph)
    mismatches = []
    methods = {}
    for name, factory in (
        ("index-topk", lambda: ExactAdapter("index-topk", graph, k)),
        ("index-allsite", lambda: ExactAdapter("index-allsite", graph, k, all_sites=True)),
        ("demand-driven", lambda: ExactAdapter("demand-driven", graph, k)),
        ("forward", lambda: ExactAdapter("forward", graph, k)),
    ):
        adapter = factory()
        methods[name] = {}
        for origin, source in sources.items():
            reply = adapter.rank_thresholds(source, witnesses=True)
            methods[name][origin] = [r["threshold_wh"] for r in reply.thresholds]
            if not valid_topk(reply.thresholds, direct[source], k):
                mismatches.append({"method": name, "origin": origin, "kind": "topk"})
    # Rebuild on static graph must match top-k answers.
    for origin, source in sources.items():
        if methods["index-topk"][origin] != methods["demand-driven"][origin]:
            # threshold values only
            if not equivalent_thresholds(
                ExactAdapter("index-topk", graph, k).rank_thresholds(source).thresholds,
                ExactAdapter("demand-driven", graph, k).rank_thresholds(source).thresholds,
            ):
                mismatches.append({"method": "demand-vs-index", "origin": origin, "kind": "values"})
    return mismatches, methods


def cold_scaling_job(ctx, origins, budget, step, k, repeat):
    """Prepared-graph service: one graph-only build shared; each method pays its solver."""
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    limits = ctx["limits"]
    started = perf_counter_ns()
    try:
        built = build_graph_only(footprint, field, origins, budget, step, limits)
    except IndexLimit as error:
        return {
            "status": "resource_limit", "states": error.states, "arcs": error.arcs,
            "elapsed_ms": _ms(started), "origins": len(origins), "budget_s": budget,
            "step_s": step, "k": k, "repeat": repeat,
            "origins_digest": digest_origins(origins),
        }
    build_ms = _ms(started)
    graph = built["graph"]
    sources = built["sources"]
    capacity = graph.grid.capacity_wh
    batteries = [round(f * capacity) for f in BATTERY_FRACTIONS]
    source0 = next(iter(sources.values()))
    shared = {}
    for method in ("index-topk", "index-allsite", "demand-driven", "forward"):
        adapter = ExactAdapter(method, graph, k, all_sites=(method == "index-allsite"))
        cold = []
        warm = []
        for origin, source in sources.items():
            started = perf_counter_ns()
            reply = adapter.rank_thresholds(source, witnesses=True)
            cold.append({"origin": origin, "ms": _ms(started),
                         "thresholds": [r["threshold_wh"] for r in reply.thresholds]})
            started = perf_counter_ns()
            reply2 = adapter.rank_thresholds(source, witnesses=False)
            warm.append({"origin": origin, "ms": _ms(started),
                         "thresholds": [r["threshold_wh"] for r in reply2.thresholds]})
        # Same battery levels for every method (defect D).
        started = perf_counter_ns()
        adapter.battery_sweep(source0, batteries, witnesses=False)
        sweep_ms = _ms(started)
        shared[method] = {
            "prep_ms": adapter._prep_ms,
            "cold_queries": cold,
            "warm_queries": warm,
            "cold_total_ms": round(sum(r["ms"] for r in cold), 3),
            "warm_total_ms": round(sum(r["ms"] for r in warm), 3),
            "sweep_ms": sweep_ms,
        }
    mismatches, _ = check_exact_agreement(graph, sources, k)
    return {
        "status": "ok", "job": "cold_scaling", "repeat": repeat,
        "origins": len(origins), "budget_s": budget, "step_s": step, "k": k,
        "origins_digest": digest_origins(origins),
        "build": {
            "elapsed_ms": build_ms,
            "states": built["states"],
            "arcs": built["arcs"],
            **built["components_ms"],
            "index_constructed": False,
        },
        "shared_graph_services": shared,
        "mismatches": mismatches,
        "boundary": "shared_preconstructed_graph",
        "accounting_note": "graph-only shared build; each method pays own solver prep+queries+sweep",
    }


def _revision_sequence(ctx, topo, condition, issue, kind, corridor_name):
    """Return a list of (label, traffic, field) phases starting with initial."""
    fit, config, vehicle = ctx["fit"], ctx["config"], ctx["vehicle"]
    corridor = ctx["topology"]["corridors"][corridor_name]
    event = corridor | {"on": issue + 15, "off": issue + 300 - 15}
    initial = make_field(topo, fit, config, vehicle, condition, issue)
    phases = [("initial", "historical", initial)]
    if kind == "empty_control":
        phases.append(("empty", "historical", initial))
    elif kind == "scheduled_corridor_restriction":
        phases.append(("restriction", "historical",
                       make_field(topo, fit, config, vehicle, condition, issue, (), event)))
    elif kind == "corridor_reopening":
        phases.append(("restriction", "historical",
                       make_field(topo, fit, config, vehicle, condition, issue, (), event)))
        phases.append(("reopen", "historical", initial))
    elif kind == "recent_observation_revision":
        obs = ctx["observations"][ctx["obs_i"] % 4]
        phases.append(("recent", "recent",
                       make_field(topo, fit, config, vehicle, condition, issue, obs)))
    elif kind == "broad_field_change":
        other = "rush_hour" if condition == "normal" else "normal"
        phases.append(("broad", "historical",
                       make_field(topo, fit, config, vehicle, other, issue)))
    elif kind == "local_exposed_edit":
        phases.append(("restriction", "historical",
                       make_field(topo, fit, config, vehicle, condition, issue, (), event)))
    elif kind == "no_op_outside_footprint":
        # Event on an edge that is not a corridor of interest for these origins:
        # still a real field object; may be no-op for the maintained index.
        far = {"edges": [ctx["far_edge"]], "on": issue + 15, "off": issue + 60, "speed": 1.0}
        phases.append(("noop_attempt", "historical",
                       make_field(topo, fit, config, vehicle, condition, issue, (), far)))
    else:
        raise ValueError(kind)
    return phases


def _query_maintained(index, sources, method, k):
    """Time threshold queries against the actual maintained Index instance."""
    adapter = ExactAdapter.wrap_index(method, index, k)
    assert adapter._index is index
    started = perf_counter_ns()
    out = {}
    for origin, source in sources.items():
        reply = adapter.rank_thresholds(source, witnesses=False)
        out[origin] = [r["threshold_wh"] for r in reply.thresholds]
    return out, _ms(started), adapter


def _run_index_lifecycle(footprint, phases, origins, budget, step, limits, k, *, rebuild):
    """Independent end-to-end lifecycle for one OnlineIndex maintenance mode."""
    method = "index-rebuild" if rebuild else "index-topk"
    components = {
        "forecast_preparation_ms": 0.0,
        "graph_generation_ms": 0.0,
        "id_mapping_ms": 0.0,
        "mutation_ms": 0.0,
        "solver_setup_or_repair_ms": 0.0,
        "threshold_evaluation_ms": 0.0,
        "witness_reconstruction_ms": 0.0,
    }
    rows = []
    wall0 = perf_counter_ns()
    label0, traffic0, field0 = phases[0]
    started = perf_counter_ns()
    active = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
    cold_ms = _ms(started)
    build = active.build
    components["forecast_preparation_ms"] += build.get("static_field_ms", 0.0)
    components["graph_generation_ms"] += build.get("expansion_ms", 0.0)
    components["id_mapping_ms"] += build.get("identifiers_ms", 0.0)
    components["mutation_ms"] += build.get("compile_ms", 0.0)
    components["solver_setup_or_repair_ms"] += build.get("labels_ms", 0.0)
    q_out, q_ms, _ = _query_maintained(active.index, active.sources, method, k)
    components["threshold_evaluation_ms"] += q_ms
    total = cold_ms + q_ms
    service_only = q_ms
    rows.append({
        "phase": label0, "traffic": traffic0,
        "update_ms": 0.0, "query_ms": q_ms, "cold_build_ms": cold_ms,
        "stats": None, "states": len(active.index.graph.states),
        "arcs": len(active.index.graph.arcs),
        "changed_arcs": None, "thresholds": q_out,
        "index_id": id(active.index),
    })
    for label, traffic, field in phases[1:]:
        started = perf_counter_ns()
        stats = active.update(field, traffic=traffic, rebuild=rebuild)
        update_ms = _ms(started)
        components["forecast_preparation_ms"] += stats.get("field_ms", 0.0)
        components["graph_generation_ms"] += stats.get("discovery_ms", 0.0)
        components["id_mapping_ms"] += stats.get("mapping_ms", 0.0)
        components["mutation_ms"] += stats.get("mutation_ms", 0.0)
        components["solver_setup_or_repair_ms"] += stats.get("label_ms", 0.0)
        q_out, q_ms, _ = _query_maintained(active.index, active.sources, method, k)
        components["threshold_evaluation_ms"] += q_ms
        total += update_ms + q_ms
        service_only += q_ms
        rows.append({
            "phase": label, "traffic": traffic,
            "update_ms": update_ms, "query_ms": q_ms, "cold_build_ms": 0.0,
            "stats": stats, "states": len(active.index.graph.states),
            "arcs": len(active.index.graph.arcs),
            "changed_arcs": None if stats is None else stats.get("changed_arcs"),
            "thresholds": q_out, "index_id": id(active.index),
        })
    enclosing = _ms(wall0)
    residual = round(enclosing - total, 3)
    return {
        "method": method,
        "active": active,
        "rows": rows,
        "lifecycle_total_ms": round(total, 3),
        "service_only_ms": round(service_only, 3),
        "enclosing_wall_ms": enclosing,
        "residual_ms": residual,
        "components_ms": {key: round(val, 3) for key, val in components.items()},
        "final_signature": graph_signature(active.index.graph),
    }


def _run_ondemand_lifecycle(footprint, phases, origins, budget, step, limits, k, method):
    """Independent lifecycle: each phase pays a fresh graph-only build + solver."""
    components = {
        "forecast_preparation_ms": 0.0,
        "graph_generation_ms": 0.0,
        "id_mapping_ms": 0.0,
        "mutation_ms": 0.0,
        "solver_setup_or_repair_ms": 0.0,
        "threshold_evaluation_ms": 0.0,
        "witness_reconstruction_ms": 0.0,
    }
    rows = []
    total = 0.0
    service_only = 0.0
    wall0 = perf_counter_ns()
    last_sig = None
    for phase_i, (label, traffic, field) in enumerate(phases):
        started = perf_counter_ns()
        built = build_graph_only(
            footprint, field, origins, budget, step, limits, traffic=traffic)
        graph_ms = _ms(started)
        for key in (
            "forecast_preparation_ms", "graph_generation_ms",
            "id_mapping_ms", "mutation_ms",
        ):
            components[key] += built["components_ms"][key]
        adapter = ExactAdapter(method, built["graph"], k)
        components["solver_setup_or_repair_ms"] += adapter._prep_ms
        started_q = perf_counter_ns()
        out = {}
        for origin, source in built["sources"].items():
            reply = adapter.rank_thresholds(source, witnesses=False)
            out[origin] = [r["threshold_wh"] for r in reply.thresholds]
        query_ms = _ms(started_q)
        components["threshold_evaluation_ms"] += query_ms
        phase_ms = graph_ms + adapter._prep_ms + query_ms
        total += phase_ms
        service_only += adapter._prep_ms + query_ms
        last_sig = graph_signature(built["graph"])
        rows.append({
            "phase": label, "traffic": traffic,
            "graph_only_ms": graph_ms, "prep_ms": adapter._prep_ms,
            "query_ms": query_ms, "phase_ms": round(phase_ms, 3),
            "states": built["states"], "arcs": built["arcs"],
            "thresholds": out, "index_constructed": False,
            "cold_phase": phase_i == 0,
        })
    enclosing = _ms(wall0)
    residual = round(enclosing - total, 3)
    return {
        "method": method,
        "rows": rows,
        "lifecycle_total_ms": round(total, 3),
        "service_only_ms": round(service_only, 3),
        "enclosing_wall_ms": enclosing,
        "residual_ms": residual,
        "components_ms": {key: round(val, 3) for key, val in components.items()},
        "final_signature": last_sig,
    }


def _run_demand_maintained_lifecycle(footprint, phases, origins, budget, step, limits, k):
    """Maintained-graph demand-driven lifecycle (no Index construction in baseline)."""
    components = {
        "forecast_preparation_ms": 0.0,
        "graph_generation_ms": 0.0,
        "id_mapping_ms": 0.0,
        "mutation_ms": 0.0,
        "solver_setup_or_repair_ms": 0.0,
        "threshold_evaluation_ms": 0.0,
        "witness_reconstruction_ms": 0.0,
    }
    rows = []
    wall0 = perf_counter_ns()
    label0, traffic0, field0 = phases[0]
    started = perf_counter_ns()
    active = OnlineGraphMaintainer(
        footprint, field0, origins, budget, step, limits, traffic=traffic0)
    cold_ms = _ms(started)
    build = active.build
    components["forecast_preparation_ms"] += build.get("static_field_ms", 0.0)
    components["graph_generation_ms"] += build.get("expansion_ms", 0.0)
    components["id_mapping_ms"] += build.get("identifiers_ms", 0.0)
    components["mutation_ms"] += build.get("compile_ms", 0.0)
    # One lazy DP solver for the maintained graph: shared memo across origins
    # in a batch; DemandDrivenBackward clears rows only when graph.revision moves.
    solver = DemandDrivenBackward(active.graph, k)
    started_q = perf_counter_ns()
    out = {}
    for origin, source in active.sources.items():
        out[origin] = [label.need_wh for label in solver.labels(source)]
    q_ms = _ms(started_q)
    components["threshold_evaluation_ms"] += q_ms
    total = cold_ms + q_ms
    service_only = q_ms
    rows.append({
        "phase": label0,
        "traffic": traffic0,
        "update_ms": 0.0,
        "query_ms": q_ms,
        "cold_build_ms": cold_ms,
        "stats": None,
        "states": len(active.graph.states),
        "arcs": len(active.graph.arcs),
        "changed_arcs": None,
        "thresholds": out,
        "index_constructed": False,
        "memo_policy": "shared_batch_conservative_revision_invalidation",
    })
    for label, traffic, field in phases[1:]:
        started = perf_counter_ns()
        stats = active.update(field, traffic=traffic)
        update_ms = _ms(started)
        components["forecast_preparation_ms"] += stats.get("field_ms", 0.0)
        components["graph_generation_ms"] += stats.get("discovery_ms", 0.0)
        components["id_mapping_ms"] += stats.get("mapping_ms", 0.0)
        components["mutation_ms"] += stats.get("mutation_ms", 0.0)
        started_q = perf_counter_ns()
        out = {}
        for origin, source in active.sources.items():
            out[origin] = [row.need_wh for row in solver.labels(source)]
        q_ms = _ms(started_q)
        components["threshold_evaluation_ms"] += q_ms
        total += update_ms + q_ms
        service_only += q_ms
        rows.append({
            "phase": label,
            "traffic": traffic,
            "update_ms": update_ms,
            "query_ms": q_ms,
            "cold_build_ms": 0.0,
            "stats": stats,
            "states": len(active.graph.states),
            "arcs": len(active.graph.arcs),
            "changed_arcs": stats.get("changed_arcs"),
            "thresholds": out,
            "index_constructed": False,
            "memo_policy": "shared_batch_conservative_revision_invalidation",
        })
    enclosing = _ms(wall0)
    residual = round(enclosing - total, 3)
    return {
        "method": "demand-maintained",
        "rows": rows,
        "lifecycle_total_ms": round(total, 3),
        "service_only_ms": round(service_only, 3),
        "enclosing_wall_ms": enclosing,
        "residual_ms": residual,
        "components_ms": {key: round(val, 3) for key, val in components.items()},
        "final_signature": graph_signature(active.graph),
        "memo_policy": "shared_batch_conservative_revision_invalidation",
    }


def lifecycle_cluster_job(ctx, cluster_id, origins, budget, step, k, repeat):
    """Independent equal-service lifecycles per method (timing defects A-D fixed)."""
    protocol = ctx["protocol"]
    kinds = protocol["workload_clusters"]["revision_kinds"]
    conditions = protocol["workload_clusters"]["traffic_conditions"]
    issues = protocol["workload_clusters"]["issue_s"]
    kind = kinds[cluster_id % len(kinds)]
    condition = conditions[cluster_id % len(conditions)]
    issue = issues[cluster_id % len(issues)]
    corridor_name = "U1" if (cluster_id // 2) % 2 == 0 else "U2"
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    phases = _revision_sequence(ctx, topo, condition, issue, kind, corridor_name)
    limits = ctx["limits"]
    mismatches = []
    try:
        repair = _run_index_lifecycle(
            footprint, phases, origins, budget, step, limits, k, rebuild=False)
        rebuild = _run_index_lifecycle(
            footprint, phases, origins, budget, step, limits, k, rebuild=True)
        demand = _run_ondemand_lifecycle(
            footprint, phases, origins, budget, step, limits, k, "demand-driven")
        demand_maintained = _run_demand_maintained_lifecycle(
            footprint, phases, origins, budget, step, limits, k)
        forward = _run_ondemand_lifecycle(
            footprint, phases, origins, budget, step, limits, k, "forward")
    except IndexLimit as error:
        return {"status": "resource_limit", "states": error.states, "arcs": error.arcs,
                "elapsed_ms": None, "cluster_id": cluster_id, "kind": kind}

    for phase_i, (label, _, _) in enumerate(phases):
        for origin in repair["rows"][phase_i]["thresholds"]:
            vals = [
                repair["rows"][phase_i]["thresholds"][origin],
                rebuild["rows"][phase_i]["thresholds"][origin],
                demand["rows"][phase_i]["thresholds"][origin],
                demand_maintained["rows"][phase_i]["thresholds"][origin],
                forward["rows"][phase_i]["thresholds"][origin],
            ]
            if not all(v == vals[0] for v in vals):
                mismatches.append({"phase": label, "origin": origin, "values": vals})

    final_label, final_traffic, final_field = phases[-1]
    independent = build_graph_only(
        footprint, final_field, origins, budget, step, limits, traffic=final_traffic)
    indep_sig = graph_signature(independent["graph"])
    if indep_sig != repair["final_signature"]:
        mismatches.append({
            "phase": final_label, "kind": "graph_signature",
            "repair_vs_independent": "mismatch",
        })

    repair_ids = {row["index_id"] for row in repair["rows"]}
    rebuild_ids = {row["index_id"] for row in rebuild["rows"]}
    if len(repair_ids) != 1 or len(rebuild_ids) != 1:
        mismatches.append({"kind": "index_identity", "repair_ids": list(repair_ids),
                           "rebuild_ids": list(rebuild_ids)})

    lifecycle = {
        "index-topk": repair["lifecycle_total_ms"],
        "index-rebuild": rebuild["lifecycle_total_ms"],
        "demand-driven": demand["lifecycle_total_ms"],
        "demand-maintained": demand_maintained["lifecycle_total_ms"],
        "forward": forward["lifecycle_total_ms"],
    }
    service_only = {
        "index-topk": repair["service_only_ms"],
        "index-rebuild": rebuild["service_only_ms"],
        "demand-driven": demand["service_only_ms"],
        "demand-maintained": demand_maintained["service_only_ms"],
        "forward": forward["service_only_ms"],
    }
    return {
        "status": "ok", "job": "lifecycle_cluster", "cluster_id": cluster_id,
        "repeat": repeat, "kind": kind, "condition": condition, "issue_s": issue,
        "corridor": corridor_name, "origins": len(origins), "budget_s": budget,
        "step_s": step, "k": k, "origins_digest": digest_origins(origins),
        "traffic_independence": "scenario_on_shared_historical_model",
        "accounting_note": (
            "Independent complete lifecycle per method on identical sealed inputs. "
            "Index methods pay one OnlineIndex cold build + their repair/rebuild "
            "updates and query the same maintained Index instance (wrap_index). "
            "On-demand methods pay a fresh graph-only expand/compile + solver prep "
            "on every phase; they never share or impute index update cost. "
            "Demand-maintained updates the graph in place and runs "
            "DemandDrivenBackward directly without constructing any Index. "
            "Forward threshold-only uses witnesses=False. "
            "Ratio direction: baseline_elapsed / dart_ev_elapsed."
        ),
        "timing_contract_version": "package1-corrected-v1",
        "rows": {
            "index-topk": repair["rows"],
            "index-rebuild": rebuild["rows"],
            "demand-driven": demand["rows"],
            "demand-maintained": demand_maintained["rows"],
            "forward": forward["rows"],
        },
        "components_ms": {
            "index-topk": repair["components_ms"],
            "index-rebuild": rebuild["components_ms"],
            "demand-driven": demand["components_ms"],
            "demand-maintained": demand_maintained["components_ms"],
            "forward": forward["components_ms"],
        },
        "enclosing_wall_ms": {
            "index-topk": repair["enclosing_wall_ms"],
            "index-rebuild": rebuild["enclosing_wall_ms"],
            "demand-driven": demand["enclosing_wall_ms"],
            "demand-maintained": demand_maintained["enclosing_wall_ms"],
            "forward": forward["enclosing_wall_ms"],
        },
        "residual_ms": {
            "index-topk": repair["residual_ms"],
            "index-rebuild": rebuild["residual_ms"],
            "demand-driven": demand["residual_ms"],
            "demand-maintained": demand_maintained["residual_ms"],
            "forward": forward["residual_ms"],
        },
        "lifecycle_total_ms": lifecycle,
        "service_only_ms": service_only,
        "ratios_vs_index_topk": {
            m: round(paired_ratio(lifecycle[m], lifecycle["index-topk"]), 4)
            for m in lifecycle if m != "index-topk"
        },
        "service_only_ratios_vs_index_topk": {
            m: round(paired_ratio(service_only[m], service_only["index-topk"]), 4)
            for m in service_only if m != "index-topk"
        },
        "mismatches": mismatches,
        "boundary": "end_to_end_lifecycle",
        "historical_defective_ratios_superseded": {
            "demand_driven_median": 1.239,
            "forward_median": 2.119,
            "status": "INVALID_AS_EQUAL_SERVICE_EVIDENCE",
            "reason": (
                "prior accounting double-charged OnlineIndex cold build, "
                "queried freshly rebuilt Index substitutes, and imputed "
                "mean(repair,rebuild) update cost onto on-demand methods"
            ),
        },
    }


def long_sequence_job(ctx, origins, budget, step, k, repeat, revisions=100):
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    condition, issue = "normal", 900
    corridor = ctx["topology"]["corridors"]["U1"]
    limits = ctx["limits"]
    field0 = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, issue)
    try:
        repair_idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
        rebuild_idx = OnlineIndex(footprint, field0, origins, budget, step, limits, k=k)
    except IndexLimit as error:
        return {"status": "resource_limit", "states": error.states, "arcs": error.arcs}
    repair_ms = rebuild_ms = 0.0
    states = []
    mismatches = 0
    for i in range(revisions):
        if i % 2 == 0:
            event = corridor | {"on": issue + 15, "off": issue + budget - 15}
            field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                               condition, issue, (), event)
        else:
            field = field0
        started = perf_counter_ns()
        repair_idx.update(field, traffic="historical", rebuild=False)
        repair_ms += _ms(started)
        started = perf_counter_ns()
        rebuild_idx.update(field, traffic="historical", rebuild=True)
        rebuild_ms += _ms(started)
        # Spot-check thresholds every 10 revisions.
        if i % 10 == 9:
            source = next(iter(repair_idx.sources.values()))
            a = [r.need_wh for r in repair_idx.index.labels(source)]
            b = [r.need_wh for r in rebuild_idx.index.labels(source)]
            if a != b:
                mismatches += 1
        states.append(len(repair_idx.index.graph.states))
    return {
        "status": "ok", "job": "long_sequence", "repeat": repeat,
        "revisions": revisions, "origins": len(origins), "budget_s": budget,
        "step_s": step, "k": k,
        "repair_total_update_ms": round(repair_ms, 3),
        "rebuild_total_update_ms": round(rebuild_ms, 3),
        "ratio_rebuild_over_repair": round(paired_ratio(rebuild_ms, repair_ms), 4),
        "states_first": states[0], "states_last": states[-1], "states_max": max(states),
        "threshold_mismatch_spots": mismatches,
        "boundary": "end_to_end_lifecycle",
    }


def menu_job(ctx, origins, budget, step, k, limits_per_site):
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    condition, issue = "normal", 900
    corridor = ctx["topology"]["corridors"]["U1"]
    event = corridor | {"on": issue + 15, "off": issue + budget - 15}
    initial = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, issue)
    restricted = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"],
                            condition, issue, (), event)
    active = OnlineIndex(footprint, initial, origins, budget, step, ctx["limits"], k=k)
    # Capture physical menus on the initial field for each origin.
    static_menus = {}
    for origin, source in active.sources.items():
        sites = sorted({s for terms in active.index.graph.terminals for s in terms})
        static_menus[origin] = generate_menu(active.index.graph, source, sites, max(limits_per_site))
    active.update(restricted, traffic="historical")
    graph = active.index.graph
    view = CostView(footprint, restricted, step, budget, "historical")
    units = restricted.units
    capacity = graph.grid.capacity_wh
    batteries = [round(f * capacity) for f in BATTERY_FRACTIONS]
    model = ForwardModel(graph)
    rows = []
    for origin, source in active.sources.items():
        exact = {r.site: r.need_wh for r in active.index.labels(source)}
        exact_values = sorted(exact.values())
        for limit in limits_per_site:
            # Static: replay the initial capture (truncated to limit paths/site).
            menu_static = {site: paths[:limit] for site, paths in static_menus[origin].items()}
            priced_s, _ = price_menu(view, ("start:" + origin, 0), menu_static)
            # Refreshed: generate on the restricted graph.
            started = perf_counter_ns()
            menu_r = generate_menu(graph, source, sorted(exact), limit)
            gen_ms = _ms(started)
            started = perf_counter_ns()
            priced_r, _ = price_menu(view, ("start:" + origin, 0), menu_r)
            price_ms = _ms(started)
            for label, priced in (("static", priced_s), ("refreshed", priced_r)):
                values = sorted(priced.values())
                gap1 = (values[0] - exact_values[0]) if values and exact_values else None
                coverage = [
                    {"battery_wh": ticks_to_wh(b, units),
                     "exact_sites": int(len(model.sites_at(b, source))),
                     "menu_sites": int(sum(1 for v in priced.values() if v <= b))}
                    for b in batteries
                ]
                misses = sum(1 for c in coverage if c["menu_sites"] < c["exact_sites"])
                rows.append({
                    "origin": origin, "menu": label, "limit": limit,
                    "priced_wh": {str(s): ticks_to_wh(v, units) for s, v in priced.items()},
                    "exact_wh": {str(s): ticks_to_wh(v, units) for s, v in exact.items()},
                    "gap_first_wh": None if gap1 is None else ticks_to_wh(gap1, units),
                    "coverage": coverage, "miss_cells": misses,
                    "menu_size": {str(s): len(p) for s, p in (menu_static if label == "static" else menu_r).items()},
                    "generation_ms": None if label == "static" else gen_ms,
                    "pricing_ms": price_ms,
                })
    return {
        "status": "ok", "job": "menu_completeness",
        "origins": len(origins), "budget_s": budget, "step_s": step,
        "rows": rows, "independent_groups": len(origins),
        "note": "battery cells within one origin are correlated",
    }


def resource_limit_job(ctx, origins, budget, step, k):
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    started = perf_counter_ns()
    try:
        active = OnlineIndex(footprint, field, origins, budget, step, ctx["limits"], k=k)
        return {"status": "ok", "job": "resource_limit_confirm", "unexpected_success": True,
                "states": len(active.index.graph.states), "arcs": len(active.index.graph.arcs),
                "elapsed_ms": _ms(started), "origins": len(origins),
                "budget_s": budget, "step_s": step}
    except IndexLimit as error:
        return {"status": "resource_limit", "job": "resource_limit_confirm",
                "states": error.states, "arcs": error.arcs, "elapsed_ms": _ms(started),
                "origins": len(origins), "budget_s": budget, "step_s": step, "k": k}


def build_context():
    lock, errors = verify_lock()
    if errors:
        raise SystemExit("protocol lock verification failed: " + "; ".join(errors))
    protocol = load_protocol()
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
    # Far edge for no-op attempts: a legal edge not in the sealed origin set.
    far_edge = next(e for e in sorted(topology["roads"]) if e not in topology["origins"])
    return {
        "lock": lock, "protocol": protocol, "topology": topology, "limits": release["limits"],
        "fit": fit, "config": config, "vehicle": vehicle, "observations": observations,
        "obs_i": 0, "samples": samples, "far_edge": far_edge,
        "input_hashes": {name: meta["sha256"] for name, meta in lock["files"].items()},
    }


def enumerate_jobs(ctx):
    protocol = ctx["protocol"]
    samples = ctx["samples"]
    reps = protocol["repetitions"]["principal_cells"]
    jobs = []
    # Expected resource limits (one attempt each; success would be unexpected).
    for cell in protocol["principal_cells"]["expected_resource_limits"]:
        count = cell["origins"][0] if isinstance(cell["origins"], list) else cell["origins"]
        jobs.append(("resource_limit", {
            "origins": samples[count], "budget": cell["budget_s"], "step": cell["step_s"], "k": 2}))
    # Cold origin scaling 300/5 and 600/5.
    for count in protocol["principal_cells"]["cold_origin_scaling_300_5"]["origins"]:
        for rep in range(reps):
            jobs.append(("cold_scaling", {
                "origins": samples[count], "budget": 300, "step": 5, "k": 2, "repeat": rep}))
    for count in protocol["principal_cells"]["cold_origin_scaling_600_5"]["origins"]:
        for rep in range(reps):
            jobs.append(("cold_scaling", {
                "origins": samples[count], "budget": 600, "step": 5, "k": 2, "repeat": rep}))
    # Fine grid.
    for rep in range(reps):
        jobs.append(("cold_scaling", {
            "origins": samples[1], "budget": 300, "step": 2, "k": 2, "repeat": rep}))
    # k sensitivity.
    for k in protocol["principal_cells"]["k_sensitivity_on_tractable"]["k"]:
        for rep in range(reps):
            jobs.append(("cold_scaling", {
                "origins": samples[8], "budget": 300, "step": 5, "k": k, "repeat": rep,
                "tag": "k_sensitivity"}))
    # Lifecycle clusters (24 scenario clusters, 1 rep each — principal diversity).
    for cluster_id in range(protocol["workload_clusters"]["target_count"]):
        jobs.append(("lifecycle_cluster", {
            "cluster_id": cluster_id, "origins": samples[8], "budget": 300, "step": 5,
            "k": 2, "repeat": 0}))
    # Long revision sequence.
    for rep in range(reps):
        jobs.append(("long_sequence", {
            "origins": samples[4], "budget": 300, "step": 5, "k": 2, "repeat": rep,
            "revisions": protocol["principal_cells"]["long_revision_sequence"]["revisions"]}))
    # Menu completeness (single confirmatory pass on 8 origins).
    jobs.append(("menu", {
        "origins": samples[8], "budget": 300, "step": 5, "k": 2,
        "limits": protocol["principal_cells"]["menu_completeness_subset"]["menu_limits"]}))
    return jobs


def run_one(kind, params, ctx):
    if kind == "resource_limit":
        return resource_limit_job(ctx, params["origins"], params["budget"], params["step"], params["k"])
    if kind == "cold_scaling":
        return cold_scaling_job(ctx, params["origins"], params["budget"], params["step"],
                                params["k"], params["repeat"])
    if kind == "lifecycle_cluster":
        return lifecycle_cluster_job(ctx, params["cluster_id"], params["origins"],
                                     params["budget"], params["step"], params["k"],
                                     params["repeat"])
    if kind == "long_sequence":
        return long_sequence_job(ctx, params["origins"], params["budget"], params["step"],
                                 params["k"], params["repeat"], params["revisions"])
    if kind == "menu":
        return menu_job(ctx, params["origins"], params["budget"], params["step"],
                        params["k"], params["limits"])
    raise ValueError(kind)


def job_path(index, kind):
    return SCRATCH / f"{index:04d}_{kind}.json"


def run_all():
    ctx = build_context()
    jobs = enumerate_jobs(ctx)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"sealed jobs: {len(jobs)}; lock ok at {ctx['lock']['sealed_utc']}", flush=True)
    results = []
    for i, (kind, params) in enumerate(jobs):
        path = job_path(i, kind)
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            print(f"job {i + 1}/{len(jobs)} resume {kind} status={payload.get('status')}", flush=True)
        else:
            # Refresh observation index for recent-revision clusters.
            ctx["obs_i"] = params.get("cluster_id", i)
            payload = run_one(kind, params, ctx)
            payload["job_index"] = i
            payload["kind_name"] = kind
            payload["input_hashes"] = ctx["input_hashes"]
            path.write_bytes((json.dumps(payload) + "\n").encode("utf-8"))
            print(f"job {i + 1}/{len(jobs)} {kind} status={payload.get('status')}", flush=True)
        results.append(payload)
    assembled = {
        "protocol": "configs/review_benchmark_protocol.yaml",
        "lock_sealed_utc": ctx["lock"]["sealed_utc"],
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

    # Cold scaling medians by (origins, budget, step, k).
    cold = defaultdict(list)
    for row in by.get("cold_scaling", []):
        if row["status"] != "ok":
            continue
        key = (row["origins"], row["budget_s"], row["step_s"], row["k"])
        cold[key].append(row)
    cold_summary = {}
    for key, rows in sorted(cold.items()):
        origins, budget, step, k = key
        build = _median([r["build"]["elapsed_ms"] for r in rows])
        services = {}
        for method in ("index-topk", "demand-driven", "forward", "index-allsite"):
            cold_q = _median([r["shared_graph_services"][method]["cold_total_ms"] for r in rows])
            warm_q = _median([r["shared_graph_services"][method]["warm_total_ms"] for r in rows])
            prep = _median([r["shared_graph_services"][method]["prep_ms"] for r in rows])
            services[method] = {"prep_ms": prep, "cold_query_total_ms": cold_q,
                                "warm_query_total_ms": warm_q}
        # Shared-graph ratios vs index-topk cold queries (baseline/dart).
        ratios = {}
        for method in ("demand-driven", "forward", "index-allsite"):
            vals = []
            for r in rows:
                base = r["shared_graph_services"][method]["cold_total_ms"]
                dart = r["shared_graph_services"]["index-topk"]["cold_total_ms"]
                vals.append(paired_ratio(base, dart))
            ratios[method] = {"median": _median(vals), "n": len(vals)}
        cold_summary[f"o{origins}_b{budget}_s{step}_k{k}"] = {
            "n": len(rows), "build_ms_median": build, "services": services,
            "cold_query_ratios_vs_index_topk": ratios,
            "states_median": _median([r["build"]["states"] for r in rows]),
        }

    # Lifecycle cluster paired ratios.
    life_rows = [r for r in by.get("lifecycle_cluster", []) if r["status"] == "ok"]
    life_ratios = defaultdict(list)
    service_ratios = defaultdict(list)
    wins = defaultdict(int)
    for row in life_rows:
        totals = row["lifecycle_total_ms"]
        for method in ("index-rebuild", "demand-driven", "forward"):
            ratio = paired_ratio(totals[method], totals["index-topk"])
            life_ratios[method].append(ratio)
            if ratio > 1:
                wins[method] += 1
            elif ratio < 1:
                wins[f"{method}_loss"] += 1
            else:
                wins[f"{method}_tie"] += 1
            if "service_only_ms" in row:
                service_ratios[method].append(
                    paired_ratio(row["service_only_ms"][method],
                                 row["service_only_ms"]["index-topk"]))
    def ratio_block(store, wins_map=None):
        out = {}
        for m, v in store.items():
            out[m] = {"median": _median(v),
                      "p90": (None if not v else sorted(v)[min(len(v) - 1, int(0.9 * len(v)))]),
                      "n": len(v)}
            if wins_map is not None:
                out[m]["wins_gt1"] = wins_map[m]
                out[m]["losses"] = wins_map[f"{m}_loss"]
        return out
    life_summary = {
        "clusters": len(life_rows),
        "traffic_independence": "scenario_on_shared_historical_model",
        "ratios_vs_index_topk": ratio_block(life_ratios, wins),
        "service_only_ratios_vs_index_topk": ratio_block(service_ratios),
        "kinds": sorted({r["kind"] for r in life_rows}),
    }

    # Long sequence.
    long_rows = [r for r in by.get("long_sequence", []) if r["status"] == "ok"]
    long_summary = {
        "n": len(long_rows),
        "repair_ms_median": _median([r["repair_total_update_ms"] for r in long_rows]),
        "rebuild_ms_median": _median([r["rebuild_total_update_ms"] for r in long_rows]),
        "ratio_rebuild_over_repair_median": _median([r["ratio_rebuild_over_repair"] for r in long_rows]),
        "states_growth": None if not long_rows else {
            "first": long_rows[0]["states_first"], "last": long_rows[0]["states_last"],
            "max": max(r["states_max"] for r in long_rows)},
        "threshold_mismatch_spots": sum(r["threshold_mismatch_spots"] for r in long_rows),
    }

    # Menus.
    menu_rows = []
    for row in by.get("menu", []):
        menu_rows.extend(row.get("rows") or [])
    menu_summary = {"rows": len(menu_rows), "by_limit": {}}
    for limit in sorted({r["limit"] for r in menu_rows}):
        for kind in ("static", "refreshed"):
            subset = [r for r in menu_rows if r["limit"] == limit and r["menu"] == kind]
            gaps = [r["gap_first_wh"] for r in subset if r["gap_first_wh"] is not None]
            misses = sum(r["miss_cells"] for r in subset)
            cells = sum(len(r["coverage"]) for r in subset)
            menu_summary["by_limit"][f"{kind}_L{limit}"] = {
                "groups": len(subset), "gap_first_wh_median": _median(gaps),
                "gap_first_wh_max": None if not gaps else max(gaps),
                "miss_cells": misses, "coverage_cells": cells,
                "independent_groups": len({r["origin"] for r in subset}),
            }

    # Break-even: within lifecycle clusters, cumulative query batches favoring index.
    break_even = {
                  "observed_crossing_vs_demand": False,
                  "observed_crossing_vs_demand_maintained": False,
                  "observed_crossing_vs_forward": False,
                  "note": "cluster totals only; per-query cumulative curves require denser cadence"}
    for row in life_rows:
        if row["lifecycle_total_ms"]["index-topk"] < row["lifecycle_total_ms"]["demand-driven"]:
            break_even["observed_crossing_vs_demand"] = True
        if row["lifecycle_total_ms"]["index-topk"] < row["lifecycle_total_ms"]["demand-maintained"]:
            break_even["observed_crossing_vs_demand_maintained"] = True
        if row["lifecycle_total_ms"]["index-topk"] < row["lifecycle_total_ms"]["forward"]:
            break_even["observed_crossing_vs_forward"] = True

    # Scientific conclusion (honest). Primary comparator = demand-maintained lifecycle.
    # Rebuild is a secondary diagnostic (often near parity when cold build dominates).
    life_demand = life_summary["ratios_vs_index_topk"].get("demand-driven", {})
    life_demand_maintained = life_summary["ratios_vs_index_topk"].get("demand-maintained", {})
    life_rebuild = life_summary["ratios_vs_index_topk"].get("index-rebuild", {})
    life_forward = life_summary["ratios_vs_index_topk"].get("forward", {})
    med_demand = life_demand.get("median")
    med_demand_maintained = life_demand_maintained.get("median")
    med_rebuild = life_rebuild.get("median")
    med_forward = life_forward.get("median")
    p90_demand_maintained = life_demand_maintained.get("p90")
    if mismatches:
        verdict = "INCOMPLETE_VALIDATION"
        conclusion = "Unresolved exact-output mismatches stop a superiority claim."
    elif (
        med_demand_maintained is not None
        and med_demand_maintained > 1
        and (p90_demand_maintained or 0) > 1
    ):
        verdict = "EXACT_METHOD_CONDITIONAL_BENEFIT"
        conclusion = (
            "On the sealed scenario clusters (shared historical-motion model), the maintained "
            f"index's lifecycle total beat demand-maintained (median ratio {med_demand_maintained}, "
            f"p90 {p90_demand_maintained}, wins {life_demand_maintained.get('wins_gt1')}/"
            f"{life_demand_maintained.get('n')}) "
            f"and remained favorable vs independent demand-driven (median ratio {med_demand}) "
            f"and forward (median ratio {med_forward}) under identical threshold services. "
            f"Versus full rebuild the lifecycle total is near parity (median ratio {med_rebuild}; "
            f"{life_rebuild.get('wins_gt1')} wins / {life_rebuild.get('losses')} losses). "
            "Benefit is conditional on this workload and end-to-end lifecycle boundary; "
            "not a general real-time claim. Shared-graph query-only ratios are much larger "
            "and must not be mixed with lifecycle totals."
        )
    elif med_demand_maintained is not None and med_demand_maintained <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = (
            f"No clear lifecycle advantage vs demand-maintained (median ratio {med_demand_maintained}); "
            "exactness holds but indexing does not establish superiority on this panel."
        )
    else:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = "Lifecycle evidence inconclusive or near parity; see ratios."

    # Refine verdict if p90 spans parity for the primary comparator.
    if verdict == "EXACT_METHOD_CONDITIONAL_BENEFIT" and (p90_demand_maintained or 0) <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = (
            f"Point median vs demand-maintained is {med_demand_maintained}, but p90 spans parity; "
            "no success declared from an interval that includes equality."
        )

    receipt = {
        "kind": "step-7 fair campaign receipt",
        "protocol": assembled["protocol"],
        "lock_sealed_utc": assembled["lock_sealed_utc"],
        "jobs_total": assembled["jobs"],
        "jobs_ok": len(oks),
        "jobs_resource_limit": len(caps),
        "mismatch_total": len(mismatches),
        "mismatches_sample": mismatches[:10],
        "resource_limit_jobs": [
            {"origins": r.get("origins"), "budget_s": r.get("budget_s"),
             "step_s": r.get("step_s"), "states": r.get("states")}
            for r in caps
        ],
        "cold_scaling": cold_summary,
        "lifecycle_clusters": life_summary,
        "long_sequence": long_summary,
        "menu_completeness": menu_summary,
        "break_even": break_even,
        "ratio_direction": "baseline_elapsed / dart_ev_elapsed (larger favors DART-EV)",
        "historical_1_5x_goal": "missed (1.02 [0.85, 94.80]); retained",
        "second_network": "blocked",
        "verdict": verdict,
        "conclusion": conclusion,
    }
    RECEIPT.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    (OUT_DIR / "summary.json").write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({
        "jobs_ok": receipt["jobs_ok"], "caps": receipt["jobs_resource_limit"],
        "mismatches": receipt["mismatch_total"], "verdict": verdict,
        "lifecycle_ratios": life_summary["ratios_vs_index_topk"],
    }, indent=1))
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "analyze", "count"])
    args = parser.parse_args(argv)
    if args.command == "count":
        ctx = build_context()
        jobs = enumerate_jobs(ctx)
        print(json.dumps({"jobs": len(jobs), "kinds": sorted({k for k, _ in jobs})}, indent=1))
        return 0
    if args.command == "run":
        assembled = run_all()
        analyze(assembled)
        return 0
    analyze()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
