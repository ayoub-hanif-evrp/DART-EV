"""Causal forecast issuance, from-zero SUMO controls and held-out EV replay."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import random
import shutil
from time import perf_counter_ns
from xml.etree import ElementTree as ET

from .benchmark import load_protocol
from .forecast import CostField, differences, mean_history, predicted_minimum
from .index import Index
from .schema import campaign_output, checksum, digest, read, write
from .sumo_observations import measure, output_file
from .sumo_replay import execute
from .sumo_support import PROBE, load_sumo, require
from .sumo_trace import read_trace


def _connectors(net, from_edge, to_edge, options):
    candidates = []
    for option in options:
        pending = [(option.getViaLaneID(), (), frozenset())]
        if not pending[0][0]:
            candidates.append(())
            continue
        while pending:
            lane_id, chain, visited = pending.pop()
            require(lane_id not in visited, f"connector cycle {from_edge} -> {to_edge}")
            lane = net.getLane(lane_id)
            if not lane.allows("passenger"):
                continue
            chain = (*chain, (lane_id, lane.getLength(), lane.getSpeed()))
            for outbound in lane.getOutgoing():
                if outbound.getToLane().getEdge().getID() == to_edge:
                    via = outbound.getViaLaneID()
                    if via:
                        pending.append((via, chain, visited | {lane_id}))
                    else:
                        candidates.append(chain)
    if not candidates:
        return None
    return min(candidates, key=lambda row: (sum(d / s for _, d, s in row), row))


def topology(network, geometry, inventory_path):
    load_sumo()
    import sumolib

    net = sumolib.net.readNet(str(network), withInternal=True)
    road_ids = sorted({edge for row in geometry["routes"] for edge in row["edges"]})
    roads, turns = {}, {}
    origin_positions = {}
    for name in road_ids:
        edge = net.getEdge(name)
        require(edge.allows("passenger") and not name.startswith(":"), f"illegal external road {name}")
        roads[name] = {"length_m": edge.getLength(), "speed_mps": edge.getSpeed(),
                       "shape": [list(point) for point in edge.getShape()]}
        if name in geometry["origins"]:
            origin_positions[name] = list(edge.getShape()[0])
        for successor, options in edge.getAllowedOutgoing("passenger").items():
            next_id = successor.getID()
            if next_id in road_ids:
                path = _connectors(net, name, next_id, options)
                if path is not None:
                    turns[name, next_id] = tuple((d, s, d / s) for _, d, s in path)
    for source in geometry["routes"]:
        require(all(pair in turns for pair in zip(source["edges"], source["edges"][1:])),
                f"illegal movement in legacy geometry path {source['route']}")
    sites = []
    for site, record in sorted(geometry["sites"].items()):
        found = {row["dest_pos_m"] for row in geometry["routes"] if row["site"] == site}
        require(len(found) == 1, "ambiguous site endpoint")
        position = found.pop()
        edge = record["edge"]
        require(0 < position <= roads[edge]["length_m"] + 0.01 and record["snap_m"] <= 100,
                f"site fails placement rule {site}")
        sites.append(record | {"site": site, "arrival_pos_m": position})
    require(checksum(inventory_path) == geometry["inventory_sha256"], "station inventory drift")
    return {"roads": roads, "turns": turns, "sites": sites, "origins": origin_positions}


def _demand(source, destination, demand_seed, jitter):
    stamp = destination.with_suffix(".json")
    identity = digest([checksum(source), demand_seed, jitter])
    if stamp.exists():
        record = read(stamp)
        require(record["identity"] == identity and checksum(destination) == record["sha256"], "demand checkpoint drift")
        return record
    tree = ET.parse(source)
    root = tree.getroot()
    require(all(node.tag == "vehicle" for node in root), "expected explicit demand vehicles")
    ids = {node.get("id") for node in root}
    require(len(ids) == len(root) and PROBE not in ids, "duplicate or reserved demand vehicle identity")
    generator = random.Random(demand_seed)
    nodes = sorted(root, key=lambda row: (float(row.get("depart")), row.get("id")))
    for node in nodes:
        node.set("depart", f"{max(0, min(3599, float(node.get('depart')) + generator.randint(-jitter, jitter))):.2f}")
    root[:] = sorted(nodes, key=lambda row: (float(row.get("depart")), row.get("id")))
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".pending")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    temporary.replace(destination)
    record = {"identity": identity, "sha256": checksum(destination), "n": len(nodes), "demand_seed": demand_seed}
    write(stamp, record)
    return record


def _control(task):
    directory, replay, spec, edges, issues, app = task
    result = execute(directory, replay, spec)
    filename = directory / "observations.json"
    if filename.exists():
        frozen = read(filename)
        require(frozen["execution_identity"] == result["identity"], "observation checkpoint drift")
        return frozen | {"manifest": result}
    if issues:
        rows = {}
        for issue in issues:
            cutoff = issue - app["information_lag_s"]
            fields = measure(directory, result, edges, cutoff, app["history_bin_s"])
            recent = {edge: values[2:] for edge, values in fields["current"].items() if values[2] > 0}
            rows[str(issue)] = {"cutoff": cutoff, "measurements": recent, "sha256": digest(recent)}
        fields = {"issue_observations": rows}
    else:
        fields = measure(directory, result, edges, app["deadline_s"], app["history_bin_s"])
    frozen = fields | {"execution_identity": result["identity"]}
    write(filename, frozen)
    return frozen | {"manifest": result}


def _run_probe(task):
    directory, replay, spec, plan, control = task
    try:
        run = execute(directory, replay, spec)
    except (ValueError, OSError, RuntimeError) as error:
        return {"status": "technical_failure", "reason": str(error), "identity": None,
                "case_id": plan["case_id"]}
    data = run["physical"]
    issue = str(plan["issue_s"])
    matched = all(data[key][issue] == control[key][issue] for key in ("state_hashes", "prefix_hashes"))
    outcome = {"case_id": plan["case_id"], "status": data["status"] if matched else "prefix_mismatch",
               "matched_prefix": matched, "identity": run["identity"], "physical": data,
               "run_files": run["files"]}
    if outcome["status"] != "valid":
        return outcome
    trace = read_trace(output_file(directory, run, "battery.xml.gz"))
    reserve = plan["reserve_wh"]
    capacity = plan["capacity_wh"]
    energy = [tick.signed_wh for tick in trace]
    last = data["tripinfo_delta_wh"]
    energy.append(last["gross_terminal_increment"] - last["regen_terminal_increment"])
    required = float(reserve)
    for sample in reversed(energy):
        required = max(reserve, required + sample)
        if required > capacity:
            required = None
            break
    outcome |= {
        "actual_margin_wh": data["minimum_wh"] - reserve,
        "actual_arrival_s": data["arrival_s"],
        "trace_threshold_wh": required,
        "experienced_feasible": data["minimum_wh"] >= reserve and data["arrival_s"] <= plan["deadline_s"],
        "trace_sha256": digest(energy),
        "trace_samples": len(energy),
    }
    return outcome


def _controls(root, raw, geometry, app, replay, roads):
    route_paths = {key: root / value for key, value in geometry["demands"].items()}
    for key, path in route_paths.items():
        require(path.is_file() and checksum(path) == geometry["demand_sha256"][key], f"missing or changed {key} demand")
    tasks, keys, rows = [], [], {}
    end_issue = max(app["issues_s"])
    for draw in app["draws"]:
        seed, name = draw["seed"], draw["id"]
        destination = raw / "demand" / (name + ".rou.xml")
        demand = _demand(route_paths[draw["condition"]], destination, seed, app["demand_jitter_s"])
        base = {"network": str(root / geometry["network"]), "demand": str(destination),
                "network_sha256": geometry["network_sha256"], "demand_sha256": demand["sha256"],
                "seed": seed + 1, "draw": name}
        if draw["split"] == "fitting":
            arms = [("R", app["deadline_s"], [])]
        else:
            arms = [(arm, end_issue, app["issues_s"]) for arm in app["arms"]]
        for arm, end, issues in arms:
            spec = base | {"end": end, "state_at": issues, "event": geometry["events"][arm],
                           "measure_edges": sorted(roads)}
            tasks.append((raw / "control" / f"{name}-{arm}", replay, spec, set(roads), issues, app))
            keys.append((name, arm))
        rows[name] = {"spec": base, "demand": demand}
    with ThreadPoolExecutor(max_workers=app["workers"]) as pool:
        controls = dict(zip(keys, pool.map(_control, tasks), strict=True))
    return controls, rows


def _prediction(root, raw, topo, app, replay, protocol, control, draws, geometry, dependencies):
    plans, maps, updates, forecasts = [], [], [], []
    field = CostField(topo, app, replay["vehicle"])
    for draw_no, draw in enumerate(row for row in app["draws"] if row["split"] == "validation"):
        name, condition = draw["id"], draw["condition"]
        train = [row["id"] for row in app["draws"] if row["split"] == "fitting" and row["condition"] == condition]
        history = mean_history([control[fit, "R"] for fit in train])
        origins = sorted(topo["origins"])
        for arm in app["arms"]:
            view = control[name, arm]["issue_observations"]
            event = geometry["events"][arm]
            if event:
                event = event[0] | {"edges": geometry["corridors"][arm]["edges"]}
            before = index = None
            for issue_no, issue in enumerate(app["issues_s"]):
                moment = view[str(issue)]
                fields = {}
                after, support = field.issue(issue, history, moment["measurements"], event, before, fields)
                forecast_id = f"{name}-{arm}-{issue}"
                raw_path = raw / "fields" / (forecast_id + ".json.gz")
                raw_path.parent.mkdir(parents=True, exist_ok=True)
                body = fields | {"arcs": [[i, arc.source, arc.target, arc.samples] for i, arc in sorted(after.items())]}
                temporary = raw_path.with_suffix(".pending")
                with temporary.open("wb") as handle:
                    with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as archive:
                        archive.write(json.dumps(body, separators=(",", ":")).encode())
                temporary.replace(raw_path)
                del body, fields
                forecast = {
                    "id": forecast_id, "draw": name, "arm": arm, "issue_s": issue,
                    "forecast_issue_utc": (datetime.fromisoformat(app["synthetic_start_utc"]) +
                                           timedelta(seconds=issue)).astimezone(timezone.utc).isoformat(),
                    "cutoff_s": moment["cutoff"], "current_sha256": moment["sha256"], "fitting_draws": train,
                    "history_sha256": digest(history), "parameters_sha256": digest([app, replay["vehicle"]]),
                    "field_sha256": field.fingerprint(after), "support": support, "arcs": len(after),
                    "raw_relative_path": raw_path.relative_to(root).as_posix(), "raw_sha256": checksum(raw_path),
                }
                forecasts.append(forecast)
                if before is None:
                    index = Index(field.graph(after), app["max_k"])
                else:
                    t0 = perf_counter_ns()
                    patch = differences(before, after)
                    diff_ns = perf_counter_ns() - t0
                    t0 = perf_counter_ns()
                    stats = index.apply(patch)
                    update_ns = perf_counter_ns() - t0
                    t0 = perf_counter_ns()
                    fresh = Index(index.graph, app["max_k"])
                    rebuild_ns = perf_counter_ns() - t0
                    require(index.rows == fresh.rows, "application repair does not equal full build")
                    updates.append({"forecast": forecast_id, "diff_ns": diff_ns, "update_ns": update_ns,
                                    "rebuild_ns": rebuild_ns, "states": len(field.states), **asdict(stats)})
                    del fresh, patch
                before = after
                for origin in origins:
                    state = field.state(f"start:{origin}", (issue - field.grid.start_s) // field.grid.step_s)
                    values = index.labels(state)
                    maps.append({"forecast": forecast_id, "draw": name, "arm": arm, "issue_s": issue, "origin": origin,
                                 "xy": topo["origins"][origin], "thresholds_wh": [item.need_wh for item in values],
                                 "sites": [topo["sites"][item.site]["site"] for item in values]})
                for slot, offset in enumerate(app["near_threshold_wh"]):
                    origin = origins[(draw_no + issue_no + slot * 3) % len(origins)]
                    state = field.state(f"start:{origin}", (issue - field.grid.start_s) // field.grid.step_s)
                    values = index.labels(state)
                    desired_rank = 1 + (draw_no + slot + issue_no) % app["max_k"]
                    record = {"case_id": f"{forecast_id}-{slot}", "draw": name, "arm": arm, "origin": origin,
                              "desired_rank": desired_rank, "issue_s": issue, "deadline_s": field.grid.deadline_s,
                              "forecast": forecast_id, "condition": condition, "target_offset_wh": offset,
                              "reserve_wh": field.grid.reserve_wh, "capacity_wh": field.grid.capacity_wh}
                    if len(values) < desired_rank:
                        plans.append(record | {"status": "no_route"})
                        continue
                    candidate = values[desired_rank - 1]
                    witness = index.witness(state, candidate.site)
                    battery = min(field.grid.capacity_wh, max(1, candidate.need_wh + offset))
                    location = topo["sites"][candidate.site]
                    plans.append(record | {
                        "status": "planned", "site": location["site"], "path_edges": field.physical_path(witness),
                        "destination_pos_m": location["arrival_pos_m"],
                        "forecast_threshold_wh": candidate.need_wh, "battery_wh": battery,
                        "predicted_feasible": battery >= candidate.need_wh,
                        "predicted_arrival_s": witness["arrival_s"],
                        "predicted_margin_wh": predicted_minimum(index.graph, witness, battery) - field.grid.reserve_wh,
                        "witness_arc_ids": witness["arc_ids"],
                        "forecast_sha256": forecast["field_sha256"],
                    })
            del index, before, after
    layout = {"roads": topo["roads"], "turns": [[*key, value] for key, value in sorted(topo["turns"].items())],
              "origins": topo["origins"], "sites": topo["sites"]}
    write(raw / "topology.json", layout)
    return {"schema": 1, "protocol_sha256": digest(protocol), "dependencies": dependencies, "plans": plans,
            "maps": maps, "updates": updates, "forecasts": forecasts, "sites": topo["sites"],
            "topology_sha256": digest(layout), "n_roads": len(topo["roads"]), "n_turns": len(topo["turns"]),
            "fitting": {name: row["execution_identity"] for (name, arm), row in control.items()
                        if row.get("entry_profiles") is not None}}


def run_application(root, config_path, output_path="results/final"):
    root = Path(root).resolve()
    config, protocol = load_protocol(root, config_path)
    app = config["application"]
    geometry = read(root / config["geometry"])
    replay = {key: config[key] for key in ("vehicle", "physics", "binary_version")} | {
        "experiment": {"max_run_seconds": app["timeout_seconds"]}
    }
    output = campaign_output(root, output_path)
    if (output / "output_manifest.json").exists():
        raise ValueError("sealed release exists; select another simulator output directory")
    raw = output / "raw/application"
    if shutil.disk_usage(root).free < app["minimum_free_bytes"]:
        raise MemoryError("insufficient free disk for frozen simulator panel")
    network = root / geometry["network"]
    require(network.is_file() and checksum(network) == geometry["network_sha256"], "missing or changed Casablanca network")
    topo = topology(network, geometry, root / config["inventory"])
    controls, draws = _controls(root, raw, geometry, app, replay, topo["roads"])
    binary_sha = checksum(load_sumo())
    dependencies = {
        "network": geometry["network_sha256"], "sumo": binary_sha,
        "measurements": {f"{name}-{arm}": digest({k: v for k, v in row.items() if k != "manifest"})
                         for (name, arm), row in controls.items()},
        "implementation": {name: checksum(Path(__file__).with_name(name)) for name in
                           ("casablanca.py", "forecast.py", "sumo_replay.py", "sumo_trace.py",
                            "sumo_observations.py", "index.py")},
    }
    sealed_plan = output / "application_plan.json"
    if sealed_plan.exists():
        envelope = read(sealed_plan)
        seal = envelope["sha256"]
        plan = envelope["plan"]
        require(seal == digest(plan) and plan["dependencies"] == dependencies, "frozen application plan drift")
        require(all(checksum(root / row["raw_relative_path"]) == row["raw_sha256"] for row in plan["forecasts"]),
                "frozen raw forecast drift")
    else:
        plan = _prediction(root, raw, topo, app, replay, protocol, controls, draws, geometry, dependencies)
        seal = digest(plan)
        write(sealed_plan, {"sha256": seal, "plan": plan})
    tasks = []
    for row in plan["plans"]:
        if row["status"] != "planned":
            continue
        baseline = controls[row["draw"], row["arm"]]["manifest"]["physical"]
        spec = draws[row["draw"]]["spec"] | {
            "rows_sha256": seal, "request": row["issue_s"], "state_at": [row["issue_s"]],
            "end": row["deadline_s"] + app["follow_up_s"], "edges": row["path_edges"],
            "soc": row["battery_wh"] / row["capacity_wh"], "event": geometry["events"][row["arm"]],
            "arrival_pos": str(row["destination_pos_m"]), "expected_arrival_m": row["destination_pos_m"],
        }
        tasks.append((raw / "probe" / row["case_id"], replay, spec, row, baseline))
    results = [{"case_id": row["case_id"], "status": row["status"]} for row in plan["plans"] if row["status"] != "planned"]
    with ThreadPoolExecutor(max_workers=app["workers"]) as pool:
        results.extend(pool.map(_run_probe, tasks))
    write(output / "application_outcomes.json", {
        "plan_sha256": seal, "binary_sha256": binary_sha, "outcomes": sorted(results, key=lambda row: row["case_id"]),
        "controls": {f"{name}-{arm}": {"identity": value["manifest"]["identity"],
                                      "physical": value["manifest"]["physical"], "files": value["manifest"]["files"]}
                     for (name, arm), value in sorted(controls.items())},
    })
    return {"planned": len(plan["plans"]), "executed": len(tasks),
            "valid": sum(row["status"] == "valid" for row in results), "plan_sha256": seal}
