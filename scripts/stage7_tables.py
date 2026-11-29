"""Generate Stage 7 numerical Markdown and CSV tables from measured evidence."""

from __future__ import annotations

import csv
from collections import defaultdict
from statistics import correlation, mean

import numpy as np

from dart_ev.stage7.common import OUTPUT, read, save
from dart_ev.stage7.decision import contrast
from dart_ev.stage7.models import TIME_METHODS

TABLES = OUTPUT / "tables"
PLOT = OUTPUT / "figure_data"
SEED = 739001


def load_if(name):
    path = OUTPUT / name
    return read(path) if path.is_file() else None


def average(values):
    data = [value for value in values if value is not None]
    return mean(data) if data else None


def percent(x):
    return 100*x if x is not None else None


def groups(rows, fields):
    result = defaultdict(list)
    for row in rows:
        result[tuple(row[key] for key in fields)].append(row)
    return result


def export(folder, stem, rows):
    folder.mkdir(parents=True, exist_ok=True)
    names = list(dict.fromkeys(k for row in rows for k in row))
    with (folder/f"{stem}.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=names,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def display(x):
    if x is None:
        return "NA"
    if isinstance(x,float):
        return f"{x:.3f}".rstrip("0").rstrip(".")
    return str(x).replace("|","\\|")


def table(stem,title,note,rows):
    export(TABLES,stem,rows)
    save(TABLES/f"{stem}.json",rows)
    names=list(dict.fromkeys(k for row in rows for k in row))
    content=[f"# {title}","",note,"",
             "| "+" | ".join(names)+" |","|"+"|".join(["---"]*len(names))+"|"]
    content.extend("| "+" | ".join(display(row.get(k)) for k in names)+" |" for row in rows)
    (TABLES/f"{stem}.md").write_text("\n".join(content)+"\n",encoding="utf-8",newline="\n")


def map_data(geometry):
    rows=[]
    for ident,meta in geometry["geometry"].items():
        family=next((family for family,b in geometry["corridors"].items() if ident in b["edges"]),"candidate")
        for i,(x,y) in enumerate(meta["shape"]):
            rows.append({"kind":family,"id":ident,"vertex":i,"x_m":x,"y_m":y,"label":""})
    for i,(ident,(x,y)) in enumerate(geometry["origins"].items(),1):
        is_new=ident in geometry["heldout_origins"]
        rows.append({"kind":"held-out origin" if is_new else "seen origin","id":ident,
                     "vertex":0,"x_m":x,"y_m":y,"label":f"O{i}"})
    for ident in geometry["sites"]:
        info=geometry["sites"][ident]
        x,y=geometry["geometry"][info["edge"]]["shape"][-1]
        label=info["name"].split()[0]
        rows.append({"kind":"site","id":ident,"vertex":0,"x_m":x,"y_m":y,"label":label})
    export(PLOT,"fig01_design_map",rows)


def physical_table(physical, manipulation):
    rows = [{"Scope":x["case"],"Status":x["physical_status"],"Peak (Wh)":x["peak_wh"],
             "Net (Wh)":x["net_wh"],"Arrival (sim s)":x.get("arrival_s"),
             "Reserve crossing (sim s)":x.get("crossing_s"),"Battery records":x["battery_rows"]}
            for x in physical["reconstructed"]]
    for case in manipulation["rows"]:
        rows.append({"Scope":case["draw"]+"/"+case["arm"],"Status":"Qualified" if case["meets_screen"] else "Unqualified",
                     "R speed (m/s)":case["R"]["mean_speed_mps"],"U speed (m/s)":case["U"]["mean_speed_mps"],
                     "R link transit (s)":case["R"]["mean_link_transit_s"],"U link transit (s)":case["U"]["mean_link_transit_s"],
                     "R completed links":case["R"]["complete_link_clocks"],"U completed links":case["U"]["complete_link_clocks"]})
    sensitivity=load_if("parameter_sensitivity.json")
    if sensitivity:
        rows.extend({"Scope":f"{r['arm']} / {r['scenario']}","Status":"Verified sensitivity",
                     "Peak (Wh)":r["variant_peak_wh"],"Peak change (Wh)":r["change_peak_wh"],
                     "Motion change (s)":r["change_motion_s"],"Critical SOC change (pp)":r["change_critical_soc_pp"]}
                    for r in sensitivity["rows"])
    table("T02_physical_validation","Physical energy and intervention validation",
          "Toy and engineering witnesses. Clock values are on the simulator clock. Corridor means summarize observed background clocks. Vehicle-parameter sensitivities compare fixed route and seed against the 800 W and 65% recuperation configuration.",rows)
    traces=[]
    for row in physical["trace_source"]:
        if row["case"] in ("toy-reference","U2-unsafe","U2-safe"):
            next_row=dict(row)
            next_row["reserve_wh"]=1340.0
            traces.append(next_row)
    export(PLOT,"fig02_energy_truth",traces)


def accounting(geom):
    rows = [{"Split":"Geometry","Independent draws":None,"Origins":len(geom["origins"]),
             "Candidate routes":len(geom["routes"]),"Site proxies":len(geom["sites"]),
             "Held-out origins":len(geom["heldout_origins"])}]
    eng=load_if("engineering.json")
    if eng:
        rows.append({"Split":"Engineering","Independent draws":len(eng["draws"]),"Arms":"R/U1/U2",
                     "Probes attempted":eng["probes"],"Probes planned":eng["probes"],
                     "Valid probes":eng["probes"],"Controls":eng["controls"]})
    for phase in ("training","validation","test"):
        observed=load_if(f"{phase}.json") if phase!="test" else None
        if phase=="test":
            labels=load_if("outcomes.json")
            lock=load_if("lock.json")
            if labels is not None and lock:
                observed={"labels":labels,"draws":lock["test"]}
        if observed is None:
            continue
        routes=observed["labels"]
        rows.append({"Split":phase,"Independent draws":len(observed["draws"]),
                     "Arms":"/".join(sorted({r["arm"] for r in routes})),"Probes planned":len(routes),
                     "Probes attempted":sum(r["attempts"]>0 for r in routes),"Valid probes":sum(r["status"]=="valid" for r in routes),
                     "Censored probes":sum(r["status"]=="censored" for r in routes),
                     "Invalid probes":sum(r["status"]=="invalid" for r in routes),
                     "Missing probes":sum(r["status"]=="missing" for r in routes),
                     "Controls":2*len({(r["draw"],r["arm"]) for r in routes}),
                     "Verified probe bytes":sum(r["bytes"] for r in routes)})
    table("T01_design_and_accounting","Design and observed execution accounting",
          "A draw is the joint demand and behavior seed. The engineering draws are disjoint from supervised development and evaluation. A missing split has no completed evidence table.",rows)


def summary(rows):
    n=len(rows)
    return {"requests":n,"known_loss":sum(r["bounds"][0]==r["bounds"][1] for r in rows),
            "loss_lower_s":average(r["bounds"][0] for r in rows),"loss_upper_s":average(r["bounds"][1] for r in rows),
            "safe_pct":percent(sum(r["safe_arrival"] is True for r in rows)/n),
            "safe_upper_pct":percent(sum(r["safe_arrival"] is not False for r in rows)/n),
            "violation_all_pct":percent(sum(r["reserve_violation"] is True for r in rows)/n),
            "violation_all_upper_pct":percent(sum(r["reserve_violation"] is not False for r in rows)/n),
            "violation_chosen_known_pct":percent(average(r["reserve_violation"] for r in rows if r["route"])),
            "chosen_reserve_known":sum(r["route"] is not None and r["reserve_violation"] is not None for r in rows),
            "abstain_pct":percent(average(r["status"]=="abstained" for r in rows)),
            "censored":sum(r["status"]=="censored" for r in rows),
            "unknown":sum(r["status"] in ("missing","invalid") for r in rows),
            "safe_time_s":average(r["safe_time_s"] for r in rows),
            "regret_lower_s":average(r["regret_bounds"][0] for r in rows),
            "regret_upper_s":average(r["regret_bounds"][1] for r in rows),
            "oracle_coverage_pct":percent(average(r["oracle_complete"] for r in rows)),
            "oracle_reachable_pct":percent(average(r["oracle_reachable"] for r in rows))}


def forecasts(geometry,predictions,labels):
    known={(r["draw"],r["arm"],r["route"]):r for r in labels if r["status"]=="valid"}
    predictions={(r["draw"],r["arm"],r["route"]):r for r in predictions}
    candidates={r["route"]:r for r in geometry["routes"]}
    lineage=load_if("lock.json")["config"]["vehicle"]
    quality=[]
    scatter=[]
    for item, true in known.items():
        (_, arm, path), pred = item, predictions[item]
        peak=true["physical"]["peak_wh"]
        duration=true["physical"]["motion_s"]
        for method in TIME_METHODS:
            guess=pred["times"][method]
            scatter.append({"arm":arm,"draw":item[0],"route":path,"kind":"time","method":method,
                            "estimate":guess,"actual":duration,"error":guess-duration,
                            "coverage":pred["coverage"][method],"entry_age_s":pred["entry_age_s"],
                            "anomaly_share":pred["anomaly_share"],"origin":candidates[path]["origin"]})
        for method,guess in pred["energy_wh"].items():
            scatter.append({"arm":arm,"draw":item[0],"route":path,"kind":"energy","method":method,
                            "estimate":guess,"actual":peak,"error":guess-peak,"coverage":None,
                            "entry_age_s":pred["entry_age_s"],"anomaly_share":pred["anomaly_share"],
                            "origin":candidates[path]["origin"]})
        external = candidates[path]["external_m"] * lineage["comparison_kwh_per_km"]
        scatter.append({"arm":arm,"draw":item[0],"route":path,"kind":"energy","method":"E-D-ext",
                        "estimate":external,"actual":peak,"error":external-peak,"coverage":None,
                        "entry_age_s":pred["entry_age_s"],"anomaly_share":pred["anomaly_share"],"origin":candidates[path]["origin"]})
    for (arm,kind,method),rows in sorted(groups(scatter,("arm","kind","method")).items()):
        errs=[r["error"] for r in rows]
        menus=groups(rows,("draw","origin")) if kind=="time" else {}
        orders=[]
        for alternatives in menus.values():
            if len(alternatives)>=2:
                first=min(alternatives,key=lambda r:(r["estimate"],r["route"]))
                orders.append(first["actual"]-min(r["actual"] for r in alternatives))
        quality.append({"Arm":arm,"Measurement":kind,"Method":method,"Valid routes":len(rows),
                        "Draws":len({r["draw"] for r in rows}),"MAE":mean(map(abs,errs)),"Bias":mean(errs),
                        "P90 AE":float(np.quantile(np.abs(errs),.9)),
                        "Critical-SOC MAE (pp)":100*mean(map(abs,errs))/lineage["capacity_wh"] if kind=="energy" else None,
                        "Mean observed length share":average(r["coverage"] for r in rows),
                        "Mean fastest-prediction rank loss (s)":average(orders),
                        "Classified ranking menus":len(orders) if kind=="time" else None})
    table("T04_forecast_benchmark","Held-out forecast benchmark",
          "Seconds for in-motion route time and Wh for peak energy. Route-level summaries describe forecast quality over correlated paths. E-D-ext excludes internal connectors and is a separate sensitivity. Observed support is the route length share with observations or a supported historical fallback. Ranking uses menus with at least two valid arrival clocks.",quality)
    export(PLOT,"fig04_forecast_quality",scatter)
    return scatter


def energy_feasibility(geometry,cases,labels):
    ev = load_if("lock.json")["config"]["vehicle"]
    base=[r for r in cases if r["policy"]=="proposed"]
    index={r["route"]:r for r in geometry["routes"]}
    lookup={(r["draw"],r["arm"],r["route"]):r for r in labels if r["status"]=="valid"}
    rows=[]
    for (arm,soc),items in sorted(groups(base,("arm","soc")).items()):
        budget=ev["capacity_wh"]*(soc-ev["reserve_soc"])
        faxes=[]
        flips=[]
        for (draw,env,path),obs in lookup.items():
            if env!=arm:
                continue
            true=obs["physical"]["peak_wh"]<=budget
            route=index[path]
            e=(route["external_m"]+route["internal_m"])*ev["comparison_kwh_per_km"]<=budget
            faxes.append((e and not true,true and not e))
            other=lookup.get((draw,"R",path))
            if arm!="R" and other:
                flips.append((other["physical"]["peak_wh"]<=budget)!=true)
        rows.append({"Arm":arm,"SOC":soc,"Cases":len(items),"Complete menus":sum(x["oracle_complete"] for x in items),
                     "Known reachable share":average(x["oracle_reachable"] for x in items),
                     "Known mixed menu share":average(0<x["known_safe_routes"]<x["menu_size"] for x in items if x["oracle_complete"]),
                     "Mean known feasible sites":average(x["known_safe_sites"] for x in items),
                     "Mean known feasible routes":average(x["known_safe_routes"] for x in items),
                     "Static false-feasible routes":sum(x for x,_ in faxes),"Static false-infeasible routes":sum(y for _,y in faxes),
                     "Classified routes":len(faxes),"R to arm flips":sum(flips),"Matched routes":len(flips)})
    table("T03_energy_feasibility","Energy feasibility and dynamic boundary shifts",
          "SOC is fractional charge. Mixed menus have at least one known safe and one unsafe option. Feasible counts use the prefix reserve and request horizon. Boundary flips compare the same route and draw. Missing physical rows are excluded from route classification denominators.",rows)
    export(PLOT,"fig03_energy_criticality",rows)
    return rows


def effects(cases, model, lock):
    b = model["baseline"]
    p = "proposed"
    band=model["band"]
    primary = load_if("primary.json")
    pol=[r for r in cases if r["soc"] in band and r["arm"]=="U2"]
    ranked=[{"Policy":label[0], "Role":"validation-locked baseline" if label[0]==b else "primary proposed" if label[0]==p else "secondary",
             **summary(values)} for label,values in sorted(groups(pol,("policy",)).items())]
    exact=primary["exact"]
    ranked.append({"Policy":b+" minus proposed", "Role":"confirmatory primary",
                   "requests":sum(r["cases"] for r in primary["rows"]),"Primary draws":len(primary["rows"]),
                   "Mean effect (s)":exact.get("mean"),"Lower t95 (s)":exact.get("t95",[None,None])[0],
                   "Upper t95 (s)":exact.get("t95",[None,None])[1],
                   "Missing bound low (s)":primary["bounds"][0],"Missing bound high (s)":primary["bounds"][1]})
    table("T05_primary_decision","U2 energy-safe access decisions",
          "Primary near-reserve SOC band: "+", ".join(display(s*100) for s in band)+"%. Loss and regret in seconds. Positive baseline-minus-proposed differences favor proposed. Confidence intervals are paired across independent draws, and bounds account for unknown selected outcomes. Chosen-known reserve percentage excludes abstentions and uncertain cases.",ranked)
    export(PLOT,"fig05_primary_decision",[{"type":"policy",**r} for r in ranked]+[{"type":"draw",**r} for r in primary["rows"]])
    safety=[{"arm":label[0],"soc":label[1],"policy":label[2],**summary(sub)}
            for label,sub in sorted(groups(cases,("arm","soc","policy")).items())]
    export(PLOT,"fig06_safety_tradeoff",safety)
    distinct=("historical-risk","fixed-risk","entry-point","entry-distance","entry-history-energy","entry-duration-risk","risk-neutral","shuffled-pairs")
    removal=[]
    for policy in distinct:
        answer=contrast(cases,policy,p,band,"U2",SEED,bootstrap=False)
        q=answer["exact"]
        removal.append({"Comparator":policy,"Policy":"proposed","Independent draws":q.get("n",len(answer["rows"])),
                         "Comparator minus proposed (s)":q.get("mean"),"Lower t95 (s)":q.get("t95",[None,None])[0],
                         "Upper t95 (s)":q.get("t95",[None,None])[1],
                         "Conservative lower (s)":answer["bounds"][0],"Conservative upper (s)":answer["bounds"][1]})
    method_rows={x["Policy"]:x for x in ranked}
    for row in removal:
        row["Comparator loss (s)"]=method_rows[row["Comparator"]]["loss_lower_s"]
        row["Proposed loss (s)"]=method_rows[p]["loss_lower_s"]
    table("T06_ablations","Mechanism and policy ablations",
          "Same U2 draws and SOC band. Positive differences favor the proposed policy. Intervals are descriptive and unadjusted.",removal)
    export(PLOT,"fig07_mechanism_ablation",removal)
    grouped = {}
    scoped = [r for r in cases if r["policy"] in (p,b)]
    for (arm,),sub in sorted(groups(scoped,("arm",)).items()):
        grouped["Arm "+arm]=(sub,arm,band)
    for (origin,),sub in sorted(groups(scoped,("origin",)).items()):
        grouped["Origin "+origin]=(sub,"U2",band)
        grouped["Omit "+origin]=([r for r in scoped if r["origin"]!=origin],"U2",band)
    new=set(load_if("geometry-panel-v1.json")["heldout_origins"])
    for mode,rows in (("Held-out origins",[r for r in scoped if r["origin"] in new]),
                      ("Development origins",[r for r in scoped if r["origin"] not in new])):
        grouped[mode]=(rows,"U2",band)
    strata={r["draw"]:r["archetype"] for r in lock["test"]}
    for mode in sorted(set(strata.values())):
        grouped["Demand "+mode]=([r for r in scoped if strata[r["draw"]]==mode],"U2",band)
    for soc in model["grid"]:
        grouped[f"SOC {100*soc:g}%"]=(scoped,"U2",[soc])
    results=[]
    for name,(sub,arm,socs) in grouped.items():
        answer=contrast(sub,b,p,socs,arm,SEED,bootstrap=False)
        q=answer["exact"]
        results.append({"Scope":name,"Arm":arm,"Draws":len(answer["rows"]),"Cases":sum(r["cases"] for r in answer["rows"]),
                        "Mean benefit (s)":q.get("mean"),"Lower t95 (s)":q.get("t95",[None,None])[0],
                        "Upper t95 (s)":q.get("t95",[None,None])[1],
                        "Bound low (s)":answer["bounds"][0],"Bound high (s)":answer["bounds"][1]})
    a,c=(contrast(scoped,b,p,band,arm,SEED,bootstrap=False) for arm in ("R","U2"))
    arm_map={r["draw"]:r for r in a["rows"]}
    if all(r["known"] and arm_map[r["draw"]]["known"] for r in c["rows"]):
        from dart_ev.stage7.decision import interval
        point=interval([r["effect"]-arm_map[r["draw"]]["effect"] for r in c["rows"]],SEED,bootstrap=False)
        results.append({"Scope":"Matched R to U2 difference","Arm":"U2 minus R","Draws":point["n"],
                        "Mean benefit (s)":point["mean"],"Lower t95 (s)":point["t95"][0],"Upper t95 (s)":point["t95"][1]})
    table("T07_robustness","Evaluation robustness and origin influence",
          "Positive baseline-minus-proposed effects favor proposed. U2 is held out by family, and U1 is development-only. The paired intervals describe the displayed subgroup. Spatial strata are fixed, with one cutoff.",results)
    export(PLOT,"fig08_robustness",results)
    return ranked


def pairs(geometry,cases,band):
    meta={r["route"]:r for r in geometry["routes"]}
    lengths={r:g["length_m"] for r,g in geometry["geometry"].items()}
    rows=[]
    for key,sub in sorted(groups([r for r in cases if r["soc"] in band],("arm","policy")).items()):
        pairs_with_route=[r for r in sub if r["route"] and r["second"]]
        overlaps=[]
        co_fail=[]
        for row in pairs_with_route:
            a,b=(set(meta[row[k]]["edges"]) for k in ("route","second"))
            shared=sum(lengths[e] for e in a&b)
            total=sum(lengths[e] for e in a|b)
            span = set(geometry["corridors"].get(key[0],{}).get("edges",()))
            overlaps.append((shared, shared/total, bool(a&span) and bool(b&span)))
            if row["safe_arrival"] is not None and row["second_safe"] is not None:
                co_fail.append(not row["safe_arrival"] and not row["second_safe"])
        rows.append({"Arm":key[0],"Policy":key[1],"Cases":len(sub),"Pairs chosen":len(pairs_with_route),
                     "Observed pair comparisons":len(co_fail),
                     "Selected safe one-site share":average(r["safe_arrival"] is True for r in sub),
                     "Selected safe two-site share":average(r["safe_arrival"] is True and r["second_safe"] is True for r in sub),
                     "Both fail given chosen observed pair":average(co_fail),
                     "Average shared directed metres":average(a for a,_,_ in overlaps),"Mean weighted Jaccard":average(b for _,b,_ in overlaps),
                     "Share of pairs both corridor exposed":average(c for _,_,c in overlaps),
                     "Mean count of known feasible sites":average(r["known_safe_sites"] for r in sub),
                     "Two-site lower loss (s)":average(r["two_site_bounds"][0] for r in sub),
                     "Two-site upper loss (s)":average(r["two_site_bounds"][1] for r in sub),
                     "Two-site oracle lower (s)":average(r["two_site_oracle"][0] for r in sub),
                     "Two-site regret lower (s)":average(r["two_site_regret_bounds"][0] for r in sub),
                     "Two-site regret upper (s)":average(r["two_site_regret_bounds"][1] for r in sub)})
    table("T08_two_site","Secondary two-site access and route overlap",
          "Separate fixed-route counterfactuals share draw demand and background observation. Co-failure uses chosen pairs with two observed safe/failure indicators. Route overlap uses directed external lengths. These quantities describe paired outcomes within this simulator panel.",rows)
    export(PLOT,"fig09_two_site_access",rows)


def evidence_status():
    p=load_if("preflight.json")
    row=[{"Item":"Existing tests","Status":str(p["tests"])},{"Item":"P5 digest","Status":p["p5_check"]},
         {"Item":"P6 regeneration","Status":p["p6_check"]}]
    for file in ("unit_suite.json","physical_audit.json","development_audit.json","independent_audit.json",
                 "clean-engineering.json","raw_archive.json","clean-reproduction.json"):
        item=load_if(file)
        cells={k:v for k,v in item.items() if k not in (
            "trace_source","files","reconstructed","commands","stdout","verified_parameter_witnesses")} if item else {}
        row.append({"Item":file,"Status":", ".join(f"{k} = {v}" for k,v in cells.items()) or "Not yet available"})
    table("T09_reproducibility","Evidence and reproducibility accounting",
          "Compact scripts read stage-specific result files. Archive locations identify local evidence, not a public full archive. An absent audit remains unverified.",row)


def build():
    geom=load_if("geometry-panel-v1.json")
    map_data(geom)
    accounting(geom)
    physical_table(load_if("physical_audit.json"),load_if("manipulation.json"))
    evidence_status()
    if load_if("primary.json") is None:
        return
    lock,model,preds,labels,cases=(load_if(file) for file in
        ("lock.json","fitted.json","predictions.json","outcomes.json","decisions.json"))
    quality=forecasts(geom,preds,labels)
    energy_feasibility(geom,cases,labels)
    effects(cases,model,lock)
    pairs(geom,cases,model["band"])
    rows=[]
    benchmark={(r["draw"],r["arm"],r["route"]):r for r in quality if r["method"]=="H+C-entry"}
    for item in quality:
        key=item["draw"],item["arm"],item["route"]
        if item["kind"]=="energy" and item["method"]=="E-entry":
            mate=benchmark.get(key)
            if mate:
                rows.append({"draw":key[0],"arm":key[1],"route":key[2],"origin":item["origin"],
                             "energy_error_wh":item["error"],"time_error_s":mate["error"],
                             "entry_age_s":item["entry_age_s"],"anomaly_share":item["anomaly_share"]})
    export(PLOT,"fig07_joint_residuals",rows)
    by_arm={a:correlation([r["time_error_s"] for r in rows if r["arm"]==a],
                         [r["energy_error_wh"] for r in rows if r["arm"]==a])
            for a in sorted({r["arm"] for r in rows})}
    save(OUTPUT/"joint_residual_dependence.json",{"Pearson_descriptive":by_arm,"route_rows":len(rows)})
    print("Generated frozen Stage 7 Markdown/CSV/JSON tables and figure sources")


if __name__=="__main__":
    build()
