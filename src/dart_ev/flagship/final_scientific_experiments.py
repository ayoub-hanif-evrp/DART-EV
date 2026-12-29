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
from dart_ev.flagship.independent_certificate import ProbeCache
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


def complete_site_labels(index, source):
    """Return every retained charging-site label from an all-site index.

    ``Index.labels`` returns at most ``k`` labels even when the index stores
    every site. Full-site accessibility must read the stored row, not that
    top-k view.
    """
    if not index.all_sites:
        raise ValueError("complete charging-site labels require an all-site index")
    index._check_revision()
    state = index.graph.state(source)
    return sorted(index.rows[state].values(), key=lambda lab: (lab.need_wh, lab.site))


def verify_complete_site_set(graph, source, labels):
    """Check a complete site set and each threshold with the forward oracle."""
    cache = ProbeCache(graph)
    capacity = int(graph.grid.capacity_wh)
    reserve = int(graph.grid.reserve_wh)
    oracle = set(cache.sites_at(source, capacity))
    reported = {lab.site for lab in labels}
    errors = []
    if oracle != reported:
        errors.append({
            "kind": "site_set",
            "oracle": sorted(oracle),
            "reported": sorted(reported),
        })
    for lab in labels:
        threshold = int(lab.need_wh)
        if lab.site not in cache.sites_at(source, threshold):
            errors.append({"kind": "site_infeasible", "site": lab.site, "threshold": threshold})
        if threshold - 1 >= reserve and lab.site in cache.sites_at(source, threshold - 1):
            errors.append({"kind": "site_not_minimal", "site": lab.site, "threshold": threshold})
    return errors


def build_index(footprint, field, origins, horizon, step, limits, *, all_sites=True, k=2):
    started = perf_counter_ns()
    holder = OnlineIndex(footprint, field, origins, horizon, step, limits, k=k, all_sites=all_sites)
    elapsed_ms = (perf_counter_ns() - started) / 1e6
    return holder, elapsed_ms


def origin_record(holder, footprint, field, origin, horizon, step, units):
    source = holder.sources[origin]
    graph = holder.index.graph
    labels = complete_site_labels(holder.index, source)
    time_sites = time_only_sites(graph, source)
    energy_sites = [lab.site for lab in labels]
    layers = horizon // step
    site_thresholds = []
    for lab in labels:
        site_thresholds.append({
            "site": lab.site,
            "threshold_ticks": int(lab.need_wh),
            "threshold_wh": int(lab.need_wh) / units,
            "above_reserve_wh": int(lab.need_wh) / units - field.config["reserve_wh"],
        })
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
        "site_thresholds": site_thresholds,
        "ranks": ranks,
        "states": len(graph.states),
        "arcs": len(graph.arcs),
    }


def _append_jsonl(path: Path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _archive_truncated_experiment_a(out: Path):
    """Keep the top-k-truncated Experiment A deposit beside the corrected rerun."""
    source = out / "rows.jsonl"
    archive = OUT / "experiment_a_superseded_topk_truncation"
    if not source.exists() or (archive / "rows.jsonl").exists():
        return
    archive.mkdir(parents=True, exist_ok=True)
    for name in ("rows.jsonl", "threshold_check.json"):
        path = out / name
        if path.exists():
            (archive / name).write_bytes(path.read_bytes())
    write_lf_json(archive / "NOTE.json", {
        "status": "superseded",
        "reason": (
            "These rows built an all-site index but read Index.labels, which returns "
            "only the best k=2 labels. A third energy-feasible site could therefore be "
            "counted as energy-infeasible. The corrected Experiment A rows replace this deposit."
        ),
    })


def run_experiment_a():
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    if protocol["status"] != "frozen-before-energy-outcomes":
        raise SystemExit("protocol is not frozen")
    ctx, base, _placement = _context()
    out = OUT / "experiment_a"
    _archive_truncated_experiment_a(out)
    rows_path = out / "rows.jsonl"
    if rows_path.exists():
        rows_path.unlink()
    forward_errors = []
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
                errors = verify_complete_site_set(
                    holder.index.graph, holder.sources[origin],
                    complete_site_labels(holder.index, holder.sources[origin]),
                )
                if errors:
                    forward_errors.append({
                        "panel": "block_positions", "block": block, "origin": origin,
                        "condition": condition, "horizon_s": 300, "errors": errors,
                    })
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
                errors = verify_complete_site_set(
                    holder.index.graph, holder.sources[origin],
                    complete_site_labels(holder.index, holder.sources[origin]),
                )
                if errors:
                    forward_errors.append({
                        "panel": "frozen_origins", "origin": origin, "condition": condition,
                        "horizon_s": horizon, "errors": errors,
                    })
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
            errors = verify_complete_site_set(
                holder.index.graph, holder.sources[origin],
                complete_site_labels(holder.index, holder.sources[origin]),
            )
            if errors:
                forward_errors.append({
                    "panel": "b00_longer", "origin": origin, "condition": "normal",
                    "horizon_s": horizon, "errors": errors,
                })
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
    write_lf_json(out / "forward_check.json", {
        "n_errors": len(forward_errors),
        "errors": forward_errors,
        "oracle": "independent forward max-charge propagation on the same expanded graph",
        "note": (
            "Complete all-site labels were compared with the set of sites reachable "
            "at capacity. Each retained threshold was also checked for feasibility "
            "at the threshold and infeasibility one tick below it."
        ),
    })
    print("experiment A mismatches", len(mismatches), "forward errors", len(forward_errors), flush=True)
    if forward_errors:
        raise SystemExit("forward oracle disagreed with the complete site set")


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
