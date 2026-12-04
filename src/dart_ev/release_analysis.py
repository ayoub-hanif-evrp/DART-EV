"""Numerical source validation and independent raw SUMO trace readback."""

from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import json
import os
from pathlib import Path
import random
from statistics import median
from zipfile import ZipFile

from dart_ev.incremental.independent_audit import _prefix, _trip_singles, verify_trace
from dart_ev.incremental.units import require_energy_schema
from dart_ev.release_integrity import file_entry
from dart_ev.incremental.schema import checksum, digest, read, write
from dart_ev.realism.release_study import (
    SOURCE, WORK, inputs, locked, active_locked, read_yaml, DESIGN)
from dart_ev.realism.statistics import confusion, errors, pair_bootstrap, paired_ratio, percentile


PRIOR = SOURCE/"prior"
VERIFICATION = Path("results/verification")
KEYS = ("arrival_s","margin_wh")


def csv_read(path):
    with path.open(encoding="utf-8",newline="") as source:
        return list(csv.DictReader(source))


def prior_rows():
    provenance = read(PRIOR/"source_receipt.json")
    for name,item in provenance["files"].items():
        # Receipts record canonical (LF) bytes; verify canonically so a
        # CRLF working tree and a fresh LF checkout agree (review step 3).
        entry = file_entry(PRIOR, name)
        if entry["sha256"]!=item["sha256"] or entry["bytes"]!=item["bytes"]:
            raise ValueError(f"prior evidence checksum differs: {name}")
    cases = csv_read(PRIOR/"route_cases.csv")
    rows = []
    for row in cases:
        if row["scope"]!="fixed" or row["status"]!="valid":
            continue
        rows.append(row | {k:row[k]=="True" for k in ("actual_joint","pred_joint","actual_time","pred_time",
                                                     "actual_reserve","pred_reserve")} |
                    {k:float(v) for k,v in row.items() if k.startswith(("error_","actual_","pred_"))
                     and k.rsplit("_",1)[-1] in {"s","wh","pp"}})
    return rows


def observed(selected):
    forecasts = read(SOURCE/"release_forecasts.json")
    measured = read(SOURCE/"release_outcomes.json")
    data = forecasts["evidence"]
    if forecasts["plan_sha256"]!=digest(data) or measured["plan_sha256"]!=digest(data):
        raise ValueError("fresh simulation plan does not bind outcomes")
    # Active compact reproduction accepts only explicitly amended source deltas.
    # Historical plan hashes must still bind the immutable parent lock.
    active = active_locked(runtime=False)
    parent_lock = active["lock"] if isinstance(active, dict) else locked(runtime=False)
    if forecasts["protocol_sha256"] != digest(parent_lock):
        raise ValueError("case plan does not bind parent release lock")
    plans = {p["id"]:p for p in data["plans"]}
    predictions = {p["id"]:p for p in data["predictions"]}
    if len(plans)!=32 or set(plans)!={p["id"] for p in measured["results"]}:
        raise ValueError("physical sample flow does not reconcile")
    rows = []
    for case in measured["results"]:
        case_id = case["id"]
        if any(case.get(k)!=v for k,v in plans[case_id].items()):
            raise ValueError("actual case metadata differs")
        row = {k:case.get(k) for k in ("id","draw","arm","scope","condition","budget_s","status","grid_s","initial_soc")}
        forecast = predictions.get(case_id,{})
        if forecast:
            row |= {"pred_arrival_s":forecast["elapsed_s"],"pred_margin_wh":forecast["min_wh"]-1340,
                    "pred_gross_wh":forecast["gross_wh"],"pred_regen_wh":forecast["regen_wh"],
                    "pred_time":forecast["elapsed_s"]<=case["budget_s"],"pred_reserve":forecast["min_wh"]>=1340,
                    "metres":case["route"]["metres"]}
            row["pred_joint"] = row["pred_time"] and row["pred_reserve"]
        if case["status"]=="valid":
            sample = case["physical"]
            elapsed = sample["arrival_s"]-case["issue_s"]
            minimum = sample["minimum_wh"]
            if selected is not None:
                ticks = selected[case_id]
                independent_min = min(26800*case["initial_soc"],sample["terminal_capacity_wh"],*(tick[6] for tick in ticks))
                if abs(independent_min-minimum)>.002:
                    raise ValueError("minimum charge disagrees with compact signed trace")
            row |= {"actual_arrival_s":elapsed,"actual_margin_wh":minimum-1340,
                    "actual_gross_wh":sample["gross_wh"],"actual_regen_wh":sample["regenerated_wh"],
                    "actual_time":elapsed<=case["budget_s"],"actual_reserve":minimum>=1340}
            row["actual_joint"] = row["actual_time"] and row["actual_reserve"]
            row.update({f"error_{k}":row[f"pred_{k}"]-row[f"actual_{k}"] for k in (*KEYS,"gross_wh","regen_wh")})
        rows.append(row)
    return forecasts,measured,rows


def raw_one(root, case, physical, checked, seal=None):
    direct = case["draw"]+"-"+case["arm"]
    folder = root/"probe"/case["id"]
    spec = read(folder/"manifest.json")
    if seal is not None:
        frozen = seal["evidence"]
        required = (spec["spec"]["specification_sha256"]==digest(frozen["plans"]) and
                    datetime.fromisoformat(spec["started_utc"])>=datetime.fromisoformat(seal["sealed_utc"]))
        if not required:
            raise ValueError("actual simulator run precedes its frozen forecast")
    if checksum(folder/"manifest.json")!=case["manifest_sha256"]:
        raise ValueError("probe manifest bytes differ")
    issue = case["issue_s"]
    match = direct,issue
    if match not in checked:
        other = root/"control"/direct
        control = read(other/"manifest.json")
        if seal is not None and checksum(other/"manifest.json")!=seal["controls"][direct]:
            raise ValueError("control manifest does not match seal")
        checked[match] = _prefix(other,control,issue)[0]
    prefix,event = _prefix(folder,spec,issue)
    if prefix!=checked[match] or any(ident=="dart-ev-validation-probe" for kind,rows in event.items()
                                    if kind.startswith("teleport") for _,ident in rows):
        raise ValueError("background prefix mismatch or probe teleport")
    route = case["route"]
    trace,final,_,departure = _trip_singles(folder,spec,{"destination_pos_m":route["arrival_pos_m"],"path_edges":route["edges"]})
    minimum = verify_trace(trace,final,26800,26800*case["initial_soc"])
    if (abs(minimum-physical["minimum_wh"])>.002 or final[0]!=physical["arrival_s"] or
        departure!=physical["depart_s"] or abs(final[2]-physical["gross_wh"])>.002 or
        abs(final[3]-physical["regenerated_wh"])>.002):
        raise ValueError("independent readback differs from reported physical trace")
    internal = [0.,0.]
    gross = regen = 0.
    for _,_,_,new_gross,new_regen,lane in trace:
        if lane.startswith(":"):
            internal[0] += new_gross-gross
            internal[1] += new_regen-regen
        gross,regen = new_gross,new_regen
    return {"case":case["id"],"draw":case["draw"],"arrival_s":final[0]-issue,"minimum_wh":minimum,
            "gross_wh":final[2],"regenerated_wh":final[3],"terminal_gross_increment_wh":final[2]-gross,
            "terminal_regenerated_increment_wh":final[3]-regen,"internal_gross_wh":internal[0],
            "internal_regenerated_wh":internal[1],"ticks":len(trace),"departure_s":departure-issue}


def raw_audit():
    forecast,outcomes,_ = observed(None)
    checked = {}
    readbacks = [raw_one(WORK/"physical",r,r["physical"],checked,forecast)
                 for r in outcomes["results"] if r["status"]=="valid"]
    _,_,archive,*_ = inputs()
    old_rows = [r for r in prior_rows() if r["method"]=="historical_motion" and r["pred_joint"] and not r["actual_joint"]]
    zip_path = Path(os.environ["LOCALAPPDATA"])/"DART-EV-archives/pre-final-release-bd3f78e/baseline-tree.zip"
    with ZipFile(zip_path) as previous:
        original = json.loads(previous.read("results/corrected/outcomes.json"))["results"]
    indexed = {r["id"]:r for r in original}
    misses = []
    prior_prefixes = {}
    for fault in old_rows:
        case = indexed[fault["case"]]
        raw = raw_one(archive/"test",case,case["physical"],prior_prefixes)
        misses.append(raw | {k:fault[k] for k in ("pred_margin_wh","actual_margin_wh","pred_gross_wh","pred_regen_wh",
                                                  "stopped_s","internal_s","condition","arm")})
    report = {"readbacks":readbacks,"count":len(readbacks),"prefixes":len(checked),
              "prior_reserve_failures":misses,"prior_failure_draws":len({r["draw"] for r in misses}),
              "protocol_sha256":forecast["protocol_sha256"],"sealed_plan":forecast["plan_sha256"]}
    write(VERIFICATION/"physical_readback.json",report)
    print("independent raw readbacks",len(readbacks),"old reserve failures",len(misses))


def clustered_interval(rows, metric, protocol):
    clusters=defaultdict(list)
    for row in rows:
        clusters[row["draw"]].append(row)
    groups=list(clusters.values())
    rng=random.Random(protocol["bootstrap_seed"])
    boot=[metric([r for group in rng.choices(groups,k=len(groups)) for r in group])
          for _ in range(protocol["bootstrap_samples"])] if groups else []
    boot=[x for x in boot if x is not None]
    return [percentile(boot,.025),percentile(boot,.975)]


def stage_metrics(rows, protocol):
    data = [r for r in rows if r["status"]=="valid"]
    metrics = {key:errors([r["error_"+key] for r in data]) for key in (*KEYS,"gross_wh","regen_wh")}
    for key in KEYS:
        def estimate(items):
            values=[abs(row["error_"+key]) for row in items if "error_"+key in row]
            return median(values) if values else None
        metrics[key]["interval"] = clustered_interval(rows,estimate,protocol)
    result={key:confusion(rows,key) for key in ("joint","time","reserve")}
    for variable in ("false_feasible_given_predicted_feasible","false_infeasible_given_predicted_infeasible"):
        result["joint"][variable+"_interval"] = clustered_interval(rows,lambda x:confusion(x,"joint")[variable],protocol)
    return {"errors":metrics,"classification":result,"flow":dict(Counter(r["status"] for r in rows))}


def compare_grids(horizons):
    panels={r["step_s"]:{row["origin"]:row for row in r["queries"]} for r in horizons
            if r["status"]=="ok" and r["scope"]=="eight" and r["budget_s"]==300}
    ref=panels[1]
    output=[]
    for seconds,rows in sorted(panels.items()):
        if seconds==1:
            continue
        keys=rows.keys() & ref.keys()
        deltas=[rows[k]["threshold_wh"][0]-ref[k]["threshold_wh"][0] for k in keys
                if rows[k]["threshold_wh"] and ref[k]["threshold_wh"]]
        output.append({"step_s":seconds,"origins":len(keys),
                       "distinct_site_set_changes":sum(rows[k]["sites"]!=ref[k]["sites"] for k in keys),
                       "witness_changes":sum(rows[k]["paths"]!=ref[k]["paths"] for k in keys),
                       "comparable_first_sites":len(deltas),
                       "med_abs_first_wh":median(abs(x) for x in deltas) if deltas else None})
    return output


def menu_comparison(forecasts):
    plans={r["id"]:r for r in forecasts["plans"]}
    out=Counter()
    for item in forecasts["predictions"]:
        if not item["id"].endswith("-alternative"):
            continue
        out["requests"]+=1
        thresholds=item["index_site_thresholds"]
        menu=item["menu_choice"]
        out["menu_available"]+=menu is not None
        if thresholds is None:
            out["index_limit"]+=1
            continue
        at_battery=plans[item["id"]]["initial_soc"]*26800
        out["index_available"]+=len(thresholds)>0 and thresholds[0]<=at_battery
        if thresholds and menu:
            if thresholds[0]>menu[0]+1e-7:
                raise ValueError("menu found a lower charge than the exact index")
            out["index_lower_than_menu"]+=thresholds[0]<menu[0]-1e-7
    return dict(out)


def benchmark(design):
    input_data = read(SOURCE/"release_timings.json")
    active = active_locked(runtime=False)
    parent_lock = active["lock"] if isinstance(active, dict) else locked(runtime=False)
    if (input_data["protocol_sha256"]!=digest(parent_lock) or len(input_data["rows"])!=input_data["planned"]):
        raise ValueError("benchmark completion does not bind protocol")
    groups = defaultdict(dict)
    timing_rows, amortization = [],[]
    for job in input_data["rows"]:
        if job["status"]!="ok":
            timing_rows.append({"status":job["status"],"method":job["method"],"draw":job["case"]["draw"],
                                "repeat":job["repeat"],"phase":"initial","reason":job.get("reason")})
            continue
        if job.get("on_demand"):
            build = job["build"]
            # Round summed floats so Python 3.11/3.12 agree on canonical JSON.
            setup_ms = round(sum(v for k, v in build.items()
                                 if k.endswith("_ms") and k != "labels_ms"), 6)
            amortization.append(job["on_demand"] | {
                "draw": job["case"]["draw"], "setup_ms": setup_ms,
                "labels_ms": build["labels_ms"]})
        for row in job["phases"]:
            entry = row | {"method":job["method"],"draw":job["case"]["draw"],"repeat":job["repeat"],
                           "horizon_s":job["case"]["horizon"],"step_s":job["case"]["step"]}
            timing_rows.append(entry)
            if row["status"]!="ok":
                continue
            groups[entry["draw"],entry["repeat"],entry["phase"]][entry["method"]] = (entry,job["inputs_sha256"])
    pairs=defaultdict(list)
    verified=Counter()
    for (draw,repeat,phase),methods in groups.items():
        if len({stamp for _,stamp in methods.values()})>1:
            raise ValueError("forecast inputs differ between methods")
        for a,b in (("DART-EV","FULL-K"),("REPAIR-S","FULL-S")):
            if not {a,b}<=methods.keys():
                continue
            lhs,rhs=methods[a][0],methods[b][0]
            if lhs["answers_sha256"]!=rhs["answers_sha256"]:
                raise ValueError("witness query mismatch")
            verified["matching_answer_pairs"]+=1
            if repeat==0:
                if lhs["full_rows"]!=rhs["full_rows"]:
                    raise ValueError("entire retained threshold or witness rows disagree")
                verified["matching_full_row_pairs"]+=1
        family="Broad" if phase=="recent observations" else "Local"
        if "DART-EV" in methods:
            verified["direct_reference_rows"]+=methods["DART-EV"][0]["reference_rows"] or 0
        if {"DART-EV","FULL-K","REPAIR-S","FULL-S"}<=methods.keys() and repeat==0:
            if len({item["full_rows"]["thresholds"] for item,_ in methods.values()})!=1:
                raise ValueError("compressed and all-site threshold ordering differs")
            verified["four_way_graph_checks"]+=1
        if "DART-EV" not in methods or "FULL-K" not in methods:
            continue
        repair,full = (methods[key][0] for key in ("DART-EV","FULL-K"))
        for endpoint,key in (("Full pipeline","pipeline_ms"),("After discovery","index_ms")):
            pairs[family,endpoint].append((draw,repair[key],full[key]))
    configuration = design["validation"]
    endpoints=[]
    for (scope,endpoint),rows in sorted(pairs.items()):
        ratio=paired_ratio([(draw,full/repair) for draw,repair,full in rows],
                           configuration["bootstrap_seed"],configuration["bootstrap_samples"])
        a,b = zip(*[(repair,full) for _,repair,full in rows])
        endpoints.append({"scope":scope,"endpoint":endpoint,**ratio,"repair_ms":median(a),"full_ms":median(b),
                          "repair_p90_ms":percentile(a,.9),"full_p90_ms":percentile(b,.9),
                          "rebuild_wins":sum(f<r for r,f in zip(a,b))})
    local_diagnostics=[]
    for draw in sorted({k[0] for k in groups}):
        local = [(m["DART-EV"][0],m["FULL-K"][0]) for (seed,_,phase),m in groups.items()
                 if seed==draw and phase!="recent observations" and {"DART-EV","FULL-K"}<=m.keys()]
        if local:
            local_diagnostics.append({"draw":draw,"pairs":len(local),"changed":sum(a["changed_arcs"]>0 for a,_ in local),
                "median_changed_arcs":median(a["changed_arcs"] for a,_ in local),
                "mean_added_states":sum(a["added_states"] for a,_ in local)/len(local),
                "ratio":median(b["pipeline_ms"]/a["pipeline_ms"] for a,b in local)})
    return {"timings":timing_rows,"ratios":endpoints,"amortization":amortization,"verification":dict(verified),
            "local_diagnostics":local_diagnostics,
            "planned":input_data["planned"],"jobs":dict(Counter(row["status"] for row in input_data["rows"])),
            "phases":dict(Counter(row["status"] for row in timing_rows))}


def analyze():
    design=read_yaml(DESIGN)
    rows=prior_rows()
    seal,outcomes,physical = observed(json.loads(gzip.decompress((SOURCE/"release_traces.json.gz").read_bytes())))
    past=pair_bootstrap(rows,"historical_motion",287001,4000)
    old_metrics={name:stage_metrics([r for r in rows if r["method"]==name],design["validation"])
                 for name in ("old","historical_motion")}
    cohorts={name:stage_metrics([r for r in physical if r["scope"]==name],design["validation"])
             for name in ("index","alternative")}
    bench=benchmark(design)
    audit=read(VERIFICATION/"physical_readback.json")
    if audit["count"]!=sum(r["status"]=="valid" for r in physical) or audit["sealed_plan"]!=seal["plan_sha256"]:
        raise ValueError("raw audit coverage differs")
    matched=read(SOURCE/"release_profile.json")
    if len({r["answers"] for r in matched})!=1:
        raise ValueError("cold-build reference mismatches")
    profiles={name:{key:median(r[key] for r in matched if r["version"]==name)
                     for key in ("total_ms","expansion_ms","compile_ms","labels_ms","peak_mib")}
              for name in ("previous","online")}
    horizons=read(SOURCE/"release_horizons.json")
    def _corrected(name):
        # Corrected Wh exports only; the tick-labeled originals are immutable
        # history (unit_correction receipt). Fail fast on unit metadata.
        path=SOURCE/name
        if not path.exists():
            return None
        data=json.loads(path.read_text(encoding="utf-8"))
        require_energy_schema(data.get("units"), ticks_per_wh=10)
        return data
    decisive=_corrected("decisive_summary_wh.json")
    if decisive is not None:
        rows_wh=_corrected("decisive_rows_wh.json")
        part3=rows_wh["part3"]
        gaps=[r["gap_first_wh"] for r in part3 if r["gap_first_wh"] is not None]
        decisive["counts"]={"first_positive":sum(1 for g in gaps if g>0),
                            "first_zero":sum(1 for g in gaps if g==0)}
    decisive_extra={"extensions":_corrected("decisive_extensions_wh.json"),
                    "menu3":_corrected("decisive_menu3_wh.json"),
                    "diagnostic":_corrected("menu_diagnostic_wh.json"),
                    "comparator":(json.loads((SOURCE/"comparator_verification.json").read_text(encoding="utf-8"))
                                  if (SOURCE/"comparator_verification.json").exists() else None)}
    fair=None
    fair_path=SOURCE/"fair_campaign"/"summary.json"
    if fair_path.exists():
        fair=json.loads(fair_path.read_text(encoding="utf-8"))
    step8=None
    step8_path=SOURCE/"step8_physical"/"summary.json"
    if step8_path.exists():
        step8=json.loads(step8_path.read_text(encoding="utf-8"))
    package2=None
    package2_path=SOURCE/"package2_campaign"/"summary.json"
    if package2_path.exists():
        package2=json.loads(package2_path.read_text(encoding="utf-8"))
    package3=None
    package3_path=SOURCE/"package3_physical"/"summary.json"
    if package3_path.exists():
        package3=json.loads(package3_path.read_text(encoding="utf-8"))
    return {"prior_effect":past,"prior_metrics":old_metrics,"fresh_metrics":cohorts,
            "performance":{key:v for key,v in bench.items() if key!="timings"},
            "cold_build":profiles,
            "verification":{"raw_readbacks":audit["count"],"prior_misses":audit["prior_reserve_failures"]},
            "thresholds":seal["evidence"]["index_attempts"],"horizons":horizons,
            "grid_checks":compare_grids(horizons),"menu":menu_comparison(seal["evidence"]),
            "grids":read(SOURCE/"release_grid_routes.json"),"decisive":decisive,
            "decisive_extra":decisive_extra,"fair_campaign":fair,"step8_physical":step8,
            "package2_campaign":package2,"package3_physical":package3},rows,physical,bench["timings"]
