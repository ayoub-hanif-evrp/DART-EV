#!/usr/bin/env python3
"""Run only the authorized P3 paired disruption controls, with no probes."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

import sumolib
import yaml

from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5_1.evidence import file_hash, fingerprint, normalized_text_hash, write_json
from dart_ev.stage5_1.panel import jitter_demand
from dart_ev.stage5_1.simulator import CorridorRestriction, RunSpec, run
from dart_ev.traffic.simulate import _scenario_dir


def get_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def checked_inputs(root):
    frozen = get_json(root / "results/stage5_1/p2/freeze.json")
    files = frozen["files"]
    if fingerprint(files) != frozen["freeze_id"]:
        raise ValueError("invalid P2 freeze fingerprint")
    for path, expected in files.items():
        if normalized_text_hash(root / path) != expected:
            raise ValueError(f"frozen P2 input was revised: {path}")
    gate_path = root / "configs/stage5_1_p3_gate.yaml"
    gate = yaml.safe_load(gate_path.read_text(encoding="utf-8"))
    if gate["authorization"] != "P3_conditional_manipulation_first" or gate["p2_freeze_id"] != frozen["freeze_id"]:
        raise ValueError("P3 no-probe authorization does not match the approved P2 freeze")
    p2 = yaml.safe_load((root / "configs/stage5_1_p2.yaml").read_text(encoding="utf-8"))
    provenance = get_json(root / "results/stage5_1/provenance.json")
    source = _scenario_dir().parent / "routes/rush_hour.rou.xml"
    net = load_net_path()
    for path in (net, source):
        if file_hash(path) != provenance["inputs"][path.relative_to(root).as_posix()]["sha256"]:
            raise ValueError("pinned network or source demand changed")
    binary = sumo_binary()
    if binary is None or file_hash(binary) != provenance["binaries"]["sumo"]["sha256"]:
        raise ValueError("SUMO binary differs from reviewed executable")
    amendment = root / "reports/stage5_1/P3_GATE_AND_ESTIMAND_AMENDMENT.md"
    binding = {
        "p2_freeze_id": gate["p2_freeze_id"],
        "p3_gate_config_sha256": normalized_text_hash(gate_path),
        "pre_outcome_amendment_sha256": normalized_text_hash(amendment),
    }
    design = get_json(root / "results/stage5_1/p2/candidate_design.json")
    geometry = get_json(root / "results/stage5_1/p2/execution_geometry.json")
    return p2, gate, binding, design, geometry, source, net


def upstream_edges(net_path, first: str) -> list[str]:
    network = sumolib.net.readNet(str(net_path))
    end = network.getEdge(first)
    return sorted(edge.getID() for edge in end.getIncoming() if end in edge.getAllowedOutgoing("passenger"))


def make_plan(root, raw):
    p2, gate, binding, design, geometry, source, net = checked_inputs(root)
    intervals = gate["cutoffs_s"]
    if intervals != [t - p2["execution"]["latency_s"] for t in p2["execution"]["decision_s"]]:
        raise ValueError("P3 controls violate the frozen information boundary")
    affected = design["corridor"]["edges"]
    reference = design["unexposed_reference_corridor"]["edges"]
    upstream_event = upstream_edges(net, affected[0])
    upstream_reference = upstream_edges(net, reference[0])
    monitor = tuple(sorted(set(affected + reference + upstream_event + upstream_reference)))
    limits = tuple((lane["lane"], lane["posted_mps"]) for lane in geometry["event_lanes"])
    start, end = geometry["event_timing_s"]
    intervention = CorridorRestriction(start, end, p2["screening"]["corridor_speed_multiplier"],
                                       tuple(lane for lane, _ in limits))
    inputs = raw / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    draw_records, specs = {}, []
    for draw in p2["demand"]["pilot"]:
        demand_file = inputs / f"{draw['id']}.rou.xml"
        draw_records[draw["id"]] = jitter_demand(source, demand_file, draw["demand_seed"], p2["demand"]["jitter_s"])
        for arm in ("R", "U"):
            for horizon in (*intervals, gate["continuing_end_s"]):
                name = f"{draw['id']}_{arm}_{horizon}"
                checkpoints = tuple(sorted({start - 1, *intervals, *p2["execution"]["decision_s"], end} & set(range(horizon + 1))))
                specs.append(RunSpec(
                    raw / "runs" / name, net, demand_file, draw["demand_seed"], draw["behavior_seed"],
                    f"p3_control_{arm}", horizon, horizon, monitor, checkpoints,
                    intervention if arm == "U" else None, teleport_seconds=p2["execution"]["teleport_s"],
                    lane_data_edges=monitor, observed_speed_limits=limits,
                ))
    if len(specs) != gate["budget"]["stopped_controls"] + gate["budget"]["continuing_controls"]:
        raise ValueError("control count differs from the approved budget")
    plan = {
        "binding": binding, "protocol_sha256": fingerprint(binding), "phase": "P3_MANIPULATION_ONLY",
        "geometry_source": "results/stage5_1/p2/execution_geometry.json",
        "network_sha256": file_hash(net), "network_repository_path": net.relative_to(root).as_posix(),
        "pinned_source_demand_sha256": file_hash(source), "draws": draw_records,
        "cutoffs_s": intervals, "continuing_end_s": gate["continuing_end_s"],
        "event_edges": affected, "reference_edges": reference, "upstream_event_edges": upstream_event,
        "upstream_reference_edges": upstream_reference, "event_lanes": geometry["event_lanes"],
        "event_timing_s": [start, end], "thresholds": gate,
        "planned_runs": [
            {"run": spec.directory.name, "arm": spec.environment[-1], "horizon_s": spec.horizon_s,
             "demand_seed": spec.demand_seed, "behavior_seed": spec.behavior_seed,
             "demand": spec.demand.relative_to(raw).as_posix(), "probe_count": 0}
            for spec in specs
        ],
    }
    if (raw / "plan.json").is_file() and get_json(raw / "plan.json") != plan:
        raise ValueError("existing control attempt is tied to a different frozen plan")
    write_json(raw / "plan.json", plan)
    return p2, gate, plan, specs


def execute(root: Path, attempt: str) -> None:
    if not attempt or any(not (char.isascii() and (char.isalnum() or char == "-")) for char in attempt):
        raise ValueError("attempt must be a plain alphanumeric name")
    raw = root / "results/stage5_1/raw" / attempt
    p2, gate, plan, specs = make_plan(root, raw)
    settings = yaml.safe_load((root / "configs/stage5_1.yaml").read_text(encoding="utf-8"))["integration"]
    opened = raw / "attempt_utc.json"
    if not opened.is_file():
        write_json(opened, {"started": datetime.now(timezone.utc).isoformat()})
    start = datetime.fromisoformat(get_json(opened)["started"])
    max_seconds = gate["budget"]["wall_h"] * 3600
    max_bytes = gate["budget"]["raw_gb"] * 10**9
    results = {}

    def budgets():
        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        size = sum(path.stat().st_size for path in raw.rglob("*") if path.is_file())
        return elapsed, size

    def simulate(spec):
        elapsed, size = budgets()
        if elapsed >= max_seconds or size >= max_bytes:
            raise RuntimeError("P3 budget stop reached")
        if spec.probe is not None or spec.restore is not None:
            raise RuntimeError("the gate runner allows only no-probe from-zero controls")
        config = dict(settings, process_timeout_s=min(settings["process_timeout_s"], max_seconds - elapsed))
        record = run(spec, config, p2["vehicle"], version=gate["version"], protocol_hash=plan["protocol_sha256"])
        if record["outcome"] is not None:
            raise RuntimeError("unexpected outcome from a no-probe control")
        return {"status": "verified_control", "wall_s": record["manifest"]["wall_s"],
                "manifest_sha256": file_hash(spec.directory / "manifest.json")}

    workers = p2["execution"]["processes_max"]
    pending = iter(specs)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        active = {pool.submit(simulate, spec): spec for spec in [next(pending) for _ in range(workers)]}
        stop = False
        while active:
            finished, _ = wait(active, return_when=FIRST_COMPLETED)
            for task in finished:
                spec = active.pop(task)
                name = spec.directory.name
                if (error := task.exception()) is not None:
                    results[name] = {"status": "error", "error": str(error)}
                    stop = True
                else:
                    results[name] = task.result()
                print(name, results[name], flush=True)
            write_json(raw / "control_execution_status.json", results)
            if not stop:
                while len(active) < workers and (spec := next(pending, None)) is not None:
                    active[pool.submit(simulate, spec)] = spec
    for spec in specs:
        results.setdefault(spec.directory.name, {"status": "not_run"})
    elapsed, size = budgets()
    write_json(raw / "control_execution_status.json", results)
    write_json(raw / "control_resource_use.json", {"elapsed_s": elapsed, "raw_bytes": size,
                                                   "three_hour_cap": elapsed < max_seconds,
                                                   "eighteen_gb_cap": size < max_bytes})
    if elapsed >= max_seconds or size >= max_bytes or any(row["status"] != "verified_control" for row in results.values()):
        raise RuntimeError("control execution did not complete within the authorized limits")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", default="p3-disruption-v1")
    execute(project_root(), parser.parse_args().attempt)
