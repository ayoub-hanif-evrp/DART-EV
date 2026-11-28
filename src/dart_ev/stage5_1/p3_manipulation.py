"""Evaluate the sealed P3 manipulation check from no-probe SUMO records."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from xml.etree import ElementTree as ET

from .evidence import EVENT_FIELDS, file_hash, number, unique_xml, verified_events, verified_manifest


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def contains_corridor(path: list[str], corridor: list[str]) -> list[int]:
    return [i for i in range(len(path) - len(corridor) + 1) if path[i:i + len(corridor)] == corridor]


def demand_routes(path: Path) -> dict[str, list[str]]:
    return {vid: row.find("route").attrib["edges"].split() for vid, row in unique_xml(path, "routes", "vehicle").items()}


def physical_passages(
    vehicles: dict[str, ET.Element], intended: dict[str, list[str]], events: dict, corridor: list[str], cutoff: int, width: int,
) -> tuple[dict[str, float], dict[str, int]]:
    """Use exact IDs and complete interior passage windows, with no inferred censoring times."""
    counts: Counter = Counter()
    complete = {}
    for vid, source in intended.items():
        occurrences = contains_corridor(source, corridor)
        if not occurrences:
            continue
        counts["intended_corridor_users"] += 1
        departure = events["departed"].get(vid)
        if not departure:
            counts["undeparted_by_cutoff"] += 1
            continue
        if len(occurrences) != 1:
            counts["ambiguous_corridor_use"] += 1
            continue
        position = occurrences[0]
        if position == 0 or position + len(corridor) == len(source):
            counts["unverified_outer_endpoint"] += 1
            continue
        veh = vehicles.get(vid)
        if veh is None or len(veh.findall("route")) != 1 or veh.find("routeDistribution") is not None:
            counts["missing_or_replaced_route"] += 1
            continue
        record = veh.find("route")
        edges = record.get("edges", "").split()
        external = [idx for idx, edge in enumerate(edges) if not edge.startswith(":")]
        if [edges[i] for i in external] != source:
            counts["route_geometry_differs"] += 1
            continue
        start = external[position] - 1
        stop = external[position + len(corridor) - 1]
        try:
            times = [number(t) for t in record.get("exitTimes", "").split()]
            depart = number(veh.attrib["depart"])
            prefix = [time for time in times if time >= 0]
            if (len(times) > len(edges) or prefix != sorted(prefix) or times != prefix + [-1] * (len(times) - len(prefix))
                    or not 0 <= depart <= cutoff or abs(departure[0] - depart) > 1
                    or any(not depart <= value <= cutoff for value in prefix)):
                raise ValueError("invalid edge exit times")
        except (KeyError, TypeError, ValueError):
            counts["invalid_clock"] += 1
            continue
        if start >= len(prefix):
            counts["entry_not_witnessed_by_cutoff"] += 1
            continue
        if stop >= len(prefix):
            counts["incomplete_after_witnessed_entry"] += 1
            continue
        entry, exit_ = times[start], times[stop]
        if exit_ <= entry:
            counts["nonpositive_passage"] += 1
            continue
        if not cutoff - width < exit_ <= cutoff:
            counts["physical_exit_outside_window"] += 1
            continue
        interruptions = events["teleport_start"].get(vid, []) + events["teleport_end"].get(vid, [])
        if any(clock <= exit_ + 1 for clock in interruptions):
            counts["teleport_affected_window_passage"] += 1
            continue
        complete[vid] = exit_ - entry
    counts["valid_full_passages_in_window"] = len(complete)
    return complete, dict(counts)


def raw_measures(path: Path, cutoff: int, width: int, attr: str) -> tuple[dict, list[float]]:
    table = defaultdict(list)
    sampled_edges = set()
    starts = []
    tree = ET.parse(path)
    for item in tree.getroot().findall("interval"):
        begin, end = number(item.get("begin")), number(item.get("end"))
        if not cutoff - width <= begin < end <= cutoff:
            continue
        if end - begin != 60 or (begin, end) in sampled_edges:
            raise ValueError(f"unexpected observation bin in {path.name}")
        sampled_edges.add((begin, end))
        starts.append(begin)
        tags = item.findall("edge") if attr == "edge" else item.findall("edge/lane")
        for tag in tags:
            row = tag.attrib
            edge = row["id"]
            if table[edge] and table[edge][-1][0] == begin:
                raise ValueError(f"duplicate {attr} measurement")
            table[edge].append((begin, row))
    if sorted(starts) != list(range(cutoff - width, cutoff, 60)):
        raise ValueError(f"missing complete {attr} measurements in {path.name}")
    return dict(table), sorted(starts)


def aggregate(edges: list[str], table: dict) -> dict:
    rows = [row for edge in edges for _, row in table.get(edge, ())]
    occupied = [(number(row["sampledSeconds"]), row) for row in rows if number(row["sampledSeconds"]) > 0]
    samples = math.fsum(seconds for seconds, _ in occupied)
    distance = math.fsum(seconds * number(row["speed"]) for seconds, row in occupied)
    halted = math.fsum(number(row["waitingTime"]) for _, row in occupied)
    entering = math.fsum(number(row["entered"]) for _, row in table.get(edges[0], ())) if edges else 0
    discharged = math.fsum(number(row["left"]) + number(row["arrived"])
                           for _, row in table.get(edges[-1], ())) if edges else 0
    return {
        "sampled_vehicle_s": samples, "weighted_speed_mps": distance / samples if samples else None,
        "halting_vehicle_s": halted, "halting_share": halted / samples if samples else None,
        "first_edge_entries": int(entering), "last_edge_discharges": int(discharged),
    }


def lane_occupancies(table: dict, width: int) -> dict:
    result = {}
    for lane, records in sorted(table.items()):
        # The SUMO writer can emit counts without occupancy for zero vehicle-seconds.
        measured = [number(row["occupancy"]) for _, row in records if number(row["sampledSeconds"]) > 0]
        result[lane] = {"mean_occupancy_percent": math.fsum(measured) * 60 / width,
                        "max_bin_occupancy_percent": max(measured, default=0.0)}
    return result


def inspect_control(raw: Path, item: dict, plan: dict) -> dict:
    directory = raw / "runs" / item["run"]
    manifest = read_json(directory / "manifest.json")
    identity = manifest["identity"]
    required = ("run.sumocfg", "additional.xml", "tripinfo.xml", "vehroute.xml", "edge_data.xml", "lane_data.xml",
                "events.jsonl", "samples.json", "stdout.log", "stderr.log")
    verified_manifest(directory, identity, required)
    expected_demand = file_hash(raw / item["demand"])
    if (identity["route"] is not None or identity["state_sha256"] is not None
            or identity["protocol_hash"] != plan["protocol_sha256"] or identity["network_sha256"] != plan["network_sha256"]
            or identity["demand_sha256"] != expected_demand or identity["behavior_seed"] != item["behavior_seed"]
            or identity["demand_seed"] != item["demand_seed"] or identity["horizon_s"] != item["horizon_s"]):
        raise ValueError(f"control identity differs from plan: {item['run']}")
    samples = read_json(directory / "samples.json")
    horizon = item["horizon_s"]
    frames = [json.loads(row) for row in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    events = verified_events(frames, 0, horizon, 1)
    probe = "stage5_1_probe"
    if samples["probe_trace"] or any(probe in events[key] for key in EVENT_FIELDS):
        raise ValueError("probe traffic contaminated a manipulation control")
    lanes = plan["event_lanes"]
    order = [row["lane"] for row in lanes]
    if samples["monitored_lane_ids"] != order or not samples["lane_permission_snapshots"]:
        raise ValueError("lane instrumentation was not complete")
    initial = samples["lane_permission_snapshots"]["0"]
    if any(permissions != initial for permissions in samples["lane_permission_snapshots"].values()):
        raise ValueError("lane permissions changed")
    posted = [row["posted_mps"] for row in lanes]
    restricted = [row["restricted_mps"] for row in lanes]
    start, end = plan["event_timing_s"]
    limits = samples["lane_speed_trace"]
    if len(limits) != horizon:
        raise ValueError("lane samples did not cover the whole horizon")
    for second, observed in enumerate(limits, 1):
        expected = restricted if item["arm"] == "U" and start < second <= end else posted
        values = observed["speed_mps"]
        if (second != observed["t"] or len(values) != len(expected)
                or any(abs(number(a) - b) > 1e-6 for a, b in zip(values, expected, strict=True))):
            raise ValueError(f"unexpected posted lane speeds at {item['run']} time {second}")
    expected_events = [start] + ([end] if horizon > end else []) if item["arm"] == "U" else []
    if [event["t"] for event in samples["interventions"]] != expected_events:
        raise ValueError("unexpected intervention event list")
    return {"item": item, "manifest_sha256": file_hash(directory / "manifest.json"), "events": events,
            "frames": frames, "samples": samples, "directory": directory, "wall_s": manifest["wall_s"],
            "permission_initial": initial, "recovery_followup_steps": max(0, horizon - end)}


def paired_window(r: dict, u: dict, routes: dict, plan: dict, cutoff: int) -> dict:
    cfg = plan["thresholds"]
    width = cfg["observation_window_s"]
    event = plan["event_edges"]
    reference = plan["reference_edges"]
    physical = {}
    per_arm = {}
    for control in (r, u):
        arm, directory = control["item"]["arm"], control["directory"]
        rd = unique_xml(directory / "vehroute.xml", "routes", "vehicle")
        agg, bins = raw_measures(directory / "edge_data.xml", cutoff, width, "edge")
        lanes, lane_bins = raw_measures(directory / "lane_data.xml", cutoff, width, "lane")
        if bins != lane_bins:
            raise ValueError("edge and lane measures disagree on the observation window")
        direct, direct_counts = physical_passages(rd, routes, control["events"], event, cutoff, width)
        ref, ref_counts = physical_passages(rd, routes, control["events"], reference, cutoff, width)
        physical[arm] = {"event": direct, "reference": ref}
        per_arm[arm] = {
            "event": aggregate(event, agg), "reference": aggregate(reference, agg),
            "upstream_event": aggregate(plan["upstream_event_edges"], agg),
            "upstream_reference": aggregate(plan["upstream_reference_edges"], agg),
            "event_passage_counts": direct_counts, "reference_passage_counts": ref_counts,
            "lane_occupancies": lane_occupancies(lanes, width),
        }
    pairing = {}
    for corridor in ("event", "reference"):
        recurring, disrupted = [physical[arm][corridor] for arm in ("R", "U")]
        shared = sorted(recurring.keys() & disrupted.keys())
        deltas = [disrupted[vid] - recurring[vid] for vid in shared]
        pairing[corridor] = {
            "valid_R": len(recurring), "valid_U": len(disrupted),
            "shared_passages": len(shared), "median_paired_increase_s": median(deltas) if deltas else None,
            "matched_passages": [{"id": vid, "R_s": recurring[vid], "U_s": disrupted[vid]} for vid in shared],
        }
    r_speed, u_speed = (per_arm[arm]["event"]["weighted_speed_mps"] for arm in ("R", "U"))
    ratio = u_speed / r_speed if u_speed is not None and r_speed else None
    event_result = pairing["event"]
    criteria = {
        "paired_passage_support": event_result["shared_passages"] >= cfg["min_shared_complete_corridor_passages"],
        "paired_duration": event_result["median_paired_increase_s"] is not None
        and event_result["median_paired_increase_s"] >= cfg["min_median_paired_passage_increase_s"],
        "relative_speed": ratio is not None and ratio <= cfg["max_corridor_speed_ratio"],
    }
    return {"cutoff_s": cutoff, "criteria": criteria, "qualifies": all(criteria.values()), "event_speed_ratio": ratio,
            "arms": per_arm, "pairing": pairing}


def teleport_fraction(control: dict, boundary: int) -> dict:
    events = control["events"]
    departed = {vid for vid, values in events["departed"].items() if values[0] <= boundary}
    teleported = {vid for key in ("teleport_start", "teleport_end") for vid, values in events[key].items()
                  if any(clock <= boundary for clock in values)}
    completed = {vid for vid, values in events["arrived"].items() if values[0] <= boundary}
    if not teleported <= departed or not completed <= departed or not departed:
        raise ValueError("teleport or arrival ledger contradicts the departure population")
    return {"departed": len(departed), "arrived": len(completed), "teleported": len(teleported),
            "teleport_fraction": len(teleported) / len(departed)}


def analyze_gate(raw: Path) -> dict:
    plan = read_json(raw / "plan.json")
    cfg = plan["thresholds"]
    execution = read_json(raw / "control_execution_status.json")
    resources = read_json(raw / "control_resource_use.json")
    core_counts = {
        "planned_if_manipulation_passes": cfg["budget"]["core_probes"], "launched": 0, "valid": 0, "censored": 0,
        "invalid": 0, "missing": 0, "not_activated": cfg["budget"]["core_probes"],
    }
    report = {"binding": plan["binding"], "resources": resources, "core_probe_accounting": core_counts, "checks": {},
              "planned_controls": len(plan["planned_runs"]), "control_execution_status": execution}
    if (set(execution) != {item["run"] for item in plan["planned_runs"]}
            or any(row["status"] != "verified_control" for row in execution.values())):
        return {**report, "status": "BLOCKED_CONTROL_EXECUTION"}
    controls = {item["run"]: inspect_control(raw, item, plan) for item in plan["planned_runs"]}
    evidence = {name: {"manifest_sha256": value["manifest_sha256"], "horizon_s": value["item"]["horizon_s"]}
                for name, value in controls.items()}
    start, end = plan["event_timing_s"]
    followup = plan["continuing_end_s"]
    all_windows, teleports, pre_event, same_replay = [], [], {}, {}
    for draw in plan["draws"]:
        routes = demand_routes(raw / "inputs" / f"{draw}.rou.xml")
        all_pairs = [(controls[f"{draw}_R_{horizon}"], controls[f"{draw}_U_{horizon}"])
                     for horizon in (*plan["cutoffs_s"], followup)]
        baseline_states = []
        for recurring, disrupted in all_pairs:
            for row in (recurring, disrupted):
                baseline_states.append(row["samples"]["states"][str(start - 1)])
            if recurring["frames"][:start] != disrupted["frames"][:start]:
                raise ValueError("paired background events diverge before intervention")
        pre_event[draw] = all(value == baseline_states[0] for value in baseline_states)
        if not pre_event[draw]:
            raise ValueError("paired observable states differ before intervention")
        for cutoff in plan["cutoffs_s"]:
            no_probe_replay = True
            for arm in ("R", "U"):
                stopped = controls[f"{draw}_{arm}_{cutoff}"]
                continued = controls[f"{draw}_{arm}_{followup}"]
                no_probe_replay &= (
                    stopped["samples"]["states"][str(cutoff)] == continued["samples"]["states"][str(cutoff)]
                    and stopped["frames"] == continued["frames"][:cutoff]
                )
            same_replay[f"{draw}_{cutoff}"] = no_probe_replay
            all_windows.append({"draw": draw, **paired_window(controls[f"{draw}_R_{cutoff}"], controls[f"{draw}_U_{cutoff}"],
                                                              routes, plan, cutoff)})
        rates = {arm: teleport_fraction(controls[f"{draw}_{arm}_{followup}"], cfg["teleport_assessment_end_s"])
                 for arm in ("R", "U")}
        flagged = (rates["U"]["teleport_fraction"] > cfg["teleport_armed_rate_max"]
                   or rates["U"]["teleport_fraction"] - rates["R"]["teleport_fraction"] > cfg["teleport_rate_increase_max"])
        teleports.append({"draw": draw, **rates, "review_flag": flagged})
    by_cutoff = {str(cutoff): sum(row["qualifies"] for row in all_windows if row["cutoff_s"] == cutoff)
                 for cutoff in plan["cutoffs_s"]}
    flagged_draws = sum(row["review_flag"] for row in teleports)
    checks = {
        "both_windows_minimum_qualifying_draws": all(value >= cfg["min_qualifying_draws_per_window"] for value in by_cutoff.values()),
        "teleport_review_clear": flagged_draws < cfg["teleport_review_draws"],
        "exact_pre_intervention_pairing": all(pre_event.values()),
        "same_environment_cutoff_replay": all(same_replay.values()),
        "lane_operation_and_permissions": True,
        "continuing_controls_observed_restored_posted_limits": all(row["recovery_followup_steps"] >= 60
            for row in controls.values() if row["item"]["horizon_s"] == followup),
        "resource_limits": resources["three_hour_cap"] and resources["eighteen_gb_cap"],
    }
    return {
        **report, "status": "PASS_MANIPULATION" if all(checks.values()) else "STOP_MANIPULATION_FAILED",
        "checks": checks, "qualifying_draws_by_cutoff": by_cutoff, "manipulation_windows": all_windows,
        "background_teleports": teleports, "teleport_review_flagged_draws": flagged_draws,
        "pre_intervention_matches": pre_event, "cutoff_replay_matches": same_replay,
        "verified_control_manifests": evidence, "run_wall_s": {name: row["wall_s"] for name, row in controls.items()},
        "gate_config": cfg, "event_timing_s": [start, end], "continuing_end_s": followup,
    }
