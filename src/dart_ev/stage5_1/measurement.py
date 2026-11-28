"""Energy and causal travel-time accounting for validated physical records."""

from __future__ import annotations

from collections import Counter
from math import fsum
from pathlib import Path

from dart_ev.energy.model import EnergyParams

from .evidence import PhysicalRoute, number, unique_xml


def route_energy(
    route: PhysicalRoute, lengths_m: dict[str, float], duration_s: float, params: EnergyParams,
) -> float:
    duration_s = number(duration_s)
    if duration_s < 0:
        raise ValueError("negative route duration")
    return params.edge_energy_kwh(route.distance_m(lengths_m), duration_s)


def soc_thresholds(
    energy_min_kwh: float | None, energy_fast_kwh: float | None, *,
    capacity_kwh: float, reserve_soc: float, departure_soc: float, tolerance: float,
) -> dict:
    if not (
        number(capacity_kwh) > 0
        and 0 <= number(reserve_soc) <= 1
        and 0 <= number(departure_soc) <= 1
        and number(tolerance) >= 0
    ):
        raise ValueError("invalid battery or tolerance")
    if energy_min_kwh is None and energy_fast_kwh is None:
        return {"soc_min": None, "soc_fast": None, "classification": "unreachable"}
    minimum, fastest = number(energy_min_kwh), number(energy_fast_kwh)
    if minimum < 0 or fastest + capacity_kwh * tolerance < minimum:
        raise ValueError("inconsistent feasible route energies")
    soc_min = reserve_soc + minimum / capacity_kwh
    soc_fast = reserve_soc + fastest / capacity_kwh
    if departure_soc + tolerance < soc_min:
        classification = "infeasible"
    elif departure_soc + tolerance < soc_fast:
        classification = "binding"
    else:
        classification = "nonbinding"
    return {"soc_min": soc_min, "soc_fast": soc_fast, "classification": classification}


def completed_window(observations: list[dict], cutoff_s: float, window_s: float) -> list[dict]:
    """Use an open-left and closed-right window on observed exit times."""
    cutoff, width = number(cutoff_s), number(window_s)
    if width <= 0:
        raise ValueError("nonpositive observation window")
    rows = []
    for obs in observations:
        entry, exit_ = number(obs["entry_s"]), number(obs["exit_s"])
        if entry < 0 or exit_ <= entry:
            raise ValueError("invalid traversal clock")
        if cutoff - width < exit_ <= cutoff:
            rows.append(obs)
    return sorted(rows, key=lambda row: (row["exit_s"], row["vehicle_id"], row["edge_id"], row["entry_s"]))


def physical_traversals(path: Path, events: dict, *, observation_end_s: int, step_s: int, exclude: set[str]) -> tuple[list[dict], dict]:
    """Build observations from a stopped-at-cutoff SUMO route output.

    Boundaries refer to exit from each link or internal junction. Reserve the
    first and last external edge for endpoint diagnostics and exclude internal
    time from external traversal costs when its exits are available.
    """
    vehicles = unique_xml(path, "routes", "vehicle")
    counts: Counter = Counter()
    observations = []
    for vehicle_id, vehicle in sorted(vehicles.items()):
        if vehicle_id in exclude:
            continue
        entries = vehicle.findall("route")
        if len(entries) != 1 or vehicle.find("routeDistribution") is not None:
            counts["reroute_or_missing_trace"] += 1
            continue
        if vehicle_id not in events["departed"]:
            counts["untracked_or_pending"] += 1
            continue
        row = entries[0]
        edges = row.attrib.get("edges", "").split()
        exit_values = row.attrib.get("exitTimes", "").split()
        try:
            exits = [number(value) for value in exit_values]
            depart = number(vehicle.attrib["depart"])
            if (len(exits) > len(edges)
                    or any((value < 0 and value != -1) or value > observation_end_s for value in exits)
                    or sorted(exits, key=lambda value: (value < 0, value)) != exits
                    or depart < 0 or abs(depart - events["departed"][vehicle_id][0]) > step_s):
                raise ValueError("invalid exit series or departure identity")
        except (KeyError, ValueError, TypeError):
            counts["malformed_clock"] += 1
            continue
        external = [index for index, edge in enumerate(edges) if not edge.startswith(":")]
        interruptions = events["teleport_start"].get(vehicle_id, []) + events["teleport_end"].get(vehicle_id, [])
        if interruptions:
            counts["teleported_background_vehicles"] += 1
        for index in external[1:-1]:
            if index >= len(exits) or exits[index] < 0:
                counts["unfinished_edge"] += 1
                continue
            entry, exit_ = exits[index - 1], exits[index]
            if any(event <= exit_ + step_s for event in interruptions):
                counts["teleport_affected_traversals"] += 1
                continue
            if entry < depart or exit_ <= entry:
                counts["unresolved_duration"] += 1
                continue
            observations.append({
                "vehicle_id": vehicle_id, "edge_id": edges[index], "entry_s": entry,
                "exit_s": exit_, "duration_s": exit_ - entry,
            })
        counts["partial_outer_edges_excluded"] += min(2, len(external))
    counts["accepted"] = len(observations)
    return observations, dict(counts)


def aggregate_window(intervals: list[dict], cutoff_s: float, window_s: float, length_m: float) -> dict:
    """Only complete bins wholly inside the declared window contribute."""
    cutoff, width, length = number(cutoff_s), number(window_s), number(length_m)
    if width <= 0 or length <= 0:
        raise ValueError("nonpositive window or edge length")
    support = []
    for row in intervals:
        begin, end = number(row["begin"]), number(row["end"])
        if begin >= end:
            raise ValueError("invalid aggregate interval")
        if cutoff - width <= begin < end <= cutoff:
            seconds, speed = number(row["sampledSeconds"]), number(row["speed"])
            if seconds < 0 or speed < 0:
                raise ValueError("negative aggregate observation")
            support.append((seconds, speed))
    samples = fsum(seconds for seconds, _ in support)
    summed_distance = fsum(seconds * speed for seconds, speed in support)
    duration = length * samples / summed_distance if summed_distance > 0 else None
    return {"sampled_seconds": samples, "travel_time_s": duration}
