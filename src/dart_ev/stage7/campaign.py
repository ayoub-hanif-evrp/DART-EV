"""Restartable design screens and campaign execution with matched controls."""

from __future__ import annotations

import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from dart_ev.stage7.common import OUTPUT, RAW, ROOT, read, require, save, sha
from dart_ev.stage7.design import draw_plan, prepare_demand
from dart_ev.stage7.observations import measure
from dart_ev.stage7.runner import execute


def config_expt(config):
    return config["experiment"]


def make_spec(geometry, draw, arm, config, kind, route=None, soc=None):
    exp = config_expt(config)
    req, cutoff = exp["request_s"], exp["cutoff_s"]
    spec = {"network": str(ROOT / geometry["network"]), "network_sha256": geometry["network_sha256"],
            "demand": str(ROOT / draw["file"]), "demand_sha256": draw["sha256"], "seed": draw["behavior_seed"],
            "event": geometry["events"][arm], "draw": draw["draw"], "arm": arm, "kind": kind, "request": req}
    if kind == "stopped":
        spec |= {"end": cutoff, "state_at": [cutoff], "measure_edges": sorted(geometry["geometry"])}
    elif kind == "full":
        longer = draw["split"] in {"screen", "engineering"} or (draw["split"] == "training" and arm == "R")
        spec |= {"end": req+exp["loss_horizon_s"] if longer else req, "state_at": [cutoff, req],
                 "measure_edges": sorted(geometry["geometry"]) if longer else []}
    else:
        require(route is not None, "probe lacks a route")
        spec |= {"end": req+exp["loss_horizon_s"], "state_at": [cutoff, req], "edges": route["edges"],
                 "expected_arrival_m": route["dest_pos_m"], "route": route["route"]}
    if soc is not None:
        spec["soc"] = soc
    return spec


def run_home(geometry, draw, arm, name):
    return RAW / geometry["version"] / draw["draw"] / arm / name


def budget(config):
    free = shutil.disk_usage(ROOT)
    require(free.free >= free.total * config_expt(config)["min_free_fraction"],
            f"working disk reserve would be violated: {free.free} bytes available")


def batch(config, tasks, *, retry=False):
    output = {}
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=config_expt(config)["workers"]) as executor:
        def one(task):
            path, spec = task
            budget(config)
            for index in range(3 if retry else 1):
                try:
                    return execute(path, config, spec)
                except (ValueError, OSError, RuntimeError) as exc:
                    if not retry or index == 2 or len(list(path.glob("attempt-*"))) >= 3:
                        return {"physical": {"status": "missing", "reason": str(exc)}, "files": {}, "spec": spec}
        futures = {executor.submit(one, task): task[0] for task in tasks}
        for idx, future in enumerate(as_completed(futures), 1):
            path = futures[future]
            output[path] = future.result()
            if idx % 12 == 0 or idx == len(tasks):
                last = output[path]["physical"]["status"]
                print(f"{idx}/{len(tasks)} {last} {path.name} ({time.monotonic()-started:.1f}s)", flush=True)
    return output


def controls(geometry, config, draws, arms, *, retry=False):
    targets = {}
    tasks = []
    for draw in draws:
        for arm in arms:
            cases = {}
            for kind in ("stopped", "full"):
                path = run_home(geometry, draw, arm, kind)
                tasks.append((path, make_spec(geometry, draw, arm, config, kind)))
                cases[kind] = path
            targets[draw["draw"], arm] = cases
    finished = batch(config, tasks, retry=retry)
    result = {}
    cutoff = str(config_expt(config)["cutoff_s"])
    clock = config_expt(config)["profile_bin_s"]
    for (draw, arm), cases in targets.items():
        stopped, full = (finished[cases[k]] for k in ("stopped", "full"))
        require(stopped["physical"]["status"] == full["physical"]["status"] == "control",
                f"control missing at {draw}/{arm}: {[stopped['physical'], full['physical']]}")
        for field in ("state_hashes", "prefix_hashes"):
            require(stopped["physical"][field][cutoff] == full["physical"][field][cutoff],
                    f"matched control cutoff differs at {draw}/{arm}/{field}")
        current = measure(cases["stopped"], stopped, set(geometry["geometry"]), int(cutoff), clock)
        predict_safe = {key: current[key] for key in ("current", "cutoff_s", "horizon_s")}
        protected = {"stopped_identity": stopped["identity"], "stopped_files": stopped["files"],
                     "view": predict_safe}
        save(cases["stopped"] / "forecast-view.json", protected)
        if full["spec"]["measure_edges"]:
            complete = measure(cases["full"], full, set(geometry["geometry"]), int(cutoff), clock)
            save(cases["full"] / "profile-view.json", complete)
        result[draw, arm] = {"stopped": stopped, "full": full}
    return result


def probes(geometry, config, draws, arms, routes, matched, *, retry=False):
    tasks = [(run_home(geometry, draw, arm, route["route"]),
              make_spec(geometry, draw, arm, config, "probe", route))
             for draw in draws for arm in arms for route in routes]
    completed = batch(config, tasks, retry=retry)
    return audited_rows(geometry, config, completed, matched)


def audited_rows(geometry, config, completed, matched):
    result = []
    req = str(config_expt(config)["request_s"])
    for path, run in sorted(completed.items()):
        spec = run["spec"]
        physical = run["physical"]
        master = matched[spec["draw"], spec["arm"]]["full"]["physical"]
        if physical["status"] != "missing":
            for name in ("state_hashes", "prefix_hashes"):
                require(physical[name][req] == master[name][req],
                        f"predecision {name} mismatch: {path.relative_to(RAW)}")
        result.append({"draw": spec["draw"], "arm": spec["arm"], "route": spec["route"],
                       "directory": path.relative_to(ROOT).as_posix(), "run_identity": run.get("identity"),
                       "attempts": len(list(path.glob("attempt-*"))), "bytes": sum((path / f).stat().st_size for f in run["files"]),
                       "wall_s": ((datetime.fromisoformat(run["ended_utc"])-datetime.fromisoformat(run["started_utc"])).total_seconds()
                                  if "ended_utc" in run else None),
                       "status": physical["status"], "physical": physical})
    return result


def draws_for(geometry, config, split):
    require(split != "test", "test demands require the sealed evaluation phase")
    return [prepare_demand(geometry, row, config_expt(config)["jitter_s"])
            for row in draw_plan(config_expt(config)) if row["split"] == split]


def pilot(geometry, config):
    controls_dir = RAW / geometry["version"]
    exp = config_expt(config)
    require(sha(ROOT / geometry["network"]) == geometry["network_sha256"], "network altered")
    draws = draws_for(geometry, config, "screen")
    arms = ("R", "U1", "U2")
    master = controls(geometry, config, draws, arms)
    readings = []
    for draw in draws:
        for arm in ("U1", "U2"):
            corridor = geometry["corridors"][arm]["edges"]
            r = read(controls_dir / draw["draw"] / "R" / "stopped/forecast-view.json")["view"]["current"]
            u = read(controls_dir / draw["draw"] / arm / "stopped/forecast-view.json")["view"]["current"]
            def sum_field(rows, offset, corridor=corridor):
                return sum(rows[ident][offset] for ident in corridor)
            r_weight, u_weight = sum_field(r, 0), sum_field(u, 0)
            speed_r = sum_field(r, 1)/r_weight if r_weight else None
            speed_u = sum_field(u, 1)/u_weight if u_weight else None
            traversals_r, traversals_u = sum_field(r, 2), sum_field(u, 2)
            readings.append({"draw": draw["draw"], "arm": arm, "archetype": draw["archetype"],
                             "observed_weight_r": r_weight, "observed_weight_u": u_weight,
                             "weighted_speed_r": speed_r, "weighted_speed_u": speed_u,
                             "complete_passages_r": traversals_r, "complete_passages_u": traversals_u,
                             "traversal_s_r": sum_field(r, 3)/traversals_r if traversals_r else None,
                             "traversal_s_u": sum_field(u, 3)/traversals_u if traversals_u else None,
                             "lane_schedule": master[draw["draw"], arm]["full"]["physical"]["settings"]})
    routes = [r for r in geometry["routes"] if not r["heldout_origin"]]
    subset = []
    for origin in geometry["origins"]:
        options = [r for r in routes if r["origin"] == origin]
        if options:
            subset.extend([min(options, key=lambda r:r["external_m"]), max(options, key=lambda r:r["external_m"])])
    labels = probes(geometry, config, draws[:1], ("R", "U1"), subset, master)
    valid = [r for r in labels if r["status"] == "valid"]
    report = {"split": "engineering-screen", "draws": draws, "controls": len(draws)*6, "readings": readings,
              "labels": labels, "route_statuses": {key: sum(row["status"] == key for row in labels)
                                                   for key in ("valid", "missing", "censored", "invalid")},
              "requested_probes": len(labels), "valid": len(valid)}
    save(OUTPUT / f"pilot-{geometry['version']}.json", report)
    print("Physical design screen", len(valid), "valid probes", "of", len(labels), exp["cutoff_s"], flush=True)
    return report
