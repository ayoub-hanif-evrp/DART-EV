#!/usr/bin/env python3
"""Audit every P4 run from archive-bound simulator XML and event records."""

from __future__ import annotations

import argparse
import csv
import json
import random
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from statistics import mean

from stage5_1_p5_archive import require, save, sha_file
from stage5_1_verify_raw import (
    FIELDS,
    PROBE,
    canonical_hash,
    clocks,
    probe_record,
    xml_ids,
)

REVIEWED = "6de4976bb97e1a54d14430219bc7c203a6005db5"
LOCK_COMMIT = "e32a76c3ea06d92eaa6e1594abbe2d06ea8e8885"
WORK = {}


def load(path):
    return json.loads(path.read_bytes())


def keyed(items, field):
    result = {row[field]: row for row in items}
    require(len(result) == len(items), f"repeated {field}")
    return result


def bind_file(path, key, index):
    expected = index[key]
    require(path.stat().st_size == expected["bytes"] and sha_file(path) == expected["sha256"], f"archive bytes differ: {key}")
    return path


def git_text(root, ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=root).decode().replace("\r\n", "\n")


def immutable_inputs(root, raw, compact, index):
    lock_path = bind_file(compact / "lock.json", "compact/lock.json", index)
    lock = load(lock_path)
    require(lock == json.loads(git_text(root, REVIEWED, "results/stage5_1/p4/lock.json"))
            == json.loads(git_text(root, LOCK_COMMIT, "results/stage5_1/p4/lock.json")), "committed lock differs")
    require(canonical_hash({k: v for k, v in lock.items() if k != "lock_id"}) == lock["lock_id"], "lock fingerprint differs")
    require(not subprocess.check_output(["git", "diff", "--name-only", LOCK_COMMIT, "HEAD", "--", *lock["file_sha256"]], cwd=root),
            "frozen code or input changed through the campaign")
    for name, expected in lock["file_sha256"].items():
        current = (root / name).read_text(encoding="utf-8")
        require(current == git_text(root, LOCK_COMMIT, name) and sha256(current.encode()).hexdigest() == expected,
                f"frozen file mismatch: {name}")
    plan = load(bind_file(raw / "plan.json", "plan.json", index))
    require({k: v for k, v in plan.items() if k not in ("draws", "protocol_sha256")} == lock["plan"]
            and plan["protocol_sha256"] == lock["lock_id"], "runtime plan differs from lock")
    source, net = (root / plan[key] for key in ("source_demand", "network_repository_path"))
    require(sha_file(source) == plan["pinned_source_demand_sha256"] and sha_file(net) == plan["network_sha256"],
            "pinned road or demand source differs")
    issue = load(bind_file(raw / "predictions_issued.json", "predictions_issued.json", index))
    require(issue["sha256"] == index["predictions.json"]["sha256"] and issue["lock_id"] == lock["lock_id"], "issued prediction bytes differ")
    started = load(bind_file(raw / "attempt_utc.json", "attempt_utc.json", index))
    date = subprocess.check_output(["git", "show", "-s", "--format=%cI", LOCK_COMMIT], cwd=root, text=True).strip()
    require(started["lock_id"] == lock["lock_id"] and datetime.fromisoformat(date) < datetime.fromisoformat(started["started"])
            < datetime.fromisoformat(issue["issued_utc"]), "lock, launch and issuance chronology differs")
    original = list(xml_ids(source, "vehicle").values())
    original.sort(key=lambda node: (float(node.get("depart")), node.get("id")))
    demand_audit = {}
    all_seeds = [entry[k] for entry in plan["staged_draws"] for k in ("demand_seed", "behavior_seed")]
    require(len(all_seeds) == len(set(all_seeds)), "duplicate demand or behavior seed")
    for entry in plan["staged_draws"]:
        label = entry["id"]
        name = f"inputs/{label}.rou.xml"
        verified = bind_file(raw / name, name, index)
        stated = plan["draws"][label]
        require(index[name]["sha256"] == stated["sha256"] and stated["demand_seed"] == entry["demand_seed"], "wrong generated demand hash/seed")
        draw = random.Random(entry["demand_seed"])
        expected = {}
        shifted = 0
        for node in original:
            departure = float(node.get("depart"))
            seconds = min(3599, max(0, departure + draw.randint(-45, 45)))
            shifted += seconds != departure
            expected[node.get("id")] = (f"{seconds:.2f}", node.find("route").get("edges"))
        actual = {name: (node.get("depart"), node.find("route").get("edges")) for name, node in xml_ids(verified, "vehicle").items()}
        require(actual == expected and len(actual) == stated["vehicles"] and shifted == stated["n_changed"]
                and list(actual) == sorted(actual, key=lambda v: (float(actual[v][0]), v)), "generated demand mapping differs")
        demand_audit[label] = {"demand_seed": entry["demand_seed"], "behavior_seed": entry["behavior_seed"],
                               "sha256": stated["sha256"], "vehicles": len(actual), "shifted_departures": shifted}
    require(len({x["sha256"] for x in demand_audit.values()}) == len(demand_audit), "duplicate generated demand")
    return lock, plan, issue, demand_audit


def cutoff_records(path, cutoff, width):
    records = []
    for _, section in ET.iterparse(path, events=("end",)):
        if section.tag == "interval":
            left, right = (float(section.get(name)) for name in ("begin", "end"))
            if right > cutoff:
                break
            if cutoff-width <= left < right <= cutoff:
                records.append({**section.attrib, "edges": sorted((edge.attrib for edge in section), key=lambda row: row["id"])})
            section.clear()
    require(len(records) == width//60 and [int(float(row["end"])) for row in records] == list(range(cutoff-width+60, cutoff+1, 60)),
            "causal aggregate bins are incomplete")
    return canonical_hash(records)


def lane_check(samples, job, plan):
    start, end = plan["event_timing_s"]
    lanes = plan["event_lanes"]
    permissions = samples["lane_permission_snapshots"]
    require(samples["monitored_lane_ids"] == [row["lane"] for row in lanes] and all(x == permissions["0"] for x in permissions.values()),
            "lane order or permissions differ")
    vectors = {mode: [row[f"{mode}_mps"] for row in lanes] for mode in ("posted", "restricted")}
    trace = samples["lane_speed_trace"]
    require(len(trace) == job["horizon_s"], "lane speed trace does not cover every step")
    for clock, row in enumerate(trace, 1):
        vector = vectors["restricted" if job["arm"] == "U" and start < clock <= end else "posted"]
        require(row["t"] == clock and all(abs(a-b) < 1e-6 for a, b in zip(vector, row["speed_mps"], strict=True)), "wrong effective lane speed")
    expected = [] if job["arm"] == "R" else [start] + ([end] if job["horizon_s"] > end else [])
    require([x["t"] for x in samples["interventions"]] == expected, "intervention start or recovery event differs")


def exposure(directory, record, samples, corridor, t0):
    vehicle = next(row for _, row in ET.iterparse(directory / "vehroute.xml", events=("end",))
                   if row.tag == "vehicle" and row.get("id") == PROBE)
    edges = vehicle.find("route").get("edges").split()
    exits = record["observed_exit_times_s"]
    begins = [record["depart_s"], *exits[:-1]]
    internal = sum(exits[i]-begins[i] for i, edge in enumerate(edges) if edge.startswith(":"))
    positions = (i for i, edge in enumerate(edges) if not edge.startswith(":"))
    segments = []
    for inside, run in groupby(positions, lambda i: edges[i] in corridor):
        if not inside:
            continue
        block = list(run)
        start, end = begins[block[0]], exits[block[-1]]
        active = [edges[i] for i in block]
        trace = [x for x in samples.get("probe_exposure_steps", ()) if start < x["t"] <= end and x["edge"] in active]
        segments.append({"entry_s": start, "exit_s": end, "decision_to_entry_s": start-t0, "duration_s": end-start,
                         "edges": active, "queue_samples": len(trace),
                         "mean_halted_vehicle_count": mean(x["halted_vehicles"] for x in trace) if trace else None,
                         "mean_cotraffic_vehicle_count": mean(max(0, x["vehicles"]-1) for x in trace) if trace else None,
                         "mean_live_edge_speed_mps": mean(x["mean_speed_mps"] for x in trace) if trace else None})
    return internal, segments


def init_worker(raw, index, plan, lock, issue, ledger, old, net, binary):
    WORK.update(raw=raw, index=index, plan=plan, lock=lock, issue=issue, ledger=ledger, old=old, net=net, binary=binary,
                routes=keyed(plan["routes"], "key"))


def audit_run(job):
    key = job["run"]
    try:
        return verify_run(job)
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        return {"run": key, "status": "DISCREPANCY", "message": str(error)}


def verify_run(job):
    key = job["run"]
    state = WORK
    directory = state["raw"] / "runs" / key
    index, plan, lock = (state[k] for k in ("index", "plan", "lock"))
    raw_name = f"runs/{key}/"
    manifest = load(bind_file(directory / "manifest.json", raw_name+"manifest.json", index))
    ledger = state["ledger"][key]
    require(index[raw_name+"manifest.json"]["sha256"] == ledger["manifest_sha256"], "manifest checksum differs from original ledger")
    identity, args = manifest["identity"], manifest["argv"]
    seed, horizon = job["behavior_seed"], job["horizon_s"]
    t0, cutoff, width = (plan["config"][k] for k in ("decision_s", "cutoff_s", "observation_window_s"))
    time = min(t0, horizon)
    probe = state["routes"].get(job.get("route"))
    require(manifest["returncode"] == 0 and manifest["error"] is None and manifest["sumo_version"] == "1.28.0"
            and manifest["effective_seed"] == seed and manifest["traci_protocol"] == 22
            and args.count("--seed") == 1 and args[args.index("--seed")+1] == str(seed)
            and args[1:3] == ["-c", "run.sumocfg"], "effective simulator build, invocation or seed differs")
    require(identity["protocol_hash"] == lock["lock_id"] and identity["network_sha256"] == plan["network_sha256"]
            and identity["binary_sha256"] == state["binary"] and identity["state_sha256"] is None and not identity["save_state"]
            and identity["demand_sha256"] == index[job["demand"]]["sha256"] and identity["demand_seed"] == job["demand_seed"]
            and identity["behavior_seed"] == seed and identity["environment"] == "p4_"+job["arm"]
            and identity["horizon_s"] == horizon and identity["decision_s"] == time,
            "run identity disagrees with sealed design")
    require(canonical_hash(identity) == manifest["execution_id"] and identity["runner_sha256"] == lock["file_sha256"]["src/dart_ev/stage5_1/simulator.py"],
            "execution identity or frozen runner digest differs")
    shape = None if probe is None else {"edges": probe["edges"], "path_hash": canonical_hash(probe["edges"]),
                                        "profile": plan["vehicle"]["profile"], "arrival_pos": "end", "depart_pos_m": 0}
    require(identity["route"] == shape, "planned probe path hash, role or endpoint differs")
    expected = {entry.name for entry in directory.iterdir()} - {"manifest.json"}
    require(set(manifest["outputs"]) == expected, "simulator manifest file inventory differs")
    for file, digest in manifest["outputs"].items():
        require(index[raw_name+file]["sha256"] == digest, f"archive differs from process hash: {file}")
        bind_file(directory / file, raw_name+file, index)
    require(identity["configuration_sha256"] == manifest["outputs"]["run.sumocfg"] == manifest["configuration_sha256"]
            and identity["additional_sha256"] == manifest["outputs"]["additional.xml"], "config hashes differ")
    config = ET.parse(directory / "run.sumocfg")
    require(config.find("input/load-state") is None and config.find("random_number/seed").get("value") == str(seed)
            and int(config.find("time/end").get("value")) == horizon, "SUMO configuration differs")
    with (directory / "tripinfo.xml").open("rb") as stream:
        header = stream.read(8192).split(b"-->", 1)[0]
    require(b"sumo 1.28.0" in header and f'<seed value="{seed}"/>'.encode() in header, "effective SUMO raw header differs")
    after = datetime.fromisoformat(manifest["ended_utc"])
    before = datetime.fromisoformat(manifest["started_utc"])
    issued = datetime.fromisoformat(state["issue"]["issued_utc"])
    require(before <= after and (before >= issued if probe else after <= issued), "run violates forecast issuance chronology")
    samples = load(directory / "samples.json")
    frames, events = clocks(directory, 0, horizon, 1)
    require(samples["start_s"] == 0 and samples["end_s"] == horizon and PROBE not in samples["states"][str(time)]["vehicles"],
            "simulator time boundary or pre-injection probe state differs")
    lane_check(samples, job, plan)
    history = canonical_hash([samples["states"][str(time)], frames[:time], cutoff_records(directory / "edge_data.xml", cutoff, width)])
    early = plan["event_timing_s"][0]
    output = {"run": key, "draw": job["draw"], "arm": job["arm"], "route": job.get("route"), "horizon_s": horizon,
              "effective_seed": seed, "demand_sha256": identity["demand_sha256"], "execution_id": manifest["execution_id"],
              "manifest_sha256": ledger["manifest_sha256"], "output_files_verified": len(expected),
              "predecision_sha256": history, "pre_event_sha256": canonical_hash([samples["states"][str(early-1)], frames[:early]]),
              "probe_teleport_events": sum(len(events[case].get(PROBE, ())) for case in ("teleport_start", "teleport_end")),
              "status": "control", "comparison_differences": []}
    if probe is None:
        require(not samples["probe_trace"] and all(PROBE not in events[field] for field in FIELDS), "unexpected control probe")
        # Stopped and continuing controls share the same 1440 s view.
        output["cutoff_sha256"] = canonical_hash([samples["states"][str(cutoff)], frames[:cutoff], cutoff_records(directory / "edge_data.xml", cutoff, width)])
        return output
    require(ledger["predecision_sha256"] == history, "reconstructed core predecision fingerprint differs")
    spec = {"net": str(state["net"]), "probe": shape, "decision_s": t0, "horizon_s": horizon}
    result = probe_record(directory, spec, samples, events, {"clock_tolerance_s": 1, "endpoint_tolerance_m": 0.001})
    old = state["old"][key]
    output["status"] = result["status"]
    if result["status"] != old["outcome_status"]:
        output["comparison_differences"].append({"field": "outcome_status", "original": old["outcome_status"], "reconstructed": result["status"]})
    if result["status"] == "valid":
        probe_info = next(node for _, node in ET.iterparse(directory / "tripinfo.xml", events=("end",))
                          if node.tag == "tripinfo" and node.get("id") == PROBE)
        values = {name: result[name] for name in ("depart_s", "arrival_s", "duration_s", "request_to_arrival_s", "insertion_delay_s")}
        values["route_length_m"] = float(probe_info.get("routeLength"))
        values["internal_dwell_s"], values["corridor_segments"] = exposure(directory, result, samples, set(plan["event_edges"]), t0)
        reference = {**old["outcome"], "internal_dwell_s": old["observed_exposure"]["internal_dwell_s"],
                     "corridor_segments": old["observed_exposure"]["physical_corridor_segments"]}
        for field, value in values.items():
            if value != reference[field]:
                output["comparison_differences"].append({"field": field, "original": reference[field], "reconstructed": value})
        output.update(values)
        output["endpoints"] = {k: result[k] for k in ("depart_lane", "depart_position_m", "arrival_lane", "arrival_position_m")}
    return output


def audit(root, workers):
    raw = root / "results/stage5_1/raw/p4-confirmatory-v1"
    compact = root / "results/stage5_1/p4"
    out = root / "results/stage5_1/p5"
    full = load(compact / "full_archive_index.json")
    require(full == json.loads(git_text(root, REVIEWED, "results/stage5_1/p4/full_archive_index.json")), "public full-archive index differs")
    index = full["members"]
    lock, plan, issue, demands = immutable_inputs(root, raw, compact, index)
    ledger = {}
    for path in ("control_ledger.jsonl", "core_ledger.jsonl"):
        lines = bind_file(raw/path, path, index).read_text(encoding="utf-8").splitlines()
        ledger.update(keyed([json.loads(line) for line in lines], "key"))
    jobs = plan["planned_runs"] + plan["planned_core"]
    require(set(ledger) == set(keyed(jobs, "run")), "exact execution ledger key set differs")
    old = keyed(load(bind_file(raw/"physical_outcomes.json", "physical_outcomes.json", index)), "key")
    require(set(old) == {j["run"] for j in plan["planned_core"]}, "original physical outcome key set differs")
    first = load(raw/"runs"/jobs[0]["run"]/"manifest.json")
    binary = sha_file(Path(first["argv"][0]))
    provenance = load(root/"results/stage5_1/provenance.json")
    require(binary == provenance["binaries"]["sumo"]["sha256"], "installed SUMO binary no longer matches pinned provenance")
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    init_worker(raw, index, plan, lock, issue, ledger, old, root/plan["network_repository_path"], binary)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, row in enumerate(pool.map(audit_run, jobs), 1):
            rows.append(row)
            if i % 100 == 0 or i == len(jobs):
                print(i, "of", len(jobs), "run records independently parsed", flush=True)
    failures = [{"run": row["run"], "severity": "material", "detail": row["message"]} for row in rows if row["status"] == "DISCREPANCY"]
    rows_by_key = keyed(rows, "run")
    complete = [row for row in rows if row["status"] != "DISCREPANCY"]
    require(len({row["execution_id"] for row in complete}) == len(complete), "duplicate execution identity")
    for row in complete:
        for diff in row["comparison_differences"]:
            failures.append({"run": row["run"], "severity": "material", **diff})
        if row["route"]:
            baseline = rows_by_key[f"{row['draw']}_{row['arm']}_{plan['continuing_end_s']}"]
            if row["predecision_sha256"] != baseline.get("predecision_sha256"):
                failures.append({"run": row["run"], "severity": "material", "detail": "matched predecision state, event history or cutoff differs"})
        else:
            stop = rows_by_key[f"{row['draw']}_{row['arm']}_{plan['config']['cutoff_s']}"]
            mate = rows_by_key[f"{row['draw']}_{'R' if row['arm']=='U' else 'U'}_{row['horizon_s']}"]
            if row["cutoff_sha256"] != stop.get("cutoff_sha256") or row["pre_event_sha256"] != mate.get("pre_event_sha256"):
                failures.append({"run": row["run"], "severity": "material", "detail": "control cutoff or pre-event pairing differs"})
    save(out / "raw_discrepancies.json", failures)
    save(raw / "p5_reconstructed_runs.json", rows)
    save(out / "raw_audit.json", {"status": "PASS" if not failures else "MATERIAL_REVIEW_REQUIRED", "planned": len(jobs),
         "statuses": dict(Counter(row["status"] for row in rows)), "frozen_file_hashes": len(lock["file_sha256"]),
         "verified_run_output_files": sum(row["output_files_verified"] for row in complete), "forecast_issuance": issue,
         "archive_sha256": full["archive_sha256"], "lock_id": lock["lock_id"], "binary_sha256": binary,
         "demands": demands, "discrepancies": len(failures)})
    keys = ["run", "draw", "arm", "route", "horizon_s", "status", "effective_seed", "demand_sha256", "execution_id",
            "manifest_sha256", "output_files_verified", "predecision_sha256", "probe_teleport_events", "depart_s", "arrival_s", "duration_s"]
    with (out/"raw_run_ledger.csv").open("w", encoding="utf-8", newline="") as stream:
        csv_writer = csv.DictWriter(stream, fieldnames=keys, extrasaction="ignore", lineterminator="\n")
        csv_writer.writeheader()
        csv_writer.writerows(rows)
    require(not failures, "material discrepancy recorded in P5 raw ledger")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    audit(Path.cwd(), args.workers)
