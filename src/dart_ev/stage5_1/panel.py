"""Prepare the frozen small integration panel before any SUMO outcome is read."""

from __future__ import annotations

import heapq
import random
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

from dart_ev.network.graph import load_net_path
from dart_ev.paths import sumo_binary
from dart_ev.traffic.simulate import _scenario_dir

from .evidence import PhysicalRoute, file_hash, number, write_json
from .simulator import Restriction, RunSpec


def _write_xml(path: Path, tree: ET.Element) -> None:
    ET.indent(tree, space="  ")
    ET.ElementTree(tree).write(path, encoding="utf-8", xml_declaration=True)


def jitter_demand(source: Path, target: Path, seed: int, jitter_s: int) -> dict:
    demand = ET.parse(source).getroot()
    if demand.tag != "routes" or {item.tag for item in demand} != {"vehicle"}:
        raise ValueError("the frozen source demand must consist of explicit vehicle routes")
    rng = random.Random(seed)
    vehicles = sorted(demand, key=lambda vehicle: (number(vehicle.attrib["depart"]), vehicle.attrib["id"]))
    seen = set()
    movement = []
    for vehicle in vehicles:
        vehicle_id, depart = vehicle.attrib["id"], number(vehicle.attrib["depart"])
        if not vehicle_id or vehicle_id in seen or not vehicle.find("route").attrib["edges"]:
            raise ValueError("source demand has a duplicate/empty ID or missing route")
        seen.add(vehicle_id)
        assigned = min(3599, max(0, depart + rng.randint(-jitter_s, jitter_s)))
        vehicle.set("depart", f"{assigned:.2f}")
        movement.append(assigned - depart)
    demand[:] = sorted(vehicles, key=lambda vehicle: (number(vehicle.attrib["depart"]), vehicle.attrib["id"]))
    _write_xml(target, demand)
    return {
        "demand_seed": seed, "source_sha256": file_hash(source), "sha256": file_hash(target),
        "vehicles": len(vehicles), "n_changed": sum(delta != 0 for delta in movement),
        "min_delta_s": min(movement), "max_delta_s": max(movement),
    }


def _free_flow(net, origin: str, targets: set[str]) -> dict[str, tuple[str, ...]]:
    """Dijkstra on passenger-allowed turns, with deterministic lexicographic ties."""
    heap = [(0.0, (origin,))]
    found = {}
    visited = set()
    while heap and targets - found.keys():
        cost, edges = heapq.heappop(heap)
        edge_id = edges[-1]
        if edge_id in visited:
            continue
        visited.add(edge_id)
        if edge_id in targets:
            found[edge_id] = edges
        outgoing = net.getEdge(edge_id).getAllowedOutgoing("passenger")
        for next_edge in sorted(outgoing, key=lambda edge: edge.getID()):
            next_id = next_edge.getID()
            if next_id not in visited and next_edge.getSpeed() > 0 and next_edge.getLength() > 0:
                heapq.heappush(heap, (cost + next_edge.getLength() / next_edge.getSpeed(), (*edges, next_id)))
    if found.keys() != targets:
        raise ValueError("the fixed integration sites must be reachable by passenger vehicle")
    return found


def fixture_specs(directory: Path, options: dict, profile: str) -> tuple[dict[str, RunSpec], dict]:
    inputs = directory / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    net = inputs / "fixture.net.xml"
    files = {
        "nodes.xml": '<nodes><node id="a" x="0" y="0"/><node id="tls" x="105" y="0" type="traffic_light"/>'
                     '<node id="b" x="197" y="15"/><node id="c" x="279" y="15"/></nodes>',
        "edges.xml": '<edges><edge id="in" from="a" to="tls" speed="13"/>'
                     '<edge id="middle" from="tls" to="b" speed="11"/><edge id="out" from="b" to="c" speed="13"/></edges>',
        "connections.xml": '<connections><connection from="in" to="middle" fromLane="0" toLane="0" tl="tls" linkIndex="0"/>'
                           '<connection from="middle" to="out" fromLane="0" toLane="0"/></connections>',
        "signals.xml": '<additional><tlLogic id="tls" type="static" programID="0" offset="0">'
                       '<phase duration="28" state="r"/><phase duration="14" state="G"/><phase duration="3" state="y"/>'
                       '</tlLogic></additional>',
    }
    for name, content in files.items():
        (inputs / name).write_text(content + "\n", encoding="utf-8")
    name = "netconvert"
    exe = sumo_binary(name)
    if exe is None:
        raise RuntimeError("netconvert unavailable")
    command = [str(exe), "--node-files", "nodes.xml", "--edge-files", "edges.xml", "--connection-files",
               "connections.xml", "--tllogic-files", "signals.xml", "--output-file", net.name, "--no-turnarounds", "true"]
    if not net.is_file():
        converted = subprocess.run(command, cwd=inputs, capture_output=True, text=True, check=True, timeout=60)
        (inputs / "netconvert.log").write_text(converted.stdout + converted.stderr, encoding="utf-8")
    demand = inputs / "fixture.rou.xml"
    demand_root = ET.Element("routes")
    ET.SubElement(demand_root, "vType", {"id": "stochastic", "sigma": "0.7", "speedFactor": "normc(1,0.15,0.5,1.5)"})
    rng = random.Random(options["fixture_demand_seed"])
    for index, depart in enumerate(range(0, 121, 6)):
        attrs = {"id": f"bg{index:02}", "depart": str(depart + rng.randint(0, 2)), "type": "stochastic",
                 "departPos": "3", "arrivalPos": "24"}
        vehicle = ET.SubElement(demand_root, "vehicle", attrs)
        ET.SubElement(vehicle, "route", {"edges": "in middle out"})
    _write_xml(demand, demand_root)
    blocked = inputs / "fixture_blocked.rou.xml"
    blocked.write_text(
        '<routes><vehicle id="blocked" depart="0" departPos="58"><route edges="in middle out"/>'
        '<stop lane="in_0" endPos="84" duration="140"/></vehicle></routes>\n', encoding="utf-8",
    )
    edges = tuple(options["fixture_probe_edges"])
    route = PhysicalRoute(edges, options["fixture_probe_depart_pos_m"], options["fixture_probe_arrival_pos_m"], profile)
    base = RunSpec(
        directory / "base", net, demand, options["fixture_demand_seed"], options["fixture_behavior_seeds"][0],
        "fixture", options["fixture_decision_s"], options["fixture_horizon_s"], edges, (60, 100, 150),
        Restriction("middle", 0.5, 50, 95), save=True, dense_trace=True, edge_period_s=10,
    )
    specs = {
        "fixture_control": base,
        "fixture_cutoff": replace(base, directory=directory / "cutoff", horizon_s=base.decision_s, save=False),
        "fixture_restore": replace(base, directory=directory / "restore", restore=base.directory / "state.xml.gz", save=False),
        "fixture_probe": replace(base, directory=directory / "probe", save=False, probe=route),
        "fixture_repeat": replace(base, directory=directory / "repeat", save=False, probe=route),
        "fixture_other_seed": replace(base, directory=directory / "other_seed", save=False, probe=route,
                                      behavior_seed=options["fixture_behavior_seeds"][1]),
        "fixture_censored": replace(base, directory=directory / "censored", save=False, probe=route,
                                    horizon_s=options["fixture_short_horizon_s"]),
        "fixture_teleport": replace(base, directory=directory / "teleport", save=False, probe=route,
                                    demand=blocked, restriction=None, decision_s=1,
                                    teleport_seconds=options["fixture_teleport_s"]),
    }
    return specs, {"fixture_net_sha256": file_hash(net), "netconvert_binary_sha256": file_hash(exe),
                   "netconvert_argv": [name, *command[1:]]}


def real_specs(directory: Path, options: dict, profile: str) -> tuple[dict[str, RunSpec], dict]:
    import sumolib

    inputs = directory / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    net_path = load_net_path()
    net = sumolib.net.readNet(str(net_path))
    routes = _free_flow(net, options["origin_edge"], set(options["site_edges"].values()))
    planned = {site: PhysicalRoute(routes[edge], 0, "end", profile) for site, edge in options["site_edges"].items()}
    lengths = {edge: net.getEdge(edge).getLength() for route in planned.values() for edge in route.edges}
    if any(route.distance_m(lengths) <= 0 for route in planned.values()):
        raise ValueError("zero-length integration geometry cannot be simulated")
    massira = next(route for site, route in planned.items() if site.endswith("massira_corner"))
    restricted_edge = massira.edges[1]
    perturbation = options["perturbation"]
    restriction = Restriction(restricted_edge, perturbation["speed_multiplier"], perturbation["start_s"], perturbation["end_s"])
    specs = {}
    draws: dict = {}
    known_routes = tuple(sorted(lengths))
    metadata: dict = {
        "sites": {site: {"edges": list(route.edges), "path_hash": route.path_hash, "distance_m": route.distance_m(lengths)}
                  for site, route in planned.items()},
        "demand_files": draws, "roles": [], "restricted_edge": restricted_edge,
    }
    dep = options["decision_s"]
    checkpoints = tuple(dep + offset for offset in options["checkpoints_after_decision_s"])
    for index, draw in enumerate(options["draws"], 1):
        for source in ("normal", "rush_hour"):
            demand = inputs / f"draw{index}_{source}.rou.xml"
            draws[demand.name] = jitter_demand(
                _scenario_dir().parent / "routes" / f"{source}.rou.xml", demand,
                draw["demand_seed"], options["departure_jitter_s"],
            )
        for env in options["environments"]:
            name = f"draw{index}_{env}"
            demand = inputs / f"draw{index}_{'normal' if env == 'normal' else 'rush_hour'}.rou.xml"
            base = RunSpec(
                directory / f"{name}_control", net_path, demand, draw["demand_seed"], draw["behavior_seed"], env,
                dep, options["probe_horizon_s"], known_routes, checkpoints,
                restriction if env == "rush_restricted" else None, save=index == 1,
                teleport_seconds=options["normal_teleport_s"],
            )
            specs[f"{name}_control"] = base
            specs[f"{name}_cutoff"] = replace(base, directory=directory / f"{name}_cutoff", horizon_s=dep, save=False)
            for ordinal, (site, route) in enumerate(planned.items(), 1):
                key = f"{name}_site{ordinal}"
                probe = replace(base, directory=directory / key, probe=route, save=False)
                specs[key] = probe
                for policy in ("control_policy", "shared_route_policy"):
                    metadata["roles"].append({"case_id": name, "policy": policy, "k": 2, "site_id": site,
                                              "role": "primary" if ordinal == 1 else "secondary", "run": key})
                if index == 1 and ordinal == 1:
                    specs[f"{name}_repeat"] = replace(probe, directory=directory / f"{name}_repeat")
                    specs[f"{name}_restored_probe"] = replace(
                        probe, directory=directory / f"{name}_restored_probe", restore=base.directory / "state.xml.gz",
                    )
            if index == 1:
                specs[f"{name}_restored_control"] = replace(
                    base, directory=directory / f"{name}_restored_control", horizon_s=checkpoints[-1],
                    save=False, restore=base.directory / "state.xml.gz",
                )
            if name == "draw1_normal":
                horizon = options["full_control_horizon_s"]
                specs["full_control"] = replace(base, directory=directory / "full_control", horizon_s=horizon)
                specs["full_restore"] = replace(base, directory=directory / "full_restore", horizon_s=horizon, save=False,
                                                restore=directory / "full_control" / "state.xml.gz")
    return specs, metadata


def freeze_run_plan(path: Path, specs: dict[str, RunSpec], metadata: dict, config: dict, protocol_hash: str) -> dict:
    def materialize(spec: RunSpec) -> dict:
        row = vars(spec).copy()
        for field in ("directory", "net", "demand", "restore"):
            row[field] = str(row[field].resolve()) if row[field] is not None else None
        row["restriction"] = vars(spec.restriction) if spec.restriction else None
        row["probe"] = vars(spec.probe) if spec.probe else None
        return row

    data = {"config": config, "protocol_sha256": protocol_hash, "metadata": metadata,
            "runs": {name: materialize(spec) for name, spec in specs.items()}}
    write_json(path, data)
    return data
