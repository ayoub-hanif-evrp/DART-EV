"""Paired cold build and untimed profile on one archived development request."""

import cProfile
import json
from pathlib import Path
import pstats
import random
import subprocess
import sys
from time import perf_counter_ns

from dart_ev.incremental import Index
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.schema import digest, write
from dart_ev.realism.expansion import Footprint, compile_pair, queries
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, millis
from dart_ev.realism.release_study import inputs, view


def isolated(version, profile):
    inp=inputs()
    design,_,_,geo,_,_=inp
    field=view(inp,"normal",900)
    old = Footprint(geo)
    origins=sorted(geo["origins"],key=lambda edge:(old.optimistic[edge],edge))[:2]
    limits=design["limits"]
    start=perf_counter_ns()
    if version=="previous":
        expansion=old.expand(field,origins,300,2,limits,"historical")
        prep=millis(start)
        started=perf_counter_ns()
        graph,ids=compile_pair(expansion)
        assembly=millis(started)
        started=perf_counter_ns()
        index=Index(graph,2)
        latency=millis(started)
        result=queries(index,ids,field.units)
        timings={"expansion_ms":prep,"compile_ms":assembly,"labels_ms":latency,
                 "states":len(graph.states),"arcs":len(graph.arcs)}
    else:
        active=OnlineIndex(OnlineFootprint(geo),field,origins,300,2,limits)
        result=active.query()
        timings=active.build
    total=millis(start)
    result={"version":version,"total_ms":total,"peak_mib":_memory()/2**20,"answers":digest(result),**timings}
    if profile:
        fresh=view(inp,"normal",900)
        trace=cProfile.Profile()
        if version=="previous":
            trace.runcall(old.expand,fresh,origins,300,2,limits,"historical")
        else:
            trace.runcall(OnlineIndex,OnlineFootprint(geo),fresh,origins,300,2,limits)
        profile_rows=pstats.Stats(trace).sort_stats("cumulative")
        result["untimed_profiler"]=[{"name":Path(file).name+":"+str(line)+":"+fn,"calls":profile_rows.stats[key][1],
                            "self_s":profile_rows.stats[key][2],"total_s":profile_rows.stats[key][3]}
                          for key in profile_rows.fcn_list[:12] for file,line,fn in [key]]
    return result


def main():
    if len(sys.argv)>1:
        print(json.dumps(isolated(sys.argv[1],sys.argv[2]=="0")))
        return
    rows=[]
    for repeat in range(3):
        versions=["previous","online"]
        random.Random(271+repeat).shuffle(versions)
        for version in versions:
            data=subprocess.check_output([sys.executable,__file__,version,str(repeat)],timeout=150)
            rows.append(json.loads(data)|{"repeat":repeat})
    if len({row["answers"] for row in rows})!=1:
        raise ValueError("matched development witness disagreement")
    write(Path("results/source/release_profile.json"),rows)
    print("Six unprofiled cold builds with equal witnesses and separate profiler runs.")


if __name__=="__main__":
    main()
