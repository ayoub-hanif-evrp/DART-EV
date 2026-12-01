"""Paired, process-isolated performance panel on finite time expansions."""

from dataclasses import asdict
import ctypes
import gc
import math
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import sys
from time import perf_counter_ns

import yaml

from .graph import Arc, Batch, Graph, Grid
from .index import Index
from .schema import campaign_output, checksum, digest, read, write
from .verification import label_rows

METHODS = ("FULL-S", "FULL-K", "REPAIR-S", "DART-EV")
PHASES = ("noop", "localized", "corridor_closure", "reopening", "random_1pct",
          "random_5pct", "random_20pct", "global", "reverse_global")


def _memory():
    if os.name != "nt":
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak if sys.platform == "darwin" else peak * 1024
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in
            ("peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise OSError("GetProcessMemoryInfo failed")
    return counters.peak_ws


def _physical(case, geometry_path):
    rng = random.Random(case["seed"])
    kind = case["topology"]
    width = case["width"]
    if kind == "casablanca":
        geometry = read(geometry_path)
        routes = sorted(geometry["routes"], key=lambda p: p["route"])
        selected = routes[:width] if width else routes
        names = sorted({edge for row in selected for edge in row["edges"]})
        idx = {name: i for i, name in enumerate(names)}
        edges = sorted({(idx[a], idx[b]) for row in selected for a, b in zip(row["edges"], row["edges"][1:])})
        sites = [idx[entry["edge"]] for entry in geometry["sites"].values() if entry["edge"] in idx]
        return names, edges, sorted(sites)
    names = [str(i) for i in range(width * width)]
    physical = set()
    for i in range(len(names)):
        if kind == "grid":
            for j in (i - width, i + width, i - 1 if i % width else -1,
                      i + 1 if (i + 1) % width else -1):
                if 0 <= j < len(names) and rng.random() > 0.07:
                    physical.add((i, j))
        else:
            physical.add((i, (i + 1) % len(names)))
            for j in rng.sample(range(len(names)), 4):
                if i != j and rng.random() > 0.15:
                    physical.add((i, j))
    return names, sorted(physical), sorted(rng.sample(range(len(names)), case["sites"]))


def generate(case, geometry_path, limits):
    names, links, sites = _physical(case, geometry_path)
    layers = case["minutes"] * 60 // case["step"]
    n = len(names)
    if n * (layers + 1) > limits["max_states"] or len(links) * layers > limits["max_arcs"]:
        raise MemoryError("planned graph exceeds frozen construction bounds")
    rng = random.Random(case["seed"] + 41)
    states = [(place, t) for t in range(layers + 1) for place in names]
    paths = []
    for link, (source, target) in enumerate(links):
        demand = rng.randint(1, 70)
        for t in range(layers):
            end = t + 1 + (rng.random() < 0.16)
            if end <= layers:
                samples = (demand + rng.randrange(-4, 9), -rng.randrange(22), rng.randrange(9))
                paths.append(Arc(link * layers + t, t * n + source, end * n + target, samples))
    terminals = [(t * n + place, site) for site, place in enumerate(sites) for t in range(layers + 1)]
    shape = (n, layers, len(links), len(sites))
    grid = Grid(0, layers * case["step"], case["step"], 900, 72)
    return grid, states, tuple(paths), terminals, shape


def _operations(arcs, shape, seed):
    physical, layers, links, sites = shape
    rng = random.Random(seed)
    local_count = max(1, math.ceil(len(arcs) * .001))
    link_start = rng.randrange(links)
    interval = rng.randrange(layers)
    nearby = sorted(arcs, key=lambda arc: (
        min((arc.id // layers - link_start) % links, (link_start - arc.id // layers) % links)
        + abs(arc.id % layers - interval), arc.id,
    ))
    local = nearby[:local_count]
    selected_links = {(link_start + i) % links for i in range(max(1, links // 100))}
    corridor = [arc for arc in arcs if arc.id // layers in selected_links]
    return local, corridor


def make_batch(phase, arcs, shape, seed, terminals):
    width, layers, _, _ = shape
    rng = random.Random(seed + PHASES.index(phase))
    if phase == "noop":
        return Batch(upsert=arcs[:1]), 0
    if phase in {"localized", "corridor_closure", "reopening"}:
        local, corridor = _operations(arcs, shape, seed)
        if phase == "localized":
            changed = tuple(
                Arc(arc.id, arc.source, arc.target + width if arc.target // width < layers else arc.target,
                    (arc.samples[0] + 25, *arc.samples[1:])) for arc in local
            )
            return Batch(upsert=changed), len({arc.id // layers for arc in changed})
        if phase == "corridor_closure":
            state, site = terminals[len(terminals) // 2]
            return Batch(delete=tuple(a.id for a in corridor), terminals=((state, site, False),)), len(
                {a.id // layers for a in corridor}
            )
        state, site = terminals[len(terminals) // 2]
        local_overrides = {arc.id: arc for arc in make_batch("localized", arcs, shape, seed, terminals)[0].upsert}
        return Batch(upsert=tuple(local_overrides.get(a.id, a) for a in corridor),
                     terminals=((state, site, True),)), len({a.id // layers for a in corridor})
    if phase == "reverse_global":
        return Batch(upsert=arcs), len({arc.id // layers for arc in arcs})
    fraction = {"random_1pct": .01, "random_5pct": .05, "random_20pct": .20, "global": 1.0}[phase]
    choices = arcs if phase == "global" else rng.sample(arcs, math.ceil(len(arcs) * fraction))
    changed = tuple(Arc(arc.id, arc.source, arc.target,
                        (arc.samples[0] + (18 if arc.id % 2 else -16), *arc.samples[1:]))
                    for arc in choices)
    return Batch(upsert=changed), len({arc.id // layers for arc in choices})


def _threshold_digest(index):
    return digest([sorted(item.need_wh for item in row.values())[:index.k] for row in index.rows])


def _run_workload(case, method, repeat, config, geometry, *, short=False):
    total_start = perf_counter_ns()
    graph_input = generate(case, geometry, config["limits"])
    grid, states, arcs, terminals, shape = graph_input
    t0 = perf_counter_ns()
    graph = Graph(grid, states, arcs, terminals)
    prepared = perf_counter_ns() - t0
    gc.collect()
    t0 = perf_counter_ns()
    index = Index(graph, case["k"], all_sites=method.endswith("-S"))
    build = perf_counter_ns() - t0
    initial_peak = _memory()
    initial = _threshold_digest(index)
    input_digest = digest([asdict(grid), states, [[a.id, a.source, a.target, a.samples] for a in arcs], terminals])
    rng = random.Random(case["seed"] + 133)
    states_to_query = sorted(rng.sample(range(len(states)), min(len(states), config["queries_per_patch"])))
    rows = []
    for phase in PHASES[:3] if short else PHASES:
        t0 = perf_counter_ns()
        patch, physical = make_batch(phase, arcs, shape, case["seed"], terminals)
        diff = perf_counter_ns() - t0
        t0 = perf_counter_ns()
        stats = index.apply(patch, rebuild=method.startswith("FULL"), diagnostics=False)
        elapsed = perf_counter_ns() - t0
        update_peak = _memory()
        t0 = perf_counter_ns()
        queries = [index.query(state, grid.capacity_wh) for state in states_to_query]
        query = perf_counter_ns() - t0
        rows.append({
            "phase": phase, "diff_ns": diff, "update_ns": elapsed, "query_ns": query,
            "peak_rss_bytes": update_peak, "modified_physical_links": physical,
            **asdict(stats), "labels": sum(map(len, index.rows)),
            "thresholds_sha256": _threshold_digest(index),
            "retained_witness_sha256": digest(label_rows(index)) if not index.all_sites else None,
            "query_thresholds_sha256": digest([item["thresholds_wh"] for item in queries]),
        })
    return {
        "case": case["id"], "method": method, "repeat": repeat, "status": "ok",
        "physical_states": shape[0], "layers": shape[1] + 1, "physical_links": shape[2],
        "sites": shape[3], "states": len(states), "arcs": len(arcs), "k": case["k"],
        "prep_ns": prepared, "build_ns": build,
        "initial_peak_rss_bytes": initial_peak, "process_peak_rss_bytes": _memory(),
        "wall_ns": perf_counter_ns() - total_start, "initial_thresholds_sha256": initial,
        "input_sha256": input_digest, "rows": rows,
    }


def load_protocol(root, config_path):
    root = Path(root).resolve()
    path = root / config_path
    frozen = read(root / "configs/experiment.lock.json")
    for name, expected in frozen["inputs"].items():
        if checksum(root / name) != expected:
            raise ValueError(f"frozen input checksum differs: {name}")
    if checksum(path) != frozen["inputs"]["configs/experiment.yaml"]:
        raise ValueError("only the sealed experimental configuration is authorized")
    return yaml.safe_load(path.read_text(encoding="utf-8")), frozen


def run_panel(root, config_path, output_path="results/final"):
    root = Path(root).resolve()
    full, protocol = load_protocol(root, config_path)
    config = full["benchmark"]
    limits = config["limits"]
    if shutil.disk_usage(root).free < 1024**3:
        raise MemoryError("less than 1 GiB workspace space")
    output = campaign_output(root, output_path)
    if (output / "output_manifest.json").exists():
        raise ValueError("sealed release exists; select another benchmark output directory")
    checkpoint = output / "raw/benchmark"
    geometry = root / full["geometry"]
    completed = []
    for case in config["cases"]:
        for repeat in range(config["repetitions"]):
            order = list(METHODS)
            random.Random(case["seed"] + repeat + 181).shuffle(order)
            for method in order:
                request = {"config": config, "case": case, "method": method, "repeat": repeat,
                           "geometry": str(geometry), "protocol_sha256": digest(protocol)}
                slug = f"{case['id']}-{repeat}-{method}"
                target = checkpoint / f"{slug}.json"
                if target.exists():
                    saved = read(target)
                    if saved["request_sha256"] != digest(request):
                        raise ValueError(f"stale benchmark checkpoint {slug}")
                else:
                    input_path = checkpoint / f"{slug}.input.json"
                    write(input_path, request)
                    basic = {"case": case["id"], "method": method, "repeat": repeat, "rows": []}
                    try:
                        run = subprocess.run(
                            [sys.executable, "-m", __name__, str(input_path)], cwd=root,
                            capture_output=True, timeout=limits["timeout_seconds"], check=False,
                        )
                        if run.returncode == 0:
                            import json

                            saved = json.loads(run.stdout)
                        else:
                            saved = basic | {"status": "failure", "message": run.stderr.decode(errors="replace")[-1000:]}
                    except subprocess.TimeoutExpired:
                        saved = basic | {"status": "timeout", "seconds": limits["timeout_seconds"]}
                    saved["request_sha256"] = digest(request)
                    write(target, saved)
                completed.append(saved)
    write(output / "benchmark_timings.json", {
        "protocol_sha256": digest(protocol), "python": sys.version, "os": platform.platform(),
        "cpu": os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor(), "logical_cpus": os.cpu_count(),
        "memory_counter": "process lifetime peak working set" if os.name == "nt" else "ru_maxrss",
        "jobs": completed,
    })
    return {"jobs": len(completed), "complete": sum(row["status"] == "ok" for row in completed)}


def _worker(request_path):
    import json

    request = read(request_path)
    args = (request["case"], request["method"], request["repeat"], request["config"], request["geometry"])
    try:
        # Each process performs the same small, unrecorded warmup, with no graph cache shared across jobs.
        warm = request["case"] | {"topology": "grid", "width": 4, "sites": 3, "minutes": 5, "step": 60}
        _run_workload(warm, request["method"], -1, request["config"], request["geometry"], short=True)
        result = _run_workload(*args)
    except MemoryError as error:
        result = dict(zip(("case", "method", "repeat"), (args[0]["id"], args[1], args[2])))
        result.update(status="resource_limit", message=str(error), rows=[])
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    _worker(sys.argv[1])
