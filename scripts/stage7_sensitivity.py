"""Run bounded, direct Casablanca energy-parameter witnesses outside model fitting."""

from __future__ import annotations

from pathlib import Path

from dart_ev.stage7.campaign import make_spec, run_home
from dart_ev.stage7.common import OUTPUT, ROOT, configuration, read, require, save
from dart_ev.stage7.runner import execute

VARIANTS = {
    "auxiliary-400-w": {"auxiliary_w":400.},
    "auxiliary-1200-w": {"auxiliary_w":1200.},
    "recuperation-45pct": {"recuperation_efficiency":.45},
    "recuperation-80pct": {"recuperation_efficiency":.80},
}


def main():
    enabled = configuration()
    engine = read(OUTPUT/"engineering.json")
    geometry = read(OUTPUT/"geometry-panel-v1.json")
    routes = {row["route"]:row for row in geometry["routes"]}
    draw = engine["draws"][0]
    rows = []
    for arm in ("R","U2"):
        reference = next(r["reference"] for r in engine["witnesses"] if r["arm"]==arm)
        route = routes[reference["route"]]
        r = reference["physical"]
        for label, fields in VARIANTS.items():
            cfg = enabled | {"vehicle":enabled["vehicle"] | fields}
            path = run_home(geometry,draw,arm,f"{route['route']}-parameter-{label}")
            result = execute(path,cfg,make_spec(geometry,draw,arm,cfg,"probe",route))
            physical = result["physical"]
            require(physical["status"]=="valid" and physical["state_hashes"]==r["state_hashes"]
                    and physical["prefix_hashes"]==r["prefix_hashes"], "parameter comparison has differing state or status")
            rows.append({"draw":draw["draw"],"arm":arm,"route":route["route"],"scenario":label,"parameter":fields,
                         "directory":Path(path).relative_to(ROOT).as_posix(),"manifest_identity":result["identity"],
                         "change_peak_wh":physical["peak_wh"]-r["peak_wh"],"reference_peak_wh":r["peak_wh"],
                         "variant_peak_wh":physical["peak_wh"],"change_motion_s":physical["motion_s"]-r["motion_s"],
                         "change_critical_soc_pp":100*(physical["peak_wh"]-r["peak_wh"])/cfg["vehicle"]["capacity_wh"]})
            print(arm,label,rows[-1]["change_peak_wh"],flush=True)
    save(OUTPUT/"parameter_sensitivity.json",{"scope":"engineering witnesses; no fitting or test decisions",
                                              "scenarios":VARIANTS,"rows":rows})


if __name__ == "__main__":
    main()
