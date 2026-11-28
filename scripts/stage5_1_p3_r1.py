#!/usr/bin/env python3
"""Freeze, run and inspect the authorized single-window P3-R1 attempt."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import xml.etree.ElementTree as ET
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path
from threading import Event

import sumolib
import yaml

from dart_ev.paths import project_root
from dart_ev.stage5_1.evidence import PhysicalRoute, file_hash, fingerprint, normalized_text_hash, verified_manifest, write_json
from dart_ev.stage5_1.panel import jitter_demand
from dart_ev.stage5_1.p3_manipulation import analyze_gate
from dart_ev.stage5_1.p3_r1_observations import entry_cohorts
from dart_ev.stage5_1.simulator import CorridorRestriction, RAW_OUTPUTS, RunSpec, run
from stage5_1_p3_controls import checked_inputs, upstream_edges
from stage5_1_p3_review import package
from stage5_1_p3_r1_review import verify_outcomes, verify_predictions

RESULTS = "results/stage5_1/p3_r1"
RAW = "results/stage5_1/raw/p3-r1-v1"
P2_TRAINING = "results/stage5_1/raw/p2-design-v1/training"
R1_CONFIG = "configs/stage5_1_p3_r1.yaml"
BIND = (
    R1_CONFIG, "reports/stage5_1/P3_R1_PROTOCOL.md", "configs/stage5_1.yaml", "configs/stage5_1_p3_gate.yaml",
    "configs/stage5_1_p2.yaml", "configs/stage5.yaml", "configs/stage1.yaml", "configs/stage2.yaml",
    "configs/stage3.yaml", "configs/stage4.yaml", "results/stage5_1/p2/freeze.json", "results/stage5_1/p3/status.json",
    "results/stage5_1/provenance.json", "datasets/vehicle_specs/profiles.yaml", "src/dart_ev/data/vehicles.py",
    "src/dart_ev/energy/probes.py",
    "scripts/stage5_1_p3_r1.py", "scripts/stage5_1_p3_controls.py", "scripts/stage5_1_p3_review.py",
    "scripts/stage5_1_p3_r1_review.py", "scripts/stage5_1_verify_raw.py",
    *(f"src/dart_ev/stage5_1/{name}.py" for name in (
        "evidence", "panel", "simulator", "measurement", "outcomes", "diagnostics", "p3_manipulation",
        "p3_selected_loss", "p3_r1_observations", "p3_r1_analysis",
    )),
)


def read(path: Path):
    return json.loads(path.read_bytes())


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def all_ints(value):
    if type(value) is int:
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from all_ints(item)
    elif isinstance(value, list):
        for item in value:
            yield from all_ints(item)


def construct_plan(root: Path):
    p2, original_gate, binding, design, geometry, source, net = checked_inputs(root)
    cfg = load_yaml(root / R1_CONFIG)
    decision, cutoff, width = (cfg[key] for key in ("decision_s", "cutoff_s", "observation_window_s"))
    end = decision + cfg["loss_horizon_s"]
    if (cfg["authorization"] != "P3_R1_single_window_conditional_pilot"
            or (decision, cutoff, width, end) != (1500, 1440, 300, 3300)
            or decision - cutoff != cfg["information_latency_s"]
            or cfg["continuing_end_s"] != original_gate["continuing_end_s"]):
        raise ValueError("single-window controls do not match researcher authorization")
    gate = {**original_gate, "version": cfg["version"], "authorization": cfg["authorization"],
            "cutoffs_s": [cutoff], "budget": cfg["budget"]}
    used = set()
    for path in BIND:
        if path.startswith("configs/") and path != R1_CONFIG:
            used.update(all_ints(load_yaml(root / path)))
    new = [entry[seed] for entry in cfg["draws"] for seed in ("demand_seed", "behavior_seed")]
    if len(cfg["draws"]) != 3 or len(set(new)) != 6 or used.intersection(new):
        raise ValueError("pilot draw seeds are not distinct from the frozen registries")
    if any(vehicle.get("type") for vehicle in ET.parse(source).getroot().findall("vehicle")):
        raise ValueError("the fixed stochastic settings rely on the source's default vehicle type")
    training = [row for row in design["training_sources"] if row["cutoff_s"] == cutoff]
    if len(training) != 4:
        raise ValueError("historical information requires four recurring cutoff runs")
    for row in training:
        directory = root / P2_TRAINING / row["run"]
        manifest_path = directory / "manifest.json"
        manifest = read(manifest_path)
        identity = manifest["identity"]
        verified_manifest(directory, identity, RAW_OUTPUTS)
        if (file_hash(manifest_path) != row["manifest_sha256"] or manifest["effective_seed"] != row["effective_seed"]
                or identity["demand_sha256"] != row["demand_sha256"] or identity["horizon_s"] != cutoff
                or identity["route"] is not None or identity["restriction"] is not None):
            raise ValueError("immutable recurring training evidence does not match P2")
    network = sumolib.net.readNet(str(net))
    geom_by_key = {row["path_hash"]: row for menu in geometry["menus"] for row in menu["candidates"]}
    route_rows = []
    for origin in design["origins"]:
        for route in origin["routes"]:
            info = geom_by_key[route["path_hash"]]
            physical = PhysicalRoute(tuple(route["edges"]), 0.0, "end", p2["vehicle"]["profile"])
            if physical.path_hash != route["path_hash"] or route["site_id"] != info["site"]:
                raise ValueError("route witness differs from the frozen geometry")
            route_rows.append({**route, **info, "origin": origin["origin_edge"], "exposure": origin["exposure"],
                               "key": f"q{len(route_rows) + 1:02d}"})
    if len(route_rows) != 28 or len({r["path_hash"] for r in route_rows}) != 28:
        raise ValueError("revised pilot does not cover the 28 frozen distinct paths")
    event = design["corridor"]["edges"]
    reference = design["unexposed_reference_corridor"]["edges"]
    upstream_event = upstream_edges(net, event[0])
    upstream_ref = upstream_edges(net, reference[0])
    lengths = {edge: {"length_m": network.getEdge(edge).getLength(), "speed_mps": network.getEdge(edge).getSpeed()}
               for edge in sorted({edge for row in route_rows for edge in row["edges"]})}
    lane_monitor = sorted(set(event + reference + upstream_event + upstream_ref))
    monitor = sorted(set(lengths) | set(lane_monitor))
    connectors = {f"{row['from']} {row['to']}": row["free_flow_s"] for row in geometry["legal_connector_witnesses"]}
    for row in route_rows:
        row["exposed_internal_allowance_s"] = sum(connectors[f"{a} {b}"] for a, b in zip(row["edges"], row["edges"][1:])
                                                  if a in event and b in event)
        row["bypasses_corridor"] = row["kind"] == "geometry_alternative" and row["corridor_overlap_m"] <= 100 and any(
            base["origin"] == row["origin"] and base["site_id"] == row["site_id"] and base["kind"] == "free_flow"
            and base["corridor_overlap_m"] >= 400 for base in route_rows)
    first_exposed = next(origin["origin_edge"] for origin in design["origins"] if origin["exposure"] == "exposed")
    first_comparison = next(origin["origin_edge"] for origin in design["origins"] if origin["exposure"] == "unexposed")
    diagnostic_routes = [min((row for row in route_rows if row["origin"] == first_exposed),
                             key=lambda r: (-r["corridor_overlap_m"], r["site_id"], r["path_hash"])),
                         min((row for row in route_rows if row["origin"] == first_comparison),
                             key=lambda r: (r["site_id"], r["path_hash"]))]
    controls, core, diagnostics = [], [], []
    for draw in cfg["draws"]:
        for arm in ("R", "U"):
            base = {"draw": draw["id"], "demand_seed": draw["demand_seed"], "behavior_seed": draw["behavior_seed"],
                    "arm": arm, "demand": f"inputs/{draw['id']}.rou.xml"}
            stem = f"{draw['id']}_{arm}"
            controls.extend({**base, "run": f"{stem}_{horizon}", "horizon_s": horizon, "probe_count": 0}
                            for horizon in (cutoff, cfg["continuing_end_s"]))
            core.extend({**base, "run": f"{stem}_{row['key']}", "horizon_s": end, "route": row["key"]}
                        for row in route_rows)
            if draw["id"] != cfg["draws"][0]["id"]:
                continue
            for row in diagnostic_routes:
                front = row["edges"][:10]
                nearby = set(front + event)
                for edge_id in front:
                    edge = network.getEdge(edge_id)
                    nearby.update(other.getID() for other in edge.getIncoming())
                    nearby.update(other.getID() for other in edge.getAllowedOutgoing("passenger"))
                for variant in ("standard", "reduced", "no_teleport"):
                    prefix = f"{stem}_{row['key']}_{variant}"
                    for role in ("control", "probe"):
                        diagnostics.append({**base, "run": f"{prefix}_{role}", "horizon_s": end,
                                            "route": row["key"] if role == "probe" else None, "variant": variant,
                                            "diagnostic_edges": sorted(nearby), "diagnostic_route": row["key"]})
    if [len(controls), len(core), len(diagnostics)] != [12, 168, 24]:
        raise ValueError("authorized process budget disagrees with plan")
    core.sort(key=lambda row: (row["route"], row["draw"], row["arm"]))
    return {
        "binding": binding, "phase": "P3_R1_SINGLE_WINDOW", "config": cfg, "network_sha256": file_hash(net),
        "network_repository_path": net.relative_to(root).as_posix(),
        "pinned_source_demand_sha256": file_hash(source), "source_demand": source.relative_to(root).as_posix(),
        "geometry_source": "results/stage5_1/p2/execution_geometry.json", "cutoffs_s": [cutoff],
        "continuing_end_s": cfg["continuing_end_s"], "event_edges": event, "reference_edges": reference,
        "upstream_event_edges": upstream_event, "upstream_reference_edges": upstream_ref,
        "event_lanes": geometry["event_lanes"], "event_timing_s": geometry["event_timing_s"], "thresholds": gate,
        "staged_draws": cfg["draws"], "training": training, "planned_runs": controls, "planned_core": core,
        "planned_diagnostics": diagnostics, "routes": route_rows, "edge_geometry": lengths,
        "monitor_edges": monitor, "lane_monitor_edges": lane_monitor,
        "vehicle": p2["vehicle"], "execution": p2["execution"], "estimators": p2["estimators"],
        "reused_seed_count": 0, "prior_seed_registry_config_count": 8,
    }


def freeze(root):
    results = root / RESULTS
    if (root / RAW).exists() or (results / "freeze.json").exists():
        raise ValueError("freeze must precede the fresh attempt")
    plan = construct_plan(root)
    files = {path: normalized_text_hash(root / path) for path in BIND}
    bound = {"files": files, "plan": plan}
    write_json(results / "freeze.json", {**bound, "freeze_id": fingerprint(bound)})
    print("P3-R1 freeze", fingerprint(bound), "12 controls, 168 conditional routes, 24 conditional diagnostics")


def check_freeze(root):
    bound = read(root / RESULTS / "freeze.json")
    freeze_id = bound.pop("freeze_id")
    if fingerprint(bound) != freeze_id or any(normalized_text_hash(root / f) != sha for f, sha in bound["files"].items()):
        raise ValueError("P3-R1 protocol, execution schedule or implementation diverged from freeze")
    current = construct_plan(root)
    if current != bound["plan"]:
        raise ValueError("P3-R1 inputs differ from the frozen plan")
    return current, freeze_id


def spec_of(root, plan, item):
    raw = root / RAW
    start, end = plan["event_timing_s"]
    lanes = tuple((lane["lane"], lane["posted_mps"]) for lane in plan["event_lanes"])
    intervention = CorridorRestriction(start, end, 0.35, tuple(lane for lane, _ in lanes))
    route = next((row for row in plan["routes"] if row["key"] == item.get("route")), None)
    probe = PhysicalRoute(tuple(route["edges"]), 0, "end", plan["vehicle"]["profile"]) if route else None
    cfg, horizon = plan["config"], item["horizon_s"]
    checkpoints = tuple(t for t in (start - 1, cfg["cutoff_s"], cfg["decision_s"], end) if t <= horizon)
    control = item in plan["planned_runs"]
    return RunSpec(
        raw / "runs" / item["run"], root / plan["network_repository_path"], raw / item["demand"],
        item["demand_seed"], item["behavior_seed"], f"p3_r1_{item['arm']}", min(cfg["decision_s"], horizon),
        horizon, tuple(plan["monitor_edges"]), checkpoints, intervention if item["arm"] == "U" else None,
        probe=probe, teleport_seconds=-1 if item.get("variant") == "no_teleport" else plan["execution"]["teleport_s"],
        lane_data_edges=tuple(plan["lane_monitor_edges"]) if control else (), observed_speed_limits=lanes,
        exposure_edges=tuple(plan["event_edges"]) if route and route["corridor_overlap_m"] > 0 else (),
        diagnostic_edges=tuple(item.get("diagnostic_edges", ())), reduced_stochasticity=item.get("variant") == "reduced",
    )


def budgets(raw, cfg):
    start = datetime.fromisoformat(read(raw / "attempt_utc.json")["started"])
    elapsed = (datetime.now(timezone.utc) - start).total_seconds()
    size = sum(path.stat().st_size for path in (raw / "runs").glob("*/*") if path.is_file())
    size += sum(path.stat().st_size for path in (raw / "inputs").glob("*") if path.is_file())
    return {"elapsed_s": elapsed, "raw_bytes": size, "three_hour_cap": elapsed < cfg["budget"]["wall_h"] * 3600,
            "eighteen_gb_cap": size < cfg["budget"]["raw_gb"] * 10**9}


def execute(root, plan, freeze_id, jobs, stem):
    raw, cfg = root / RAW, plan["config"]
    options = load_yaml(root / "configs/stage5_1.yaml")["integration"]
    results_path = raw / f"{stem}_execution_status.json"
    results = read(results_path) if results_path.exists() else {}
    if any(row["status"] == "error" for row in results.values()):
        raise ValueError("immutable failed process recorded, analyze the preserved attempt")
    stop = Event()

    def simulate(item):
        spec = spec_of(root, plan, item)
        result = run(spec, options, plan["vehicle"], version=cfg["version"], protocol_hash=freeze_id, stop=stop)
        outcome = result["outcome"]
        if (spec.probe is None) != (outcome is None):
            raise ValueError("unexpected physical role in simulator result")
        return {"status": outcome["status"] if outcome else "verified_control", "outcome": outcome,
                "wall_s": result["manifest"]["wall_s"], "manifest_sha256": file_hash(spec.directory / "manifest.json"),
                "raw_bytes": sum(path.stat().st_size for path in spec.directory.iterdir())}

    workers = plan["execution"]["processes_max"]
    pending = iter(item for item in jobs if item["run"] not in results or results[item["run"]]["status"] == "not_run")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        active = {}
        while True:
            resource = budgets(raw, cfg)
            # Leave room for SUMO's shutdown flush from at most four active processes.
            if (not resource["three_hour_cap"] or resource["raw_bytes"] >= cfg["budget"]["raw_gb"] * 10**9 - 200_000_000):
                stop.set()
            if not stop.is_set():
                while len(active) < workers and (item := next(pending, None)) is not None:
                    if (raw / "runs" / item["run"]).exists() and not (raw / "runs" / item["run"] / "manifest.json").exists():
                        raise ValueError(f"preserve incomplete run {item['run']} before continuing")
                    active[pool.submit(simulate, item)] = item
            if not active:
                break
            ready, _ = wait(active, timeout=3, return_when=FIRST_COMPLETED)
            for future in ready:
                name = active.pop(future)["run"]
                try:
                    results[name] = future.result()
                except Exception as error:
                    results[name] = {"status": "error", "error": str(error)}
                    stop.set()
                print(name, results[name]["status"], results[name].get("wall_s", results[name].get("error")), flush=True)
            if ready:
                write_json(results_path, results)
    for item in jobs:
        results.setdefault(item["run"], {"status": "not_run"})
    write_json(results_path, results)
    write_json(raw / f"{stem}_resource_use.json", budgets(raw, cfg))


def controls(root, plan, freeze_id):
    raw, results = root / RAW, root / RESULTS
    (raw / "inputs").mkdir(parents=True, exist_ok=True)
    if not (raw / "attempt_utc.json").exists():
        write_json(raw / "attempt_utc.json", {"started": datetime.now(timezone.utc).isoformat()})
    draws = {}
    previous = {row["demand_sha256"] for row in plan["training"]}
    old_plan = root / "results/stage5_1/raw/p3-disruption-v1/plan.json"
    if old_plan.is_file():
        previous.update(row["sha256"] for row in read(old_plan)["draws"].values())
    for draw in plan["staged_draws"]:
        demand = jitter_demand(root / plan["source_demand"], raw / "inputs" / f"{draw['id']}.rou.xml",
                               draw["demand_seed"], 45)
        if demand["sha256"] in previous or demand["vehicles"] != 6000 or not demand["n_changed"]:
            raise ValueError("fresh demand does not match the authorized generator and split")
        previous.add(demand["sha256"])
        draws[draw["id"]] = demand
    runtime = {**plan, "draws": draws, "protocol_sha256": freeze_id}
    if (raw / "plan.json").exists() and read(raw / "plan.json") != runtime:
        raise ValueError("attempt plan differs from frozen identity")
    write_json(raw / "plan.json", runtime)
    execute(root, plan, freeze_id, plan["planned_runs"], "control")
    manipulation = analyze_gate(raw)
    if "both_windows_minimum_qualifying_draws" in manipulation["checks"]:
        manipulation["checks"]["retained_window_minimum_qualifying_draws"] = manipulation["checks"].pop(
            "both_windows_minimum_qualifying_draws")
    print(manipulation["status"], manipulation.get("qualifying_draws_by_cutoff"), flush=True)
    write_json(results / "manipulation_check.json", manipulation)
    if manipulation["status"] == "BLOCKED_CONTROL_EXECUTION":
        return
    write_json(results / "entry_cohort.json", entry_cohorts(raw, runtime))
    with (results / "manipulation_windows.csv").open("w", encoding="utf-8", newline="") as stream:
        keys = ["draw", "cutoff_s", "pairs", "median_increase_s", "speed_ratio_U_to_R", "qualifies"]
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        for row in manipulation["manipulation_windows"]:
            paired = row["pairing"]["event"]
            writer.writerow(dict(draw=row["draw"], cutoff_s=row["cutoff_s"], pairs=paired["shared_passages"],
                                 median_increase_s=paired["median_paired_increase_s"],
                                 speed_ratio_U_to_R=row["event_speed_ratio"], qualifies=row["qualifies"]))
    # Pack the immutable gate plan and all raw simulator evidence before proceeding.
    package(raw, results, raw / "p3_r1_gate_evidence.tar.xz")


def pilot(root, plan, freeze_id):
    from dart_ev.stage5_1.p3_r1_analysis import predictions

    results = root / RESULTS
    raw = root / RAW
    manipulation = read(results / "manipulation_check.json")
    independent = read(results / "independent_raw_control_audit.json")
    clean_gate = (manipulation["status"] == "PASS_MANIPULATION" and all(manipulation["checks"].values())
                  and independent["gate_passed"] is True and independent["controls_verified"] == 12
                  and independent["qualifying_by_cutoff"] == manipulation["qualifying_draws_by_cutoff"])
    if not clean_gate or read(root / RAW / "plan.json")["protocol_sha256"] != freeze_id:
        raise ValueError("fresh manipulation and standalone raw check must both pass before any probe")
    if shutil.disk_usage(root).free < cfg_reserve(plan) - budgets(root / RAW, plan["config"])["raw_bytes"]:
        raise ValueError("insufficient free disk space for the revised authorized attempt")
    forecasts = results / "factorial_predictions.json"
    that_day = raw / "predictions_issued_before_probes.json"
    if not that_day.is_file():
        if (raw / "core_execution_status.json").exists():
            raise ValueError("causal predictions must be issued before probes")
        training = root / P2_TRAINING
        predicted = predictions(raw, training, plan)
        audit = verify_predictions(plan, predicted, raw, training)
        write_json(forecasts, predicted)
        write_json(results / "independent_forecast_audit.json", audit)
        write_json(that_day, {"sha256": file_hash(forecasts), "issued_utc": datetime.now(timezone.utc).isoformat()})
        print(audit, flush=True)
    elif read(that_day)["sha256"] != file_hash(forecasts):
        raise ValueError("issued prediction bytes differ from preprobe checksum")
    execute(root, plan, freeze_id, plan["planned_core"], "core")
    if all(row["status"] not in ("error", "not_run") for row in read(root / RAW / "core_execution_status.json").values()):
        execute(root, plan, freeze_id, plan["planned_diagnostics"], "diagnostic")


def cfg_reserve(plan):
    return (plan["config"]["budget"]["raw_gb"] + 1) * 10**9


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["freeze", "controls", "pilot", "analyze"])
    phase = parser.parse_args().phase
    root = project_root()
    if phase == "freeze":
        freeze(root)
    else:
        plan, freeze_id = check_freeze(root)
        if phase == "controls":
            controls(root, plan, freeze_id)
        elif phase == "pilot":
            pilot(root, plan, freeze_id)
        else:
            from dart_ev.stage5_1.p3_r1_analysis import analyze

            analyze(root, root / RAW, root / RESULTS, root / P2_TRAINING, plan)
            write_json(root / RESULTS / "independent_physical_audit.json",
                       verify_outcomes(plan, root / RAW, read(root / RESULTS / "execution_outcomes.json")))
