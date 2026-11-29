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
    temporary.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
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


def battery(directory):
    manifest = read(directory/"manifest.json")
    ensure(all(sha(directory/name)==val for name,val in manifest["files"].items()), f"modified raw file {directory}")
    with gzip.open(member(directory,manifest,"events.json.gz"),"rb") as stream:
        events = json.load(stream)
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
    ensure(len(ends)==1,"probe trip identity differs")
    trip = ends[0]
    status = manifest["physical"]["status"]
    if status == "censored":
        ensure(all(v!=ID for _,v in events["arrive"]) and trip.get("vaporized")=="end", "censor evidence disagrees")
        return manifest, rows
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
    ensure(sum(vid==ID for _,vid in events["arrive"])==1 and sum(vid==ID for _,vid in events["depart"])==1,
           "probe event presence differs")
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
    emit("physical_audit.json",{"status":"PASS","reconstructed":notes,"trace_source":vectors})


def average(x):
    return math.fsum(x)/len(x)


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
    horizon = lock["config"]["experiment"]["loss_horizon_s"]
    ev = lock["config"]["vehicle"]
    guard = lock["config"]["experiment"]["risk_primary"]
    count = 0
    rebuilt = defaultdict(dict)

    def bounds(arrival, limit):
        if arrival is None or arrival["status"]=="censored":
            return [horizon,horizon]
        if arrival["status"]!="valid":
            return [0,horizon]
        obs=arrival["physical"]
        elapsed = min(horizon,obs["request_to_arrival_s"]) if obs["peak_wh"]<=limit else horizon
        return [elapsed,elapsed]

    residuals = fitted["residuals"]
    shuffled = {name:np.random.default_rng(739105).permutation([p[1] for p in group]).tolist()
                for name,group in residuals.items()}
    for (draw,arm,origin),menu in groups.items():
        for soc in fitted["grid"]:
            limit = ev["capacity_wh"]*(soc-ev["reserve_soc"])
            actual = {p["route"]:bounds(arrivals[draw,arm,p["route"]],limit) for p in menu}
            oracle = [min(v[i] for v in actual.values()) for i in (0,1)]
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
                qualifying.sort()
                chosen=qualifying[0][1] if qualifying else None
                second=next((row[1] for row in qualifying[1:] if row[2]!=qualifying[0][2]),None) if qualifying else None
                value=actual.get(chosen,[horizon,horizon])
                comparator=lookup[draw,arm,origin,soc,policy]
                ensure((chosen,second,value,oracle)==(comparator["route"],comparator["second"],comparator["bounds"],comparator["oracle"]),
                       f"decision disagreement {draw}/{arm}/{origin}/{soc}/{policy}")
                regret=[max(0.,value[0]-oracle[1]),max(0.,value[1]-oracle[0])]
                ensure(regret==comparator["regret_bounds"],"selected regret differs")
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
    if all(a==b for a,b in by_draw.values()):
        samples=[val[0] for val in by_draw.values()]
        mu=average(samples)
        variance=math.fsum((v-mu)**2 for v in samples)/(len(samples)-1)
        half=float(t.isf(.025,len(samples)-1))*math.sqrt(variance/len(samples))
        ensure(abs(mu-primary["exact"]["mean"])<1e-9 and max(abs(x-y) for x,y in zip(
            [mu-half,mu+half],primary["exact"]["t95"],strict=True))<1e-9,"primary CI mismatch")
        rng=random.Random(lock["config"]["experiment"]["bootstrap_seed"])
        boot=[]
        for _ in range(10000):
            counter=defaultdict(int)
            for _ in samples:
                counter[rng.randrange(len(samples))]+=1
            boot.append(math.fsum(samples[k]*v for k,v in counter.items())/len(samples))
        boot.sort()
        ensure(max(abs(x-y) for x,y in zip([boot[249],boot[9749]],primary["exact"]["bootstrap95"],strict=True))<1e-9,
               "paired bootstrap multiplicities differ")
    return {"decisions_verified":count,"draws":len(by_draw),"matrix_outputs":len(arrivals),"result":"PASS"}


def audit(compact_only=False):
    lock = read(RESULTS/"lock.json")
    issued=read(RESULTS/"issued_forecasts.json")
    ensure(issued["lock_id"]==lock["lock_id"] and issued["results_sha256"]==sha(RESULTS/"predictions.json"),
           "issued forecast seal differs")
    fitted,predictions,labels,published=(read(RESULTS/file) for file in
        ("fitted.json","predictions.json","outcomes.json","decisions.json"))
    ensure(set(fitted["fit_draws"]).isdisjoint(d["draw"] for d in lock["test"]),"training includes evaluation seed")
    outcome=compare_results(lock,fitted,predictions,labels,published)
    if not compact_only:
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
                ensure(row["attempts"]>0,"a missing witness lacks an attempted execution")
                continue
            manifest=read(directory/"manifest.json")
            ensure(datetime.fromisoformat(manifest["started_utc"])>=datetime.fromisoformat(issued["issued_utc"]),
                   "probe started before forecast issuance")
            if row["status"] in ("valid","censored"):
                battery(directory)
            control=directory.parent/"full"
            no_probe=read(control/"manifest.json")
            state_file=f"state-{lock['config']['experiment']['request_s']}.xml.gz"
            ensure(physical_snapshot(tree(member(control,no_probe,state_file)))==
                   physical_snapshot(tree(member(directory,manifest,state_file))),"raw predecision snapshot differs")
            verified+=1
        outcome["raw_witnesses"]=verified
    emit("independent_audit.json",outcome)
    print(outcome,flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physics",action="store_true")
    parser.add_argument("--compact-only",action="store_true")
    args=parser.parse_args()
    if args.physics:
        physics()
    else:
        audit(args.compact_only)
