#!/usr/bin/env python3
"""Independently verify P1 from SUMO XML, event frames and the frozen run plan."""

from __future__ import annotations

import gzip
import json
import math
import random
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from hashlib import file_digest, sha256
from itertools import pairwise
from pathlib import Path

PROBE = "stage5_1_probe"
FIELDS = ("departed", "arrived", "teleport_start", "teleport_end")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def canonical_hash(data):
    return sha256(json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def xml_ids(path, tag):
    records = {}
    for node in ET.parse(path).getroot().findall(tag):
        key = node.get("id")
        require(key and key not in records, f"{path.name}: duplicate/missing {tag} ID")
        records[key] = node
    return records


def scalar(token):
    value = Decimal(token)
    require(value.is_finite(), f"nonfinite raw field {token}")
    return value


@lru_cache
def lanes(path):
    result = {}
    for _, row in ET.iterparse(path, events=("end",)):
        if row.tag == "lane":
            result[row.attrib["id"]] = (scalar(row.attrib["length"]), scalar(row.attrib["speed"]))
        row.clear()
    return result


def clocks(directory, head, horizon, step):
    inverted = {field: {} for field in FIELDS}
    frames = []
    rows = (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()
    require(len(rows) == (horizon - head) // step, "missing simulation event sample")
    for expected, line in zip(range(head + step, horizon + 1, step), rows, strict=True):
        frame = json.loads(line)
        require(type(frame["t"]) is int and frame["t"] == expected, "discontinuous simulation event clock")
        for field in FIELDS:
            require(len(frame[field]) == len(set(frame[field])), f"duplicate ID at {expected} in {field}")
            for vid in frame[field]:
                inverted[field].setdefault(vid, []).append(expected)
                require(field.startswith("teleport") or len(inverted[field][vid]) == 1, f"duplicate {field} for {vid}")
        frames.append(frame)
    return frames, inverted


def probe_record(directory, spec, captured, events, opts):
    trips = xml_ids(directory / "tripinfo.xml", "tripinfo")
    doc = trips[PROBE].attrib
    vehicle = spec["probe"]
    require(doc["vType"] == "ev_" + vehicle["profile"], "probe vType differs from planned profile")
    starts, ends = events["teleport_start"].get(PROBE, []), events["teleport_end"].get(PROBE, [])
    if starts or ends:
        return {"status": "invalid", "reason": "teleported", "teleport_start": starts, "teleport_end": ends}
    actual_depart, actual_arrival, duration, insertion = (
        scalar(doc[item]) for item in ("depart", "arrival", "duration", "departDelay"))
    state = captured["states"][str(spec["horizon_s"])]
    if actual_arrival == -1 and PROBE not in events["arrived"]:
        require(doc["vaporized"] in ("end", "") and (PROBE in state["vehicles"] or PROBE in state["pending"]),
                "unfinished trip has no physical/pending evidence")
        require(actual_depart == -1 or captured["probe_trace"], "no physical samples of active censored probe")
        return {"status": "censored", "reason": "tracked_at_horizon"}
    require(doc["vaporized"] == "" and doc["rerouteNo"] == "0", "probe was removed or rerouted")
    departure_events, arrival_events = events["departed"][PROBE], events["arrived"][PROBE]
    require(len(departure_events) == len(arrival_events) == 1, "missing exact probe departure or arrival event")
    t0 = Decimal(spec["decision_s"])
    step = Decimal(opts["clock_tolerance_s"])
    differences = [actual_arrival - actual_depart - duration, actual_depart - insertion - t0,
                   actual_arrival - t0 - duration - insertion, departure_events[0] - actual_depart, arrival_events[0] - actual_arrival]
    require(t0 <= actual_depart <= actual_arrival <= spec["horizon_s"] and duration >= 0 and insertion >= 0,
            "impossible probe clocks")
    require(all(abs(value) <= step for value in differences), "motion/request/event clocks disagree")
    observed = xml_ids(directory / "vehroute.xml", "vehicle")[PROBE]
    require(len(observed.findall("route")) == 1 and observed.find("routeDistribution") is None, "probe route missing or replaced")
    route = observed.find("route")
    edge_sequence = route.attrib["edges"].split()
    external = [edge for edge in edge_sequence if edge[0] != ":"]
    require(external == vehicle["edges"], "realized vehicle route differs from plan")
    exit_times = [scalar(token) for token in route.attrib["exitTimes"].split()]
    require(len(edge_sequence) == len(exit_times) and sorted(exit_times) == exit_times and exit_times[0] >= actual_depart,
            "wrong number or order of observed physical exits")
    require(abs(exit_times[-1] - actual_arrival) <= step, "vehroute exit clock differs from tripinfo")

    observations = captured["probe_trace"]
    require(observations and observations[0]["t"] == departure_events[0], "missing beginning of probe trace")
    observed_edges = iter(edge_sequence)
    previous = None
    for sample in observations:
        current = sample["edge"]
        if previous != current:
            require(any(item == current for item in observed_edges), "lane trace order differs from realized route")
        previous = current
    require(all(right["t"] - left["t"] == 1 for left, right in pairwise(observations)), "gap in lane trace")
    require(arrival_events[0] - observations[-1]["t"] <= 1, "missing end of probe trace")
    source_lanes = lanes(Path(spec["net"]))
    for field, edge, expected in (
        ("depart", external[0], Decimal(str(vehicle["depart_pos_m"]))),
        ("arrival", external[-1], source_lanes[doc["arrivalLane"]][0] if vehicle["arrival_pos"] == "end"
         else Decimal(str(vehicle["arrival_pos"]))),
    ):
        location = doc[field + "Lane"].rsplit("_", 1)[0]
        require(edge == location, f"wrong {field} edge")
        require(abs(scalar(doc[field + "Pos"]) - expected) <= Decimal(str(opts["endpoint_tolerance_m"])),
                f"wrong {field} position")
    require(scalar(doc["routeLength"]) >= 0, "negative route length")
    return {
        "status": "valid", "depart_s": float(actual_depart), "arrival_s": float(actual_arrival),
        "duration_s": float(duration), "insertion_delay_s": float(insertion),
        "request_to_arrival_s": float(actual_arrival - t0), "external_edges": external,
        "observed_exit_times_s": list(map(float, exit_times)),
        "depart_lane": doc["departLane"], "depart_position_m": float(doc["departPos"]),
        "arrival_lane": doc["arrivalLane"], "arrival_position_m": float(doc["arrivalPos"]),
    }


def process_record(spec, protocol, opts):
    directory = Path(spec["directory"])
    manifest = read(directory / "manifest.json")
    identity = manifest["identity"]
    seed = spec["behavior_seed"]
    require(manifest["error"] is None and manifest["returncode"] == 0, "nonzero or failed SUMO execution")
    require(manifest["argv"].count("--seed") == 1 and manifest["argv"][manifest["argv"].index("--seed") + 1] == str(seed),
            "seed absent from actual argv")
    config = ET.parse(directory / "run.sumocfg")
    require(config.find("random_number/seed").attrib["value"] == str(seed), "seed absent from SUMO config")
    # SUMO embeds its effective configuration in raw output as provenance.
    xml_header = (directory / "tripinfo.xml").read_text(encoding="utf-8").split("-->", 1)[0]
    require(f'<seed value="{seed}"/>' in xml_header and "sumo 1.28.0" in xml_header, "SUMO output header seed/version mismatch")
    require(manifest["effective_seed"] == seed and manifest["traci_protocol"] == 22
            and manifest["sumo_version"] == opts["sumo_version"] and identity["protocol_hash"] == protocol,
            "effective simulator provenance disagrees with plan")
    require(identity["network_sha256"] == digest(Path(spec["net"])) and identity["demand_sha256"] == digest(Path(spec["demand"]))
            and identity["state_sha256"] == (digest(Path(spec["restore"])) if spec["restore"] else None),
            "network/demand/state bytes disagree with run identity")
    require(digest(Path(manifest["argv"][0])) == identity["binary_sha256"], "actual executable hash mismatch")
    require(identity["demand_seed"] == spec["demand_seed"] and identity["behavior_seed"] == seed,
            "manifest seed mismatch")
    require(identity["environment"] == spec["environment"] and identity["decision_s"] == spec["decision_s"]
            and identity["horizon_s"] == spec["horizon_s"] and identity["restriction"] == spec["restriction"], "run context mismatch")
    require(digest(directory / "run.sumocfg") == identity["configuration_sha256"]
            and digest(directory / "additional.xml") == identity["additional_sha256"], "configuration identity mismatch")
    expected = {"run.sumocfg", "additional.xml", "tripinfo.xml", "vehroute.xml", "edge_data.xml",
                "events.jsonl", "samples.json", "stdout.log", "stderr.log"}
    if spec["save"]:
        expected.add("state.xml.gz")
        with gzip.open(directory / "state.xml.gz", "rb") as stream:
            snapshot = ET.parse(stream).getroot()
        require(snapshot.find("rngState") is not None and scalar(snapshot.get("time")) == spec["decision_s"],
                "saved state has no RNG payload or wrong time")
        require(config.find("state/save-state.precision").get("value") == str(opts["state_precision"]),
                "state precision differs from the frozen configuration")
    require(set(manifest["outputs"]) == expected, "raw output set mismatch")
    for name, sha in manifest["outputs"].items():
        require(digest(directory / name) == sha, f"checksum mismatch for {name}")
    require(canonical_hash(identity) == manifest["execution_id"], "execution hash mismatch")
    if spec["probe"]:
        physical = spec["probe"]
        require(identity["route"] == dict(physical, path_hash=canonical_hash(physical["edges"])), "physical route identity mismatch")
    else:
        require(identity["route"] is None, "control manifest unexpectedly defines a probe")
    captured = read(directory / "samples.json")
    start = spec["decision_s"] if spec["restore"] else 0
    require(captured["start_s"] == start and captured["end_s"] == spec["horizon_s"], "observed clock range mismatch")
    events, inverted = clocks(directory, start, spec["horizon_s"], opts["step_s"])
    require(spec["probe"] or all(PROBE not in inverted[field] for field in FIELDS), "unexpected probe traffic in a control")
    require(PROBE not in captured["states"][str(spec["decision_s"])]["vehicles"], "probe was present before injection")
    result = probe_record(directory, spec, captured, inverted, opts) if spec["probe"] else None
    return manifest, captured, events, inverted, result


def aggregates(directory, begin, end):
    records = {}
    for interval in ET.parse(directory / "edge_data.xml").getroot().findall("interval"):
        left, right = scalar(interval.get("begin")), scalar(interval.get("end"))
        if begin <= left < right <= end:
            require((left, right) not in records, f"repeated edge measure interval {(left, right)}")
            records[left, right] = {edge.get("id"): edge.attrib for edge in interval}
    return records


def independent_traversals(directory, event_index, t0, window):
    observed = []
    for vid, car in xml_ids(directory / "vehroute.xml", "vehicle").items():
        children = car.findall("route")
        if vid not in event_index["departed"] or vid == PROBE or len(children) != 1 or car.find("routeDistribution") is not None:
            continue
        edge_ids = children[0].get("edges", "").split()
        exits = [scalar(text) for text in children[0].get("exitTimes", "").split()]
        depart = scalar(car.get("depart", "-1"))
        if len(exits) > len(edge_ids) or depart < 0 or abs(depart - event_index["departed"][vid][0]) > 1:
            continue
        prefix = [value for value in exits if value >= 0]
        if prefix != sorted(prefix) or exits != prefix + [Decimal(-1)] * (len(exits) - len(prefix)) or any(v > t0 for v in prefix):
            continue
        outer = [i for i, edge in enumerate(edge_ids) if not edge.startswith(":")]
        interrupted = event_index["teleport_start"].get(vid, []) + event_index["teleport_end"].get(vid, [])
        for i in outer[1:-1]:
            if i >= len(prefix):
                continue
            entry, exit_time = prefix[i - 1:i + 1]
            if t0 - window < exit_time <= t0 and depart <= entry < exit_time and all(t > exit_time + 1 for t in interrupted):
                observed.append({
                    "vehicle_id": vid, "edge_id": edge_ids[i], "entry_s": float(entry),
                    "exit_s": float(exit_time), "duration_s": float(exit_time - entry),
                })
    return sorted(observed, key=lambda obs: (obs["exit_s"], obs["vehicle_id"], obs["edge_id"], obs["entry_s"]))


def verify_demand(plan, specs):
    source_root = Path(__file__).resolve().parents[1] / "datasets" / "casablanca_sumo" / "extracted" / "Casablanca-SUMO-v2.2" / "routes"
    metadata = plan["metadata"]["demand_files"]
    durable = {}
    opts = plan["config"]["integration"]
    for draw in (1, 2):
        for scenario, source_name in (("normal", "normal"), ("rush", "rush_hour")):
            path = Path(specs[f"draw{draw}_{scenario}_control"]["demand"])
            reference = source_root / f"{source_name}.rou.xml"
            declared = metadata[path.name]
            require(digest(reference) == declared["source_sha256"] and digest(path) == declared["sha256"],
                    "demand hash differs from frozen source or generated plan")
            source, target = (xml_ids(item, "vehicle") for item in (reference, path))
            require(source.keys() == target.keys() and len(target) == declared["vehicles"] and PROBE not in target,
                    "demand generation dropped, duplicated or pre-added a vehicle")
            jitter = random.Random(declared["demand_seed"])
            width = opts["departure_jitter_s"]
            changed = 0
            for vid, original in sorted(source.items(), key=lambda pair: (scalar(pair[1].attrib["depart"]), pair[0])):
                planned = target[vid]
                require(original.find("route").attrib == planned.find("route").attrib, "jitter changed an OD route")
                start = scalar(original.attrib["depart"])
                expected = min(Decimal(3599), max(Decimal(0), start + jitter.randint(-width, width)))
                require(scalar(planned.attrib["depart"]) == expected, "jitter mismatch")
                changed += expected != start
            sorted_keys = [(scalar(row.attrib["depart"]), vid) for vid, row in target.items()]
            require(sorted_keys == sorted(sorted_keys) and changed == declared["n_changed"], "invalid demand chronology")
            durable[path.name] = {"vehicles": len(target), "departure_times_changed": changed}
    require(len({r["sha256"] for r in metadata.values()}) == 4, "repeated synthetic demand draw")
    return durable


def verify(plan, compact):
    specs, opts = plan["runs"], plan["config"]["integration"]
    production = read(compact / "integration_audit.json")
    records, discrepancies = {}, []
    for name, spec in specs.items():
        try:
            records[name] = process_record(spec, plan["protocol_sha256"], opts)
        except (ValueError, KeyError, OSError, ET.ParseError) as error:
            discrepancies.append({"run": name, "error": str(error)})
    if discrepancies:
        return {"status": "BLOCKED", "discrepancies": discrepancies, "checked_processes": len(records)}

    demand_checks = verify_demand(plan, specs)
    require(set(records) == set(production["run_manifest_sha256"]), "production/raw process membership mismatch")
    core_outcomes = Counter()
    for name, (manifest, _, _, _, outcome) in records.items():
        require(digest(Path(specs[name]["directory"]) / "manifest.json") == production["run_manifest_sha256"][name],
                f"manifest hash differs for {name}")
        if outcome is None:
            continue
        reported = production["probe_outcomes"][name]
        require(outcome["status"] == reported["status"], f"probe QC classification differs for {name}")
        if outcome["status"] == "valid":
            for key in ("duration_s", "insertion_delay_s", "request_to_arrival_s", "arrival_s", "depart_s"):
                require(reported[key] == outcome[key], f"{name} differs for {key}")
            require(reported["verified_external_edges"] == outcome["external_edges"], f"reported route differs for {name}")
        else:
            require(outcome["reason"] == reported["reason"], f"probe QC reason differs for {name}")
        if name in production["core_runs"]:
            core_outcomes[outcome["status"]] += 1

    raw_role_plan = plan["metadata"]["roles"]
    physical_runs = {role["run"] for role in raw_role_plan}
    require(len(raw_role_plan) == 24 and len(physical_runs) == 12 and physical_runs == set(production["core_runs"]),
            "unexpected real panel size or repeated execution accounting")
    role_ids = set()
    for row in production["roles"]:
        pair_id = (row["case_id"], row["policy"], row["role"])
        require(pair_id not in role_ids, "duplicate role")
        role_ids.add(pair_id)
        require(row["execution_id"] == records[row["run"]][0]["execution_id"], "role is joined to wrong execution")
        require(specs[row["run"]]["probe"]["edges"][-1] == opts["site_edges"][row["site_id"]], "wrong site in role")
    for case in production["cases"]:
        for policy in {r["policy"] for r in raw_role_plan if r["case_id"] == case}:
            pair = [r["site_id"] for r in raw_role_plan if r["case_id"] == case and r["policy"] == policy]
            require(len(pair) == len(set(pair)) == 2, "incomplete or repeated k=2 sites")

    cutoff_rows = {}
    background_checks = {}
    for case in production["cases"]:
        cutoff_name = f"{case}_cutoff"
        start = specs[cutoff_name]["decision_s"]
        measured = Path(specs[cutoff_name]["directory"])
        base_aggregates = aggregates(measured, start - opts["observation_window_s"], start)
        base = records[cutoff_name]
        base_state = base[1]["states"][str(start)]
        candidates = {role["run"] for role in raw_role_plan if role["case_id"] == case}
        control_names = [f"{case}_control", *sorted(candidates)]
        for name in control_names:
            record = records[name]
            require(record[1]["states"][str(start)] == base_state, f"{name}: unequal observable decision state")
            require([event for event in record[2] if event["t"] <= start] == base[2], f"{name}: unequal pre-decision events")
            require(aggregates(Path(specs[name]["directory"]), start - opts["observation_window_s"], start) == base_aggregates,
                    f"{name}: unequal causal aggregate records")
        control = records[control_names[0]]
        base_arrivals = {vid for vid, clock in control[3]["arrived"].items() if clock[0] > start}
        baseline_departures = {vid for vid, clock in control[3]["departed"].items() if clock[0] > start}
        demand_records = xml_ids(Path(specs[control_names[0]]["demand"]), "vehicle")
        for name in sorted(candidates):
            alternative = records[name]
            arrivals = {vid for vid, clock in alternative[3]["arrived"].items() if clock[0] > start and vid != PROBE}
            departures = {vid for vid, clock in alternative[3]["departed"].items() if clock[0] > start and vid != PROBE}
            affected = (base_arrivals ^ arrivals)
            simulated_route = set(specs[name]["probe"]["edges"])
            no_overlap = sum(
                not simulated_route.intersection(demand_records[vid].find("route").get("edges").split())
                for vid in affected
            )
            first_event = next(
                (a["t"] for a, b in zip(control[2], alternative[2], strict=True) if a["t"] > start
                 and any(set(a[field]) != set(b[field]) - {PROBE} for field in FIELDS)),
                None,
            )
            summary = production["cases"][case]["probes"][name]
            require(summary["arrival_change"] == len(arrivals) - len(base_arrivals) and
                    summary["departure_change"] == len(departures) - len(baseline_departures),
                    f"{name}: post-decision counts disagree")
            teleport_counts = [
                len((events["teleport_start"].keys() | events["teleport_end"].keys()) - {PROBE})
                for events in (control[3], alternative[3])
            ]
            background_checks[name] = {
                "first_background_event_difference_s": first_event, "only_control_arrivals": len(base_arrivals - arrivals),
                "only_probe_branch_arrivals": len(arrivals - base_arrivals),
                "changed_arrival_ids_without_shared_route_edge": no_overlap,
                "control_background_teleported_vehicles": teleport_counts[0],
                "probe_branch_background_teleported_vehicles": teleport_counts[1],
            }
        causal = independent_traversals(measured, base[3], start, opts["observation_window_s"])
        require(len(causal) and canonical_hash(causal) == production["cases"][case]["cutoff_completed_window_hash"],
                f"{case}: independently eligible traversal rows differ")
        cutoff_rows[case] = len(causal)

    require(records["fixture_teleport"][4]["teleport_start"] and records["fixture_teleport"][4]["teleport_end"],
            "teleport negative fixture lacks exact start and end events")
    warning = (Path(specs["fixture_teleport"]["directory"]) / "stderr.log").read_text(encoding="utf-8")
    require(f"Teleporting vehicle '{PROBE}'" in warning, "negative fixture lacks a simulator teleport warning")
    require(records["fixture_censored"][4]["status"] == "censored", "censoring was not reproduced")
    fixture, repeat, different = (records[name] for name in ("fixture_probe", "fixture_repeat", "fixture_other_seed"))
    require(fixture[4] == repeat[4] and fixture[2] == repeat[2], "same-seed fixture replay differs")
    require(fixture[0]["identity"]["demand_sha256"] == different[0]["identity"]["demand_sha256"]
            and fixture[1]["dense_vehicle_trace"] != different[1]["dense_vehicle_trace"],
            "independent seed fixture failed to vary traffic on fixed demand")
    fixture_measurements = production["fixture"]["measurements"]
    raw_clocks = [fixture[4]["depart_s"], *fixture[4]["observed_exit_times_s"]]
    computed_legs = [end - start for start, end in pairwise(raw_clocks)]
    require(computed_legs == fixture_measurements["probe_leg_durations_s"]
            and sum(computed_legs) == fixture[4]["duration_s"], "fixture route-leg clocks disagree with physical exits")
    fixture_cutoff = records["fixture_cutoff"]
    t0 = opts["fixture_decision_s"]
    physical = independent_traversals(
        Path(specs["fixture_cutoff"]["directory"]), fixture_cutoff[3], t0, opts["observation_window_s"])
    require([row for row in physical if row["edge_id"] == "middle"] == fixture_measurements["middle_physical_observations"]
            and physical, "instrumented full-link observations differ")
    fixture_full = Path(specs["fixture_control"]["directory"])
    stopped_intervals = aggregates(Path(specs["fixture_cutoff"]["directory"]), 0, t0)
    require(aggregates(fixture_full, 0, t0) == stopped_intervals
            and aggregates(fixture_full, t0, opts["fixture_horizon_s"]), "toy cutoff/leakage controls disagree")
    mid = [rows["middle"] for rows in stopped_intervals.values() if "middle" in rows]
    weights = [scalar(row["sampledSeconds"]) for row in mid]
    weighted_speed = sum(w * scalar(row["speed"]) for w, row in zip(weights, mid, strict=True)) / sum(weights)
    length = lanes(Path(specs["fixture_control"]["net"]))["middle_0"][0]
    require(abs(float(length / weighted_speed) - fixture_measurements["middle_aggregate"]["travel_time_s"]) < 1e-6,
            "speed-derived fixture cost differs from independently weighted raw values")

    for env in opts["environments"]:
        actual = records[f"draw1_{env}_site1"]
        reproduced = records[f"draw1_{env}_repeat"]
        require(actual[4] == reproduced[4] and actual[2] == reproduced[2], f"{env}: repeated real branch disagrees")

    restore_event_diffs = {}
    pairs = [("fixture_control", "fixture_restore"), ("full_control", "full_restore")]
    pairs.extend((f"draw1_{env}_control", f"draw1_{env}_restored_control") for env in opts["environments"])
    for original, restore in pairs:
        restored = records[restore][2]
        filtered = [frame for frame in records[original][2] if restored[0]["t"] <= frame["t"] <= restored[-1]["t"]]
        restore_event_diffs[restore] = sum(a != b for a, b in zip(filtered, restored, strict=True))

    for draw in (1, 2):
        names = [f"draw{draw}_rush_control", f"draw{draw}_rush_restricted_control"]
        a, b = [records[name] for name in names]
        require(a[0]["identity"]["demand_sha256"] == b[0]["identity"]["demand_sha256"]
                and a[0]["effective_seed"] == b[0]["effective_seed"], "paired manipulation confounds seeds or demand")
        intervention = b[1]["interventions"]
        t0, t1 = opts["perturbation"]["start_s"], opts["perturbation"]["end_s"]
        require([point["t"] for point in intervention] == [t0, t1], "intervention clock mismatch")
        for lane, speed in intervention[0]["lanes"].items():
            original = lanes(Path(specs[names[1]]["net"]))[lane][1]
            require(abs(Decimal(str(speed)) - original * Decimal(str(opts["perturbation"]["speed_multiplier"]))) < Decimal("0.000001"),
                    "restricted speed differs from source-network limit and multiplier")

    params = plan["config"]["vehicle"]
    candidate_site_checks = {}
    network_lanes = lanes(Path(specs[min(physical_runs)]["net"]))
    for site_id, row in plan["metadata"]["sites"].items():
        length = sum(network_lanes[f"{edge}_0"][0] for edge in row["edges"])
        energy = length * Decimal(str(params["alpha_kwh_per_km"])) / Decimal(1000)
        threshold = Decimal(str(params["reserve_soc"])) + energy / Decimal(str(params["usable_capacity_kwh"]))
        observed = production["site_energy"][site_id]
        require(math.isclose(float(length), observed["planned_external_distance_m"], abs_tol=1e-6)
                and math.isclose(float(threshold), observed["soc_min"], abs_tol=1e-10), "independent modeled SOC or geometry mismatch")
        candidate_site_checks[site_id] = {"external_length_m": float(length), "candidate_soc": float(threshold)}
    example = records[min(physical_runs)][4]
    return {
        "status": "PASS_INTEGRITY", "discrepancies": [], "checked_processes": len(records),
        "checked_real_probes": len(physical_runs), "role_assignments": len(raw_role_plan),
        "core_outcome_counts": dict(core_outcomes), "real_case_eligible_traversals": cutoff_rows,
        "restore_event_differences": restore_event_diffs, "modeled_site_results": candidate_site_checks, "demand": demand_checks,
        "background_divergence": background_checks,
        "fixture_probe": fixture[4], "fixture_other_seed": different[4],
        "fixture_teleport": records["fixture_teleport"][4], "example_real_probe": example,
    }


def main():
    plan_path, compact = map(Path, sys.argv[1:])
    try:
        result = verify(read(plan_path), compact)
    except (KeyError, ValueError, OSError, ET.ParseError) as error:
        result = {"status": "BLOCKED", "discrepancies": [{"error": str(error)}]}
    report_path = compact / "independent_raw_audit.json"
    report_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(result["status"])
    return int(result["status"] != "PASS_INTEGRITY")


if __name__ == "__main__":
    raise SystemExit(main())
