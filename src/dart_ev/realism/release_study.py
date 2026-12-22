"""Frozen, independent selected-route validation and practical horizon probes."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

import yaml

from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.schema import checksum, digest, read, write
from .expansion import IndexLimit
from .models import Field
from .online import OnlineFootprint, OnlineIndex, millis
from .replay import control_specs, run_controls, run_probes
from .study import fitting

ROOT = Path(".")
SOURCE = ROOT/"results/source"
WORK = ROOT/"tmp/final-release"
DESIGN = ROOT/"configs/release.yaml"
LOCK = ROOT/"configs/release.lock.json"
ACTIVE_AMENDMENT = ROOT/"configs/release_active_amendment_01.json"


def read_yaml(file):
    return yaml.safe_load(file.read_text(encoding="utf-8"))


def archive_root():
    """Resolve the Casablanca simulation archive.

    Precedence:
    1. ``DART_EV_ARCHIVES`` — if set, this directory is the archive root
       containing ``network.json`` (portable, documented override).
    2. ``LOCALAPPDATA`` / ``release.yaml`` ``archive`` relative path
       (historical Windows fallback).
    """
    override = os.environ.get("DART_EV_ARCHIVES")
    if override:
        root = Path(override)
        if not (root / "network.json").is_file():
            raise FileNotFoundError(
                f"DART_EV_ARCHIVES={override!r} is set but {root / 'network.json'} "
                "is missing. Point DART_EV_ARCHIVES at the directory that contains "
                "network.json (the realism-correction raw archive)."
            )
        return root
    local = os.environ.get("LOCALAPPDATA")
    release = read_yaml(DESIGN)
    if not local:
        raise FileNotFoundError(
            "Casablanca archive not found. Set DART_EV_ARCHIVES to the directory "
            "containing network.json, or on Windows restore "
            f"%LOCALAPPDATA%/{release['archive']}."
        )
    archived = Path(local) / release["archive"]
    if not (archived / "network.json").is_file():
        raise FileNotFoundError(
            f"Expected archive at {archived} (network.json missing). "
            "Set DART_EV_ARCHIVES to a reconstructed archive directory."
        )
    return archived


def inputs():
    release = read_yaml(DESIGN)
    prior = read_yaml(ROOT/"configs/corrected_protocol.yaml")
    archived = archive_root()
    topology = read(archived/"network.json")
    full = read(ROOT/"datasets/casablanca_sumo/geometry.json")
    full["study"] = topology
    old = read_yaml(ROOT/"configs/experiment.yaml")
    replay = {k:old[k] for k in ("vehicle","physics","binary_version")} | {
        "experiment":{"max_run_seconds":prior["generation"]["max_replay_seconds"]}}
    return release,prior,archived,topology,full,replay


def prepared(inp):
    _,prior,archive,topology,_,replay = inp
    source = WORK/"fitted.json"
    if not source.exists():
        fit = fitting(archive,topology,prior["models"])
        serialized = {condition:[[list(key),v] for key,v in values.items()]
                      for condition,values in fit["traffic"].items()}
        write(source,fit | {"traffic":serialized})
    interim = read(source)
    fit = interim | {"traffic":{condition:{tuple(k):v for k,v in pairs} for condition,pairs in interim["traffic"].items()}}
    return fit,prior["models"],replay["vehicle"]


def freeze():
    inp = inputs()
    release,_,archive,*_ = inp
    prepared(inp)
    previous = read(ROOT/"configs/corrected_protocol.lock.json")["runtime_inputs"]
    archived = {path.removeprefix("results/corrected/raw/"):sha for path,sha in previous.items()}
    for path,sha in archived.items():
        if checksum(archive/path)!=sha:
            raise ValueError(f"archived fitting/profiling input changed: {path}")
    files = [DESIGN,ROOT/"configs/experiment.yaml",ROOT/"configs/corrected_protocol.yaml",
             ROOT/"datasets/casablanca_sumo/geometry.json",ROOT/"docs/release_protocol.md"]
    files += sorted((ROOT/"src/dart_ev/realism").glob("*.py"))
    files += sorted((ROOT/"src/dart_ev/incremental").glob("*.py"))
    lock = {"schema":1,"inputs":{path.as_posix():source_hash(path) for path in files},"archive_inputs":archived,
            "fit_sha256":checksum(WORK/"fitted.json"),"baseline":release["baseline"]}
    if LOCK.exists() and read(LOCK)!=lock:
        raise ValueError("existing release lock differs")
    write(LOCK,lock)
    print("frozen",digest(lock),"one old training panel, eight independent validation seeds",flush=True)


def source_hash(path):
    if path.suffix in {".py",".yaml",".md"}:
        return sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    return checksum(path)


def locked(runtime=True):
    if not LOCK.exists():
        raise ValueError("freeze the protocol first")
    lock = read(LOCK)
    for name,sha in lock["inputs"].items():
        if source_hash(ROOT/name)!=sha:
            raise ValueError(f"frozen release input changed: {name}")
    if runtime and checksum(WORK/"fitted.json")!=lock["fit_sha256"]:
        raise ValueError("fitted data hash mismatch")
    return lock


def active_locked(runtime=True):
    """Validate active-code reproduction against a versioned lock amendment.

    Historical release inputs remain immutable in ``release.lock.json``.  Active
    compact reproduction can proceed when specific source deltas are explicitly
    approved by a versioned amendment that records old/new hashes and rationale.
    """
    lock = read(LOCK)
    if not ACTIVE_AMENDMENT.exists():
        return locked(runtime=runtime)
    amendment = read(ACTIVE_AMENDMENT)
    parent = amendment.get("parent_lock_sha256")
    lock_sha = digest(lock)
    if parent != lock_sha:
        raise ValueError("active amendment parent lock mismatch")
    approved = amendment.get("approved_changed_inputs", {})
    for name, sha in lock["inputs"].items():
        current = source_hash(ROOT/name)
        if name in approved:
            row = approved[name]
            if row.get("old_sha256") != sha:
                raise ValueError(f"active amendment old hash mismatch: {name}")
            if row.get("new_sha256") != current:
                raise ValueError(f"active amendment new hash mismatch: {name}")
            continue
        if current != sha:
            raise ValueError(f"unapproved frozen release input changed: {name}")
    if runtime and checksum(WORK/"fitted.json") != lock["fit_sha256"]:
        raise ValueError("fitted data hash mismatch")
    return {"lock": lock, "amendment": amendment, "lock_sha256": lock_sha}


def view(inp, condition, issue, event=None, observations=()):
    _,_,_,topology,_,_ = inp
    fit,config,vehicle = prepared(inp)
    return Field(topology,config,vehicle,fit,observations,condition,issue,event)


def route_at(topology, paths, site_idx, origin, name):
    station = topology["stations"][site_idx]
    return {"id":name,"origin":origin,"site":station["site"],"station_edge":station["edge"],
            "edges":paths,"arrival_pos_m":station["arrival_pos_m"],
            "metres":sum(topology["roads"][e][0] for e in paths[:-1])+station["arrival_pos_m"]+
                    sum(topology["turns"][x][y][0] for x,y in zip(paths,paths[1:]))}


def estimate(field, route, grid, charge):
    return field.path(route["edges"],route["arrival_pos_m"],grid,"historical","motion",charge)


def physical_plans(inp, jobs):
    release,_,_,topology,_,_ = inp
    fit,models,vehicle = prepared(inp)
    protocol = release["validation"]
    fp = OnlineFootprint(topology)
    plans,predictions,attempts = [],[],[]
    capacity = vehicle["capacity_wh"]
    deadline = protocol["search_horizon"]
    for job in jobs:
        draw,arm,i = (job[k] for k in ("draw","arm","index"))
        origin = topology["origins"][i]
        issue = protocol["issue_s"][i%2]
        event = None if arm=="R" else topology["corridors"][arm]
        field = Field(topology,models,vehicle,fit,[],job["condition"],issue,event)
        base = {"draw":draw,"arm":arm,"condition":job["condition"],"origin":origin,"issue_s":issue}
        id_ = f"{draw}-{arm}"
        indexed = base | {"id":id_+"-index","scope":"index","budget_s":deadline,"deadline_s":issue+deadline}
        for grid in protocol["search_grids"]:
            started = perf_counter_ns()
            try:
                index = OnlineIndex(fp,field,[origin],deadline,grid,release["limits"])
                metrics = index.build
                row = index.query()[0]
                del index
                attempts.append(indexed | {"grid_s":grid,"status":"ok","answers":row,"ms":millis(started),**metrics})
                break
            except IndexLimit as error:
                attempts.append(indexed | {"grid_s":grid,"status":"resource_limit","ms":millis(started),
                                           "states":error.states,"arcs":error.arcs})
        else:
            row = None
        if row is None:
            plans.append(indexed | {"predeclared_status":"resource_limit"})
        elif not row["sites"]:
            plans.append(indexed | {"no_witness":True})
        else:
            route = route_at(topology,row["paths"][0],row["sites"][0],origin,indexed["id"]+"-route")
            margin = protocol["matched_margin_wh"] * (1 if i%4<2 else -1)
            charge = max(models["reserve_wh"],row["threshold_wh"][0]+margin)
            prediction = estimate(field,route,grid,charge)
            if abs(prediction["threshold_wh"]-row["threshold_wh"][0])>1e-7 or prediction["elapsed_s"]>deadline:
                raise ValueError("query witness and same-grid path replay disagree")
            plan = indexed | {"route":route,"grid_s":grid,"initial_soc":charge/capacity}
            plans.append(plan)
            predictions.append({"id":plan["id"],**prediction})
        # A fixed legal alternative supplies deadline and false-rejection evidence.
        # Assign the station and charge before seeing any physical trips.
        site = topology["stations"][(i+1)%len(topology["stations"])]
        route = next(r for r in topology["routes"] if r["origin"]==origin and
                     r["station_edge"]==site["edge"] and r["kind"]=="alternative")
        soc = protocol["alternative_socs"][(i//2)%len(protocol["alternative_socs"])]
        prediction = estimate(field,route,2,soc*capacity)
        sign = protocol["deadline_offsets_s"][(i//2)%2]
        budget = max(30,int(prediction["elapsed_s"])+sign)
        # The simple menu baseline uses the same field, legal starts, SOC and index horizon.
        menu = []
        for option in topology["routes"]:
            if option["origin"]==origin:
                forecast = estimate(field,option,grid,soc*capacity)
                if forecast["elapsed_s"]<=deadline and forecast["min_wh"]>=models["reserve_wh"]:
                    menu.append((forecast["threshold_wh"],forecast["elapsed_s"],option["id"],option["site"]))
        alternate = base | {"id":id_+"-alternative","scope":"alternative","budget_s":budget,
                            "deadline_s":issue+budget,"route":route,"initial_soc":soc,"grid_s":2}
        plans.append(alternate)
        predictions.append({"id":alternate["id"],**prediction,"menu_choice":min(menu) if menu else None,
                            "menu_common_horizon_s":deadline,"menu_common_grid_s":grid,
                            "index_site_thresholds":row["threshold_wh"] if row is not None else None})
        print("sealed forecast",id_,"index",attempts[-1]["status"],attempts[-1]["grid_s"],flush=True)
    return {"plans":plans,"predictions":predictions,"index_attempts":attempts}


def phase_controls():
    lock = locked()
    inp = inputs()
    release,prior,_,_,full,replay = inp
    protocol = release["validation"]
    settings = prior["generation"] | {"test_seeds":protocol["seeds"],"issue_s":protocol["issue_s"],
                                      "worker_count":protocol["worker_count"]}
    if shutil.disk_usage(ROOT).free < release["limits"]["minimum_disk_gib"]*2**30:
        raise MemoryError("simulation storage below the frozen floor")
    raw = WORK/"physical"
    jobs = control_specs(ROOT.resolve(),raw.resolve(),full,settings,"test")
    controls = run_controls(raw,replay,full["study"],jobs,settings["worker_count"])
    checksum_map = {key:row["manifest_sha256"] for key,row in controls.items()}
    return inp,settings,raw,jobs,controls,checksum_map,digest(lock)


def physical():
    inp,settings,raw,jobs,controls,claims,sha = phase_controls()
    release,_,_,_,_,replay = inp
    seal = SOURCE/"release_forecasts.json"
    if seal.exists():
        prior = read(seal)
        if prior["controls"]!=claims or prior["protocol_sha256"]!=sha or prior["plan_sha256"]!=digest(prior["evidence"]):
            raise ValueError("physical requests no longer match their frozen evidence")
        frozen = prior["evidence"]
    else:
        frozen = physical_plans(inp,jobs)
        write(seal,{"evidence":frozen,"controls":claims,"plan_sha256":digest(frozen),"protocol_sha256":sha,
                    "sealed_utc":datetime.now(timezone.utc).isoformat()})
    print("starting sealed probes",len(frozen["plans"]),flush=True)
    rows = run_probes(raw,replay,frozen["plans"],jobs,controls,settings)
    compact = [{key:value for key,value in row.items() if key!="ticks"} for row in rows]
    traces = {row["id"]:row["ticks"] for row in rows if "ticks" in row}
    (SOURCE/"release_traces.json.gz").write_bytes(gzip.compress(json.dumps(traces,separators=(",",":"),sort_keys=True).encode(),mtime=0))
    write(SOURCE/"release_outcomes.json",{"plan_sha256":digest(frozen),"results":compact,
          "flow":{key:row["flow"] for key,row in controls.items()}})
    print("outcomes",dict(Counter((row["scope"]+"/"+row["status"]) for row in rows)),flush=True)


def horizon_worker(budget,step,scope):
    inp = inputs()
    release,_,_,topology,_,_ = inp
    field = view(inp,"normal",release["geometry"]["development_issue"])
    footprint = OnlineFootprint(topology)
    origins = topology["origins"] if scope=="eight" else [min(topology["origins"],key=footprint.optimistic.get)]
    start = perf_counter_ns()
    try:
        index = OnlineIndex(footprint,field,origins,budget,step,release["limits"])
        result = {"status":"ok","queries":index.query(),**index.build}
    except IndexLimit as error:
        result = {"status":"resource_limit","states":error.states,"arcs":error.arcs}
    return result | {"elapsed_ms":millis(start),"peak_mib":_memory()/2**20,"budget_s":budget,"step_s":step,"scope":scope}


def horizons():
    inp = inputs()
    release,prior,archive,topology,_,_ = inp
    prepared(inp)
    rows = []
    for budget in release["geometry"]["horizons"]:
        for step in release["geometry"]["grids"]:
            for scope in ("one","eight"):
                cmd = [sys.executable,"-m","dart_ev.realism.release_study","horizon-worker",str(budget),str(step),scope]
                try:
                    p = subprocess.run(cmd,capture_output=True,timeout=release["limits"]["worker_s"])
                    row = json.loads(p.stdout) if p.returncode==0 else {"status":"failure","reason":p.stderr.decode(errors="replace")[-1000:]}
                except subprocess.TimeoutExpired:
                    row = {"status":"timeout"}
                rows.append(row | {"scope":scope,"budget_s":budget,"step_s":step})
                print("horizon",budget,step,scope,row["status"],row.get("states"),flush=True)
                write(SOURCE/"release_horizons.json",rows)
    route_rows = []
    fit,models,ev = prepared(inp)
    for case in read(archive/"tune/outcomes.json"):
        route = case["route"]
        field = Field(topology,models,ev,fit,[],case["condition"],case["issue_s"])
        if case["status"]!="valid":
            continue
        ref = estimate(field,route,0,ev["capacity_wh"]*case["initial_soc"])
        for step in release["geometry"]["grids"]:
            prediction = estimate(field,route,step,ev["capacity_wh"]*case["initial_soc"])
            route_rows.append({"case":case["id"],"step_s":step,"threshold_wh":prediction["threshold_wh"],
                               "padding_s":prediction["padding_s"],
                               "threshold_difference_wh":prediction["threshold_wh"]-ref["threshold_wh"],
                               "elapsed_difference_s":prediction["elapsed_s"]-ref["elapsed_s"],
                               "absolute_error_s":abs(prediction["elapsed_s"]-(case["physical"]["arrival_s"]-case["issue_s"]))})
    write(SOURCE/"release_grid_routes.json",route_rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["freeze","controls","physical","horizons","horizon-worker"])
    parser.add_argument("parameters",nargs="*")
    a = parser.parse_args()
    if a.command=="horizon-worker":
        budget,step,scope = a.parameters
        print(json.dumps(horizon_worker(int(budget),int(step),scope)))
    elif a.command=="controls":
        phase_controls()
    else:
        globals()[a.command]()


if __name__ == "__main__":
    main()
