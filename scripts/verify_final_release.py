"""Independently reconcile the principal manuscript values and deposit inventory."""

from collections import Counter, defaultdict
import csv
from hashlib import file_digest
import json
from pathlib import Path
from statistics import median


ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"results/source"


def load(path):
    return json.loads(path.read_bytes())


def earlier():
    with (SOURCE/"prior/route_cases.csv").open(encoding="utf-8",newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["status"]=="valid" and r["scope"]=="fixed"]
    fixed = {}
    summary = {}
    digits = {"old":(1,0),"historical_motion":(0,1)}
    for method,precision in digits.items():
        cases = [r for r in rows if r["method"]==method]
        fixed[method] = {r["case"] for r in cases}
        if len(fixed[method])!=len(cases):
            raise AssertionError("duplicate matched physical case")
        counts=Counter((r["pred_joint"],r["actual_joint"]) for r in cases)
        metrics=[median(abs(float(r["pred_"+k])-float(r["actual_"+k])) for r in cases)
                 for k in ("arrival_s","margin_wh")]
        joint=", ".join(str(counts[a,b]) for a,b in [("True","True"),("True","False"),("False","False"),("False","True")])
        summary[method]=[f"{value:,.{places}f}" for value,places in zip(metrics,precision)] + [joint]
    assert fixed["old"]==fixed["historical_motion"] and len(fixed["old"])==144
    return summary


def new():
    plans = load(SOURCE/"release_forecasts.json")["evidence"]
    pred = {x["id"]:x for x in plans["predictions"]}
    physical = load(SOURCE/"release_outcomes.json")["results"]
    checked=load(ROOT/"results/verification/physical_readback.json")["readbacks"]
    independent={r["case"]:r for r in checked}
    valid=[r for r in physical if r["status"]=="valid" and r["scope"]=="index"]
    counts=Counter()
    errors={"arrival":[],"margin":[]}
    for row in valid:
        measured=independent[row["id"]]
        y=pred[row["id"]]
        budget=row["deadline_s"]-row["issue_s"]
        errors["arrival"].append(abs(measured["arrival_s"]-y["elapsed_s"]))
        errors["margin"].append(abs(measured["minimum_wh"]-y["min_wh"]))
        counts[y["elapsed_s"]<=budget and y["min_wh"]>=1340,
               measured["arrival_s"]<=budget and measured["minimum_wh"]>=1340]+=1
    return {"NewArrival":f"{median(errors['arrival']):.1f}","NewMargin":f"{median(errors['margin']):.1f}",
            "NewValid":len(valid),"NewTP":counts[True,True],"NewFP":counts[True,False],
            "NewTN":counts[False,False],"NewFN":counts[False,True]}


def timings():
    all_jobs=load(SOURCE/"release_timings.json")
    jobs=[r for r in all_jobs["rows"] if r["status"]=="ok"]
    index={(j["case"]["draw"],j["repeat"],j["method"],r["phase"]):r
           for j in jobs for r in j["phases"] if r["status"]=="ok"}
    paired=defaultdict(list)
    local=[]
    for (draw,rep,method,name),repair in index.items():
        if method!="DART-EV" or (draw,rep,"FULL-K",name) not in index:
            continue
        full=index[draw,rep,"FULL-K",name]
        scope="broad" if name=="recent observations" else "local"
        paired[scope,draw,"pipeline"].append(full["pipeline_ms"]/repair["pipeline_ms"])
        paired[scope,draw,"patch"].append(full["index_ms"]/repair["index_ms"])
        if scope=="local":
            local.append((repair,full))
    def headline(scope,endpoint):
        return f"{median(median(v) for (s,_,e),v in paired.items() if s==scope and e==endpoint):.2f}"
    return {"LocalRatio":headline("local","pipeline"),"LocalPatchRatio":headline("local","patch"),
            "BroadRatio":headline("broad","pipeline"),"LocalPairs":len(local),
            "NoOpPairs":sum(a["changed_arcs"]==0 for a,_ in local),
            "LocalRepairMs":f"{median(a['pipeline_ms'] for a,_ in local):.2f}",
            "LocalFullMs":f"{median(b['pipeline_ms'] for _,b in local):.2f}",
            "BenchmarkJobs":len(jobs)}


def verify():
    previous=earlier()
    p,c=previous["old"],previous["historical_motion"]
    expected={"BaselineArrival":p[0],"BaselineMargin":p[1],"OldJoint":p[2],"CorrectedArrival":c[0],
              "CorrectedMargin":c[1],"CorrectedJoint":c[2],"PriorValid":144} | new() | timings()
    provided=load(SOURCE/"manuscript_values.json")
    definitions=(SOURCE/"manuscript_values.tex").read_text(encoding="utf-8").splitlines()
    for field,value in expected.items():
        assert value==provided[field] and rf"\newcommand{{\{field}}}{{{value}}}" in definitions, field
    fig=ROOT/"results/figures"
    assert all(p.suffix in {".png",".md"} for p in fig.rglob("*") if p.is_file())
    assert len(list((fig/"main").glob("*.png")))==6 and len(list((fig/"supplementary").glob("*.png")))==3
    tabs=ROOT/"results/tables"
    assert len(list((tabs/"main").glob("*.md")))==4 and len(list((tabs/"supplementary").glob("*.md")))==3
    files=load(ROOT/"results/verification/release_manifest.json")["files"]
    for path,receipt in files.items():
        with (ROOT/path).open("rb") as stream:
            assert file_digest(stream,"sha256").hexdigest()==receipt["sha256"],path
    print(json.dumps({"independent_manuscript_values":len(expected),"checksummed_files":len(files),
                      "figures":9,"tables":7,"fixed_matched_routes":144,"new_selected_routes":expected["NewValid"],
                      "timed_workers":expected["BenchmarkJobs"]},sort_keys=True))


if __name__=="__main__":
    verify()
