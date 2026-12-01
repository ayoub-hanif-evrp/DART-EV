"""Preparation, freeze, and execution of the corrected Casablanca study."""

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import gc
import gzip
import json
import shutil
from statistics import median
from time import perf_counter_ns

import yaml

from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.schema import checksum, digest, read, write
from .models import Field, METHODS, collect, fit_motion
from .expansion import Footprint, IndexLimit, run_query
from .replay import case_plan, control_specs, load_run, run_controls, run_probes


def fitting(raw, study, config):
    grouped = defaultdict(list)
    flows = []
    for path in sorted((raw / "fit/control").glob("*/movements.json")):
        record = read(path)
        draw = int(path.parent.name.split("-")[1]) - 1
        condition = "normal" if draw % 2 == 0 else "rush_hour"
        grouped[condition].extend(record["movements"])
        flows.append({"draw": path.parent.name, "condition": condition, **record["flow"]})
    cases = read(raw / "fit/outcomes.json")
    return {
        "traffic": {group: collect(rows, config["bin_s"]) for group, rows in grouped.items()},
        "motion": fit_motion(cases, study), "flow": flows,
        "movement_counts": {group: len(rows) for group, rows in grouped.items()},
    }


def predict(field, route, capacity, initial_soc, step, method, *, details=False):
    traffic, energy, default_grid = METHODS[method]
    return field.path(route["edges"], route["arrival_pos_m"], default_grid if method == "old" else step,
                      traffic, energy, capacity * initial_soc, details=details)


def tuning(root, design):
    root = Path(root).resolve()
    output = root / "results/corrected"
    raw = output / "raw"
    settings, config = design["generation"], design["models"]
    geometry, replay = load_run(root, output, settings)
    topology = geometry["study"]
    fit = fitting(raw, topology, config)
    footprint = Footprint(topology)
    cases = read(raw / "tune/outcomes.json")
    results, resolution = [], []
    for case in cases:
        if case["status"] != "valid":
            continue
        observed = read(raw / "tune/control" / (case["draw"]+"-R") / "movements.json")
        field = Field(topology, config, replay["vehicle"], fit, observed["movements"], case["condition"],
                      case["issue_s"])
        physical = case["physical"]
        for name in METHODS:
            predicted = predict(field, case["route"], replay["vehicle"]["capacity_wh"], case["initial_soc"], 2, name)
            results.append({"case": case["id"], "method": name,
                            "arrival_error_s": predicted["elapsed_s"]-(physical["arrival_s"]-case["issue_s"]),
                            "margin_error_wh": predicted["min_wh"]-physical["minimum_wh"],
                            "net_error_wh": predicted["net_wh"]-physical["net_wh"]})
        for step in [0, *config["grid_seconds"]]:
            estimate = field.path(case["route"]["edges"], case["route"]["arrival_pos_m"], step, "recent", "motion")
            resolution.append({"case": case["id"], "grid_s": step, "route": case["route"]["id"],
                               "moves": len(case["route"]["edges"]), "padding_s": estimate["padding_s"],
                               "threshold_wh": estimate["threshold_wh"], "model_elapsed_s": estimate["elapsed_s"],
                               "actual_elapsed_s": physical["arrival_s"] - case["issue_s"]})
    # Size exactly the same one-origin 600-second request on all four grids.
    first = cases[0]
    obs = read(raw / "tune/control" / (first["draw"]+"-R") / "movements.json")
    indexes = []
    for step in config["grid_seconds"]:
        field = Field(topology, config, replay["vehicle"], fit, obs["movements"], first["condition"], first["issue_s"])
        started = perf_counter_ns()
        try:
            query, timing = run_query(field, footprint, [first["route"]["origin"]], 600, step,
                                      config["resolution_rule"])
            indexes.append({"grid_s": step, "status": "ok", "query": query, "process_peak_mib": _memory()/2**20,
                            **timing})
        except IndexLimit as error:
            indexes.append({"grid_s": step, "status": "resource_limit", "states": error.states, "arcs": error.arcs,
                            "cost_state_ms": (perf_counter_ns()-started)/1e6, "process_peak_mib": _memory()/2**20})
        print("grid", step, indexes[-1]["status"], indexes[-1]["states"], indexes[-1]["arcs"], flush=True)
        gc.collect()
    for path in resolution:
        ref = next(row for row in resolution if row["case"] == path["case"] and row["grid_s"] == 0)
        path["elapsed_minus_continuous_s"] = path["model_elapsed_s"] - ref["model_elapsed_s"]
        path["threshold_minus_continuous_wh"] = path["threshold_wh"] - ref["threshold_wh"]
    write(output / "development.json", {
        "predictions": results, "resolution": resolution, "indexes": indexes, "fit_counts": fit["movement_counts"],
        "motion": {key:value for key,value in fit["motion"].items() if key != "boundary_mps"},
        "fitting_controls": fit["flow"], "status": dict(Counter(row["status"] for row in cases)),
    })
    for method in METHODS:
        selected = [x for x in results if x["method"] == method]
        print(method, *(round(median(abs(row[k]) for row in selected), 2) for k in
                        ("arrival_error_s", "margin_error_wh", "net_error_wh")), flush=True)


def load_lock(root, *, runtime=False):
    root = Path(root).resolve()
    path = root / "configs/corrected_protocol.yaml"
    lock = read(root / "configs/corrected_protocol.lock.json")
    for file, expected in lock["inputs"].items():
        if checksum(root / file) != expected:
            raise ValueError(f"frozen correction input changed: {file}")
    if runtime:
        for file, expected in lock["runtime_inputs"].items():
            if checksum(root / file) != expected:
                raise ValueError(f"frozen simulator input changed: {file}")
    return yaml.safe_load(path.read_text(encoding="utf-8")), lock


def _compact_case(item):
    return {key: value for key, value in item.items() if key not in {"ticks"}}


def _policy_menu(field, topology, case, method, step):
    site_options = {}
    fixed = case["route"]["origin"]
    size = field.vehicle["capacity_wh"]
    for route in topology["routes"]:
        if route["origin"] != fixed:
            continue
        data = predict(field, route, size, case["initial_soc"], step, method)
        if data["elapsed_s"] <= case["budget_s"] and data["min_wh"] >= field.config["reserve_wh"]:
            key = data["threshold_wh"], data["elapsed_s"], route["id"]
            if route["site"] not in site_options or key < site_options[route["site"]][0]:
                site_options[route["site"]] = key, route, data
    if not site_options:
        return None
    return min(site_options.values(), key=lambda row: row[0])[1:]


def seal_cases(root, protocol, lock, controls, jobs, fit, geometry, replay):
    output = root / "results/corrected"
    settings, config = protocol["generation"], protocol["models"]
    topology = geometry["study"]
    plans = case_plan(topology, settings, jobs, "test")
    fields = {}
    predictions, details, policy = [], [], []
    for plan in plans:
        key = plan["draw"], plan["arm"], plan["issue_s"]
        if key not in fields:
            event = None if key[1] == "R" else topology["corridors"][key[1]]
            obs = controls["-".join(key[:2])]["movements"]
            fields[key] = Field(topology, config, replay["vehicle"], fit, obs, plan["condition"], key[2], event)
        field = fields[key]
        capacity = replay["vehicle"]["capacity_wh"]
        for method in METHODS:
            predicted = predict(field, plan["route"], capacity, plan["initial_soc"], protocol["fixed_grid_s"], method,
                                details=(plan["id"] == protocol["trace_case"] and method == protocol["active_method"]))
            if predicted["path_trace"]:
                details.extend(predicted["path_trace"])
            predicted.pop("path_trace")
            predictions.append({"case": plan["id"], "method": method, **predicted})
        if plan["slot"] == 0 and plan["draw"] in protocol["selected_draws"]:
            for method in ("old", "free_distance", protocol["active_method"]):
                selected = _policy_menu(field, topology, plan, method, protocol["fixed_grid_s"])
                selection = {key: value for key, value in plan.items() if key != "route"} | {
                    "id": plan["id"]+"-selected-"+method, "method": method, "scope": "selected_menu",
                    "origin": plan["route"]["origin"],
                }
                if selected is None:
                    policy.append(selection | {"no_witness": True})
                else:
                    route, forecast = selected
                    forecast.pop("path_trace")
                    policy.append(selection | {"route": route})
                    predictions.append({"case": selection["id"], "method": method, **forecast})
    accesses = []
    footprint = Footprint(topology)
    for job in jobs:
        name, arm = job["draw"], job["arm"]
        if name not in protocol["access_draws"]:
            continue
        for issue in settings["issue_s"]:
            field = fields[name, arm, issue]
            start = perf_counter_ns()
            key = {"draw": name, "arm": arm, "condition": job["condition"], "issue_s": issue,
                   "budget_s": protocol["access_budget_s"], "grid_s": protocol["access_grid_s"]}
            scheduled = issue == settings["issue_s"][job["index"] % 2]
            origin = topology["origins"][job["index"] % len(topology["origins"])]
            selection = key | {
                "id": f"{name}-{arm}-index-{issue}", "scope": "selected_index", "method": protocol["active_method"],
                "initial_soc": .12, "origin": origin, "deadline_s": issue+key["budget_s"],
            }
            try:
                index_rows, metrics = run_query(field, footprint, topology["origins"], key["budget_s"],
                                                key["grid_s"], config["resolution_rule"],
                                                traffic=METHODS[protocol["active_method"]][0])
                accesses.append(key | {"status": "ok", "queries": index_rows, **metrics})
            except IndexLimit as error:
                accesses.append(key | {"status": "resource_limit", "queries": [], "states": error.states,
                                       "arcs": error.arcs, "cost_state_ms": (perf_counter_ns()-start)/1e6})
                if scheduled:
                    policy.append(selection | {"predeclared_status": "resource_limit"})
                continue
            query = next(row for row in index_rows if row["origin"] == origin)
            if not scheduled:
                continue
            if not query["threshold_wh"] or query["threshold_wh"][0] > .12*replay["vehicle"]["capacity_wh"]:
                policy.append(selection | {"no_witness": True})
            else:
                site = topology["stations"][query["sites"][0]]
                path = query["paths"][0]
                travelled = sum(topology["roads"][e][0] for e in path[:-1]) + site["arrival_pos_m"]
                travelled += sum(topology["turns"][a][b][0] for a,b in zip(path,path[1:]))
                route = {"id": selection["id"]+"-witness", "origin": origin, "site": site["site"],
                         "station_edge": site["edge"], "arrival_pos_m": site["arrival_pos_m"],
                         "edges": path, "metres": travelled}
                policy.append(selection | {"route": route})
                pred = predict(field, route, replay["vehicle"]["capacity_wh"], selection["initial_soc"],
                               key["grid_s"], protocol["active_method"])
                pred.pop("path_trace")
                if abs(pred["threshold_wh"]-query["threshold_wh"][0]) > 1e-6 or pred["elapsed_s"] > key["budget_s"]:
                    raise ValueError("indexed witness disagrees with its fixed movement replay")
                predictions.append({"case": selection["id"], "method": protocol["active_method"], **pred})
    metadata = {"protocol_sha256": digest(lock), "control_hashes": {
        key: {"manifest": row["manifest_sha256"], "movements": digest(row["movements"]),
              "execution_identity": row["execution_identity"]} for key, row in controls.items()},
                "station_sites": [x["site"] for x in topology["stations"]], "trace_case": protocol["trace_case"]}
    frozen = {"plans": plans+policy, "predictions": predictions, "detail": details,
              "accessibility": accesses, "metadata": metadata}
    write(output / "forecast_seal.json", {"sha256": digest(frozen), "evidence": frozen,
                                         "sealed_utc": datetime.now(timezone.utc).isoformat()})
    return frozen


def confirm(root):
    root = Path(root).resolve()
    protocol, lock = load_lock(root, runtime=True)
    output = root / "results/corrected"
    settings, config = protocol["generation"], protocol["models"]
    if shutil.disk_usage(root).free < settings["min_free_bytes"]:
        raise MemoryError("free storage below the frozen simulation floor")
    geometry, replay = load_run(root, output, settings)
    raw = output / "raw/test"
    jobs = control_specs(root, raw, geometry, settings, "test")
    controls = run_controls(raw, replay, geometry["study"], jobs, settings["worker_count"])
    if (output / "forecast_seal.json").exists():
        stored = read(output / "forecast_seal.json")
        frozen = stored["evidence"]
        if stored["sha256"] != digest(frozen) or frozen["metadata"]["protocol_sha256"] != digest(lock):
            raise ValueError("forecast seal changed")
        for key, row in controls.items():
            if row["manifest_sha256"] != frozen["metadata"]["control_hashes"][key]["manifest"]:
                raise ValueError("sealed observations changed")
    else:
        fit = fitting(output / "raw", geometry["study"], config)
        frozen = seal_cases(root, protocol, lock, controls, jobs, fit, geometry, replay)
    used = run_probes(raw, replay, frozen["plans"], jobs, controls, settings)
    zipped = gzip.compress(json.dumps(used, separators=(",", ":"), sort_keys=True).encode(), mtime=0)
    (output / "traces.json.gz").write_bytes(zipped)
    write(output / "outcomes.json", {"forecast_sha256": digest(frozen), "results": [_compact_case(row) for row in used],
                                     "control_flow": {k:v["flow"] for k,v in controls.items()}})
    print("confirmed", dict(Counter((r["scope"]+"/"+r["status"]) for r in used)), flush=True)
