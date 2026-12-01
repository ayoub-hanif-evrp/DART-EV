"""Entry points for the corrected release and independent experiment repetition."""

import argparse
from collections import Counter
import json
from pathlib import Path

from dart_ev.incremental.schema import campaign_output, digest, read, write
from dart_ev.realism.audit import physics
from dart_ev.realism.network import study_network
from dart_ev.realism.replay import case_plan, control_specs, run_controls, run_probes
from dart_ev.realism.study import fitting, load_lock, seal_cases
from dart_ev.realism_report import deliver, reproduce


def export_geometry(root):
    output = root/"results/corrected"
    geometry = read(output/"raw/network.json")
    include = ("bounds","projection","full_passenger_roads","n_roads","n_turns","boundary","stations","origins","corridors",
               "network_sha256")
    public = {name:geometry[name] for name in include}
    public["shapes"] = {ident:value[2] for ident,value in geometry["roads"].items()}
    write(output/"network_display.json",public)


def replicate(root, target):
    """Repeat the sealed simulation in an independent scratch namespace."""
    protocol,lock = load_lock(root)
    config = protocol["generation"]
    raw = target/"results/corrected/raw"
    if (target/"results/corrected/forecast_seal.json").exists():
        raise ValueError("use a new output directory for a complete repetition")
    baseline = read(root/"datasets/casablanca_sumo/geometry.json")
    geometry = study_network(root/baseline["network"],root/baseline["demands"]["rush_hour"],baseline,config)
    archive = root/"results/corrected"
    expected = read(archive/"network_display.json")
    if any(geometry[k]!=expected[k] for k in ("network_sha256","origins","stations","bounds","corridors","n_roads","n_turns")):
        raise ValueError("reconstructed topology differs from the sealed study")
    write(raw/"network.json",geometry)
    # Reuse only the source configuration and executable, not preexisting outcomes.
    import yaml
    old = yaml.safe_load((root/"configs/experiment.yaml").read_text(encoding="utf-8"))
    replay = {key:old[key] for key in ("vehicle","physics","binary_version")} | {
        "experiment":{"max_run_seconds":config["max_replay_seconds"]}}
    baseline["study"]=geometry
    for split in ("fit","tune","test"):
        directory=raw/split
        jobs=control_specs(root,directory,baseline,config,split)
        controls=run_controls(directory,replay,geometry,jobs,config["worker_count"])
        if split=="test":
            fit=fitting(raw,geometry,protocol["models"])
            frozen=seal_cases(target,protocol,lock,controls,jobs,fit,baseline,replay)
            plans=frozen["plans"]
        else:
            plans=case_plan(geometry,config,jobs,split)
        outcomes=run_probes(directory,replay,plans,jobs,controls,config)
    return {"physical_cases":len(outcomes),"statuses":dict(Counter(row["status"] for row in outcomes)),
            "recipe_sha256":digest(lock),"output":str(target)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("report","reproduce","raw-audit","replicate"))
    parser.add_argument("--root",default=".")
    parser.add_argument("--output",default="tmp/realism-replication")
    args=parser.parse_args()
    root=Path(args.root).resolve()
    if args.command=="reproduce":
        result=reproduce(root)
    elif args.command=="report":
        folder=root/"results/corrected"
        result=deliver(root,folder/"reproduced" if (folder/"manifest.json").exists() else folder)
        result={"verdict":result["verdict"],"active":result["active"]}
    elif args.command=="raw-audit":
        result=physics(root,raw=True)
    else:
        result=replicate(root,campaign_output(root,args.output))
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
