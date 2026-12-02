"""Fresh-process timings of complete causal forecast updates and query replies."""

from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys
from time import perf_counter_ns

from dart_ev.incremental import Arc, Graph, Grid, Index
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.reference import full_direct
from dart_ev.incremental.schema import digest, read, write
from .computational import on_demand
from .expansion import IndexLimit
from .models import Field
from .online import CostView, OnlineFootprint, OnlineIndex, millis
from .release_study import SOURCE, WORK, inputs, locked, prepared

METHODS = ("DART-EV","FULL-K","REPAIR-S","FULL-S")


def signature(index):
    rows = [sorted((site,row.need_wh,row.arc_id) for site,row in labels.items()) for labels in index.rows]
    thresholds = [sorted(row.need_wh for row in labels.values())[:index.k] for labels in index.rows]
    return {"thresholds":digest(thresholds),"witnesses":digest(rows)}


def verify_update(active):
    """Re-enumerate all currently reachable arcs with no previous graph state."""
    graph = active.index.graph
    copy = CostView(active.footprint,active.view.field,active.step,active.budget,active.view.traffic)
    _,arcs,terminals = copy.expand(active.roots,active.limits)
    if len(arcs)!=len(graph.arcs):
        raise ValueError("online arc count differs from independent current expansion")
    for i,x,y,s in arcs:
        arc = graph.arcs[i].arc
        if (graph.states[arc.source],graph.states[arc.target],arc.samples)!=(x,y,s):
            raise ValueError("online arc differs from independent current expansion")
    if set(terminals)!={(graph.states[i],s) for i,x in enumerate(graph.terminals) for s in x}:
        raise ValueError("terminal eligibility discrepancy")
    del arcs
    reference = full_direct(graph)
    checks = 0
    for expected,built in zip(reference,active.index.rows):
        if (sorted(expected.values())[:active.index.k]!=sorted(x.need_wh for x in built.values()) or
            any(expected.get(site)!=row.need_wh for site,row in built.items())):
            raise ValueError("online top-k mismatch with all-site reference")
        checks += 1
    return checks


def worker(request):
    inp = inputs()
    release,_,_,topology,_,_ = inp
    fit,config,vehicle = prepared(inp)
    need = request["method"]
    case = request["case"]
    draw = f"test-{case['draw']+1:02}"
    observations = read(WORK/"physical/control"/(draw+"-R")/"movements.json")["movements"]
    condition = "rush_hour" if case["draw"]%2 else "normal"
    issue = release["validation"]["issue_s"][case["draw"]%2]
    budget,step = case["horizon"],case["step"]
    origins = [topology["origins"][i] for i in case["origins"]]
    corridor = topology["corridors"]["U1" if (case["draw"]//2)%2==0 else "U2"]
    event = corridor | {"on":issue+15,"off":issue+budget-15}
    kwargs = {"k":2,"all_sites":need.endswith("-S")}
    def make(data=(), disruption=None):
        return Field(topology,config,vehicle,fit,data,condition,issue,disruption)
    idx = Index(Graph(Grid(0,2,1,20,2),[("a",0),("b",1)],[Arc(1,0,1,(2,3))],[(1,0)]),2)
    idx.query(0,8)
    start = perf_counter_ns()
    fp = OnlineFootprint(topology)
    static_ms = millis(start)
    start = perf_counter_ns()
    base = make()
    field_ms = millis(start)
    active = OnlineIndex(fp,base,origins,budget,step,release["limits"],**kwargs)
    build = active.build | {"topology_ms":static_ms,"field_constructor_ms":field_ms,"peak_mib":_memory()/2**20}
    phases = []
    first_repeat = request["repeat"]==0
    initial = None
    if first_repeat and need=="DART-EV":
        chosen = active.sources[origins[0]]
        start = perf_counter_ns()
        direct,searches = on_demand(active.index.graph,chosen,2)
        elapsed = millis(start)
        actual = active.index.labels(chosen)
        if [value for value,_ in direct]!=[p.need_wh for p in actual]:
            raise ValueError("forward exact baseline threshold disagreement")
        start = perf_counter_ns()
        response = active.index.query(chosen,active.index.graph.grid.capacity_wh)
        initial = {"threshold_query_ms":elapsed,"searches":searches,"index_query_ms":millis(start),
                   "thresholds":response["thresholds_wh"],"origins":len(origins)}
    sequence = (("restriction","historical",event,()),("reopening","historical",None,()),
                ("recent observations","recent",None,observations))
    for phase,mode,restriction,data in sequence:
        begin = perf_counter_ns()
        candidate = make(data,restriction)
        field_create = millis(begin)
        try:
            measurements = active.update(candidate,traffic=mode,rebuild=need.startswith("FULL"))
        except IndexLimit as error:
            phases.append({"phase":phase,"status":"resource_limit","states":error.states,"arcs":error.arcs,
                           "elapsed_ms":millis(begin)})
            break
        query_start = perf_counter_ns()
        result = active.query()
        query_ms = millis(query_start)
        start = perf_counter_ns()
        encoded = json.dumps(result,separators=(",",":"),sort_keys=True).encode()
        serialization_ms = millis(start)
        pipeline_ms = millis(begin)
        peak_before_audit = _memory()/2**20
        row = {"phase":phase,"status":"ok","forecast_input_ms":field_create,
               "query_ms":query_ms,"serialization_ms":serialization_ms,"reply_bytes":len(encoded),
               "pipeline_ms":pipeline_ms,"working_peak_mib":peak_before_audit,"answers_sha256":digest(result),
               "full_rows":signature(active.index) if first_repeat else None,
               "reference_rows":verify_update(active) if first_repeat and need=="DART-EV" else None}
        phases.append(row|measurements)
    return {"status":"ok","build":build,"phases":phases,"on_demand":initial,
            "inputs_sha256":digest({"case":case,"event":event,"condition":condition,
                                   "observations":observations,"fit":fit["movement_counts"]})}


def run():
    lock = locked()
    release,*_ = inputs()
    design = release["realistic"]
    results = []
    plan = [(case,rep) for case in design["cases"] for rep in range(design["repetitions"])]
    folder = WORK/"benchmark"
    for case,rep in plan:
        methods = list(METHODS)
        random.Random(286601+100*case["draw"]+rep).shuffle(methods)
        for method in methods:
            request = {"case":case,"repeat":rep,"method":method}
            stem = f"{case['draw']}-{rep}-{method}"
            source,dest = folder/(stem+"-input.json"),folder/(stem+"-result.json")
            provenance = digest(request|{"lock":digest(lock)})
            if dest.exists():
                data = read(dest)
                if data["request_sha256"]!=provenance:
                    raise ValueError("stale benchmark result")
            else:
                write(source,request)
                try:
                    p = subprocess.run([sys.executable,"-m","dart_ev.realism.release_benchmark",str(source)],capture_output=True,
                                       timeout=release["limits"]["worker_s"])
                    data = json.loads(p.stdout) if p.returncode==0 else {
                        "status":"failure","reason":p.stderr.decode(errors="replace")[-1600:]}
                except subprocess.TimeoutExpired:
                    data = {"status":"timeout"}
                write(dest,data|{"request_sha256":provenance})
            results.append(request|data)
            write(SOURCE/"release_timings.json",{"protocol_sha256":digest(lock),"rows":results,
                                                 "planned":len(plan)*len(METHODS)})
        print("benchmarked",len(results),"of",len(plan)*len(METHODS),dict(Counter(r["status"] for r in results)),flush=True)


if __name__ == "__main__":
    if len(sys.argv)==1:
        run()
    else:
        try:
            print(json.dumps(worker(read(Path(sys.argv[1]))),separators=(",",":")))
        except IndexLimit as error:
            print(json.dumps({"status":"resource_limit","states":error.states,"arcs":error.arcs}))
