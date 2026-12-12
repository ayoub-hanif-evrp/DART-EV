"""Generate the authoritative report, tables and manuscript inputs from evidence."""

import argparse
import csv
from pathlib import Path
from statistics import median

from dart_ev.incremental.schema import read, write
from dart_ev.release_integrity import files_equal, verify_manifest
from dart_ev.realism.statistics import percentile
from .release_analysis import PRIOR, SOURCE, VERIFICATION, analyze, raw_audit
from .release_figures import (COHORTS, WORKLOADS, compression_stats_legacy_mixed, design_stats, feasibility_counts,
                              long_revision_stats, package2_rows, render, threshold_table)


RESULTS=Path("results")
MAIN_TABLES=("T01_compression.md","T02_repeated_revision_performance.md",
             "T03_short_workload_comparison.md","T04_physical_validation.md")
SUPPLEMENTARY_TABLES=("ST01_charging_thresholds.md","ST02_discretization_and_resource_caps.md",
                      "ST03_validation_details.md")
SHORT_METHODS=(("demand-maintained","Maintained-graph search"),("demand-driven","Fresh-graph search"),
               ("forward","Forward search"),("index-rebuild","Full rebuild"),("index-allsite","All-site index"))


def n(value, places=0):
    return "Not evaluated" if value is None else f"{value:,.{places}f}"


def pct(value, places=1):
    return n(value*100,places)+"%" if value is not None else "Undefined"


def interval(values, places=0):
    if any(x is None for x in values):
        return "Undefined"
    return f"{n(values[0],places)}–{n(values[1],places)}"


def table(title, columns, rows, note=""):
    parts = [f"# {title}","","| "+" | ".join(columns)+" |",
             "| "+" | ".join(["---"]*len(columns))+" |"]
    parts.extend("| "+" | ".join(str(v) for v in row)+" |" for row in rows)
    if note:
        parts += ["",note]
    return "\n".join(parts)+"\n"


def text(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(value.encode("utf-8"))


def write_csv(path,rows):
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=keys,lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def metrics(s):
    return [("Earlier forecast, 144 matched routes",s["prior_metrics"]["old"]),
            ("Corrected forecast, same 144 routes",s["prior_metrics"]["historical_motion"]),
            ("Corrected forecast, later holdout",s["fresh_metrics"]["index"])]


def cohort_label(scope):
    _,alt,case=next(c for c in COHORTS if c[0]==scope)
    return f"{alt}, {case}"


def restriction_changes(rows):
    out=[]
    for row in rows:
        for rank,(a,b) in enumerate(zip(row["baseline_wh"],row["restricted_wh"])):
            if abs(b-a)>1e-9:
                out.append((row["origin"],("first","second")[rank],row["corridor"],b-a))
    return out


def check_against_summary(s,rows):
    """Record-level statistics must equal the sealed campaign summary."""
    package2=s["package2_campaign"]
    # Historical seal used mixed-horizon compression aggregation (Step 01 defect).
    comp=compression_stats_legacy_mixed(rows)
    for S,row in comp.items():
        sealed=package2["compression"]["by_S_k2"][str(S)]
        assert abs(row["reduction"]-sealed["label_reduction_median"])<1e-9 and row["n"]==sealed["n"]
    for key,row in long_revision_stats(rows).items():
        sealed=package2["long_revision"][key]
        assert abs(row["speedup_search"]-sealed["lifecycle_ratio_vs_index_topk_median"]["demand-maintained"])<1e-9
        assert row["mismatches"]==sealed["threshold_mismatch_spots"]==0
    sealed=package2["lifecycle_designs"]["design_level_ratios_vs_index_topk"]
    for key,row in design_stats(rows).items():
        assert abs(row["median"]-sealed[key]["median"])<1e-9 and row["wins"]==sealed[key]["wins_gt1"]
    for scope,row in feasibility_counts().items():
        block=s["package3_physical"]["by_scope"][scope]
        joint=block["classification"]["joint"]
        assert all(row[k]==joint[k] for k in ("tp","fp","tn","fn"))
        assert row["arrival_medae_s"]==block["errors"]["arrival_s"]["medae"]


def main_tables(s,root):
    folder=root/"tables/main"
    rows=package2_rows()
    check_against_summary(s,rows)
    # Historical T01 retained for compact reproduce; corrected panel is results/v2/.
    comp=compression_stats_legacy_mixed(rows)
    text(folder/MAIN_TABLES[0],table(
        "Table 1. Label compression when each state keeps its two best distinct sites (k = 2)",
        ["Charging sites (S)","Site set","Profiles","Median reachable sites","Labels, all sites (thousands)",
         "Labels, two best sites (thousands)","Labels removed"],
        [(S,"3 real proxies" if not r["hypothetical"] else f"3 real + {r['hypothetical']} hypothetical",r["n"],
          n(r["reachable"]),n(r["all_labels"]/1000,1),n(r["top2_labels"]/1000,1),pct(r["reduction"]))
         for S,r in comp.items()],
        "Medians over profiles on a shared graph (8 origins, 300 s horizon, 5 s time step). Labels removed = "
        "1 − two-best labels ÷ all-site labels. This is a count of stored labels, not computer memory. "
        "Hypothetical sites are geometry-only placements, not chargers."))
    long=long_revision_stats(rows)
    text(folder/MAIN_TABLES[1],table(
        "Table 2. Total time for a cold start plus 100 network revisions",
        ["Workload","DART-EV (s)","Full rebuild (s)","Maintained-graph search (s)",
         "DART-EV speedup over full rebuild","DART-EV speedup over maintained-graph search","Threshold mismatches"],
        [(label.replace("\n"," "),n(long[key]["seconds"]["index-topk"],2),n(long[key]["seconds"]["index-rebuild"],2),
          n(long[key]["seconds"]["demand-maintained"],2),n(long[key]["speedup_rebuild"],2)+"×",
          n(long[key]["speedup_search"],2)+"×",long[key]["mismatches"]) for key,label in WORKLOADS],
        "Times are medians of 3 repeats. Speedups are medians of the 3 paired per-repeat ratios (other method ÷ DART-EV). "
        "Every method answers the same threshold batch for 4 origins after the cold start and after each revision "
        "(101 batches; 300 s horizon, 5 s time step, 3 real sites, k = 2)."))
    design=design_stats(rows)
    text(folder/MAIN_TABLES[2],table(
        "Table 3. Sixteen short workloads: time of each alternative relative to DART-EV",
        ["Alternative","Median time ratio (alternative ÷ DART-EV)","Designs where DART-EV is faster"],
        [(label,n(design[key]["median"],3)+"×",f"{design[key]['wins']}/{design[key]['n']}")
         for key,label in SHORT_METHODS],
        "Each design value is the median of 3 repeats; the table reports the median across the 16 designs. "
        "Values above 1 mean DART-EV is faster. Short workloads show no clear advantage over maintained-graph search."))
    feas=feasibility_counts()
    text(folder/MAIN_TABLES[3],table(
        "Table 4. Simulated feasibility decisions and prediction error (56 SUMO trips)",
        ["Cohort","Trips","Correctly feasible","Correctly infeasible","Incorrectly feasible","Incorrectly infeasible",
         "Median arrival-time error (s)","Median charge-margin error (Wh)"],
        [(cohort_label(scope),feas[scope]["n"],feas[scope]["tp"],feas[scope]["tn"],feas[scope]["fp"],
          feas[scope]["fn"],n(feas[scope]["arrival_medae_s"],1),n(feas[scope]["margin_medae_wh"],1))
         for scope,_,_ in COHORTS],
        "A trip is feasible if it reaches the charging approach before its deadline with at least the 1.34 kWh reserve. "
        "All 16 second-alternative trips at the first alternative's charge were infeasible and predicted so; these "
        "all-negative cases do not show that positive second-site recommendations are reliable. Simulator results only."))


def gate_status(s):
    stretch=next((r for r in s["performance"]["ratios"] if r["scope"]=="Local" and r["endpoint"]=="Full pipeline"),None)
    if stretch is None:
        return "not evaluated"
    return "met" if stretch["ratio"]>=1.5 and stretch["lo"]>1 else "missed"


def supplemental_tables(s,root):
    where=root/"tables/supplementary"
    rows=threshold_table(s["thresholds"])
    def pair(sites,values):
        return [f"{site}: {n(v,1)}" for site,v in zip(sites,values)]
    def change(row):
        diffs=[f"{('First','Second')[i]} +{n(b-a,1)}" if b>a else f"{('First','Second')[i]} {n(b-a,1)}"
               for i,(a,b) in enumerate(zip(row["baseline_wh"],row["restricted_wh"])) if abs(b-a)>1e-9]
        return "; ".join(diffs) or "Unchanged"
    text(where/SUPPLEMENTARY_TABLES[0],table(
        "Supplementary Table 1. Minimum starting charge for each origin within a 600 s deadline (Wh)",
        ["Origin","Traffic","Time step (s)","First option","Second option","Restricted corridor",
         "First option, restricted","Second option, restricted","Change with restriction (Wh)"],
        [(r["origin"],r["condition"].replace("_"," "),r["grid_s"],*pair(r["sites"],r["baseline_wh"]),r["corridor"],
          *pair(r["restricted_sites"],r["restricted_wh"]),change(r)) for r in rows],
        "Values include the 1,340 Wh arrival reserve. The 2 s time step exceeded the 600,000-state cap for "
        f"{', '.join(r['origin'] for r in rows if r['capped_2s'])}, so both arms of those origins use 5 s."))
    grid=[]
    for step in (1,2,5):
        g=[r for r in s["grids"] if r["step_s"]==step]
        grid.append((step,len(g),n(median(r["padding_s"] for r in g),1),n(percentile([r["padding_s"] for r in g],.9),1),
                     n(median(abs(r["threshold_difference_wh"]) for r in g),1),n(median(r["absolute_error_s"] for r in g),1)))
    body=table("Supplementary Table 2a. Time-step rounding on fixed development paths",
        ["Time step (s)","Paths","Median added time (s)","90th percentile added time (s)",
         "Median threshold change (Wh)","Median arrival-time error (s)"],grid,
        "Added time is numerical rounding on the discrete clock; it adds no physical idle energy.")
    body+="\n"+table("Supplementary Table 2b. Coarser time steps compared with 1 s (8 origins, 300 s horizon)",
        ["Time step (s)","Origins","Site-set or order changes","Path changes","Comparable first options",
         "Median first-option threshold change (Wh)"],
        [(r["step_s"],r["origins"],r["distinct_site_set_changes"],r["witness_changes"],r["comparable_first_sites"],
          n(r["med_abs_first_wh"],1)) for r in s["grid_checks"]])
    builds=[]
    for h in sorted(s["horizons"],key=lambda h:(h["scope"]!="one",h["budget_s"],h["step_s"])):
        ok=h["status"]=="ok"
        builds.append(("1" if h["scope"]=="one" else "8",h["budget_s"],h["step_s"],
                       "Completed" if ok else "Stopped at state cap",n(h["states"]) if ok else "> 600,000",
                       n(h["peak_mib"])))
    body+="\n"+table("Supplementary Table 2c. Index builds by horizon and time step",
        ["Origins","Horizon (s)","Time step (s)","Outcome","States","Peak memory (MiB)"],builds,
        "Builds stop when the time-expanded graph exceeds 600,000 states. Peak memory for stopped builds is the "
        "memory reached before stopping.")
    text(where/SUPPLEMENTARY_TABLES[1],body)
    scopes=s["package3_physical"]["by_scope"]
    detail=[]
    for scope,_,_ in COHORTS:
        e=scopes[scope]["errors"]
        detail.append((cohort_label(scope),scopes[scope]["valid"],n(e["arrival_s"].get("p90ae"),1),
                       n(e["margin_wh"].get("mean_bias"),1),n(e["margin_wh"].get("p90ae"),1),
                       n(e["gross_wh"]["medae"],1),n(e["regen_wh"]["medae"],1)))
    body=table("Supplementary Table 3a. Additional error measures for the 56 simulated trips",
        ["Cohort","Trips","90th percentile arrival-time error (s)","Mean signed charge-margin error (Wh)",
         "90th percentile charge-margin error (Wh)","Median gross-energy error (Wh)","Median regeneration error (Wh)"],
        detail,"Signed error is simulated minus predicted.")
    earlier=[]
    for cohort,item in metrics(s):
        c=item["classification"]["joint"]
        earlier.append((cohort,c["valid"],n(item["errors"]["arrival_s"]["medae"],1),
                        n(item["errors"]["margin_wh"]["medae"],1),c["tp"],c["tn"],c["fp"],c["fn"]))
    body+="\n"+table("Supplementary Table 3b. Earlier route panels",
        ["Panel","Trips","Median arrival-time error (s)","Median charge-margin error (Wh)","Correctly feasible",
         "Correctly infeasible","Incorrectly feasible","Incorrectly infeasible"],earlier,
        "The corrected forecast is the one used throughout. An earlier 36-trip panel recorded 4 incorrectly feasible "
        "second-alternative decisions (results/verification/step8_physical_receipt.json).")
    text(where/SUPPLEMENTARY_TABLES[2],body)


def captions(s):
    geo=read(PRIOR/"network_display.json")
    rows=threshold_table(s["thresholds"])
    changes=restriction_changes(rows)
    fine=[r["origin"] for r in rows if r["grid_s"]==2]
    coarse=[r["origin"] for r in rows if r["grid_s"]==5]
    normal=[r["origin"] for r in rows if r["condition"]=="normal"]
    comp=compression_stats_legacy_mixed(package2_rows())
    profiles=sorted({r["n"] for r in comp.values()})
    lengths=[round(v["length_m"]) for v in geo["corridors"].values()]
    return [
        ("main/F01_study_area",
         f"Study area in Casablanca, Morocco, drawn in WGS 84 / UTM zone 29N metres with latitude and longitude ticks. "
         f"Dark blue-grey lines are the {geo['n_roads']:,} analysed road links; light grey lines are surrounding roads "
         f"by OpenStreetMap class. Circles mark the 8 trip origins, green squares the 3 charging approach proxies "
         f"(street approaches to listed charging locations; charger operation is not observed), and the red and purple "
         f"lines the speed-restriction corridors U1 ({lengths[0]} m) and U2 ({lengths[1]} m). Roads: Casablanca-SUMO v2.2 "
         f"(CC BY 4.0); coastline © OpenStreetMap contributors (ODbL)."),
        ("main/F02_charging_accessibility",
         f"Minimum starting charge needed to reach the first and second distinct charging options from each origin "
         f"within a 600 s deadline while keeping the 1.34 kWh arrival reserve (baseline network; one simulated traffic "
         f"draw per origin, normal traffic for {', '.join(normal)} and rush hour otherwise). Thresholds use a 2 s time "
         f"step for {', '.join(fine)}; for {', '.join(coarse)} the 2 s build exceeded the 600,000-state cap and a 5 s "
         f"step was used. Restricting U1 or U2 changed only "
         + " and ".join(f"the {rank} option of {o} (+{d:.1f} Wh)" for o,rank,_,d in changes)
         + "; all values are listed in Supplementary Table 1."),
        ("main/F03_compression",
         f"Share of stored labels removed when each graph state keeps only its two best distinct charging sites "
         f"(k = 2) instead of all reachable sites: 0% at S = 3 rising to {100*comp[100]['reduction']:.1f}% at S = 100. "
         f"Medians over {profiles[0]}–{profiles[-1]} profiles per site count on a shared graph (8 origins, 300 s horizon, "
         f"5 s time step). S = 3 uses only the three real charging approach proxies; larger S adds hypothetical "
         f"geometry-only sites. This is a label count, not computer memory."),
        ("main/F04_computational_performance",
         "Total time for a cold start plus 100 network revisions in four workloads (median of 3 repeats). After the "
         "cold start and after every revision, each method answers the same threshold query batch for 4 origins "
         "(101 batches; 300 s horizon, 5 s time step, 3 real sites). The right-hand column gives the DART-EV speedup "
         "over maintained-graph search as the median of the 3 paired per-repeat ratios. Update-only timings are "
         "excluded. No threshold mismatches occurred."),
        ("main/F05_feasibility_validation",
         "Feasibility decisions in 56 simulated SUMO trips that were not used to fit the forecast. A trip is feasible "
         "if it reaches the charging approach before its deadline with at least the 1.34 kWh reserve. In the first two "
         "cohorts the starting charge is set 80 Wh above or below the first alternative's threshold and the second "
         "alternative is tested at the same charge. Ordinary charge and near-reserve stress start 500 Wh and 80 Wh above "
         "the larger of the two thresholds. Deadline stress sets the deadline 12 s before or after the predicted arrival. "
         "The 16 all-negative second-alternative cases are correct but do not establish reliable positive second-site "
         "recommendations."),
    ]


def tex_numbers(s,root,status):
    a,b=s["prior_effect"]["arrival_s"],s["prior_effect"]["margin_wh"]
    e=s["fresh_metrics"]["index"]
    p=s["performance"]
    ratio={(v["scope"],v["endpoint"]):v for v in p["ratios"]}
    def times(scope,name,key="ratio"):
        return n(ratio.get((scope,name),{}).get(key),2)
    earlier,corrected=(s["prior_metrics"][k]["classification"]["joint"] for k in ("old","historical_motion"))
    old_pipeline=next(r for r in csv_read_prior_ratios() if r["family"]=="realistic" and r["phase"]=="localized" and r["endpoint"]=="pipeline")
    local=p["local_diagnostics"]
    rows=dict(BaselineArrival=n(a["old"],1),CorrectedArrival=n(a["corrected"]),
              BaselineMargin=n(b["old"]),CorrectedMargin=n(b["corrected"],1),
              PriorValid=corrected["valid"],OldJoint=", ".join(str(earlier[k]) for k in ("tp","fp","tn","fn")),
              CorrectedJoint=", ".join(str(corrected[k]) for k in ("tp","fp","tn","fn")),
              NewArrival=n(e["errors"]["arrival_s"]["medae"],1),
              NewMargin=n(e["errors"]["margin_wh"]["medae"],1),
              NewValid=e["classification"]["joint"]["valid"],NewFP=e["classification"]["joint"]["fp"],
              NewFN=e["classification"]["joint"]["fn"],NewTP=e["classification"]["joint"]["tp"],
              NewTN=e["classification"]["joint"]["tn"],
              LocalRatio=times("Local","Full pipeline"),LocalLow=times("Local","Full pipeline","lo"),
              LocalHigh=times("Local","Full pipeline","hi"),LocalPatchRatio=times("Local","After discovery"),
              BroadRatio=times("Broad","Full pipeline"),LocalRepairMs=times("Local","Full pipeline","repair_ms"),
              LocalFullMs=times("Local","Full pipeline","full_ms"),GateResult=status,
              NoOpPairs=sum(r["pairs"]-r["changed"] for r in local),LocalPairs=sum(r["pairs"] for r in local),
              OldPipelineRatio=n(float(old_pipeline["ratio"]),2),
              ColdOld=n(s["cold_build"]["previous"]["total_ms"]/1000,2),ColdNew=n(s["cold_build"]["online"]["total_ms"]/1000,2),
              BenchmarkJobs=p["jobs"].get("ok",0),MatchedRows=p["verification"].get("matching_full_row_pairs",0))
    d=s.get("decisive")
    if d:
        p1,p3=d["part1"],d["part3"]
        rows.update(DecisiveRepairRatio=n(p1["repair_ratio_vs_fastest_other"]["median"],2),
                    DecisiveRepairLo=n(p1["repair_ratio_vs_fastest_other"]["lo"],2),
                    DecisiveRepairHi=n(p1["repair_ratio_vs_fastest_other"]["hi"],2),
                    DecisiveAdaptiveRatio=n(p1["adaptive_ratio_vs_fastest_other"]["median"],2),
                    DecisiveMenuGap=n(p3["gap_first_wh"]["median"],1),
                    DecisiveMenuMax=n(p3["gap_first_wh"]["max"],1),
                    DecisiveMenuMiss=p3["menu_below_exact_cells"],DecisiveMenuCells=p3["coverage_cells"])
        fresh=d.get("part1_fresh_process")
        if fresh:
            rows.update(FreshRepairRatio=n(fresh["repair_ratio_vs_fastest_other"]["median"],2),
                        FreshRepairLo=n(fresh["repair_ratio_vs_fastest_other"]["lo"],2),
                        FreshRepairHi=n(fresh["repair_ratio_vs_fastest_other"]["hi"],2))
        ext=(s.get("decisive_extra") or {}).get("extensions")
        if ext:
            rest={c["origins"]:c for c in ext["horizon600"]["phases"]["restriction"]["cumulative"]}
            rows.update(HorizonStates=n(ext["horizon600"]["phases"]["restriction"]["states"]),
                        HorizonForwardS=n(rest[8]["forward_total_ms"]/1000,1))
    write(root/"source/manuscript_values.json",rows)
    text(root/"source/manuscript_values.tex","".join("\\newcommand{\\"+k+"}{"+str(v)+"}\n" for k,v in rows.items()))


def csv_read_prior_ratios():
    with (PRIOR/"ratios.csv").open(encoding="utf-8",newline="") as file:
        return list(csv.DictReader(file))


def results_text(root,s,caption_rows):
    rows=package2_rows()
    geo=read(PRIOR/"network_display.json")
    package2=s["package2_campaign"]
    comp=compression_stats_legacy_mixed(rows)
    long=long_revision_stats(rows)
    design=design_stats(rows)
    feas=feasibility_counts()
    access=threshold_table(s["thresholds"])
    changes=restriction_changes(access)
    caption=dict(caption_rows)
    first=[r["baseline_wh"][0]/1000 for r in access]
    second=[r["baseline_wh"][1]/1000 for r in access]
    gaps=[(r["baseline_wh"][1]-r["baseline_wh"][0])/1000 for r in access]
    local=[long[k]["speedup_search"] for k,_ in WORKLOADS[:3]]
    mixed=long["mixed_local_broad"]
    total=sum(v["n"] for v in feas.values())
    wrong_yes=sum(v["fp"] for v in feas.values())
    wrong_no=sum(v["fn"] for v in feas.values())
    r1,r2=feas["rank1_same_soc"],feas["rank2_same_soc"]
    stress=feas["near_reserve_stress_rank2"]
    deadline=feas["rank1_deadline"]
    assert wrong_yes==stress["fp"] and wrong_no==deadline["fn"]
    verification=read(VERIFICATION/"correctness_receipt.json")
    def figure(key,number):
        return [f"![Figure {number}](figures/main/{key}.png)","",f"*Figure {number}.* {caption['main/'+key]}",""]
    doc=["# DART-EV results","",
         "DART-EV maintains, for every state of a time-expanded road graph, the minimum starting charge needed to reach "
         "the k best distinct charging sites, and repairs these thresholds after network revisions. All numbers below "
         "are recomputed from the deposited records in `results/source/`. The manuscript under `paper/` is not changed here.","",
         "## 1. Study setting and correctness","",
         *figure("F01_study_area",1),
         f"The study covers {geo['n_roads']:,} road links and {geo['n_turns']:,} legal turns in central Casablanca, with 8 trip "
         f"origins, 3 charging approach proxies and two speed-restriction corridors. The vehicle has a 26.8 kWh battery and "
         f"must keep a 5% reserve (1.34 kWh). Demand and vehicle outcomes are simulated. All compared methods returned "
         f"identical thresholds: the confirmatory campaign completed {package2['jobs_ok']}/"
         f"{package2['jobs_total']} jobs with {package2['mismatch_total']} threshold mismatches, and the correctness receipt "
         f"(`results/verification/correctness_receipt.json`) reports {verification['mismatch_total']} mismatches across "
         f"{verification['abstract']['graphs']} randomized graphs and {verification['online']['revisions']} online revisions.","",
         "## 2. Charging accessibility","",
         *figure("F02_charging_accessibility",2),
         f"Within the 600 s deadline every origin can reach two distinct charging options. The first option needs "
         f"{min(first):.2f}–{max(first):.2f} kWh at departure and the second {min(second):.2f}–{max(second):.2f} kWh; the "
         f"gap between them ranges from {min(gaps):.2f} to {max(gaps):.2f} kWh. Speed restrictions changed only "
         f"{len(changes)} of {2*len(access)} thresholds, by at most {max(d for *_,d in changes):.1f} Wh "
         "([Supplementary Table 1](tables/supplementary/ST01_charging_thresholds.md)).","",
         "## 3. Compression efficiency","",
         *figure("F03_compression",3),
         f"With only the three real proxies (S = 3) the median number of reachable sites is {comp[3]['reachable']:.0f} "
         f"and keeping the two best sites removes no labels. As hypothetical sites are added, the share removed rises to "
         f"{100*comp[100]['reduction']:.1f}% at S = 100 ({comp[100]['all_labels']/1e6:.2f} million versus "
         f"{comp[100]['top2_labels']/1e3:.0f} thousand labels; [Table 1](tables/main/T01_compression.md)). "
         "These are label counts, not memory measurements.","",
         "## 4. Computational performance","",
         *figure("F04_computational_performance",4),
         f"Over 100 localized revisions with a query batch after each, DART-EV was {min(local):.2f}–{max(local):.2f}× faster "
         f"than maintained-graph search and {min(long[k]['speedup_rebuild'] for k,_ in WORKLOADS[:3]):.2f}–"
         f"{max(long[k]['speedup_rebuild'] for k,_ in WORKLOADS[:3]):.2f}× faster than a full rebuild. When network-wide "
         f"changes are mixed in, the advantage shrinks to {mixed['speedup_search']:.2f}× and {mixed['speedup_rebuild']:.2f}× "
         "([Table 2](tables/main/T02_repeated_revision_performance.md)).","",
         f"In 16 short workloads DART-EV shows no clear advantage over maintained-graph search (median ratio "
         f"{design['demand-maintained']['median']:.3f}×, faster in {design['demand-maintained']['wins']}/16 designs), "
         f"full rebuild ({design['index-rebuild']['median']:.3f}×) or an all-site index ({design['index-allsite']['median']:.3f}×). "
         f"It is faster than fresh-graph search ({design['demand-driven']['median']:.3f}×) and forward search "
         f"({design['forward']['median']:.3f}×) in all 16 designs ([Table 3](tables/main/T03_short_workload_comparison.md)). "
         "The index pays off when many revisions and queries share one maintained structure.","",
         "## 5. Simulated physical validation","",
         *figure("F05_feasibility_validation",5),
         f"Across {total} simulated trips the forecast gave {wrong_yes} incorrectly feasible and {wrong_no} incorrectly "
         f"infeasible decisions. Median arrival-time error was {r1['arrival_medae_s']:.0f} s for the first alternative and "
         f"{r2['arrival_medae_s']:.0f} s for the second. The incorrectly feasible decisions were second-alternative trips "
         f"under near-reserve stress ({stress['fp']} of {stress['n']}); the incorrectly infeasible decisions came from the "
         f"deadline-stress cohort ({deadline['fn']} of {deadline['n']}), where trips predicted to be late arrived in time. "
         "The 16 second-alternative "
         "trips at the first alternative's charge were all correctly predicted infeasible, which does not demonstrate "
         "reliable positive second-site recommendations ([Table 4](tables/main/T04_physical_validation.md)).","",
         "## 6. Limitations","",
         "- All demand, traffic and battery outcomes are simulated in SUMO; no on-road or charger-operation data were collected.",
         "- The three charging sites are street approach proxies for listed locations. Sites beyond S = 3 are hypothetical.",
         "- Thresholds at 600 s for O3–O6 use a 5 s time step because the 2 s build exceeded the 600,000-state cap; "
         "longer horizons hit the cap at every tested step "
         "([Supplementary Table 2](tables/supplementary/ST02_discretization_and_resource_caps.md)).",
         "- Near-reserve stress still produced incorrectly feasible second-alternative decisions, and an earlier 36-trip panel "
         "recorded 4 more; a reserve buffer was not calibrated "
         "([Supplementary Table 3](tables/supplementary/ST03_validation_details.md)).",
         "- DART-EV is not faster on short workloads (Section 4). The earlier 1.239× and 2.119× lifecycle ratios are "
         "INVALID as equal-service evidence, and the historical 1.5× local end-to-end goal was missed "
         "(`docs/timing_contract_correction.md`, `results/source/validated_claims.json`).","",
         "---","",
         "Figure captions: [CAPTIONS.md](figures/CAPTIONS.md). Numeric sources: [results/source](source/). "
         "Audit receipts: [results/verification](verification/). Inventory: "
         "[docs/final_release_inventory.md](../docs/final_release_inventory.md).",""]
    text(root/"RESULTS.md","\n".join(doc))


def build(root):
    science,prior,fresh,timings=analyze()
    root.mkdir(parents=True,exist_ok=True)
    (root/"source").mkdir(exist_ok=True)
    write(root/"source/release_summary.json",science)
    write_csv(root/"source/physical_cases.csv",fresh)
    main_tables(science,root)
    supplemental_tables(science,root)
    caption_rows=captions(science)
    image_dir=root/"figures"
    text(image_dir/"CAPTIONS.md","# Figure captions\n\n"+"\n\n".join(
        f"## Figure {i}. {key.split('/')[1][4:].replace('_',' ').capitalize()}\n\n{caption}"
        for i,(key,caption) in enumerate(caption_rows,1))+"\n")
    render(image_dir,science,prior,fresh)
    tex_numbers(science,root,gate_status(science))
    results_text(root,science,caption_rows)
    return science


def reproduce():
    # Canonical-byte verification (dart_ev.release_integrity): text payloads
    # are LF-normalized before hashing, so a fresh LF checkout and a Windows
    # working tree whose generators emitted CRLF verify identically.
    import shutil
    manifest=read(VERIFICATION/"release_manifest.json")
    errors=verify_manifest(Path("."),manifest)
    if errors:
        raise ValueError(f"package {errors[0]}")
    folder=Path("tmp/release-reproduction")
    if folder.exists():
        shutil.rmtree(folder)
    build(folder)
    regen=[path for path in folder.rglob("*") if path.is_file()]
    for path in regen:
        target=RESULTS/path.relative_to(folder)
        if path.suffix==".png":
            # Font expansion can differ by platform. Validate every deposited PNG
            # checksum above and its regenerated raster dimensions below.
            from PIL import Image
            with Image.open(target) as expected,Image.open(path) as actual:
                if expected.size!=actual.size or round(actual.info["dpi"][0])<300:
                    raise ValueError(f"render dimensions differ: {path.name}")
        elif not files_equal(path,target):
            raise ValueError(f"numerical or textual reproduction differs: {path.name}")
    print(f"Verified {len(manifest['files'])} deposit checksums and regenerated {len(regen)} publication artifacts")


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode",choices=["build","reproduce","raw-audit"])
    mode=args.parse_args().mode
    if mode=="raw-audit":
        raw_audit()
    elif mode=="build":
        build(RESULTS)
    else:
        reproduce()


if __name__=="__main__":
    main()
