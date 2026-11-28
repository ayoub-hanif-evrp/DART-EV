#!/usr/bin/env python3
"""Produce only P2's recurring, no-probe training diagnostics."""

from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import yaml

from dart_ev.network.graph import load_net_path
from dart_ev.paths import project_root, sumo_binary
from dart_ev.stage5_1.evidence import file_hash, write_json
from dart_ev.stage5_1.panel import jitter_demand
from dart_ev.stage5_1.simulator import RunSpec, run
from dart_ev.traffic.simulate import _scenario_dir


def main() -> None:
    root = project_root()
    protocol = root / "configs/stage5_1_p2.yaml"
    cfg = yaml.safe_load(protocol.read_text(encoding="utf-8"))
    if cfg["authorization"] != "P2-only":
        raise ValueError("this command only accepts the P2 training authorization")
    protocol_hash = hashlib.sha256(protocol.read_text(encoding="utf-8").encode()).hexdigest()
    provenance = json.loads((root / "results/stage5_1/provenance.json").read_text(encoding="utf-8"))
    source = _scenario_dir().parent / "routes/rush_hour.rou.xml"
    net = load_net_path()
    for path in (source, net):
        if file_hash(path) != provenance["inputs"][path.relative_to(root).as_posix()]["sha256"]:
            raise ValueError("pinned Casablanca input changed")
    binary = sumo_binary()
    if binary is None or file_hash(binary) != provenance["binaries"]["sumo"]["sha256"]:
        raise ValueError("SUMO binary differs from reviewed build")
    raw = root / "results/stage5_1/raw/p2-design-v1/training"
    inputs = raw / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    source_routes = ET.parse(source).getroot().findall("vehicle/route")
    monitor = tuple(sorted({edge for row in source_routes for edge in row.attrib["edges"].split()}))
    settings = yaml.safe_load((root / "configs/stage5_1.yaml").read_text(encoding="utf-8"))["integration"]
    horizon = [t - cfg["execution"]["latency_s"] for t in cfg["execution"]["decision_s"]]
    specs, demand = [], {}
    for draw in cfg["demand"]["training"]:
        path = inputs / f"{draw['id']}.rou.xml"
        demand[draw["id"]] = jitter_demand(source, path, draw["demand_seed"], cfg["demand"]["jitter_s"])
        for t in horizon:
            specs.append(RunSpec(
                raw / f"{draw['id']}_{t}", net, path, draw["demand_seed"], draw["behavior_seed"],
                "p2_recurring_training", t, t, monitor,
            ))
    write_json(raw / "training_inputs.json", {
        "protocol_config_sha256": protocol_hash, "demand": demand, "observed_external_edges": len(monitor),
        "horizons_s": horizon, "probe_count": 0, "environments": ["recurring_training"],
    })

    def simulate(spec):
        process = run(spec, settings, cfg["vehicle"], version=cfg["version"], protocol_hash=protocol_hash)
        if process["outcome"] is not None:
            raise RuntimeError("P2 training produced an unexpected probe")
        print(f"{spec.directory.name} {process['manifest']['wall_s']:.1f} s", flush=True)
        return spec.directory

    with ThreadPoolExecutor(max_workers=cfg["execution"]["processes_max"]) as pool:
        list(pool.map(simulate, specs))


if __name__ == "__main__":
    main()
