"""Measurements for the final scientific validation campaign."""

from __future__ import annotations

import gc
import json
import statistics
from copy import deepcopy
from pathlib import Path
from time import perf_counter_ns

from dart_ev.flagship.final_scientific_validation import (
    CAPACITY_WH,
    ISSUE,
    ORIGINS,
    OUT,
    PLACEMENT_SEED,
    PROTOCOL,
    RESERVE_WH,
    TICKS,
)
from dart_ev.flagship.io_lf import write_lf_json
from dart_ev.incremental.benchmark import _memory
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.models import Field, Travel
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, build_graph_only
from dart_ev.realism.package2_campaign import _site_topology, build_context

LIMITS = {"max_index_states": 600_000, "max_index_arcs": 1_500_000}
LIMITS_FINE = {"max_index_states": 1_200_000, "max_index_arcs": 4_000_000}
LIMITS_LONG = {"max_index_states": 2_500_000, "max_index_arcs": 8_000_000}
B00 = ["1499532548", "1499522986", "1499518741", "392582856"]


class ScaledTravelField(Field):
    """Lengthen predicted road and connector times; energy uses those durations."""

    def __init__(self, *args, factor: float, **kwargs):
        self.travel_time_factor = float(factor)
        super().__init__(*args, **kwargs)

    def _travel_tick(self, edge, child, entry_bin, use_recent, active_event, model):
        result = super()._travel_tick(edge, child, entry_bin, use_recent, active_event, model)
        factor = self.travel_time_factor
        return Travel(result.road * factor, result.internal * factor, result.tier,
                      result.support, result.recent)


def _origins():
    return [row["origin"] for row in json.loads(ORIGINS.read_text(encoding="utf-8"))["origins"]]


def _context():
    ctx = build_context()
    base, placement = _site_topology(ctx, 3, PLACEMENT_SEED)
    return ctx, base, placement


def _wh(ticks, units=TICKS):
    if ticks is None:
        return None
    return ticks / units


def time_only_sites(graph, source):
    seen = {source}
    stack = [source]
    sites = set()
    while stack:
        state = stack.pop()
        sites.update(graph.terminals[state])
        for movement in graph.outgoing[state].values():
            target = movement.arc.target
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return sorted(sites)


def witness_edges(footprint, witness, layers):
    inverse = {move_id: pair for pair, move_id in footprint.move_ids.items()}
    edges = []
    for arc_id in witness["arc_ids"]:
        node, _child = inverse[arc_id // (layers + 1)]
        edge = node[6:] if node.startswith("start:") else node
        if not edges or edges[-1] != edge:
            edges.append(edge)
    return edges


def _labels(index, source):
    rows = []
    for lab in index.labels(source):
        rows.append({"site": lab.site, "ticks": lab.need_wh, "wh": lab.need_wh / index.graph.grid.capacity_wh * 0 + lab.need_wh})
    # capacity is ticks; Wh conversion uses caller units. Store ticks here.
    return [{"site": lab.site, "ticks": int(lab.need_wh)} for lab in index.labels(source)]


def build_index(footprint, field, origins, horizon, step, limits, *, all_sites=True, k=2):
    started = perf_counter_ns()
    holder = OnlineIndex(footprint, field, origins, horizon, step, limits, k=k, all_sites=all_sites)
    elapsed_ms = (perf_counter_ns() - started) / 1e6
    return holder, elapsed_ms


def origin_record(holder, footprint, field, origin, horizon, step, units):
    source = holder.sources[origin]
    graph = holder.index.graph
    labels = sorted(holder.index.labels(source), key=lambda lab: (lab.need_wh, lab.site))
    time_sites = time_only_sites(graph, source)
    energy_sites = [lab.site for lab in labels]
    layers = horizon // step
    ranks = []
    for rank, lab in enumerate(labels[:2], start=1):
        witness = holder.index.witness(source, lab.site)
        edges = witness_edges(footprint, witness, layers)
        station = field.topology["stations"][lab.site]
        ranks.append({
            "rank": rank,
            "site": lab.site,
            "threshold_ticks": int(lab.need_wh),
            "threshold_wh": int(lab.need_wh) / units,
            "above_reserve_wh": int(lab.need_wh) / units - field.config["reserve_wh"],
            "arrival_s": witness["arrival_s"] - field.issue,
            "edges": edges,
            "station_edge": station["edge"],
            "arrival_pos_m": station["arrival_pos_m"],
        })
    return {
        "origin": origin,
        "time_only_sites": time_sites,
        "n_time_only": len(time_sites),
        "energy_feasible_sites": energy_sites,
        "n_energy_feasible": len(energy_sites),
        "excluded_by_energy": [site for site in time_sites if site not in set(energy_sites)],
        "ranks": ranks,
        "states": len(graph.states),
        "arcs": len(graph.arcs),
    }


def _append_jsonl(path: Path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_experiment_a():
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    if protocol["status"] != "frozen-before-energy-outcomes":
        raise SystemExit("protocol is not frozen")
    ctx, base, _placement = _context()
    out = OUT / "experiment_a"
    rows_path = out / "rows.jsonl"
    if rows_path.exists():
        rows_path.unlink()
    corrected = json.loads(
        (Path(__file__).resolve().parents[3] / "results/flagship/final_eval/run_final_eval/accessibility_corrected.json")
        .read_text(encoding="utf-8")
    )
    deposited = {
        (row["block"], row["origin"], row["condition"], row["horizon"], row["sites"]): row
        for row in corrected["rows"]
        if row["seed"] == PLACEMENT_SEED and row["sites"] == 3
    }
    traces = json.loads(
        (Path(__file__).resolve().parents[3] / "configs/flagship/validation_v2/traces.json").read_text(encoding="utf-8")
    )
    blocks = {}
    for trace in traces["traces"]:
        blocks.setdefault(trace["block_id"], trace["origins"])

    mismatches = []
    # Existing 32 block-origin positions, current 5 s model, plus a fresh threshold check.
    for block, origins in blocks.items():
        topo = topology_with_origins(base, origins)
        footprint = OnlineFootprint(topo)
        for condition in ("normal", "rush_hour"):
            field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
            holder, elapsed = build_index(footprint, field, origins, 300, 5, LIMITS)
            for origin in origins:
                rec = origin_record(holder, footprint, field, origin, 300, 5, TICKS)
                dep = deposited.get((block, origin, condition, 300, 3))
                fresh_ranks = [None, None]
                for item in rec["ranks"]:
                    fresh_ranks[item["rank"] - 1] = item["threshold_ticks"]
                dep_ranks = None if dep is None else dep["ranks"][:2]
                agree = dep_ranks == fresh_ranks
                if not agree:
                    mismatches.append({
                        "block": block, "origin": origin, "condition": condition,
                        "deposited": dep_ranks, "fresh": fresh_ranks,
                    })
                _append_jsonl(rows_path, {
                    "panel": "block_positions",
                    "block": block,
                    "condition": condition,
                    "horizon_s": 300,
                    "step_s": 5,
                    "build_ms": round(elapsed, 3),
                    "deposited_ranks_ticks": dep_ranks,
                    "fresh_matches_deposited": agree,
                    **rec,
                })
            del holder
            gc.collect()

    # Frozen distance-stratified origins.
    frozen = _origins()
    for origin in frozen:
        topo = topology_with_origins(base, [origin])
        footprint = OnlineFootprint(topo)
        for condition in ("normal", "rush_hour"):
            for horizon, limits in ((300, LIMITS), (600, LIMITS_LONG), (900, LIMITS_LONG)):
                field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
                try:
                    holder, elapsed = build_index(footprint, field, [origin], horizon, 5, limits)
                except IndexLimit as err:
                    _append_jsonl(rows_path, {
                        "panel": "frozen_origins", "origin": origin, "condition": condition,
                        "horizon_s": horizon, "step_s": 5, "status": "resource_limit",
                        "states": err.states, "arcs": err.arcs, "limits": limits,
                    })
                    continue
                rec = origin_record(holder, footprint, field, origin, horizon, 5, TICKS)
                _append_jsonl(rows_path, {
                    "panel": "frozen_origins", "condition": condition, "horizon_s": horizon,
                    "step_s": 5, "status": "ok", "build_ms": round(elapsed, 3),
                    "peak_rss_mib": round(_memory() / (1024 * 1024), 3),
                    **rec,
                })
                del holder
                gc.collect()

    # Matched longer horizons on the earlier B00 origins.
    topo = topology_with_origins(base, B00)
    footprint = OnlineFootprint(topo)
    for horizon, limits in ((600, LIMITS_LONG), (900, LIMITS_LONG), (1800, LIMITS_LONG)):
        field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
        try:
            holder, elapsed = build_index(footprint, field, B00, horizon, 5, limits)
        except IndexLimit as err:
            _append_jsonl(rows_path, {
                "panel": "b00_longer", "horizon_s": horizon, "status": "resource_limit",
                "states": err.states, "arcs": err.arcs, "limits": limits,
            })
            continue
        for origin in B00:
            rec = origin_record(holder, footprint, field, origin, horizon, 5, TICKS)
            dep = deposited.get(("val2-b00", origin, "normal", horizon, 3))
            _append_jsonl(rows_path, {
                "panel": "b00_longer", "block": "val2-b00", "condition": "normal",
                "horizon_s": horizon, "step_s": 5, "status": "ok",
                "build_ms": round(elapsed, 3),
                "deposited_ranks_ticks": None if dep is None else dep["ranks"][:2],
                **rec,
            })
        del holder
        gc.collect()

    write_lf_json(out / "threshold_check.json", {
        "n_mismatches": len(mismatches),
        "mismatches": mismatches,
        "note": "Fresh 5 s thresholds compared with deposited corrected ticks.",
    })
    print("experiment A mismatches", len(mismatches), flush=True)


def _path_padding(field, edges, arrival_pos, step):
    detail = field.path(edges, arrival_pos, step, "historical", "motion", details=True)
    return {
        "padding_s": detail["padding_s"],
        "unrounded_s": detail["unrounded_lookup_s"],
        "rounded_elapsed_s": detail["elapsed_s"],
        "threshold_wh_on_path": detail["threshold_wh"],
    }


def run_experiment_b():
    ctx, base, _placement = _context()
    out = OUT / "experiment_b"
    rows_path = out / "rows.jsonl"
    if rows_path.exists():
        rows_path.unlink()
    for origin in _origins():
        topo = topology_with_origins(base, [origin])
        footprint = OnlineFootprint(topo)
        for condition in ("normal", "rush_hour"):
            field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
            for step in (1, 2, 5):
                limits = LIMITS_FINE if step == 1 else LIMITS
                status = "ok"
                holder = None
                elapsed = None
                used = limits
                try:
                    holder, elapsed = build_index(footprint, field, [origin], 300, step, limits)
                except IndexLimit as err:
                    if limits is LIMITS:
                        used = LIMITS_FINE
                        try:
                            holder, elapsed = build_index(footprint, field, [origin], 300, step, used)
                            status = "ok_after_raised_cap"
                        except IndexLimit as err2:
                            _append_jsonl(rows_path, {
                                "panel": "time_step", "origin": origin, "condition": condition,
                                "step_s": step, "status": "resource_limit",
                                "states": err2.states, "arcs": err2.arcs, "limits": used,
                                "first_limit": {"states": err.states, "arcs": err.arcs, "limits": limits},
                            })
                            continue
                    else:
                        _append_jsonl(rows_path, {
                            "panel": "time_step", "origin": origin, "condition": condition,
                            "step_s": step, "status": "resource_limit",
                            "states": err.states, "arcs": err.arcs, "limits": limits,
                        })
                        continue
                rec = origin_record(holder, footprint, field, origin, 300, step, TICKS)
                padding = []
                for rank in rec["ranks"]:
                    padding.append(_path_padding(field, rank["edges"], rank["arrival_pos_m"], step))
                _append_jsonl(rows_path, {
                    "panel": "time_step", "origin": origin, "condition": condition,
                    "step_s": step, "horizon_s": 300, "status": status,
                    "build_ms": round(elapsed, 3),
                    "peak_rss_mib": round(_memory() / (1024 * 1024), 3),
                    "limits": used, "path_padding": padding, **rec,
                })
                del holder
                gc.collect()

            # Energy quantization from a fresh unrounded recomputation, 5 s grid.
            for units in (10, 1):
                config = deepcopy(ctx["config"])
                config["energy_ticks_per_wh"] = units
                qfield = make_field(topo, ctx["fit"], config, ctx["vehicle"], condition, ISSUE)
                try:
                    holder, elapsed = build_index(footprint, qfield, [origin], 300, 5, LIMITS)
                except IndexLimit as err:
                    _append_jsonl(rows_path, {
                        "panel": "energy_units", "origin": origin, "condition": condition,
                        "units": units, "status": "resource_limit",
                        "states": err.states, "arcs": err.arcs,
                    })
                    continue
                rec = origin_record(holder, footprint, qfield, origin, 300, 5, units)
                _append_jsonl(rows_path, {
                    "panel": "energy_units", "origin": origin, "condition": condition,
                    "units": units, "step_s": 5, "status": "ok",
                    "build_ms": round(elapsed, 3), **rec,
                })
                del holder
                gc.collect()
    print("experiment B done", flush=True)


def _variant_field(ctx, topo, condition, spec):
    vehicle = deepcopy(ctx["vehicle"])
    config = deepcopy(ctx["config"])
    if "mass_kg" in spec:
        vehicle["mass_kg"] = spec["mass_kg"]
    if "auxiliary_w" in spec:
        vehicle["auxiliary_w"] = spec["auxiliary_w"]
    if "recuperation_efficiency" in spec:
        vehicle["recuperation_efficiency"] = spec["recuperation_efficiency"]
    if "reserve_wh" in spec:
        config["reserve_wh"] = spec["reserve_wh"]
    if "travel_time_factor" in spec:
        return ScaledTravelField(
            topo, config, vehicle, ctx["fit"], (), condition, ISSUE, None,
            factor=spec["travel_time_factor"],
        ), vehicle, config
    return make_field(topo, ctx["fit"], config, vehicle, condition, ISSUE), vehicle, config


def run_experiment_c():
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    ctx, base, _placement = _context()
    out = OUT / "experiment_c"
    rows_path = out / "rows.jsonl"
    if rows_path.exists():
        rows_path.unlink()
    specs = [{"name": "nominal"}] + protocol["experiment_c"]["one_factor"]
    for origin in _origins():
        topo = topology_with_origins(base, [origin])
        footprint = OnlineFootprint(topo)
        for condition in ("normal", "rush_hour"):
            for spec in specs:
                field, vehicle, config = _variant_field(ctx, topo, condition, spec)
                try:
                    holder, elapsed = build_index(footprint, field, [origin], 300, 5, LIMITS)
                except IndexLimit as err:
                    _append_jsonl(rows_path, {
                        "panel": "sensitivity", "origin": origin, "condition": condition,
                        "variant": spec["name"], "status": "resource_limit",
                        "states": err.states, "arcs": err.arcs,
                    })
                    continue
                units = config["energy_ticks_per_wh"]
                rec = origin_record(holder, footprint, field, origin, 300, 5, units)
                _append_jsonl(rows_path, {
                    "panel": "sensitivity", "origin": origin, "condition": condition,
                    "variant": spec["name"], "status": "ok",
                    "mass_kg": vehicle["mass_kg"],
                    "auxiliary_w": vehicle["auxiliary_w"],
                    "recuperation_efficiency": vehicle["recuperation_efficiency"],
                    "reserve_wh": config["reserve_wh"],
                    "build_ms": round(elapsed, 3),
                    **rec,
                })
                del holder
                gc.collect()
    print("experiment C done", flush=True)


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1]
    if cmd == "a":
        run_experiment_a()
    elif cmd == "b":
        run_experiment_b()
    elif cmd == "c":
        run_experiment_c()
    else:
        raise SystemExit("use a|b|c")
