"""Fresh-process factorial timings for synthetic and realistic graph updates."""

from collections import defaultdict
from dataclasses import asdict
import gc
from heapq import heappop, heappush
import json
from pathlib import Path
import random
import subprocess
import sys
from time import perf_counter_ns

import yaml

from dart_ev.incremental import Arc, Graph, Grid, Index
from dart_ev.incremental.benchmark import METHODS, _memory, _run_workload
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.schema import digest, pack_index, read, write
from .expansion import Footprint, IndexLimit, compile_pair, patch_between, queries, signature
from .models import Field, METHODS as FORECASTS
from .replay import load_run
from .study import fitting, load_lock


class TimedGraph(Graph):
    """Instrument graph mutation without changing solver control flow."""
    def apply(self, batch):
        started = perf_counter_ns()
        out = super().apply(batch)
        self.mutation_ms = (perf_counter_ns()-started)/1e6
        return out


def _available(graph, source, battery):
    """Forward dominance at identical time/location, with explicit battery updates."""
    if not graph.grid.reserve_wh <= battery <= graph.grid.capacity_wh:
        return set()
    labels = {source: battery}
    pending = [(-graph.rank[source], source)]
    sites = set()
    while pending:
        _, current = heappop(pending)
        charge = labels[current]
        sites.update(graph.terminals[current])
        for data in graph.outgoing[current].values():
            arc = data.arc
            after = charge
            for demand in arc.samples:
                after -= demand
                if after < graph.grid.reserve_wh:
                    break
                after = min(after, graph.grid.capacity_wh)
            else:
                prior = labels.get(arc.target)
                if prior is None or after > prior:
                    labels[arc.target] = after
                    if prior is None:
                        heappush(pending, (-graph.rank[arc.target], arc.target))
    return sites


def on_demand(graph, root, k):
    reserve, capacity = graph.grid.reserve_wh, graph.grid.capacity_wh
    cache = {capacity: _available(graph, root, capacity)}
    out = []
    for site in sorted(cache[capacity]):
        lo, hi = reserve, capacity
        while lo < hi:
            middle = (lo+hi)//2
            if middle not in cache:
                cache[middle] = _available(graph, root, middle)
            if site in cache[middle]:
                hi = middle
            else:
                lo = middle+1
        out.append((lo, site))
    return sorted(out)[:k], len(cache)


def _encoded(arcs):
    return [[a.id, a.source, a.target, list(a.samples)] for a in sorted(arcs.values(), key=lambda a:a.id)]


def prepare(root, protocol):
    output = root / "results/corrected"
    raw = output / "raw"
    geometry, engine = load_run(root, output, protocol["generation"])
    topology = geometry["study"]
    config = protocol["models"]
    fit = fitting(raw, topology, config)
    footprint = Footprint(topology)
    traffic = FORECASTS[protocol["active_method"]][0]
    prepared = []
    for case in protocol["benchmark"]["realistic_cases"]:
        table = read(raw / "tune/control" / (case["draw"]+"-R") / "movements.json")
        shot = sorted(topology["origins"], key=lambda p: (footprint.optimistic[p], p))
        origins = shot[case["origin_offset"]:case["origin_offset"]+2]
        for scope in ("localized", "broad"):
            location = raw / "benchmark-input" / (case["id"]+"-"+scope+".json")
            metadata = case | {"scope": scope, "origins": origins}
            if location.is_file():
                data = read(location)
                if data["case"] != metadata:
                    raise ValueError("benchmark input metadata drift")
                prepared.append(data["receipt"] | {"path": str(location), "sha256": digest(data)})
                continue
            try:
                start = perf_counter_ns()
                base = Field(topology, config, engine["vehicle"], fit, table["movements"], case["condition"], case["issue_s"])
                left = footprint.expand(base, origins, case["remaining_s"], case["step_s"], config["resolution_rule"], traffic)
                left_ms = (perf_counter_ns()-start)/1e6
                start = perf_counter_ns()
                public = topology["corridors"][case["corridor"]]
                event = public if scope == "localized" else None
                changed = Field(topology, config, engine["vehicle"], fit, table["movements"], case["condition"],
                                case["issue_s"], event)
                right = footprint.expand(changed, origins, case["remaining_s"], case["step_s"],
                                         config["resolution_rule"], traffic if scope == "localized" else "free")
                update_ms = (perf_counter_ns()-start)/1e6
            except IndexLimit as error:
                prepared.append(metadata | {"status": "resource_limit", "states": error.states, "arcs": error.arcs})
                continue
            graph, roots, arcs_before, sites_before, arcs_after, sites_after = compile_pair(left, right)
            receipt = metadata | {"status": "ok", "forecast_initial_ms": left_ms, "forecast_update_ms": update_ms,
                                  "states": len(graph.states), "arcs": len(arcs_before), "replacement_arcs":len(arcs_after)}
            data = {"case": metadata, "receipt": receipt, "grid": asdict(graph.grid), "states": graph.states,
                    "origins": roots, "arc_before": _encoded(arcs_before), "arc_after": _encoded(arcs_after),
                    "terminal_before": sorted(sites_before), "terminal_after": sorted(sites_after),
                    "physical_moves_sha256": digest(sorted((key[0], key[1], value) for key,value in footprint.move_ids.items())),
                    "control_movements_sha256": digest(table["movements"]), "units": base.units}
            write(location, data)
            prepared.append(receipt | {"path": str(location), "sha256": digest(data)})
            del graph, data, left, right, base, changed
            gc.collect()
    return prepared


def real_worker(data, method, measurement):
    def arcs(rows):
        return {i: Arc(i, a, b, tuple(samples)) for i,a,b,samples in rows}

    grid = Grid(**data["grid"])
    left, right = arcs(data["arc_before"]), arcs(data["arc_after"])
    terminals_left = {tuple(pair) for pair in data["terminal_before"]}
    terminals_right = {tuple(pair) for pair in data["terminal_after"]}
    start = perf_counter_ns()
    graph = TimedGraph(grid, data["states"], left.values(), terminals_left)
    graph_ms = (perf_counter_ns()-start)/1e6
    start = perf_counter_ns()
    index = Index(graph, data["case"]["k"], all_sites=method.endswith("-S"))
    build_ms = (perf_counter_ns()-start)/1e6
    initial_mem = _memory()/2**20
    before = signature(index, False)
    start = perf_counter_ns()
    patch = patch_between(left, terminals_left, right, terminals_right)
    patch_ms = (perf_counter_ns()-start)/1e6
    start = perf_counter_ns()
    stats = index.apply(patch, rebuild=method.startswith("FULL"), diagnostics=False)
    update_ms = (perf_counter_ns()-start)/1e6
    patch_mutation_ms = graph.mutation_ms
    after = signature(index, False)
    witness = None if index.all_sites else signature(index, True)
    start = perf_counter_ns()
    answers = queries(index, data["origins"], data["units"])
    query_ms = (perf_counter_ns()-start)/1e6
    forward = None
    if measurement == 0 and method == "DART-EV":
        direct = full_direct(graph)
        exact_rows = {name: sorted(direct[state].values())[:index.k] for name,state in data["origins"].items()}
        for root, row in enumerate(index.rows):
            if any(label.need_wh != direct[root][site] for site, label in row.items()):
                raise ValueError("retained site has inaccurate threshold")
        start = perf_counter_ns()
        evaluations = 0
        for name, state in data["origins"].items():
            values, count = on_demand(graph, state, index.k)
            if [value for value,_ in values] != exact_rows[name]:
                raise ValueError("ondemand threshold mismatch")
            evaluations += count
        forward = {"query_ms": (perf_counter_ns()-start)/1e6, "battery_state_searches":evaluations}
        del direct
    # Serialize common top-k query answers for all methods and the full index
    # representation only for compressed rows, whose schema supports snapshots.
    started = perf_counter_ns()
    serialize_answers_bytes = len(json.dumps(answers, separators=(",", ":")).encode())
    serialization_ms = (perf_counter_ns()-started)/1e6
    return {
        "graph_ms":graph_ms, "build_ms":build_ms, "patch_ms":patch_ms, "update_ms":update_ms,
        "mutation_ms":patch_mutation_ms, "solver_ms":update_ms-patch_mutation_ms, "query_ms":query_ms,
        "query_serialization_ms":serialization_ms, "query_serialization_bytes":serialize_answers_bytes,
        "initial_peak_mib":initial_mem, "peak_mib":_memory()/2**20, "labels":sum(map(len,index.rows)),
        "states":len(index.rows), "arcs":len(graph.arcs), "repair":asdict(stats), "before":before, "after":after,
        "witness":witness, "on_demand":forward,
    }


def worker(path):
    request = read(path)
    try:
        if request["family"] == "realistic":
            data = read(request["path"])
            if digest(data) != request["sha256"]:
                raise ValueError("benchmark input hash differs")
            # Identical small warmup on the common solver and graph types.
            graph = TimedGraph(Grid(0, 2, 1, 20, 2), [("a", 0), ("b", 2)], [Arc(0,0,1,(+5,-1))], [(1,7)])
            Index(graph, 2).query(0, 10)
            data_out = real_worker(data, request["method"], request["repeat"])
        else:
            case = request["case"]
            warm = case | {"topology":"grid", "width":4, "sites":3, "minutes":5, "step":60}
            _run_workload(warm, request["method"], -1, request["config"], request["geometry"], short=True)
            data_out = _run_workload(case, request["method"], request["repeat"], request["config"], request["geometry"])
    except MemoryError as error:
        return {"status":"resource_limit", "message":str(error)}
    return {"status":"ok", "metrics":data_out}


def run(root):
    root = Path(root).resolve()
    config, lock = load_lock(root, runtime=True)
    output = root / "results/corrected"
    raw = output / "raw/benchmark"
    scenario = config["benchmark"]
    requests = []
    definitions = yaml.safe_load((root / "configs/experiment.yaml").read_text())["benchmark"]
    for case in definitions["cases"]:
        if case["id"] in scenario["synthetic_cases"]:
            for repeat in range(scenario["repetitions"]):
                order = list(METHODS)
                random.Random(case["seed"]+repeat+809).shuffle(order)
                for method in order:
                    requests.append({"family":"synthetic", "case":case, "method":method, "repeat":repeat,
                                     "geometry":str(root/"datasets/casablanca_sumo/geometry.json"), "config":definitions})
    inputs = prepare(root, config)
    for case in inputs:
        if case["status"] != "ok":
            continue
        for repeat in range(scenario["repetitions"]):
            order = list(METHODS)
            random.Random(case["seed"]+repeat+809).shuffle(order)
            for method in order:
                requests.append(case | {"family":"realistic","method":method,"repeat":repeat})
    results = []
    for request in requests:
        name = request["case"]["id"] if request["family"] == "synthetic" else request["id"]+"-"+request["scope"]
        stem = f"{name}-{request['method']}-{request['repeat']}"
        inp, out = raw/(stem+".input.json"), raw/(stem+".json")
        binding = digest(request)
        if out.is_file():
            result = read(out)
            if result["request_sha256"] != binding:
                raise ValueError("stale benchmark job")
        else:
            write(inp, request)
            try:
                process = subprocess.run([sys.executable,"-m",__name__,str(inp)], capture_output=True,
                                         timeout=scenario["per_worker_s"], cwd=root)
                result = json.loads(process.stdout) if process.returncode == 0 else {
                    "status":"failure","message":process.stderr.decode(errors="replace")[-1300:]}
            except subprocess.TimeoutExpired:
                result = {"status":"timeout"}
            result["request_sha256"] = binding
            write(out, result)
        info = {k:v for k,v in request.items() if k not in {"geometry","config","path"}}
        results.append(info | result)
        if len(results)%10 == 0:
            print(len(results), "/",len(requests), flush=True)
    write(output / "timings.json", {"protocol_sha256":digest(lock), "planned":len(requests),"rows":results,
                                    "inputs":[{k:v for k,v in case.items() if k!="path"} for case in inputs]})


if __name__ == "__main__":
    print(json.dumps(worker(sys.argv[1]),separators=(",", ":")))
