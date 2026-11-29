"""Separate raw and compact Stage 7 checker without production-analysis imports."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import random
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from scipy.stats import t

RESULTS = Path("results/stage7")
RAW = RESULTS / "raw"
ID = "s7-probe"
SCHEMES = {
    "FF-distance": ("F0", "E-D", "point"),
    "HT-distance": ("HT", "E-D", "point"),
    "CT-distance": ("CT", "E-D", "point"),
    "historical-risk": ("H-TD", "E-HT", "risk"),
    "fixed-risk": ("H+C-fixed", "E-fixed", "risk"),
    "entry-point": ("H+C-entry", "E-entry", "point"),
    "entry-distance": ("H+C-entry", "E-D", "point"),
    "entry-history-energy": ("H+C-entry", "E-HT", "risk"),
    "entry-duration-risk": ("H+C-entry", "E-duration", "risk"),
    "proposed": ("H+C-entry", "E-entry", "risk"),
    "history-empirical": ("H-TD", "E-HT", "empirical"),
    "risk-neutral": ("H+C-entry", "E-entry", "neutral"),
    "shuffled-pairs": ("H+C-entry", "E-entry", "shuffle"),
}


def read(path):
    return json.loads(path.read_bytes())


def emit(name, result):
    p = RESULTS / name
    temporary = p.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
                         encoding="utf-8",newline="\n")
    temporary.replace(p)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ensure(condition, name):
    if not condition:
        raise ValueError(name)


def member(directory, manifest, name):
    names = [key for key in manifest["files"] if key.endswith("/"+name)]
    ensure(len(names) == 1, f"missing/repeated member {name}")
    return directory/names[0]


def tree(path):
    with gzip.open(path, "rb") as stream:
        return ET.parse(stream).getroot()


def physical_snapshot(node):
    if node.tag == "vType":
        return None
    if node.tag == "device" and node.get("id","").split("_",1)[0] in ("tripinfo","vehroute"):
        return None
    content = [element for child in node if (element:=physical_snapshot(child)) is not None]
    return (node.tag,sorted(node.attrib.items())," ".join((node.text or "").split()),content)


def raw_events(directory, manifest):
    with gzip.open(member(directory,manifest,"events.json.gz"),"rb") as stream:
        return json.load(stream)


def battery(directory):
    manifest = read(directory/"manifest.json")
    ensure(all(sha(directory/name)==val for name,val in manifest["files"].items()), f"modified raw file {directory}")
    events = raw_events(directory,manifest)
    rows = []
    for step in tree(member(directory,manifest,"battery.xml.gz")):
        if not len(step):
            continue
        ensure(len(step)==1 and step[0].get("id")==ID,"unexpected probe battery identifier")
        car = step[0].attrib
        ensure(car["chargingStationId"]=="NULL" and Decimal(car["energyCharged"])==0,"unplanned charging")
        rows.append({"time_s":float(step.get("time")), "lane":car["lane"], "x_m":float(car["posOnLane"]),
                     "speed_mps":float(car["speed"]), "accel_mps2":float(car["acceleration"]),
                     **{k:float(car[src]) for k,src in (("gross_wh","totalEnergyConsumed"),
                       ("regen_wh","totalEnergyRegenerated"),("capacity_wh","actualBatteryCapacity"),
                       ("signed_wh","energyConsumed"))}})
    for row in rows:
        row["net_wh"] = row["gross_wh"]-row["regen_wh"]
    ends = [trip for trip in tree(member(directory,manifest,"tripinfo.xml.gz")) if trip.get("id")==ID]
    status = manifest["physical"]["status"]
    if status == "censored":
        occupancy=manifest["physical"]["horizon"]
        ensure(all(v!=ID for _,v in events["arrive"]), "censored probe has an arrival")
        if occupancy["pending"]:
            ensure(not ends and not rows and not any(v==ID for _,v in events["depart"]),
                   "pending-insertion censor evidence disagrees")
        else:
            ensure(len(ends)==1 and ends[0].get("vaporized")=="end" and bool(rows),
                   "in-network censor evidence disagrees")
        return manifest, rows
    ensure(len(ends)==1,"probe trip identity differs")
    trip = ends[0]
    ensure(status=="valid" and not any(vid==ID for k in ("teleport_start","teleport_end") for _,vid in events[k]),
           "unexpected valid or teleported probe status")
    terminal = trip.find("battery").attrib
    gross, regen, charge = (float(terminal[k]) for k in ("totalEnergyConsumed","totalEnergyRegenerated","actualBatteryCapacity"))
    peak = max([0.,gross-regen, *(row["net_wh"] for row in rows)])
    expected = manifest["physical"]
    ensure(abs(peak-expected["peak_wh"]) < 1e-6, f"peak mismatch {directory}")
    ensure(abs(rows[0]["capacity_wh"]+rows[0]["net_wh"]-(charge+gross-regen)) < .003,
           "terminal cumulative-balance discrepancy")
    ensure([float(trip.get("depart")),float(trip.get("arrival")),float(trip.get("routeLength"))]==
           [expected["depart_s"],expected["arrival_s"],expected["route_length_m"]],"route clocks or length mismatch")
    arrivals=[clock for clock,vid in events["arrive"] if vid==ID]
    departures=[clock for clock,vid in events["depart"] if vid==ID]
    ensure(len(arrivals)==len(departures)==1 and abs(arrivals[0]-expected["arrival_s"])<=1 and
           abs(departures[0]-expected["depart_s"])<=1,
           "probe event presence or clock differs")
    spec=manifest["spec"]
    ensure(expected["probe_effective"]["route"]==spec["edges"] and
           trip.get("departLane").rsplit("_",1)[0]==spec["edges"][0] and
           trip.get("arrivalLane").rsplit("_",1)[0]==spec["edges"][-1] and
           ("expected_arrival_m" not in spec or abs(float(trip.get("arrivalPos"))-spec["expected_arrival_m"])<=.02),
           "independent route and endpoint differs")
    return manifest,rows


def physics():
    toy = read(RESULTS/"toy_physics.json")
    paths = ["reference","safe","unsafe","short","censored"]
    notes = []
    vectors = []
    folder=RAW/toy["raw_relative"]
    for case in paths:
        actual, rows = battery(folder/case)
        physical = actual["physical"]
        vectors.extend({"case":f"toy-{case}",**row} for row in rows)
        notes.append({"case":case,"physical_status":physical["status"],"peak_wh":physical.get("peak_wh"),
                      "net_wh":physical.get("net_wh"),"arrival_s":physical.get("arrival_s"),
                      "battery_rows":len(rows)})
    real = RESULTS/"engineering.json"
    if real.is_file():
        recorded=read(real)["witnesses"]
        for item in recorded:
            ref_path=Path(item["reference"]["directory"])
            weak_path=Path(item["path"])
            a,x=battery(ref_path)
            b,y=battery(weak_path)
            cutoff=1500
            norm=[physical_snapshot(tree(member(path,man,f"state-{cutoff}.xml.gz")))
                  for path,man in ((ref_path,a),(weak_path,b))]
            ensure(norm[0]==norm[1],"independent differing predecision state under SOC variant")
            ensure([(r["time_s"],r["lane"],r["x_m"],r["speed_mps"]) for r in x]==
                   [(r["time_s"],r["lane"],r["x_m"],r["speed_mps"]) for r in y],
                   "independent low-SOC trajectory mismatch")
            until=next((row["time_s"] for row in y if row["capacity_wh"]<1340.),None)
            if until is None and b["physical"]["terminal_capacity_wh"]<1340.:
                until=b["physical"]["arrival_s"]
            ensure(until==item["observed_crossing_s"],"independent reserve crossing mismatch")
            notes.append({"case":item["arm"]+"-"+item["label"],"physical_status":b["physical"]["status"],
                          "peak_wh":b["physical"]["peak_wh"],"net_wh":b["physical"]["net_wh"],
                          "arrival_s":b["physical"]["arrival_s"],"crossing_s":until,"battery_rows":len(y)})
            vectors.extend({"case":item["arm"]+"-"+item["label"],**row} for row in y)
    variants=[]
    sensitivity=RESULTS/"parameter_sensitivity.json"
    if sensitivity.is_file():
        refs={row["arm"]:row for row in read(real)["witnesses"]}
        for row in read(sensitivity)["rows"]:
            manifest,_=battery(Path(row["directory"]))
            physical=manifest["physical"]
            ref=refs[row["arm"]]["reference"]["physical"]
            ensure(manifest["identity"]==row["manifest_identity"] and ref["state_hashes"]==physical["state_hashes"] and
                   abs(physical["peak_wh"]-ref["peak_wh"]-row["change_peak_wh"])<1e-6 and
                   physical["motion_s"]-ref["motion_s"]==row["change_motion_s"],"energy-parameter witness differs")
            variants.append({"arm":row["arm"],"scenario":row["scenario"],"change_peak_wh":row["change_peak_wh"]})
    emit("physical_audit.json",{"status":"PASS","reconstructed":notes,"trace_source":vectors,
                               "verified_parameter_witnesses":variants})


def average(x):
    return math.fsum(x)/len(x)


def reconstruct_view(directory, manifest, edges, cutoff, bin_size):
    events=raw_events(directory,manifest)
    teleports={vehicle for category in ("teleport_start","teleport_end") for _,vehicle in events[category]}
    departures={vehicle:clock for clock,vehicle in events["depart"]}
    current={edge:[0.,0.,0,0.] for edge in edges}
    profiles=defaultdict(lambda:defaultdict(lambda:[0,0.]))
    for period in tree(member(directory,manifest,"edge.xml.gz")).findall("interval"):
        start,stop=map(float,(period.get("begin"),period.get("end")))
        if stop-start != 60 or not cutoff-300 < stop <= cutoff:
            continue
        for row in period.findall("edge"):
            edge=row.get("id")
            n,speed=map(float,(row.get("sampledSeconds",0),row.get("speed",-1)))
            if edge in current and n > 0 and speed >= 0:
                current[edge][0]+=n
                current[edge][1]+=n*speed
    for car in tree(member(directory,manifest,"vehroute.xml.gz")).findall("vehicle"):
        vid=car.get("id")
        if vid not in departures or vid in teleports or abs(float(car.get("depart",-100))-departures[vid])>1:
            continue
        route=car.find("route")
        if route is None or "exitTimes" not in route.attrib:
            continue
        edge_ids=route.get("edges").split()
        exits=list(map(float,route.get("exitTimes").split()))
        external=[i for i,edge in enumerate(edge_ids) if edge[:1]!=":"]
        for i in external[1:-1]:
            edge=edge_ids[i]
            if i>=len(exits) or edge not in current:
                continue
            enter,leave=exits[i-1:i+1]
            if not 0 <= enter < leave <= manifest["spec"]["end"]:
                continue
            elapsed=leave-enter
            center=int(enter/bin_size)*bin_size+bin_size//2
            bucket=profiles[edge][str(center)]
            bucket[0]+=1
            bucket[1]+=elapsed
            if cutoff-300 < leave <= cutoff:
                current[edge][2]+=1
                current[edge][3]+=elapsed
    return current,{edge:dict(bins) for edge,bins in profiles.items()}


def same_view(current, original):
    return current.keys()==original.keys() and all(
        math.isclose(n,old,rel_tol=1e-13,abs_tol=1e-9)
        for edge,vector in current.items() for n,old in zip(vector,original[edge],strict=True))


def historical_link(bank, edge):
    windows=[row["observations"]["current"][edge] for row in bank]
    hist=[math.fsum(w[i] for w in windows if (w[0]>=30 if i<2 else w[2]>=3)) for i in range(4)]
    support=defaultdict(list)
    for row in bank:
        for clock,(n,total) in row["observations"]["entry_profiles"].get(edge,{}).items():
            if n>=3:
                support[int(clock)].append((n,total))
    return hist,{clock:math.fsum(x[1] for x in items)/sum(x[0] for x in items) for clock,items in support.items()}


def historical_time(profile, clock, fallback):
    nearby=sorted(profile,key=lambda k:(abs(k-clock),-k))
    if not nearby or abs(nearby[0]-clock)>450:
        return fallback,False
    before=max((x for x in profile if x<=clock),default=None)
    after=min((x for x in profile if x>=clock),default=None)
    if before is None or after is None or after==before or after-before>600:
        return profile[nearby[0]],True
    fraction=(clock-before)/(after-before)
    return (1-fraction)*profile[before]+fraction*profile[after],True


def check_costs(pred, route, geometry, current, bank, fitted, cfg):
    methods=tuple(pred["times"])
    times=dict.fromkeys(methods,0.)
    coverage=dict(times)
    exp,ev=cfg["experiment"],cfg["vehicle"]
    length_age=with_anomaly=0.
    k,decay=fitted["hyper"]["entry"]
    for i,edge in enumerate(route["edges"]):
        length=geometry[edge]["length_m"]
        free=length/geometry[edge]["speed_mps"]
        history,profile=bank[edge]
        past_n, now_n=history[2],current[edge][2]
        past_t=history[3]/past_n if past_n>=3 else free
        now_t=current[edge][3]/now_n if now_n>=3 else free
        both=past_n>=3 and now_n>=3
        delta=now_t-past_t if both else 0.
        past_a, now_a=(length/max(.5,v[1]/v[0]) if v[0]>=30 else free for v in (history,current[edge]))
        pieces={"F0":(free,False),"HA":(past_a,history[0]>=30),"CA":(now_a,current[edge][0]>=30),
                "HT":(past_t,past_n>=3),"CT":(now_t,now_n>=3)}
        for method in ("H-TD","H+C-fixed","H+C-entry"):
            clock=exp["request_s"]+times[method]
            cost,supported=historical_time(profile,clock,past_t)
            correction=0.
            if method=="H+C-fixed":
                correction=delta*fitted["hyper"]["fixed"]
            if method=="H+C-entry":
                age=clock-exp["cutoff_s"]
                correction=(delta*now_n/(now_n+k)*math.exp(-age/decay)) if now_n>=3 else 0.
                length_age+=length*age
                with_anomaly+=length*both
            pieces[method]=(max(length/45.,min(4*max(cost,free),cost+correction)),supported or past_n>=3)
        junction=route["connector_s"][i] if i<len(route["connector_s"]) else 0.
        for method,(cost,observed) in pieces.items():
            times[method]+=cost+junction
            coverage[method]+=length*observed
    exposure=route["external_m"]
    distance=(exposure+route["internal_m"])/1000
    energy={"E-D":distance*1000*ev["comparison_kwh_per_km"]}
    for model,time in (("E-HT","H-TD"),("E-fixed","H+C-fixed"),("E-entry","H+C-entry"),("E-duration","H+C-entry")):
        hours=times[time]/3600
        features=[1.,distance,hours]
        if model!="E-duration":
            features.append(route["junctions"]/100)
        if model in ("E-fixed","E-entry"):
            features.append(distance*(distance/max(hours,.0005)/50)**2)
        energy[model]=1000*math.fsum(a*b for a,b in zip(features,fitted["coefficients"][model],strict=True))
    expected={"times":times,"coverage":{m:c/exposure for m,c in coverage.items()},"energy_wh":energy}
    for family,values in expected.items():
        ensure(values.keys()==pred[family].keys() and all(abs(value-pred[family][m])<1e-7 for m,value in values.items()),
               f"independently rebuilt {family} differs for {pred['draw']}/{pred['arm']}/{pred['route']}")
    ensure(abs(pred["entry_age_s"]-length_age/exposure)<1e-7 and
           abs(pred["anomaly_share"]-with_anomaly/exposure)<1e-7,"entry-age or anomaly-share differs")


def causal_forecasts(lock, fitted, predictions):
    geom=read(RESULTS/"geometry-panel-v1.json")
    bank=read(RESULTS/"history_bank.json")
    ensure({r["draw"] for r in bank}==set(fitted["fit_draws"]),"history-bank donor membership differs")
    exp=lock["config"]["experiment"]
    cutoff,bin_size=exp["cutoff_s"],exp["profile_bin_s"]
    for row in bank:
        path=Path(row["source"])
        ensure(path.parts[-4:-1] == (row["draw"],"R","full"),"history donor path differs")
        ensure(sha(path)==row["source_sha256"] and read(path)==row["observations"],"historical view seal differs")
        m=read(path.parent/"manifest.json")
        direct= reconstruct_view(path.parent,m,geom["geometry"],cutoff,bin_size)
        ensure(same_view(direct[0],row["observations"]["current"]) and
               direct[1]==row["observations"]["entry_profiles"],
               f"independently rebuilt history differs: {row['draw']}")
    draw_by_id={d["draw"]:d for d in lock["test"]}
    control_stamps={(r["draw"],r["arm"]):r for r in read(RESULTS/"evaluation_controls.json")}
    ensure(control_stamps.keys()=={(draw,arm) for draw in draw_by_id for arm in lock["arms"]},
           "stopped-control ledger membership differs")
    selected={min(draw_by_id),max(draw_by_id)}
    route_by_id={r["route"]:r for r in geom["routes"]}
    count=0
    for draw in sorted(selected):
        compatible=[row for row in bank if row["archetype"]==draw_by_id[draw]["archetype"]]
        history={edge:historical_link(compatible if len(compatible)>=3 else bank,edge) for edge in geom["geometry"]}
        for arm in lock["arms"]:
            path=RAW/geom["version"]/draw/arm/"stopped"
            m=read(path/"manifest.json")
            sealed=path/"forecast-view.json"
            frozen=read(sealed)
            ensure(m["spec"]["end"]==cutoff and m["identity"]==frozen["stopped_identity"]
                   and m["files"]==frozen["stopped_files"] and
                   all(sha(path/name)==digest for name,digest in m["files"].items()),"causal raw manifest differs")
            current,_=reconstruct_view(path,m,geom["geometry"],cutoff,bin_size)
            view=frozen["view"]
            ensure(set(view)=={"cutoff_s","horizon_s","current"} and view["cutoff_s"]==view["horizon_s"]==cutoff and
                   same_view(current,view["current"]),
                   "independently observed cutoff values differ")
            total=[math.fsum(current[edge][i] for edge in geom["corridors"]["U2"]["edges"]) for i in range(4)]
            ensure(control_stamps[draw,arm]["stopped"]==m["identity"] and all(abs(a-b)<1e-8 for a,b in zip(
                total,control_stamps[draw,arm]["u2_corridor_window"],strict=True)),"sealed corridor observation differs")
            view_sha=sha(sealed)
            for row in predictions:
                if row["draw"]==draw and row["arm"]==arm:
                    ensure(row["view_sha256"]==view_sha,"sealed prediction depends on another view")
                    check_costs(row,route_by_id[row["route"]],geom["geometry"],current,history,fitted,lock["config"])
                    count+=1
    return {"views":len(selected)*len(lock["arms"]),"historical_donors":len(bank),"route_forecasts":count}


def trajectory_witnesses(lock, geometry, labels):
    corridor=set(geometry["corridors"]["U2"]["edges"])
    route_ids={}
    for row in sorted(geometry["routes"],key=lambda route:route["route"]):
        if corridor.intersection(row["edges"]):
            route_ids.setdefault(row["origin"], row["route"])
    ids={row["draw"] for row in lock["test"]}
    endpoints={min(ids),max(ids)}
    selected=[r for r in labels if r["draw"] in endpoints and r["route"] in route_ids.values()]
    evidence=[]
    for row in selected:
        path=Path(row["directory"])
        outcome={key:row[key] for key in ("draw","arm","route","status","directory")}
        if row["status"]=="valid":
            _,series=battery(path)
            physical=row["physical"]
            outcome.update({"battery_ticks":len(series),"stopped_ticks":sum(x["speed_mps"]<=.10 for x in series),
                            "internal_ticks":sum(x["lane"].startswith(":") for x in series),
                            "positive_acceleration_ticks":sum(x["accel_mps2"]>.10 for x in series),
                            "braking_ticks":sum(x["accel_mps2"]<-.10 for x in series),
                            "mean_exported_speed_mps":average([x["speed_mps"] for x in series]),
                            "gross_wh":physical["gross_wh"],"regenerated_wh":physical["regenerated_wh"],
                            "peak_wh":physical["peak_wh"],"motion_s":physical["motion_s"]})
        evidence.append(outcome)
    emit("motion_witnesses.json",{"scope":"first and last draw; lexical first corridor path per exposed origin",
                                  "routes_by_origin":route_ids,"records":evidence})
    return len(evidence)


def seed_values(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if isinstance(item,int) and "seed" in key.lower():
                yield item
            else:
                yield from seed_values(item)
    elif isinstance(value,list):
        for row in value:
            yield from seed_values(row)


def verify_development():
    import yaml

    fit,screen,training,validation=(read(RESULTS/name) for name in
        ("fitted.json","soc_screen.json","training.json","validation.json"))
    geometry=read(RESULTS/"geometry-panel-v1.json")
    orig={r["route"]:r["origin"] for r in geometry["routes"] if not r["heldout_origin"]}
    tr={r["draw"] for r in training["draws"]}
    val={r["draw"] for r in validation["draws"]}
    ensure(len(tr)==12 and len(val)==8 and tr.isdisjoint(val) and
           tr==set(fit["fit_draws"]) and val==set(fit["selection_draws"]),"development draws differ")
    for cohort,draws in ((training,tr),(validation,val)):
        membership={(r["draw"],r["arm"],r["route"]) for r in cohort["labels"]}
        expected={(draw,arm,route) for draw in draws for arm in ("R","U1") for route in orig}
        ensure(membership==expected and len(membership)==len(cohort["labels"]),"development route membership differs")
    source_soc=screen["grid"]
    eligible=sorted(x for x in source_soc if x<.20)
    cases=defaultdict(list)
    for row in training["labels"]:
        collection=cases[row["draw"],row["arm"],orig[row["route"]]]
        if row["status"]=="valid":
            collection.append(row["physical"]["peak_wh"])
    candidates=[]
    for band in (eligible[i:i+3] for i in range(len(eligible)-2)):
        possible=0
        mixed=[]
        for (_,_,origin),peaks in cases.items():
            for charge in band:
                flags=[value<=26800*(charge-.05) for value in peaks]
                possible+=any(flags)
                if any(flags) and not all(flags):
                    mixed.append(origin)
        n=len(cases)*len(band)
        if len(mixed)/n>=.30 and possible/n>=.50:
            candidates.append((-len(mixed),-len(set(mixed)),band))
    ensure(bool(candidates) and min(candidates)[2]==fit["band"]==screen["selected"]["band"],
           "independent energy headroom qualification or ranking differs")
    ar=read(RESULTS/"validation_decisions.json")
    groups=defaultdict(list)
    for row in ar:
        if row["soc"] in fit["band"]:
            groups[row["policy"],row["draw"]].append(row["bounds"][1])
    means=defaultdict(list)
    for (policy,_),values in groups.items():
        means[policy].append(average(values))
    scores={policy:average(v) for policy,v in means.items()}
    ensure(scores.keys()==fit["validation_mean_loss"].keys() and all(
        abs(value-fit["validation_mean_loss"][p])<1e-9 for p,value in scores.items()),"validation policy loss differs")
    choices=("HT-distance","CT-distance","historical-risk","fixed-risk","history-empirical")
    ensure(min(choices,key=lambda p:(fit["validation_mean_loss"][p],p))==fit["baseline"],
           "validation-selected credible baseline differs")
    for field,method in (("fixed","H+C-fixed"),("entry","H+C-entry")):
        block=fit["hyper"]["validation_candidates"]
        relevant=block[:5] if field=="fixed" else block[5:]
        best=min(relevant,key=lambda option:(option["validation_draw_MAE"][method],option[field]))
        ensure(best[field]==fit["hyper"][field],"chosen traffic shrinkage differs")
    ensure(all(set(groups)==tr for groups in fit["residual_draw_ids"].values()),
           "cross-fitted residual donors differ from the training split")
    exp=yaml.safe_load(Path("configs/stage7.yaml").read_text(encoding="utf-8"))["experiment"]
    allocated=[seed for split,first in exp["seed_bases"].items()
               for seed in range(first,first+2*exp.get(f"{split}_draws",2))]
    previous=set(seed_values(read(Path("results/stage5_1/p4/lock.json"))["plan"]))
    ensure(len(allocated)==len(set(allocated)) and not previous.intersection(allocated),
           "stage7 seeds overlap among splits or with prior P4")
    out={"result":"PASS","training_draws":len(tr),"validation_draws":len(val),"primary_soc":fit["band"],
         "selected_baseline":fit["baseline"],"validation_policies":len(scores),"seed_split_disjoint":True,
         "all_stage7_seeds_checked":len(allocated),"prior_p4_seeds_checked":len(previous),
         "development_rows":len(training["labels"])+len(validation["labels"])}
    emit("development_audit.json",out)
    print(out,flush=True)


def compare_results(lock, fitted, predictions, labels, published):
    import numpy as np

    primary = read(RESULTS/"primary.json")
    ref_policies = SCHEMES | {f"proposed-risk-{g:g}":SCHEMES["proposed"] for g in (.05,.20)}
    geometry = read(RESULTS/"geometry-panel-v1.json")
    route_info = {r["route"]:r for r in geometry["routes"]}
    groups = defaultdict(list)
    pmap={(r["draw"],r["arm"],r["route"]):r for r in predictions}
    arrivals={(r["draw"],r["arm"],r["route"]):r for r in labels}
    ensure(len(pmap)==len(predictions) and len(arrivals)==len(labels)
           and set(pmap)==set(arrivals)=={tuple(k) for k in lock["plan"]},"membership or uniqueness mismatch")
    for key,p in pmap.items():
        groups[key[0],key[1],route_info[key[2]]["origin"]].append(p)
    lookup = {(r["draw"],r["arm"],r["origin"],r["soc"],r["policy"]):r for r in published}
    ensure(len(lookup)==len(published),"duplicated decision rows")
    calibration_rows=read(RESULTS/"calibration.json")
    calibration={(r["draw"],r["arm"],r["origin"],r["soc"],r["policy"],r["route"]):r for r in calibration_rows}
    ensure(len(calibration)==len(calibration_rows),"duplicated calibration rows")
    horizon = lock["config"]["experiment"]["loss_horizon_s"]
    ev = lock["config"]["vehicle"]
    guard = lock["config"]["experiment"]["risk_primary"]
    count = 0
    risk_count = 0
    rebuilt = defaultdict(dict)

    def bounds(arrival, limit):
        if arrival is None or arrival["status"]=="censored":
            return [horizon,horizon]
        if arrival["status"]!="valid":
            return [0,horizon]
        obs=arrival["physical"]
        elapsed = min(horizon,obs["request_to_arrival_s"]) if obs["peak_wh"]<=limit else horizon
        return [elapsed,elapsed]

    def status(arrival, limit):
        if arrival is None:
            return ("abstained",False,False)
        label=arrival["status"]
        if label=="censored":
            return (label,False,None)
        if label!="valid":
            return (label,None,None)
        obs=arrival["physical"]
        breach=obs["peak_wh"]>limit
        return (label,obs["request_to_arrival_s"]<=horizon and not breach,breach)

    residuals = fitted["residuals"]
    shuffled = {name:np.random.default_rng(739105).permutation([p[1] for p in group]).tolist()
                for name,group in residuals.items()}
    for (draw,arm,origin),menu in groups.items():
        for soc in fitted["grid"]:
            limit = ev["capacity_wh"]*(soc-ev["reserve_soc"])
            actual = {p["route"]:bounds(arrivals[draw,arm,p["route"]],limit) for p in menu}
            oracle = [min(v[i] for v in actual.values()) for i in (0,1)]
            candidates={p["route"]:arrivals[draw,arm,p["route"]] for p in menu}
            feasible={route for route,outcome in candidates.items() if status(outcome,limit)[1] is True}
            pairs=[(a,b) for a in actual for b in actual if route_info[a]["site"]!=route_info[b]["site"]]
            pair_oracle=[min([max(actual[a][i],actual[b][i]) for a,b in pairs]+[horizon]) for i in range(2)]
            for policy,(traffic,energy,mode) in ref_policies.items():
                qualifying=[]
                cutoff=float(policy.rsplit("-",1)[1]) if policy.startswith("proposed-risk-") else guard
                for p in menu:
                    route=p["route"]
                    elapsed,drawdown=p["times"][traffic],p["energy_wh"][energy]
                    if mode=="point":
                        predicted_loss, risk = elapsed,float(drawdown>limit)
                        take=drawdown<=limit
                    else:
                        source=f"{traffic}/{energy}"
                        if mode=="empirical" and route in fitted["historical_route"]:
                            scenarios=fitted["historical_route"][route]
                        elif mode=="shuffle":
                            scenarios=[[elapsed+pair[0],drawdown+y] for pair,y in zip(residuals[source],shuffled[source],strict=True)]
                        else:
                            scenarios=[[elapsed+pair[0],drawdown+pair[1]] for pair in residuals[source]]
                        risk=sum(max(0,e)>limit for _,e in scenarios)/len(scenarios)
                        take=mode=="neutral" or risk<=cutoff+1.e-12
                        predicted_loss=average([horizon if max(0,e)>limit else min(horizon,max(0,s)) for s,e in scenarios])
                    if take:
                        qualifying.append((round(predicted_loss,10),route,route_info[route]["site"],risk))
                    if policy in ("proposed","historical-risk","fixed-risk"):
                        outcome=calibration[draw,arm,origin,soc,policy,route]
                        ensure(abs(outcome["risk"]-risk)<1e-12 and outcome["eligible"]==take and
                               outcome["unsafe"]==status(candidates[route],limit)[2] and
                               outcome["support"]==p["anomaly_share"],"candidate calibration differs")
                        risk_count+=1
                qualifying.sort()
                chosen=qualifying[0][1] if qualifying else None
                second=next((row[1] for row in qualifying[1:] if row[2]!=qualifying[0][2]),None) if qualifying else None
                value=actual.get(chosen,[horizon,horizon])
                comparator=lookup[draw,arm,origin,soc,policy]
                ensure((chosen,second,value,oracle)==(comparator["route"],comparator["second"],comparator["bounds"],comparator["oracle"]),
                       f"decision disagreement {draw}/{arm}/{origin}/{soc}/{policy}")
                ensure((not qualifying and comparator["risk"] is None) or
                       (bool(qualifying) and abs(qualifying[0][3]-comparator["risk"])<1e-12),
                       "selected-route risk differs")
                regret=[max(0.,value[0]-oracle[1]),max(0.,value[1]-oracle[0])]
                ensure(regret==comparator["regret_bounds"],"selected regret differs")
                ensure(status(candidates.get(chosen),limit)==tuple(comparator[k] for k in
                       ("status","safe_arrival","reserve_violation")),"selected physical status differs")
                second_value=actual.get(second,[horizon,horizon])
                pair_value=[max(a,b) for a,b in zip(value,second_value,strict=True)]
                ensure(comparator["two_site_bounds"]==pair_value and comparator["two_site_oracle"]==pair_oracle and
                       comparator["two_site_regret_bounds"]==[max(0.,pair_value[i]-pair_oracle[1-i]) for i in range(2)] and
                       status(candidates.get(second),limit)[1:]==(comparator["second_safe"],comparator["second_violation"]),
                       "two-site loss or status differs")
                ensure(comparator["known_safe_routes"]==len(feasible) and
                       comparator["known_safe_sites"]==len({route_info[route]["site"] for route in feasible}) and
                       comparator["oracle_complete"]==all(lo==hi for lo,hi in actual.values()),"oracle coverage differs")
                count+=1
                if arm=="U2" and soc in fitted["band"] and policy in (fitted["baseline"],"proposed"):
                    rebuilt[draw,origin,soc][policy]=(chosen,value)
    pairs = defaultdict(list)
    for (draw,origin,soc),values in rebuilt.items():
        a,b=(values[p] for p in (fitted["baseline"],"proposed"))
        pairs[draw].append((0.,0.) if a[0]==b[0] else (a[1][0]-b[1][1],a[1][1]-b[1][0]))
    by_draw = {key:[average([p[i] for p in data]) for i in (0,1)] for key,data in sorted(pairs.items())}
    official = {row["draw"]:[row["lo"],row["hi"]] for row in primary["rows"]}
    ensure(by_draw.keys()==official.keys() and all(max(abs(a-b) for a,b in zip(val,official[key],strict=True))<1e-9
           for key,val in by_draw.items()),"draw estimates differ")
    ensure(all(abs(bound-average([p[i] for p in by_draw.values()]))<1e-9 for i,bound in enumerate(primary["bounds"])),
           "identified primary bounds differ")
    def check_interval(samples, result):
        mu=average(samples)
        variance=math.fsum((v-mu)**2 for v in samples)/(len(samples)-1)
        half=float(t.isf(.025,len(samples)-1))*math.sqrt(variance/len(samples))
        ensure(abs(mu-result["mean"])<1e-9 and max(abs(x-y) for x,y in zip(
            [mu-half,mu+half],result["t95"],strict=True))<1e-9,"primary CI mismatch")
        rng=random.Random(lock["config"]["experiment"]["bootstrap_seed"])
        boot=[]
        for _ in range(10000):
            counter=defaultdict(int)
            for _ in samples:
                counter[rng.randrange(len(samples))]+=1
            boot.append(math.fsum(samples[k]*v for k,v in counter.items())/len(samples))
        boot.sort()
        ensure(max(abs(x-y) for x,y in zip([boot[249],boot[9749]],result["bootstrap95"],strict=True))<1e-9,
               "paired bootstrap multiplicities differ")
    if all(a==b for a,b in by_draw.values()):
        check_interval([val[0] for val in by_draw.values()],primary["exact"])
    else:
        uncertain=primary["uncertain_effect_intervals"]
        for i, name in enumerate(("lower_endpoint","upper_endpoint")):
            check_interval([val[i] for val in by_draw.values()],uncertain[name])
    ensure(count==len(lookup) and risk_count==len(calibration),"compact verification has extra rows")
    return {"decisions_verified":count,"calibration_rows_verified":risk_count,
            "draws":len(by_draw),"matrix_outputs":len(arrivals),"result":"PASS"}


def audit(compact_only=False):
    lock = read(RESULTS/"lock.json")
    issued=read(RESULTS/"issued_forecasts.json")
    lock_payload={key:value for key,value in lock.items() if key!="lock_id"}
    lock_bytes=json.dumps(lock_payload,sort_keys=True,allow_nan=False,separators=(",",":")).encode("utf-8")
    ensure(hashlib.sha256(lock_bytes).hexdigest()==lock["lock_id"],"lock fingerprint differs")
    for name,value in lock["source_hashes"].items():
        normalized=Path(name).read_text(encoding="utf-8")
        raw=json.dumps(normalized,sort_keys=True,allow_nan=False,separators=(",",":")).encode("utf-8")
        ensure(hashlib.sha256(raw).hexdigest()==value,f"locked method source differs: {name}")
    ensure(sha(RESULTS/"fitted.json")==lock["fit_sha256"] and
           sha(RESULTS/"geometry-panel-v1.json")==lock["geometry_sha256"] and
           sha(RESULTS/"preflight.json")==lock["input_hashes"]["preflight"],"pinned model, geometry or input differs")
    ensure(issued["lock_id"]==lock["lock_id"] and issued["results_sha256"]==sha(RESULTS/"predictions.json")
           and issued["controls_sha256"]==sha(RESULTS/"evaluation_controls.json"),
           "issued forecast seal differs")
    for name,value in lock["development_hashes"].items():
        ensure(sha(RESULTS/name)==value,f"development evidence differs: {name}")
    fitted,predictions,labels,published=(read(RESULTS/file) for file in
        ("fitted.json","predictions.json","outcomes.json","decisions.json"))
    seeds=[d[field] for d in lock["seeds"] for field in ("demand_seed","behavior_seed")]
    ensure(len(seeds)==len(set(seeds)),"demand and behavior seeds overlap")
    split={d["draw"]:d["split"] for d in lock["seeds"]}
    ensure(set(fitted["fit_draws"])=={d for d,s in split.items() if s=="training"} and
           set(fitted["selection_draws"])=={d for d,s in split.items() if s=="validation"} and
           {d["draw"] for d in lock["test"]}=={d for d,s in split.items() if s=="test"},
           "fit/selection/test draw split differs")
    geometry=read(RESULTS/"geometry-panel-v1.json")
    development_routes={r["route"] for r in geometry["routes"] if not r["heldout_origin"]}
    ensure(set(fitted["fit_route_ids"])==development_routes,"fit includes an unregistered candidate")
    for split_name,draw_ids in (("training",fitted["fit_draws"]),("validation",fitted["selection_draws"])):
        development=read(RESULTS/f"{split_name}.json")
        ensure({(r["draw"],r["arm"],r["route"]) for r in development["labels"]}==
               {(draw,arm,route) for draw in draw_ids for arm in ("R","U1") for route in development_routes},
               f"forbidden or missing labels in {split_name}")
    ensure(all(set(ids)==set(fitted["fit_draws"]) for ids in fitted["residual_draw_ids"].values()),
           "cross-fitted residual lineage differs")
    outcome=compare_results(lock,fitted,predictions,labels,published)
    if not compact_only:
        start=read(RAW/"evaluation-started.json")
        ensure(start["issued"]==issued and start["lock_id"]==lock["lock_id"] and
               datetime.fromisoformat(start["started_utc"])>=datetime.fromisoformat(issued["issued_utc"])>=
               datetime.fromisoformat(lock["utc"]),"forecasts, release and outcome timestamps are out of order")
        outcome["causal_forecasts"]=causal_forecasts(lock,fitted,predictions)
        rows = sorted(labels,key=lambda r:(r["draw"],r["arm"],r["route"]))
        first,last = rows[0]["draw"],rows[-1]["draw"]
        valid = [r for r in rows if r["status"]=="valid"]
        forecast={ (r["draw"],r["arm"],r["route"]):r for r in predictions }
        extreme=sorted(valid,key=lambda r:abs(r["physical"]["peak_wh"]-
            forecast[r["draw"],r["arm"],r["route"]]["energy_wh"]["E-entry"]),reverse=True)[:3]
        budgets=[lock["config"]["vehicle"]["capacity_wh"]*(x-lock["config"]["vehicle"]["reserve_soc"]) for x in fitted["band"]]
        near=sorted(valid,key=lambda r:min(abs(r["physical"]["peak_wh"]-b) for b in budgets))[:5]
        selected={r["directory"]:r for r in rows if r["draw"] in (first,last) or r["status"]!="valid"}
        choose=random.Random(739081).sample(valid,min(20,len(valid)))
        selected.update({r["directory"]:r for r in [*extreme,*near,*choose]})
        verified=0
        for name,row in selected.items():
            directory=Path(name)
            if row["status"]=="missing":
                attempts=list(directory.glob("attempt-*"))
                ensure(len(attempts)==row["attempts"]>0 and any((p/"failure.json").is_file() for p in attempts),
                       "a missing witness lacks an attempted execution")
                continue
            manifest=read(directory/"manifest.json")
            ensure(datetime.fromisoformat(manifest["started_utc"])>=datetime.fromisoformat(issued["issued_utc"]),
                   "probe started before forecast issuance")
            if row["status"] in ("valid","censored"):
                battery(directory)
            else:
                events=raw_events(directory,manifest)
                ensure(row["status"]=="invalid" and any(
                    vehicle==ID for kind in ("teleport_start","teleport_end") for _,vehicle in events[kind]),
                    "invalid route has no raw teleport witness")
            control=directory.parent/"full"
            no_probe=read(control/"manifest.json")
            state_file=f"state-{lock['config']['experiment']['request_s']}.xml.gz"
            ensure(physical_snapshot(tree(member(control,no_probe,state_file)))==
                   physical_snapshot(tree(member(directory,manifest,state_file))),"raw predecision snapshot differs")
            request=lock["config"]["experiment"]["request_s"]
            original, counterfactual=raw_events(control,no_probe),raw_events(directory,manifest)
            ensure(original=={kind:[event for event in seq if event[0]<=request] for kind,seq in counterfactual.items()},
                   "UID event prefix differs at the decision time")
            verified+=1
        outcome["raw_witnesses"]=verified
        outcome["trajectory_witnesses"]=trajectory_witnesses(lock,geometry,labels)
    emit("independent_audit.json",outcome)
    print(outcome,flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physics",action="store_true")
    parser.add_argument("--development",action="store_true")
    parser.add_argument("--compact-only",action="store_true")
    args=parser.parse_args()
    if args.physics:
        physics()
    elif args.development:
        verify_development()
    else:
        audit(args.compact_only)
