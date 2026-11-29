"""Explicit Stage 7 phases. Outcome access is guarded by the committed lock."""

from __future__ import annotations

import argparse
from pathlib import Path

from stage7_physics import compare_trajectory, physics, trace

from dart_ev.stage7.campaign import (
    controls,
    draws_for,
    make_spec,
    pilot,
    probes,
    run_home,
)
from dart_ev.stage7.common import OUTPUT, configuration, read, require, save
from dart_ev.stage7.design import capacity_panel, plan_geometry
from dart_ev.stage7.energy import first_crossing
from dart_ev.stage7.runner import execute


def engineering(geometry, config):
    draws = draws_for(geometry, config, "engineering")
    arms = ("R", "U1", "U2")
    master = controls(geometry, config, draws, arms)
    witness_origins = [route for route in geometry["routes"] if not route["heldout_origin"]]
    witnessed = []
    for arm in arms:
        related = set(geometry["corridors"].get(arm, {}).get("edges", ()))
        options = [route for route in witness_origins if set(route["edges"]) & related] or witness_origins
        witnessed.append((arm, min(options, key=lambda route: route["route"])))
    evidence = []
    ev = config["vehicle"]
    for arm, route in witnessed:
        labels = probes(geometry, config, draws[:1], (arm,), (route,), master)
        reference = labels[0]
        require(reference["status"] == "valid", f"engineering route {arm} invalid")
        directory = Path(reference["directory"])
        prefix = trace(directory, read(directory/"manifest.json"))
        peak = reference["physical"]["peak_wh"]
        critical = ev["reserve_soc"] + peak/ev["capacity_wh"]
        for label, off in (("safe", 15.), ("unsafe", -15.)):
            soc = critical + off/ev["capacity_wh"]
            path = run_home(geometry, draws[0], arm, route["route"] + f"-{label}")
            run = execute(path, config, make_spec(geometry, draws[0], arm, config, "probe", route, soc))
            valid = run["physical"]
            require(valid["status"] == "valid", "direct SOC witness lacked a physical trajectory")
            samples = trace(path, run)
            summary = compare_trajectory(prefix, samples, config["physics"])
            require(valid["state_hashes"] == reference["physical"]["state_hashes"], "SOC changes predecision state")
            crossing = first_crossing(prefix, (soc-ev["reserve_soc"])*ev["capacity_wh"])
            if crossing is None and reference["physical"]["net_wh"] > (soc-ev["reserve_soc"])*ev["capacity_wh"]:
                crossing = valid["arrival_s"]
            actual = next((k.time for k in samples if k.capacity_wh < ev["reserve_soc"]*ev["capacity_wh"]), None)
            if actual is None and valid["terminal_capacity_wh"] < ev["reserve_soc"]*ev["capacity_wh"]:
                actual = valid["arrival_s"]
            require(crossing == actual and (actual is None) == (label == "safe"), "direct SOC crossing mismatch")
            evidence.append({"arm": arm, "route": route["route"], "soc": soc, "label": label, "critical_soc": critical,
                             "predicted_crossing_s": crossing, "observed_crossing_s": actual,
                             "reference": reference, "witness": valid, "path": str(path), "trajectory": summary})
    save(OUTPUT/"engineering.json", {"status":"PASS_REAL_LOW_SOC", "draws":draws,"witnesses":evidence,
                                     "controls":len(draws)*len(arms)*2,"probes":len(evidence)+len(witnessed)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["toy", "design", "pilot", "engineering", "develop", "fit",
                                          "lock", "forecast", "evaluate", "analyze", "resume"])
    args = parser.parse_args()
    cfg = configuration()
    if args.phase == "toy":
        physics("passed-fixture")
        return
    if args.phase == "design":
        if not (OUTPUT/"geometry-screen-v1.json").is_file():
            plan_geometry()
        capacity_panel()
        return
    geom = read(OUTPUT/"geometry-panel-v1.json")
    if args.phase == "pilot":
        pilot(geom, cfg)
    elif args.phase == "engineering":
        engineering(geom, cfg)
    else:
        from dart_ev.stage7 import workflow
        getattr(workflow, args.phase)(geom, cfg)


if __name__ == "__main__":
    main()
