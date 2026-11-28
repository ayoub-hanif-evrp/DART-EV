"""Causal observation fields and experienced corridor exposure for P3-R1."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import fsum
from statistics import mean, median

from .diagnostics import _frames, _read, cutoff_traversals
from .evidence import number, unique_xml, verified_events
from .p3_manipulation import contains_corridor, demand_routes, raw_measures
from .simulator import PROBE_ID


def exposure_clock(vehicle, horizon):
    route = vehicle.find("route")
    if route is None or len(vehicle.findall("route")) != 1 or vehicle.find("routeDistribution") is not None:
        return None
    edges = route.get("edges", "").split()
    try:
        depart = number(vehicle.get("depart"))
        exits = [number(value) for value in route.get("exitTimes", "").split()]
    except (TypeError, ValueError):
        return None
    complete = [time for time in exits if time >= 0]
    if not (0 <= depart <= horizon and len(exits) <= len(edges) and complete == sorted(complete)
            and exits == complete + [-1] * (len(exits) - len(complete))
            and all(depart <= time <= horizon for time in complete)):
        return None
    return edges, complete, depart


def entry_cohorts(raw, plan):
    cutoff = plan["config"]["cutoff_s"]
    start = cutoff - plan["config"]["observation_window_s"]
    end = plan["continuing_end_s"]
    corridor = plan["event_edges"]
    results = []
    for item in plan["planned_runs"]:
        if item["horizon_s"] != end:
            continue
        directory = raw / "runs" / item["run"]
        intended = demand_routes(raw / item["demand"])
        observed = unique_xml(directory / "vehroute.xml", "routes", "vehicle")
        events = verified_events(_frames(directory), 0, end, 1)
        counts, cohort = Counter(), []
        for vid, route in intended.items():
            positions = contains_corridor(route, corridor)
            if not positions:
                continue
            counts["intended_users"] += 1
            if vid not in observed or vid not in events["departed"]:
                counts["missing_or_undeparted"] += 1
                continue
            clock = exposure_clock(observed[vid], end)
            if len(positions) != 1 or positions[0] == 0 or positions[0] + len(corridor) == len(route) or clock is None:
                counts["unresolved_geometry_or_clock"] += 1
                continue
            edges, exits, depart = clock
            external = [j for j, edge in enumerate(edges) if not edge.startswith(":")]
            if [edges[j] for j in external] != route or abs(events["departed"][vid][0] - depart) > 1:
                counts["unresolved_geometry_or_clock"] += 1
                continue
            enter_index, exit_index = external[positions[0]] - 1, external[positions[0] + len(corridor) - 1]
            if enter_index >= len(exits):
                counts["unwitnessed_entry"] += 1
                continue
            entry = exits[enter_index]
            if not start < entry <= cutoff:
                counts["entry_outside_window"] += 1
                continue
            exit_ = exits[exit_index] if exit_index < len(exits) else None
            interruptions = events["teleport_start"].get(vid, []) + events["teleport_end"].get(vid, [])
            if any(t <= (exit_ + 1 if exit_ is not None else end) for t in interruptions):
                category = "teleport_affected"
            elif exit_ is None:
                category = "unresolved_exit_at_follow_up"
            elif exit_ <= entry:
                category = "unresolved_geometry_or_clock"
            else:
                category = "complete_by_cutoff" if exit_ <= cutoff else "complete_later"
            counts[category] += 1
            cohort.append({"id": vid, "entry_s": entry, "exit_s": exit_, "status": category,
                           "duration_s": exit_ - entry if category.startswith("complete_") else None,
                           "followup_opportunity_s": end - entry})
        complete = [row["duration_s"] for row in cohort if row["duration_s"] is not None]
        results.append({"draw": item["draw"], "arm": item["arm"], "counts": dict(counts), "entry_count": len(cohort),
                        "median_completed_duration_s": median(complete) if complete else None, "passages": cohort})
    paired = []
    for draw in plan["draws"]:
        r, u = [{row["id"]: row for row in cell["passages"]} for cell in results if cell["draw"] == draw]
        shared = r.keys() & u.keys()
        deltas = [u[vid]["duration_s"] - r[vid]["duration_s"] for vid in shared
                  if u[vid]["duration_s"] is not None and r[vid]["duration_s"] is not None]
        paired.append({"draw": draw, "entered_in_both": len(shared), "completed_in_both": len(deltas),
                       "entered_in_R_only": len(r.keys() - u.keys()), "entered_in_U_only": len(u.keys() - r.keys()),
                       "median_completed_paired_increase_s": median(deltas) if deltas else None})
    return {"cohort_window_s": [start, cutoff], "followup_end_s": end, "cells": results, "paired": paired}


def observe(directory, demand, plan):
    cfg, spec = plan["config"], plan["estimators"]
    cutoff, width = cfg["cutoff_s"], cfg["observation_window_s"]
    edge_ids = plan["edge_geometry"]
    raw, _ = raw_measures(directory / "edge_data.xml", cutoff, width, "edge")
    agg, traverse = {}, defaultdict(list)
    rejects = Counter()
    for edge in edge_ids:
        accepted = []
        for _, row in raw.get(edge, []):
            try:
                seconds = number(row["sampledSeconds"])
                if seconds == 0 and "speed" not in row:
                    continue
                speed = number(row["speed"])
                if min(seconds, speed) < 0:
                    raise ValueError("negative speed or weight")
            except (KeyError, ValueError, TypeError):
                rejects["malformed_A_records"] += 1
                continue
            accepted.append((seconds, speed))
        weight = fsum(seconds for seconds, _ in accepted)
        if weight >= spec["aggregate_min_vehicle_seconds_per_edge_window"]:
            agg[edge] = [weight, fsum(seconds * speed for seconds, speed in accepted)]
    if any(PROBE_ID in row[field] for row in _frames(directory) for field in ("departed", "arrived")):
        raise ValueError("probe contamination in causal input")
    observed, counts = cutoff_traversals(directory, {"observation_window_s": width, "step_s": 1}, cutoff=cutoff)
    intended = demand_routes(demand)
    vehicles = unique_xml(directory / "vehroute.xml", "routes", "vehicle")
    matching = {vid for vid, row in vehicles.items() if row.find("route") is not None
                and [edge for edge in row.find("route").get("edges", "").split() if not edge.startswith(":")]
                == intended.get(vid)}
    for row in observed:
        edge = row["edge_id"]
        if row["vehicle_id"] not in matching:
            rejects["nonmatching_T_records"] += 1
        elif edge in edge_ids:
            traverse[edge].append(row["duration_s"])
    traverse = {edge: [len(vals), fsum(vals)] for edge, vals in traverse.items()
                if len(vals) >= spec["traversal_min_complete_traversals_per_edge_window"]}
    return {"A": agg, "T": traverse, "geometry_and_clock_rejections": {**counts, **rejects},
            "record_counts": {"A_edges_supported": len(agg), "T_edges_supported": len(traverse),
                              "T_window_passages_before_geometry_filter": len(observed)}}


def costs(plan, samples, method):
    primitive = method[-1]
    floor = plan["estimators"]["aggregate_speed_floor_mps"]
    result = {}
    for edge, g in plan["edge_geometry"].items():
        support = [sample[primitive][edge] for sample in samples if edge in sample[primitive]] if method != "F0" else []
        weight = fsum(stat[0] for stat in support)
        avg = fsum(stat[1] for stat in support) / weight if weight else None
        if not support:
            time = g["length_m"] / g["speed_mps"]
        elif primitive == "A":
            time = g["length_m"] / max(avg, floor)
        else:
            time = avg
        result[edge] = {"cost_s": time, "source_draws": len(support), "support": weight,
                        "speed_floor": primitive == "A" and avg is not None and avg < floor}
    return result


def probe_geometry(directory, row, outcome, plan):
    vehicle = unique_xml(directory / "vehroute.xml", "routes", "vehicle").get(PROBE_ID)
    horizon = plan["config"]["decision_s"] + plan["config"]["loss_horizon_s"]
    event_edges = set(plan["event_edges"])
    result = {"planned_exposure_m": row["corridor_overlap_m"], "physical_corridor_segments": [], "internal_dwell_s": None}
    clock = exposure_clock(vehicle, horizon) if vehicle is not None else None
    if clock is None or outcome["status"] == "invalid":
        return result
    edges, exits, depart = clock
    external = [index for index, edge in enumerate(edges) if not edge.startswith(":")]
    if [edges[index] for index in external] != row["edges"]:
        raise ValueError("probe geometry differs from planned external path")
    beginnings = [depart, *exits]
    if outcome["status"] == "valid":
        result["internal_dwell_s"] = fsum(exits[i] - beginnings[i] for i in range(len(exits)) if edges[i].startswith(":"))
    sample = _read(directory, "samples.json").get("probe_exposure_steps", [])
    blocks = []
    for index in external:
        if edges[index] in event_edges:
            if not blocks or any(edge not in event_edges and not edge.startswith(":")
                                 for edge in edges[blocks[-1][-1] + 1:index]):
                blocks.append([])
            blocks[-1].append(index)
    for block in blocks:
        first, last = block[0], block[-1]
        entry = beginnings[first] if first < len(beginnings) else None
        exit_ = exits[last] if last < len(exits) else None
        inside = [step for step in sample if entry is not None and entry < step["t"] <= (exit_ or horizon)
                  and step["edge"] in {edges[j] for j in block}]
        result["physical_corridor_segments"].append({
            "edges": [edges[j] for j in block], "entry_s": entry, "exit_s": exit_,
            "decision_to_entry_s": entry - plan["config"]["decision_s"] if entry is not None else None,
            "duration_s": exit_ - entry if exit_ is not None else None,
            "queue_samples": len(inside), "mean_halted_vehicle_count": mean(s["halted_vehicles"] for s in inside) if inside else None,
            "mean_cotraffic_vehicle_count": mean(max(0, s["vehicles"] - 1) for s in inside) if inside else None,
            "mean_live_edge_speed_mps": mean(s["mean_speed_mps"] for s in inside) if inside else None,
        })
    return result
