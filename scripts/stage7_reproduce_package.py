"""Reproduce the sealed numerical and visual package in a clean local checkout."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from uuid import uuid4

from stage7_reproduce import portable_physics

from dart_ev.stage7.common import OUTPUT, ROOT, read, require, save, sha


def main():
    target=ROOT/"tmp"/f"stage7-package-check-{uuid4().hex[:10]}"
    target.parent.mkdir(parents=True,exist_ok=True)
    records=[]
    environment=os.environ | {"DART_EV_ROOT":str(target),"PYTHONPATH":str(target/"src"),"PYTHONUTF8":"1"}

    def run(args, cwd, env=None):
        result=subprocess.run(args,cwd=cwd,env=env,capture_output=True,text=True,encoding="utf-8",check=False)
        records.append({"argv":args,"cwd":str(cwd),"returncode":result.returncode,
                        "stdout":result.stdout,"stderr":result.stderr})
        require(result.returncode==0,f"Reproduction command failed: {args}\n{result.stdout}\n{result.stderr}")
        return result.stdout.strip()

    branch=run(["git","branch","--show-current"],ROOT)
    revision=run(["git","rev-parse","HEAD"],ROOT)
    run(["git","clone","--quiet","--shared","--single-branch","--no-tags","--no-checkout","--branch",branch,
         "--config","core.autocrlf=false","--config","core.eol=lf",str(ROOT),str(target)],ROOT)
    run(["git","sparse-checkout","set","--cone","configs","src","scripts","tests","prompts",
         "reports/stage7","results/stage7"],target)
    run(["git","checkout","--quiet",revision],target)
    require(not run(["git","status","--short"],target),"checkout starts with working changes")
    output=target/"results/stage7"
    figures=read(output/"figures/figure_hashes.json")
    sources={p.relative_to(target).as_posix():sha(p) for part in ("tables","figure_data")
             for p in sorted((output/part).glob("*")) if p.is_file() and not p.name.startswith("T09_")}
    require(all(sha(target/name)==checksum for name,checksum in figures.items()),"committed plotted assets differ")
    locked_toy=read(output/"toy_physics.json")
    for args in (["scripts/stage7_verify.py","--compact-only"],["scripts/stage7_diagnostics.py"],
                 ["scripts/stage7_tables.py"],["scripts/stage7_render_verified.py"],["scripts/stage7_run.py","toy"]):
        run([sys.executable,*args],target,environment)
    toy=read(output/"toy_physics.json")
    selected=("reference","low_soc","critical_soc","short","censored","stopped_wh","steady_wh")
    require(all(portable_physics(locked_toy[field])==portable_physics(toy[field]) for field in selected),
            "fresh SUMO fixture differs from locked numerical evidence")
    require(all(sha(target/name)==checksum for name,checksum in sources.items()),"reproduced source or table differs")
    require(read(output/"figures/figure_hashes.json")==figures and
            all(sha(target/name)==checksum for name,checksum in figures.items()),"reproduced plot, PDF or source differs")
    result={"status":"PASS","commit":revision,"checkout":str(target),"utc":datetime.now(UTC).isoformat(),
            "fresh_sumo_runs":toy["sumo_processes"],"toy_peak_wh":toy["reference"]["peak_wh"],
            "toy_unsafe_crossing_s":toy["low_soc"]["unsafe"]["crossing_s"],
            "independent_compact":read(output/"independent_audit.json"),
            "checked_table_and_source_files":len(sources),"checked_figure_files":len(figures),"commands":records}
    save(OUTPUT/"clean-reproduction.json",result)
    print({key:value for key,value in result.items() if key!="commands"},flush=True)


if __name__=="__main__":
    main()
