"""Rebuild Stage 7 in an isolated local sparse checkout and record the evidence."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import UTC, datetime
from uuid import uuid4

from stage7_verify import member, physical_snapshot, tree

from dart_ev.stage7.common import OUTPUT, ROOT, read, require, save, sha


def portable_physics(value):
    if isinstance(value,dict):
        return {key:portable_physics(item) for key,item in value.items() if key!="state_hashes"}
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engineering-only",action="store_true")
    args=parser.parse_args()
    root=ROOT/"tmp"/f"stage7-clean-{uuid4().hex[:10]}"
    root.parent.mkdir(parents=True,exist_ok=True)
    commands=[]
    environment=os.environ | {"DART_EV_ROOT":str(root),"PYTHONPATH":str(root/"src"),"PYTHONUTF8":"1"}

    def run(command,cwd,env=None):
        completed=subprocess.run(command,cwd=cwd,env=env,capture_output=True,text=True,encoding="utf-8",check=False)
        commands.append({"argv":command,"cwd":str(cwd),"returncode":completed.returncode,
                         "stdout":completed.stdout,"stderr":completed.stderr})
        require(completed.returncode==0,f"command failed: {command}\n{completed.stdout}\n{completed.stderr}")
        return completed.stdout.strip()

    branch=run(["git","branch","--show-current"],ROOT)
    revision=run(["git","rev-parse","HEAD"],ROOT)
    run(["git","clone","--quiet","--shared","--single-branch","--no-tags","--no-checkout","--branch",branch,
         "--config","core.autocrlf=false","--config","core.eol=lf",str(ROOT),str(root)],ROOT)
    run(["git","sparse-checkout","set","--cone","configs","src","scripts","tests","prompts",
         "reports/stage7","results/stage7"],root)
    run(["git","checkout","--quiet",revision],root)
    require(not run(["git","status","--short"],root),"checkout is not clean at the start")
    output=root/"results/stage7"
    expected=read(output/"toy_physics.json")
    run([sys.executable,"scripts/stage7_run.py","toy"],root,environment)
    observed=read(output/"toy_physics.json")
    numeric_fields=("reference","low_soc","critical_soc","short","censored","stopped_wh","steady_wh")
    require(all(portable_physics(observed[field])==portable_physics(expected[field]) for field in numeric_fields),
            "clean SUMO fixture metrics differ from frozen raw measurements")
    raw_checks=None
    original_raw=OUTPUT/"raw"/expected["raw_relative"]
    new_raw=output/"raw"/observed["raw_relative"]
    if original_raw.is_dir():
        names=("control","reference","safe","unsafe","censored","short")
        for name in names:
            a,b=(parent/name for parent in (original_raw,new_raw))
            normalized=[physical_snapshot(tree(member(p,read(p/"manifest.json"),"state-10.xml.gz"))) for p in (a,b)]
            require(normalized[0]==normalized[1],f"clean raw pre-decision state differs: {name}")
        raw_checks=len(names)
    result={"status":"PASS","commit":revision,"checkout":str(root),"utc":datetime.now(UTC).isoformat(),
            "fresh_sumo_runs":observed["sumo_processes"],"toy_peak_wh":observed["reference"]["peak_wh"],
            "toy_unsafe_crossing_s":observed["low_soc"]["unsafe"]["crossing_s"],
            "normalized_raw_states_compared":raw_checks,"commands":commands}
    if not args.engineering_only:
        original_fig=read(output/"figures/figure_hashes.json")
        original={p.relative_to(root).as_posix():sha(p) for sub in ("tables","figure_data")
                  for p in sorted((output/sub).glob("*")) if p.is_file() and not p.name.startswith("T09_")}
        run([sys.executable,"scripts/stage7_verify.py","--compact-only"],root,environment)
        independent=read(output/"independent_audit.json")
        run([sys.executable,"scripts/stage7_diagnostics.py"],root,environment)
        run([sys.executable,"scripts/stage7_tables.py"],root,environment)
        run([sys.executable,"scripts/stage7_figures.py"],root,environment)
        require(all(sha(root/path)==expected for path,expected in original.items()),"clean tables or figure sources differ")
        regenerated=read(output/"figures/figure_hashes.json")
        require(original_fig==regenerated and all(sha(root/path)==value for path,value in regenerated.items()),
                "PNG, vector or plotted source differs in clean checkout")
        result.update({"independent_compact":independent,"checked_table_and_source_files":len(original),
                       "checked_figure_files":len(regenerated)})
    name="clean-engineering.json" if args.engineering_only else "clean-reproduction.json"
    save(OUTPUT/name,result)
    print({k:v for k,v in result.items() if k!="commands"},flush=True)


if __name__=="__main__":
    main()
