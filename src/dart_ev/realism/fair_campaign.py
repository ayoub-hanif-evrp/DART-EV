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
from dart_ev.realism.online import CostView, OnlineFootprint, OnlineIndex
from dart_ev.realism.release_study import inputs, prepared
from dart_ev.realism.service_adapters import ExactAdapter, equivalent_thresholds, valid_topk
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.forward_search import ForwardModel
from dart_ev.incremental.index import Index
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
    topo = topology_with_origins(ctx["topology"], origins)
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", 900)
    limits = ctx["limits"]
    started = perf_counter_ns()
    try:
        active = OnlineIndex(footprint, field, origins, budget, step, limits, k=k)
    except IndexLimit as error:
        return {
            "status": "resource_limit", "states": error.states, "arcs": error.arcs,
            "elapsed_ms": _ms(started), "origins": len(origins), "budget_s": budget,
            "step_s": step, "k": k, "repeat": repeat,
            "origins_digest": digest_origins(origins),
        }
    build_ms = _ms(started)
    graph = active.index.graph
    capacity = graph.grid.capacity_wh
    batteries = [round(f * capacity) for f in BATTERY_FRACTIONS]
    shared = {}
    for method in ("index-topk", "index-allsite", "demand-driven", "forward"):
        adapter = ExactAdapter(method, graph, k, all_sites=(method == "index-allsite"))
        cold = []
        warm = []
        for origin, source in active.sources.items():
            started = perf_counter_ns()
            reply = adapter.rank_thresholds(source, witnesses=True)
            cold.append({"origin": origin, "ms": _ms(started),
                         "thresholds": [r["threshold_wh"] for r in reply.thresholds]})
            started = perf_counter_ns()
            reply2 = adapter.rank_thresholds(source, witnesses=False)
            warm.append({"origin": origin, "ms": _ms(started),
                         "thresholds": [r["threshold_wh"] for r in reply2.thresholds]})
        sweep_ms = None
        if method == "forward":
            # One origin sweep — same batteries for every method comparison cell.
            source0 = next(iter(active.sources.values()))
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
    mismatches, _ = check_exact_agreement(graph, active.sources, k)
    return {
        "status": "ok", "job": "cold_scaling", "repeat": repeat,
        "origins": len(origins), "budget_s": budget, "step_s": step, "k": k,
        "origins_digest": digest_origins(origins),
        "build": dict(active.build) | {"elapsed_ms": build_ms,
                                       "states": len(graph.states),
                                       "arcs": len(graph.arcs)},
        "shared_graph_services": shared,
        "mismatches": mismatches,
        "boundary": "shared_preconstructed_graph",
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


def lifecycle_cluster_job(ctx, cluster_id, origins, budget, step, k, repeat):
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
    rows = []
    mismatches = []
    # Two OnlineIndex instances: repair path and rebuild path.
    started = perf_counter_ns()
    try:
        repair_idx = OnlineIndex(footprint, phases[0][2], origins, budget, step, limits, k=k)
        rebuild_idx = OnlineIndex(footprint, phases[0][2], origins, budget, step, limits, k=k)
    except IndexLimit as error:
        return {"status": "resource_limit", "states": error.states, "arcs": error.arcs,
                "elapsed_ms": _ms(started), "cluster_id": cluster_id, "kind": kind}
    cold_build_ms = _ms(started)
    # Shared graph construction is charged equally to every method (or would be
    # omitted from all under a pure shared-graph boundary).  On-demand methods
    # do not pay OnlineIndex discovery on later revisions; they pay a fresh
    # solver prep + queries on the current shared graph after each update.
    lifecycle = {
        "index-topk": cold_build_ms,
        "index-rebuild": cold_build_ms,
        "demand-driven": cold_build_ms,
        "forward": cold_build_ms,
    }
    service_only = {"index-topk": 0.0, "index-rebuild": 0.0,
                    "demand-driven": 0.0, "forward": 0.0}

    def query_all(graph, sources, method_name):
        key = "index-topk" if method_name.startswith("index") else method_name
        adapter = ExactAdapter(key, graph, k, all_sites=False)
        started_q = perf_counter_ns()
        out = {}
        for origin, source in sources.items():
            reply = adapter.rank_thresholds(source, witnesses=False)
            out[origin] = [r["threshold_wh"] for r in reply.thresholds]
        return out, _ms(started_q)

    for phase_i, (label, traffic, field) in enumerate(phases):
        if phase_i:
            started = perf_counter_ns()
            repair_stats = repair_idx.update(field, traffic=traffic, rebuild=False)
            repair_ms = _ms(started)
            started = perf_counter_ns()
            rebuild_stats = rebuild_idx.update(field, traffic=traffic, rebuild=True)
            rebuild_ms = _ms(started)
            lifecycle["index-topk"] += repair_ms
            lifecycle["index-rebuild"] += rebuild_ms
            # Shared discovery/mutation is infrastructure for on-demand methods
            # on this boundary; charge the mean of repair/rebuild discovery to
            # demand/forward so they do not receive a free updated graph.
            shared_update = 0.5 * (repair_ms + rebuild_ms)
            lifecycle["demand-driven"] += shared_update
            lifecycle["forward"] += shared_update
        else:
            repair_stats = rebuild_stats = None
            repair_ms = rebuild_ms = 0.0
        graph = repair_idx.index.graph
        q_repair, q_repair_ms = query_all(graph, repair_idx.sources, "index-topk")
        lifecycle["index-topk"] += q_repair_ms
        service_only["index-topk"] += q_repair_ms
        q_rebuild, q_rebuild_ms = query_all(rebuild_idx.index.graph, rebuild_idx.sources, "index-rebuild")
        lifecycle["index-rebuild"] += q_rebuild_ms
        service_only["index-rebuild"] += q_rebuild_ms
        started = perf_counter_ns()
        demand = ExactAdapter("demand-driven", graph, k)
        q_demand = {}
        for origin, source in repair_idx.sources.items():
            q_demand[origin] = [r["threshold_wh"] for r in demand.rank_thresholds(source).thresholds]
        demand_ms = _ms(started)
        lifecycle["demand-driven"] += demand_ms
        service_only["demand-driven"] += demand_ms
        started = perf_counter_ns()
        forward = ExactAdapter("forward", graph, k)
        q_forward = {}
        for origin, source in repair_idx.sources.items():
            q_forward[origin] = [r["threshold_wh"] for r in forward.rank_thresholds(source).thresholds]
        forward_ms = _ms(started)
        lifecycle["forward"] += forward_ms
        service_only["forward"] += forward_ms
        for origin in repair_idx.sources:
            vals = [q_repair[origin], q_rebuild[origin], q_demand[origin], q_forward[origin]]
            if not all(v == vals[0] for v in vals):
                mismatches.append({"phase": label, "origin": origin, "values": vals})
        rows.append({
            "phase": label, "traffic": traffic,
            "repair_update_ms": repair_ms, "rebuild_update_ms": rebuild_ms,
            "repair_query_ms": q_repair_ms, "rebuild_query_ms": q_rebuild_ms,
            "demand_query_ms": demand_ms, "forward_query_ms": forward_ms,
            "repair_stats": repair_stats, "rebuild_stats": rebuild_stats,
            "states": len(graph.states), "arcs": len(graph.arcs),
            "changed_arcs": None if repair_stats is None else repair_stats.get("changed_arcs"),
            "thresholds": q_repair,
        })
    return {
        "status": "ok", "job": "lifecycle_cluster", "cluster_id": cluster_id,
        "repeat": repeat, "kind": kind, "condition": condition, "issue_s": issue,
        "corridor": corridor_name, "origins": len(origins), "budget_s": budget,
        "step_s": step, "k": k, "origins_digest": digest_origins(origins),
        "traffic_independence": "scenario_on_shared_historical_model",
        "accounting_note": "cold graph build charged equally; revision discovery "
                           "shared to on-demand as mean(repair,rebuild) update cost; "
                           "each method pays its own solver prep+queries",
        "rows": rows,
        "lifecycle_total_ms": {m: round(v, 3) for m, v in lifecycle.items()},
        "service_only_ms": {m: round(v, 3) for m, v in service_only.items()},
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
    break_even = {"observed_crossing_vs_demand": False, "observed_crossing_vs_forward": False,
                  "note": "cluster totals only; per-query cumulative curves require denser cadence"}
    for row in life_rows:
        if row["lifecycle_total_ms"]["index-topk"] < row["lifecycle_total_ms"]["demand-driven"]:
            break_even["observed_crossing_vs_demand"] = True
        if row["lifecycle_total_ms"]["index-topk"] < row["lifecycle_total_ms"]["forward"]:
            break_even["observed_crossing_vs_forward"] = True

    # Scientific conclusion (honest). Primary comparator = demand-driven lifecycle.
    # Rebuild is a secondary diagnostic (often near parity when cold build dominates).
    life_demand = life_summary["ratios_vs_index_topk"].get("demand-driven", {})
    life_rebuild = life_summary["ratios_vs_index_topk"].get("index-rebuild", {})
    life_forward = life_summary["ratios_vs_index_topk"].get("forward", {})
    med_demand = life_demand.get("median")
    med_rebuild = life_rebuild.get("median")
    med_forward = life_forward.get("median")
    p90_demand = life_demand.get("p90")
    if mismatches:
        verdict = "INCOMPLETE_VALIDATION"
        conclusion = "Unresolved exact-output mismatches stop a superiority claim."
    elif med_demand is not None and med_demand > 1 and (p90_demand or 0) > 1:
        verdict = "EXACT_METHOD_CONDITIONAL_BENEFIT"
        conclusion = (
            "On the sealed scenario clusters (shared historical-motion model), the maintained "
            f"index's lifecycle total beat demand-driven (median ratio {med_demand}, "
            f"p90 {p90_demand}, wins {life_demand.get('wins_gt1')}/{life_demand.get('n')}) "
            f"and forward (median ratio {med_forward}) under identical threshold services. "
            f"Versus full rebuild the lifecycle total is near parity (median ratio {med_rebuild}; "
            f"{life_rebuild.get('wins_gt1')} wins / {life_rebuild.get('losses')} losses). "
            "Benefit is conditional on this workload and end-to-end lifecycle boundary; "
            "not a general real-time claim. Shared-graph query-only ratios are much larger "
            "and must not be mixed with lifecycle totals."
        )
    elif med_demand is not None and med_demand <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = (
            f"No clear lifecycle advantage vs demand-driven (median ratio {med_demand}); "
            "exactness holds but indexing does not establish superiority on this panel."
        )
    else:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = "Lifecycle evidence inconclusive or near parity; see ratios."

    # Refine verdict if p90 spans parity for the primary comparator.
    if verdict == "EXACT_METHOD_CONDITIONAL_BENEFIT" and (p90_demand or 0) <= 1:
        verdict = "EXACT_METHOD_NO_CLEAR_LIFECYCLE_ADVANTAGE"
        conclusion = (
            f"Point median vs demand-driven is {med_demand}, but p90 spans parity; "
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
