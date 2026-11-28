"""Summaries for the bounded integration checks."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from statistics import mean

from .evidence import exact_trip, fingerprint, number, unique_xml, verified_events
from .measurement import aggregate_window, completed_window, physical_traversals
from .simulator import PROBE_ID


def _read(directory: Path, name: str):
    return json.loads((directory / name).read_text(encoding="utf-8"))


def _frames(directory):
    return [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]


def _edge_data(directory, begin, end):
    tree = ET.parse(directory / "edge_data.xml")
    return [dict(interval.attrib, edges=sorted((edge.attrib for edge in interval), key=lambda edge: edge["id"]))
            for interval in tree.findall("interval")
            if begin <= number(interval.attrib["begin"]) < number(interval.attrib["end"]) <= end]


def cutoff_edge_hash(directory: Path, cutoff: int, window: int) -> str:
    return fingerprint(_edge_data(directory, max(cutoff - window, 0), cutoff))


def cutoff_traversals(directory: Path, options: dict, *, cutoff: int) -> tuple[list[dict], dict]:
    samples = _read(directory, "samples.json")
    if samples["end_s"] != cutoff or samples["start_s"] != 0:
        raise ValueError("the causal traversal input must be a fresh process stopped at the cutoff")
    events = verified_events(_frames(directory), 0, cutoff, options["step_s"])
    rows, counts = physical_traversals(
        directory / "vehroute.xml", events, observation_end_s=cutoff, step_s=options["step_s"], exclude={PROBE_ID}
    )
    return completed_window(rows, cutoff, options["observation_window_s"]), counts


def state_difference(base: dict, other: dict, tolerance: float) -> dict:
    ids, alternative = base["vehicles"], other["vehicles"]
    possible = sorted(ids.keys() & alternative.keys())
    differing = [vid for vid in possible if any(ids[vid][field] != alternative[vid][field]
                for field in ("edge", "lane", "route", "route_index"))]
    position = [
        abs(a - b) for vid in possible
        for a, b in zip([ids[vid]["position_m"], *ids[vid]["xy_m"]],
                        [alternative[vid]["position_m"], *alternative[vid]["xy_m"]], strict=True)
    ]
    speeds = [abs(ids[vid]["speed_mps"] - alternative[vid]["speed_mps"]) for vid in possible]
    static = ("time_s", "signals", "pending", "restriction_active", "restrictions")
    mismatch = [field for field in static if base[field] != other[field]]
    max_pos, max_speed = max(position, default=0), max(speeds, default=0)
    return {
        "within_tolerance": not mismatch and ids.keys() == alternative.keys() and not differing
        and max(max_pos, max_speed) <= tolerance,
        "differing_state_fields": mismatch, "vehicle_count_base": len(ids), "vehicle_count_comparison": len(alternative),
        "missing_ids_n": len(ids.keys() - alternative.keys()), "extra_ids_n": len(alternative.keys() - ids.keys()),
        "path_or_lane_differences_n": len(differing), "first_different_ids": differing[:5],
        "max_position_difference_m": max_pos, "max_speed_difference_mps": max_speed,
        "base_fingerprint": fingerprint(base), "other_fingerprint": fingerprint(other),
    }


def compare_controls(base: Path, other: Path, options: dict) -> dict:
    a, b = (_read(directory, "samples.json") for directory in (base, other))
    time0, end = b["start_s"], b["end_s"]
    result = {}
    for time, obs in b["states"].items():
        if time in a["states"]:
            result[time] = state_difference(a["states"][time], obs, options["state_position_speed_tolerance"])
    a_events = [row for row in _frames(base) if time0 < row["t"] <= end]
    b_events = _frames(other)
    diff = [a_row["t"] for a_row, b_row in zip(a_events, b_events, strict=True) if a_row != b_row]
    dense_a = [row for row in a["dense_vehicle_trace"] if time0 < row["t"] <= end]
    dense_b = b["dense_vehicle_trace"]
    dense_frames = [
        state_difference(
            {**x, "time_s": x["t"], "pending": [], "restriction_active": False, "restrictions": {}},
            {**y, "time_s": y["t"], "pending": [], "restriction_active": False, "restrictions": {}},
            options["state_position_speed_tolerance"],
        )
        for x, y in zip(dense_a, dense_b, strict=True)
    ]
    cost_match = _edge_data(base, time0, end) == _edge_data(other, time0, end)
    equal = bool(result) and all(row["within_tolerance"] for row in result.values()) and not diff and cost_match
    return {
        "within_tolerance": equal and all(frame["within_tolerance"] for frame in dense_frames),
        "state_checks": result, "checked_event_steps": len(a_events),
        "different_event_steps": len(diff), "first_different_event_s": diff[0] if diff else None,
        "edge_measure_records_equal": cost_match, "dense_trace_steps": len(dense_frames),
        "dense_trace_different_steps": sum(not frame["within_tolerance"] for frame in dense_frames),
    }


def background_metrics(directory: Path, decision: int, horizon: int) -> tuple[dict, dict[str, float]]:
    all_frames = _frames(directory)
    frames = [row for row in all_frames if decision < row["t"] <= horizon]
    teleported = {vid for row in all_frames for field in ("teleport_start", "teleport_end") for vid in row[field]}
    all_departures = {vid for row in all_frames for vid in row["departed"] if vid != PROBE_ID}
    ever_teleported = teleported - {PROBE_ID}
    counts = {field: Counter(vid for row in frames for vid in row[field] if vid != PROBE_ID)
              for field in ("departed", "arrived", "teleport_start")}
    trips = unique_xml(directory / "tripinfo.xml", "tripinfos", "tripinfo")
    outcomes = {vid: number(trips[vid].attrib["duration"]) for vid in counts["arrived"]
                if vid in trips and number(trips[vid].attrib["arrival"]) >= 0
                and trips[vid].attrib.get("vaporized") == "" and vid not in teleported}
    return {
        "arrivals": counts["arrived"].total(), "departures": counts["departed"].total(),
        "arrivals_per_hour": counts["arrived"].total() * 3600 / (horizon - decision),
        "background_teleport_starts": counts["teleport_start"].total(),
        "background_teleported_vehicles": len(counts["teleport_start"]),
        "background_ever_teleported": len(ever_teleported),
        "background_departed_since_start": len(all_departures),
        "background_ever_teleported_fraction": len(ever_teleported) / len(all_departures) if all_departures else None,
        "mean_completed_physical_duration_s": mean(outcomes.values()) if outcomes else None,
        "physical_duration_n": len(outcomes),
    }, outcomes


def fixture_measurements(specs: dict, options: dict) -> dict:
    control = specs["fixture_control"]
    cutoff = specs["fixture_cutoff"]
    probe = specs["fixture_probe"]
    vehicle = unique_xml(probe.directory / "vehroute.xml", "routes", "vehicle")[PROBE_ID]
    trip = exact_trip(probe.directory / "tripinfo.xml", PROBE_ID)
    edges = vehicle.find("route").attrib["edges"].split()
    exits = [number(value) for value in vehicle.find("route").attrib["exitTimes"].split()]
    durations = [right - left for left, right in zip([number(trip["depart"]), *exits[:-1]], exits, strict=True)]
    trace = _read(probe.directory, "samples.json")["probe_trace"]
    signal_ticks = _read(control.directory, "samples.json")["dense_vehicle_trace"]
    eligible, counts = cutoff_traversals(cutoff.directory, options, cutoff=cutoff.decision_s)
    replay = compare_controls(control.directory, specs["fixture_restore"].directory, options)
    measurements = _edge_data(control.directory, 0, control.horizon_s)
    cutoff_measurements = _edge_data(cutoff.directory, 0, cutoff.decision_s)
    aggregate_records = [dict(begin=row["begin"], end=row["end"], **edge)
                         for row in measurements for edge in row["edges"] if edge["id"] == "middle"]
    length = number(ET.parse(probe.net).find("edge[@id='middle']/lane").attrib["length"])
    aggregate = aggregate_window(aggregate_records, cutoff.decision_s, options["observation_window_s"], length)
    without_future = aggregate_window(
        [row for row in aggregate_records if number(row["end"]) <= cutoff.decision_s],
        cutoff.decision_s, options["observation_window_s"], length,
    )
    aggregate_future = [row for row in aggregate_records if number(row["end"]) > cutoff.decision_s]
    return {
        "probe_route_with_internal": edges, "probe_exit_times_s": exits, "probe_leg_durations_s": durations,
        "sum_leg_duration_s": sum(durations), "tripinfo_duration_s": number(trip["duration"]),
        "red_signal_steps": sum(frame["signals"]["tls"] == "r" for frame in signal_ticks),
        "probe_stopped_steps_on_in": sum(row["edge"] == "in" and row["speed_mps"] < 0.1 for row in trace),
        "middle_lane_length_m": length, "middle_aggregate": aggregate,
        "middle_physical_observations": [row for row in eligible if row["edge_id"] == "middle"],
        "cutoff_physical_counts": counts, "nonempty_aggregate_future_bins": len(aggregate_future),
        "cutoff_aggregate_equal": aggregate == without_future
        and _edge_data(control.directory, 0, cutoff.decision_s) == cutoff_measurements,
        "restore_control": replay,
    }
