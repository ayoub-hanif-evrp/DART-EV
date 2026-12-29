"""Bounded InTAS lifecycle campaign for the final scientific validation.

Does not rewrite the historical 400-road deposits. Charging sites are synthetic.
Traffic is free-flow plus scheduled restrictions. No Casablanca calibration is
transferred. The new reserve is an explicit policy value, not the historical
reserve_wh=5.0 field.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from time import perf_counter_ns

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.final_scientific_validation import OUT
from dart_ev.flagship.intas_integrate import build_topology_from_sumo, locate_net
from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import topology_with_origins, _query_maintained
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex

ROOT = Path(__file__).resolve().parents[3]
EOUT = OUT / "experiment_e"
METHODS = ("index-topk", "index-rebuild", "demand-maintained", "selective-demand")
BLOCK_SEEDS = (72014099, 72014101, 72014103, 72014107)
LIMITS = {"max_index_states": 400_000, "max_index_arcs": 1_600_000}


def _config():
    return {
        "lag_s": 2, "bin_s": 5, "recent_window_s": 30, "recent_horizon_s": 10,
        "minimum_support": 3, "prior_strength": 1.0,
        "energy_ticks_per_wh": 10,
        "reserve_wh": 1340.0,
        "distance_wh_per_m": 0.14,
    }


def _vehicle():
    return {
        "capacity_wh": 26800, "mass_kg": 1500, "rotating_mass_kg": 32,
        "drag_coefficient": 0.3, "resistance_area_m2": 2.0, "rolling_coefficient": 0.01,
        "propulsion_efficiency": 0.9, "recuperation_efficiency": 0.7, "auxiliary_w": 800,
    }


def _fit(topology):
    return {
        "traffic": {"normal": {}, "rush_hour": {}},
        "motion": {
            "boundary_mps": {edge: float(row[1]) for edge, row in topology["roads"].items()},
            "dwell_fraction": {},
            "insertion_s": {},
        },
    }


def _ms(started):
    return (perf_counter_ns() - started) / 1e6


def extract_blocks(max_edges=800):
    net = locate_net()
    blocks = []
    for i, seed in enumerate(BLOCK_SEEDS):
        topo = build_topology_from_sumo(
            net, max_edges=max_edges, seed=seed, n_stations=8, n_origins=16)
        topo["network_id"] = f"intas_ingolstadt_bounded_v2_b{i}"
        blocks.append(topo)
        write_lf_json(EOUT / "topologies" / f"block_{i}.json", {
            "seed": seed,
            "n_roads": len(topo["roads"]),
            "n_origins": len(topo["origins"]),
            "n_stations": len(topo["stations"]),
            "origins": topo["origins"],
            "assumptions": topo["assumptions"],
        })
    return blocks


def revision_fields(topo, field0, fit, config, vehicle):
    """Twenty revisions: single-road, multi-road, and reopenings. No rush-hour label."""
    corridor = topo["corridors"]["I1"]
    edges = list(corridor["edges"])
    fields = []
    kinds = []
    for i in range(20):
        phase = i % 4
        if phase == 0:
            event = {"edges": edges[:1], "on": 10, "off": 120, "speed": 1.5}
            fields.append(Field(topo, config, vehicle, fit, (), "normal", 0, event))
            kinds.append("single_road")
        elif phase == 1:
            event = {"edges": edges[:6], "on": 10, "off": 140, "speed": 1.2}
            fields.append(Field(topo, config, vehicle, fit, (), "normal", 0, event))
            kinds.append("multi_road")
        elif phase == 2:
            fields.append(field0)
            kinds.append("reopen")
        else:
            event = {"edges": edges[6:7] or edges[:1], "on": 20, "off": 90, "speed": 1.8}
            fields.append(Field(topo, config, vehicle, fit, (), "normal", 0, event))
            kinds.append("single_road")
    return fields, kinds


def lifecycle(topo, origins, method, fields):
    config, vehicle = _config(), _vehicle()
    fit = _fit(topo)
    footprint = OnlineFootprint(topo)
    field0 = Field(topo, config, vehicle, fit, (), "normal", 0, None)
    started = perf_counter_ns()
    if method in {"index-topk", "index-rebuild"}:
        holder = OnlineIndex(footprint, field0, origins, 300, 5, LIMITS, k=2)
        sources = holder.sources
    else:
        holder = OnlineGraphMaintainer(footprint, field0, origins, 300, 5, LIMITS, traffic="historical")
        sources = holder.sources
        selective = SelectiveDemandCache(holder.graph, 2) if method == "selective-demand" else None
        demand = DemandDrivenBackward(holder.graph, 2) if method == "demand-maintained" else None
    cold_ms = _ms(started)
    update_ms = query_ms = 0.0
    answers = []

    def query():
        nonlocal query_ms, demand
        t0 = perf_counter_ns()
        if method == "index-topk":
            out, _, _ = _query_maintained(holder.index, sources, "index-topk", 2)
        elif method == "index-rebuild":
            out, _, _ = _query_maintained(holder.index, sources, "index-rebuild", 2)
        elif method == "demand-maintained":
            out = {origin: [lab.need_wh for lab in demand.labels(source)] for origin, source in sources.items()}
        else:
            out = {origin: [lab.need_wh for lab in selective.labels(source)] for origin, source in sources.items()}
        query_ms += _ms(t0)
        answers.append(out)
        return out

    query()
    for field in fields:
        t0 = perf_counter_ns()
        if method == "index-topk":
            holder.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            holder.update(field, traffic="historical", rebuild=True)
        else:
            stats = holder.update(field, traffic="historical")
            if method == "selective-demand":
                selective.observe_apply(set(stats.get("dirty") or []), None)
            if method == "demand-maintained":
                demand = DemandDrivenBackward(holder.graph, 2)
        update_ms += _ms(t0)
        query()
    return {
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(cold_ms + update_ms + query_ms, 3),
        "final": answers[-1],
        "states": len(holder.index.graph.states) if method.startswith("index") else len(holder.graph.states),
    }


def pilot():
    blocks = extract_blocks(800)
    topo = blocks[0]
    origins = topo["origins"][:4]
    local = topology_with_origins(topo, origins)
    fit, config, vehicle = _fit(local), _config(), _vehicle()
    field = Field(local, config, vehicle, fit, (), "normal", 0, None)
    footprint = OnlineFootprint(local)
    started = perf_counter_ns()
    try:
        holder = OnlineIndex(footprint, field, origins, 300, 5, LIMITS, k=2)
    except IndexLimit as err:
        print("pilot resource", err.states, err.arcs)
        return
    print("pilot", len(local["roads"]), "states", len(holder.index.graph.states),
          "ms", round(_ms(started), 1))


def run():
    blocks = extract_blocks(800)
    rows = []
    mismatches = []
    for block_id, topo in enumerate(blocks):
        fit, config, vehicle = _fit(topo), _config(), _vehicle()
        field0 = Field(topo, config, vehicle, fit, (), "normal", 0, None)
        fields, kinds = revision_fields(topo, field0, fit, config, vehicle)
        for n_origins in (4, 16):
            origins = list(topo["origins"])[:n_origins]
            local = topology_with_origins(topo, origins)
            local_fields = []
            for field in fields:
                local_fields.append(Field(
                    local, config, vehicle, fit, (), "normal", 0, field.event))
            for repeat in range(3):
                finals = {}
                for method in METHODS:
                    try:
                        result = lifecycle(local, origins, method, local_fields)
                    except IndexLimit as err:
                        rows.append({
                            "block": block_id, "n_origins": n_origins, "repeat": repeat,
                            "method": method, "status": "resource_limit",
                            "states": err.states, "arcs": err.arcs,
                        })
                        continue
                    finals[method] = result["final"]
                    rows.append({
                        "block": block_id, "seed": BLOCK_SEEDS[block_id],
                        "n_roads": len(local["roads"]), "n_origins": n_origins,
                        "repeat": repeat, "method": method, "status": "ok",
                        "revisions": 20, "revision_kinds": kinds,
                        "cold_ms": result["cold_ms"], "update_ms": result["update_ms"],
                        "query_ms": result["query_ms"], "lifecycle_ms": result["lifecycle_ms"],
                        "states": result["states"],
                    })
                    print(block_id, n_origins, repeat, method, result["lifecycle_ms"], flush=True)
                reference = finals.get("index-rebuild")
                if reference is not None:
                    for method, answer in finals.items():
                        if answer != reference:
                            mismatches.append({
                                "block": block_id, "n_origins": n_origins,
                                "repeat": repeat, "method": method,
                            })
    write_lf_json(EOUT / "rows.json", {"rows": rows, "mismatches": mismatches})
    summary = summarize(rows, mismatches)
    write_lf_json(EOUT / "summary.json", summary)
    print("intas mismatches", len(mismatches))


def summarize(rows, mismatches):
    out = {"mismatches": len(mismatches), "groups": []}
    for n_origins in (4, 16):
        for method in METHODS:
            vals = [row["lifecycle_ms"] for row in rows
                    if row.get("status") == "ok" and row["n_origins"] == n_origins and row["method"] == method]
            if not vals:
                continue
            out["groups"].append({
                "n_origins": n_origins, "method": method, "n": len(vals),
                "median_lifecycle_ms": round(statistics.median(vals), 3),
                "min_lifecycle_ms": round(min(vals), 3),
                "max_lifecycle_ms": round(max(vals), 3),
            })
    return out


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "pilot":
        pilot()
    elif sys.argv[1] == "run":
        run()
    else:
        raise SystemExit("pilot|run")
