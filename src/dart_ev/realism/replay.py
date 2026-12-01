"""Bounded matched control/probe jobs using the audited SUMO replay engine."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
from itertools import pairwise
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.schema import checksum, digest, read, write
from dart_ev.incremental.sumo_observations import output_file
from dart_ev.incremental.sumo_replay import execute
from dart_ev.incremental.sumo_support import PROBE
from dart_ev.incremental.sumo_trace import read_trace


def control_specs(root, raw, geometry, design, split):
    jobs = []
    issues = design["issue_s"]
    for i, seed in enumerate(design[split + "_seeds"]):
        condition = "rush_hour" if i % 2 else "normal"
        ident = f"{split}-{i+1:02}"
        source = root / geometry["demands"][condition]
        if checksum(source) != geometry["demand_sha256"][condition]:
            raise ValueError("original demand mismatch")
        destination = raw / "demand" / (ident + ".rou.xml")
        demand = _demand(source, destination, seed, design["demand_jitter_s"])
        for arm in (("R", "U1" if (i // 2) % 2 == 0 else "U2") if split == "test" else ("R",)):
            event = [] if arm == "R" else [geometry["study"]["corridors"][arm]]
            monitors = sorted({edge for row in geometry["study"]["routes"] if row["kind"] == "fast"
                               for edge in row["edges"]})
            jobs.append({"draw": ident, "index": i, "split": split, "condition": condition, "arm": arm,
                         "spec": {"network": str(root / geometry["network"]), "demand": str(destination),
                                  "network_sha256": geometry["network_sha256"], "demand_sha256": demand["sha256"],
                                  "seed": seed+1, "end": 3480 if split == "fit" else max(issues),
                                  "state_at": issues, "event": event, "measure_edges": monitors}})
    return jobs


def _event_rows(folder, result):
    with gzip.open(output_file(folder, result, "events.json.gz"), "rt", encoding="utf-8") as source:
        return json.load(source)


def _endpoints(raw, folder, result):
    path = output_file(folder, result, "vehroute.xml.gz")
    events = _event_rows(folder, result)
    teleports = {i for key in ("teleport_start", "teleport_end") for _, i in events[key]}
    bounds = result["physical"]["end_s"]
    movements, profiles = [], []
    issues = result["spec"]["state_at"]
    for name in issues:
        dep = sum(t <= name for t, _ in events["depart"])
        arr = sum(t <= name for t, _ in events["arrive"])
        profiles.append({"at_s": name, "departed": dep, "arrived": arr, "remaining_or_removed": dep - arr,
                         "teleported": sum(t <= name for t, _ in events["teleport_start"])})
    with gzip.open(path, "rb") as input_stream:
        for _, element in ET.iterparse(input_stream, events=("end",)):
            if element.tag != "vehicle":
                continue
            route = element.find("route")
            if route is not None and element.get("id") not in teleports:
                edges = route.get("edges", "").split()
                exits = [float(v) for v in route.get("exitTimes", "").split()]
                if len(edges) == len(exits):
                    ext = [i for i, name in enumerate(edges) if not name.startswith(":")]
                    # Require a completed external+connector movement and a nonpartial source edge.
                    for left, right in pairwise(ext[1:]):
                        start, middle, end = exits[left-1], exits[left], exits[right-1]
                        source, target = edges[left], edges[right]
                        if target in raw.get(source, {}) and 0 <= start < middle <= end <= bounds:
                            movements.append([source, target, int(start), int(middle), int(end)])
            element.clear()
    summary = {"departed": len(events["depart"]), "arrived": len(events["arrive"]),
               "teleported_vehicles": len(teleports), "profiles": profiles, "movement_samples": len(movements)}
    return movements, summary


def _run_control(raw, replay, topology, job):
    case = f"{job['draw']}-{job['arm']}"
    folder = raw / "control" / case
    manifest = execute(folder, replay, job["spec"])
    receipt = folder / "movements.json"
    if not receipt.is_file():
        movements, flow = _endpoints(topology["turns"], folder, manifest)
        write(receipt, {"movements": movements, "flow": flow, "execution_identity": manifest["identity"]})
    result = read(receipt)
    if result["execution_identity"] != manifest["identity"]:
        raise ValueError("control measurement and execution mismatch")
    return case, result | {"snapshot": manifest["physical"], "manifest_sha256": checksum(folder / "manifest.json")}


def run_controls(raw, replay, topology, jobs, workers):
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = pool.map(lambda job: _run_control(raw, replay, topology, job), jobs)
        return dict(results)


def case_plan(topology, design, jobs, split):
    routes = {(row["origin"], row["station_edge"], row["kind"]): row for row in topology["routes"]}
    origins = topology["origins"]
    stations = [row["edge"] for row in topology["stations"]]
    counts = {"fit": design["fit_probes_per_draw"], "tune": design["tune_probes_per_draw"],
              "test": design["fixed_probes_per_arm"]}
    plans = []
    for job in jobs:
        i = job["index"]
        for j in range(counts[split]):
            origin = origins[(i*3 + j*2 + j//3) % len(origins)]
            station = stations[(i+j) % len(stations)]
            kind = ("fast", "distance", "alternative")[(i//2+j) % 3]
            route = routes[origin, station, kind]
            # Comparable geometry, SOC and clocks for recurring and disrupted replays.
            issue = design["issue_s"][(i+j) % 2]
            soc = (.060, .065, .073, .085, .105, .160)[(j+i//2) % 6] if split != "fit" else .60
            time_budget = (600, 1200, 1800)[(i + j//2) % 3]
            plans.append({"id": f"{job['draw']}-{job['arm']}-{j:02}", "draw": job["draw"], "arm": job["arm"],
                          "condition": job["condition"], "route": route, "issue_s": issue,
                          "deadline_s": issue + time_budget, "budget_s": time_budget,
                          "initial_soc": soc, "scope": "fixed", "slot": j})
    return plans


def _run_probe(raw, replay, plans_sha, controls, jobs, follow_up, case):
    key = case["draw"], case["arm"]
    if status := case.get("predeclared_status"):
        return case | {"status": status}
    if case.get("no_witness"):
        return case | {"status": "no_witness"}
    job = jobs[key]
    issue = str(case["issue_s"])
    route = case["route"]
    spec = {k: v for k, v in job["spec"].items() if k != "measure_edges"} | {
        "specification_sha256": plans_sha, "edges": route["edges"], "state_at": [case["issue_s"]],
        "request": case["issue_s"], "end": case["deadline_s"] + follow_up, "soc": case["initial_soc"],
        "arrival_pos": str(route["arrival_pos_m"]), "expected_arrival_m": route["arrival_pos_m"],
    }
    folder = raw / "probe" / case["id"]
    for attempt in range(2):
        try:
            manifest = execute(folder, replay, spec)
            break
        except (OSError, RuntimeError, ValueError) as error:
            if attempt == 1:
                return case | {"status": "technical_failure", "reason": str(error)}
    physical = manifest["physical"]
    control = controls["-".join(key)]["snapshot"]
    matched = all(physical[k].get(issue) == control[k].get(issue) for k in ("state_hashes", "prefix_hashes"))
    outcome = case | {"status": physical["status"] if matched else "prefix_mismatch", "prefix_matched": matched,
                      "physical": physical, "manifest_sha256": checksum(folder / "manifest.json"),
                      "execution_identity": manifest["identity"]}
    if outcome["status"] == "valid":
        ticks = read_trace(output_file(folder, manifest, "battery.xml.gz"))
        outcome["ticks"] = [[t.time, t.lane, t.pos, t.speed, t.accel, t.signed_wh, t.capacity_wh]
                            for t in ticks]
        outcome["summary"] = {
            "stopped_seconds": sum(t.speed < .1 for t in ticks),
            "internal_seconds": sum(t.lane.startswith(":") for t in ticks),
            "arrival_s": physical["arrival_s"], "wait_s": physical["wait_s"],
            "time_feasible": physical["arrival_s"] <= case["deadline_s"],
            "reserve_feasible": physical["minimum_wh"] >= 1340,
        }
    return outcome


def run_probes(raw, replay, plans, jobs, controls, design):
    sha = digest(plans)
    requests = raw / "probe_plan.json"
    if requests.exists() and digest(read(requests)) != sha:
        raise ValueError("attempt to replace sealed probe plan")
    if not requests.exists():
        write(requests, plans)
    job_table = {(row["draw"], row["arm"]): row for row in jobs}
    with ThreadPoolExecutor(max_workers=design["worker_count"]) as pool:
        outcomes = list(pool.map(lambda case: _run_probe(raw, replay, sha, controls, job_table,
                                                         design["followup_s"], case), plans))
    write(raw / "outcomes.json", outcomes)
    return outcomes


def load_run(root, output, design):
    import yaml

    geometry = read(root / "datasets/casablanca_sumo/geometry.json")
    current = read(output / "raw/network.json")
    if checksum(root / geometry["network"]) != geometry["network_sha256"] or (
        current["network_sha256"] != geometry["network_sha256"]
    ):
        raise ValueError("pinned network checksum changed")
    geometry["study"] = current
    baseline = yaml.safe_load((root / "configs/experiment.yaml").read_text(encoding="utf-8"))
    replay = {key: baseline[key] for key in ("vehicle", "physics", "binary_version")} | {
        "experiment": {"max_run_seconds": design["max_replay_seconds"]}
    }
    return geometry, replay


def development(root, design):
    root = Path(root).resolve()
    output = root / "results/corrected"
    settings = design["generation"]
    geometry, replay = load_run(root, output, settings)
    for subset in ("fit", "tune"):
        raw = output / "raw" / subset
        jobs = control_specs(root, raw, geometry, settings, subset)
        controls = run_controls(raw, replay, geometry["study"], jobs, settings["worker_count"])
        plans = case_plan(geometry["study"], settings, jobs, subset)
        cases = run_probes(raw, replay, plans, jobs, controls, settings)
        print(subset, dict(Counter(case["status"] for case in cases)), flush=True)
