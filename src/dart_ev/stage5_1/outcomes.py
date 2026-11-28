"""Physical completion, matched roles, and bounded decision loss."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from itertools import combinations

from .evidence import PhysicalRoute, number


def traversed_edges(route: ET.Element) -> tuple[tuple[str, ...], tuple[float, ...]]:
    edges = tuple(route.attrib["edges"].split())
    exits = tuple(number(value) for value in route.attrib["exitTimes"].split())
    if not edges or len(exits) != len(edges) or any(a > b for a, b in zip(exits, exits[1:])):
        raise ValueError("route and ordered finite exit boundaries must have the same length")
    return edges, exits


def probe_outcome(
    vehicle_id: str,
    route: PhysicalRoute,
    trip: dict[str, str],
    vehicle: ET.Element | None,
    events: dict,
    *,
    requested_s: int,
    horizon_s: int,
    clock_tolerance_s: int,
    endpoint_tolerance_m: float,
    endpoint_lanes: dict[str, float],
    at_horizon: set[str],
    trace: list[dict],
) -> dict:
    def invalid(reason):
        return {"status": "invalid", "reason": reason}

    if trip.get("id") != vehicle_id:
        return invalid("wrong_probe_id")
    if events.get("teleport_start") is None or events.get("teleport_end") is None:
        return invalid("unknown_teleport_evidence")
    if vehicle_id in events["teleport_start"] or vehicle_id in events["teleport_end"]:
        return invalid("teleported")
    if trip.get("vType") != f"ev_{route.profile}":
        return invalid("wrong_vehicle_profile")
    try:
        depart, arrival, duration, delay = (number(trip[key]) for key in ("depart", "arrival", "duration", "departDelay"))
        reroutes = number(trip["rerouteNo"])
        if reroutes != 0:
            return invalid("unexpected_reroute")
        departed = events["departed"].get(vehicle_id, [])
        arrived = events["arrived"].get(vehicle_id, [])
        sample_times = [number(sample["t"]) for sample in trace]
        if sample_times and (
            not departed or sample_times[0] != departed[0]
            or any(b - a != clock_tolerance_s for a, b in zip(sample_times, sample_times[1:]))
        ):
            return invalid("discontinuous_probe_trace")
        if arrival == -1 and not arrived and trip.get("vaporized") in ("end", ""):
            if vehicle_id in at_horizon and ((depart == -1 and not departed) or (departed and trace)):
                return {"status": "censored", "reason": "tracked_at_horizon", "horizon_s": horizon_s}
            return invalid("unfinished_without_horizon_evidence")
        if trip.get("vaporized") != "":
            return invalid("removed_or_unknown_removal_status")
        if len(departed) != 1 or len(arrived) != 1:
            return invalid("missing_or_duplicate_clock_event")
        if depart < requested_s or arrival < depart or arrival > horizon_s or duration < 0 or delay < 0:
            return invalid("impossible_clock")
        if max(abs(arrival - depart - duration), abs(depart - requested_s - delay),
               abs(arrival - requested_s - duration - delay),
               abs(departed[0] - depart), abs(arrived[0] - arrival)) > clock_tolerance_s:
            return invalid("clock_mismatch")
        if not trace or vehicle is None or vehicle.attrib.get("id") != vehicle_id:
            return invalid("missing_physical_trace")
        if not 0 <= arrived[0] - sample_times[-1] <= clock_tolerance_s:
            return invalid("missing_final_trace")
        entries = vehicle.findall("route")
        if len(entries) != 1 or vehicle.find("routeDistribution") is not None:
            return invalid("missing_route_or_reroute")
        all_edges, exits = traversed_edges(entries[0])
        if exits[0] < depart or abs(exits[-1] - arrival) > clock_tolerance_s:
            return invalid("route_exit_clock_mismatch")
        physical = tuple(edge for edge in all_edges if not edge.startswith(":"))
        if physical != route.edges:
            return invalid("physical_route_mismatch")
        # Microscopic lane samples can skip very short edges at a one-second step.
        # Each sampled edge must occur in order within the realized vehicle route.
        remaining = iter(all_edges)
        last = None
        for sample in trace:
            road = sample["edge"]
            if road != last and not any(road == edge for edge in remaining):
                return invalid("trace_route_mismatch")
            last = road
        depart_lane, arrival_lane = trip["departLane"], trip["arrivalLane"]
        if depart_lane.rsplit("_", 1)[0] != route.edges[0] or arrival_lane.rsplit("_", 1)[0] != route.edges[-1]:
            return invalid("endpoint_lane_mismatch")
        expected_arrival = endpoint_lanes[arrival_lane] if route.arrival_pos == "end" else number(route.arrival_pos)
        if max(abs(number(trip["departPos"]) - route.depart_pos_m),
               abs(number(trip["arrivalPos"]) - expected_arrival)) > endpoint_tolerance_m:
            return invalid("endpoint_position_mismatch")
        route_length = number(trip["routeLength"])
        if route_length < 0:
            return invalid("negative_route_length")
    except (KeyError, ValueError, TypeError, IndexError) as error:
        return invalid(f"malformed_raw_record: {error}")

    return {
        "status": "valid", "reason": "verified_physical_traversal", "path_hash": route.path_hash,
        "depart_s": depart, "arrival_s": arrival, "duration_s": duration, "insertion_delay_s": delay,
        "request_to_arrival_s": arrival - requested_s, "route_length_m": route_length,
        "verified_external_edges": list(physical), "teleport_count": 0,
    }


def join_roles(roles: list[dict], outcomes: list[dict]) -> list[dict]:
    """Require exact execution IDs and account for every assignment without replicating trips."""
    by_execution: dict[str, dict] = {}
    for outcome in outcomes:
        key = outcome["execution_id"]
        if key in by_execution:
            raise ValueError(f"duplicate execution outcome: {key}")
        by_execution[key] = outcome
    assignment_keys = set()
    groups: dict[tuple, list[dict]] = {}
    joined = []
    for row in roles:
        group = (row["case_id"], row["policy"], row["k"])
        assignment = (*group, row["role"])
        if assignment in assignment_keys:
            raise ValueError(f"duplicate role: {assignment}")
        assignment_keys.add(assignment)
        matched_outcome = by_execution.get(row["execution_id"])
        if matched_outcome is None or matched_outcome["path_hash"] != row["path_hash"]:
            raise ValueError(f"missing or inconsistent execution: {assignment}")
        groups.setdefault(group, []).append(row)
        joined.append({**row, "outcome": matched_outcome})
    for group, rows in groups.items():
        k = group[-1]
        expected = {1: {"primary"}, 2: {"primary", "secondary"}}.get(k)
        if expected != {row["role"] for row in rows} or k != len({row["site_id"] for row in rows}):
            raise ValueError(f"incomplete or repeated-site assignment: {group}")
    return joined


def paired_benefit(baseline_s: float, comparator_s: float) -> float:
    return number(baseline_s) - number(comparator_s)


def bounded_regret(candidates: list[dict], k: int) -> dict | None:
    """Enumerate a tiny common feasible set using observed, finite restricted losses."""
    if k not in (1, 2):
        raise ValueError("k must be 1 or 2")
    choices = [
        pair for pair in combinations(candidates, k)
        if len({candidate["site_id"] for candidate in pair}) == k
    ]
    if not choices:
        return None
    for choice in candidates:
        if min(number(choice["prediction_s"]), number(choice["restricted_loss_s"])) < 0:
            raise ValueError("negative route cost")

    def score(pair, metric):
        return max(number(candidate[metric]) for candidate in pair)

    def order(pair, metric):
        ids = tuple(sorted((candidate["site_id"], candidate["path_hash"]) for candidate in pair))
        return score(pair, metric), ids

    selected = min(choices, key=lambda pair: order(pair, "prediction_s"))
    oracle = min(choices, key=lambda pair: order(pair, "restricted_loss_s"))
    return {
        "selected_sites": sorted(candidate["site_id"] for candidate in selected),
        "oracle_sites": sorted(candidate["site_id"] for candidate in oracle),
        "regret_s": score(selected, "restricted_loss_s") - score(oracle, "restricted_loss_s"),
    }
