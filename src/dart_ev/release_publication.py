"""Generate the authoritative report, tables and manuscript inputs from evidence."""

import argparse
import csv
from pathlib import Path
from statistics import median

from dart_ev.incremental.schema import read, write
from dart_ev.release_integrity import files_equal, verify_manifest
from dart_ev.realism.statistics import percentile
from .release_analysis import PRIOR, SOURCE, VERIFICATION, analyze, raw_audit
from .release_figures import render


RESULTS=Path("results")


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
    return [("Earlier forecast",s["prior_metrics"]["old"]),
            ("Corrected forecast",s["prior_metrics"]["historical_motion"]),
            ("New index witness",s["fresh_metrics"]["index"]),
            ("New fixed alternative",s["fresh_metrics"]["alternative"])]


def energy_scope(summary):
    geometry = read(PRIOR/"network_display.json")
    v = read(PRIOR/"verification.json")
    return [
        ("Road footprint",f"{geometry['n_roads']:,} passenger roads, {geometry['n_turns']:,} legal turns"),
        ("Access",f"{len(geometry['origins'])} origins and {len(geometry['stations'])} compatible street proxies"),
        ("Battery model","26.8 kWh pack, 5% reserve, signed 0.1 Wh samples"),
        ("Prior fit and tune","Eight fitting draws and four separate tuning draws"),
        ("Earlier held-out sample",f"{summary['prior_effect']['pairs']} matched routes in {summary['prior_effect']['draws']} draws"),
        ("New held-out sample","Eight paired draws and 32 planned simulator probe slots"),
        ("Signed inverse",f"{v['model']['exhaustive']['inverse_comparisons']:,} independent comparisons"),
        ("Exact labels",f"{v['model']['exhaustive']['graphs']:,} exhaustive and {v['model']['randomized']['graphs']:,} random comparison graphs"),
        ("Exact repair",f"{v['model']['randomized']['batches']:,} original mixed batches and 96 new construction/field comparisons"),
        ("Online full references",f"{summary['performance']['verification'].get('direct_reference_rows',0):,} state rows checked against a direct all-site recurrence"),
        ("New raw simulator audit",f"{summary['verification']['raw_readbacks']} independent reads of matched prefixes, route identity and charge"),
    ]


def main_tables(s,root):
    folder=root/"tables/main"
    package2=s.get("package2_campaign") or {}
    package3=s.get("package3_physical") or {}
    # T01 study design and exactness
    scope=energy_scope(s)
    if package2:
        scope.append(("Package 2 exactness",
                      f"{package2.get('jobs_ok')}/{package2.get('jobs_total')} jobs ok, "
                      f"{package2.get('mismatch_total')} threshold mismatches"))
        scope.append(("Short-panel designs","16 scenario designs × 3 repeats on a shared historical-motion model"))
        scope.append(("Long-panel workloads","4 workload designs × 3 timing repeats (12/12), not 12 traffic scenarios"))
    text(folder/"T01_study_and_exactness.md",table("Study design and exactness",["Item","Evidence"],scope,
         "Road geometry and street-approach proxies are observational. Demand and vehicle experience are simulated. "
         "Ratio direction throughout is baseline / DART-EV."))
    # T02 compression
    compression_rows=[]
    if package2.get("compression"):
        by=package2["compression"]["by_S_k2"]
        for s_key in sorted(by,key=lambda x:int(x)):
            row=by[s_key]
            compression_rows.append((s_key,row["n"],n(100*row["label_reduction_median"],1)+"%",
                                     n(row["S_x_median_of_medians"],0),n(row["Lk_median"]),
                                     n(row["La_median"]),n(row["cold_topk_ms_median"]),
                                     n(row["cold_allsite_ms_median"])))
    text(folder/"T02_compression.md",table(
        "Distinct-site label compression (k=2)",
        ["Nominal S","n","Stored labels removed","Median effective S_x","Median L_topk","Median L_allsite",
         "Cold top-k construction (ms)","Cold all-site construction (ms)"],
        compression_rows,
        "Label reduction is 1 − L_topk/L_allsite. Effective S_x is the median reachable distinct-site count, "
        "not nominal S and not total RAM. Cold construction times are separate medians — do not read them as a "
        "paired speedup. Hypothetical geometry-only sites beyond the three Casablanca approaches are not field chargers."))
    # T03 matched computational comparisons
    p=s["performance"]
    stretch=next((r for r in p["ratios"] if r["scope"]=="Local" and r["endpoint"]=="Full pipeline"),None)
    state="Passed" if (stretch and stretch["ratio"]>=1.5 and stretch["lo"]>1) else ("Missed" if stretch else "Not evaluated")
    body=""
    if package2.get("lifecycle_designs"):
        designs=package2["lifecycle_designs"]
        run=designs["ratios_vs_index_topk"]
        design=designs.get("design_level_ratios_vs_index_topk") or {}
        order=["demand-maintained","demand-driven","forward","index-rebuild","index-allsite"]
        labels={"demand-maintained":"Maintained demand (primary)",
                "demand-driven":"Fresh-graph demand",
                "forward":"Forward search",
                "index-rebuild":"Compressed rebuild",
                "index-allsite":"All-site maintain"}
        life_rows=[]
        for key in order:
            if key not in run:
                continue
            r=run[key]; drow=design.get(key) or {}
            life_rows.append((labels[key], n(r.get("median"),3), n(r.get("p90"),3),
                              f"{r.get('wins_gt1')}/{r.get('n')}",
                              n(drow.get("median"),3) if drow else "—",
                              f"{drow.get('wins_gt1')}/{drow.get('n')}" if drow else "—"))
        body += table(
            "Short equal-service lifecycle ratios (baseline / DART-EV)",
            ["Comparator","Run median","Run p90","Run wins","Design median","Design wins"],
            life_rows,
            "Primary short comparator is demand-driven search on a maintained graph. Design-level = median of 3 repeats "
            f"within each of 16 designs, then across designs. Verdict `{package2.get('verdict')}`.")
        long=package2.get("long_revision") or {}
        if long:
            order=["sparse_local_U1","larger_exposed_U2","reopen_and_noop","mixed_local_broad"]
            labels={"sparse_local_U1":"Sparse local","larger_exposed_U2":"Larger exposed",
                    "reopen_and_noop":"Reopen / no-op","mixed_local_broad":"Mixed broad"}
            abs_rows=[]; ratio_rows=[]
            for key in order:
                row=long.get(key) or {}
                life_ms=row.get("lifecycle_ms_median") or {}
                life=(row.get("lifecycle_ratio_vs_index_topk_median") or {})
                abs_rows.append((labels[key],
                                 n((life_ms.get("index-topk") or 0)/1000,3),
                                 n((life_ms.get("index-rebuild") or 0)/1000,3),
                                 n((life_ms.get("demand-maintained") or 0)/1000,3),
                                 row.get("threshold_mismatch_spots")))
                ratio_rows.append((labels[key],
                                   n(life.get("demand-maintained"),2),
                                   n(life.get("index-rebuild"),2),
                                   n(row.get("ratio_rebuild_over_repair_median"),2),
                                   n(row.get("ratio_demand_maintained_over_repair_update_only_median"),2)))
            body += "\n"+table(
                "100-revision full lifecycle times (seconds; amendment long-revision-demand-maintained-v1)",
                ["Workload","DART-EV","Compressed rebuild","Maintained demand","Mismatches"],
                abs_rows,
                "4 workload designs × 3 timing repeats (12/12). Each revision pays an equivalent threshold query batch "
                "after cold start and every revision (101 batches). Fixed 300 s / 5 s request; conservative memo invalidation.")
            body += "\n"+table(
                "100-revision ratios (baseline / DART-EV)",
                ["Workload","Maintained-demand / repair (full lifecycle)","Rebuild / repair (full lifecycle)",
                 "Rebuild / repair (update-only)","Maintained-demand / repair (update-only)"],
                ratio_rows,
                "Update-only and full lifecycle are distinct endpoints and must not be mixed. "
                "Demand-maintained never constructs Index.")
        body += package2_campaign_note(s)
    # Historical local goal (negative)
    data=[]
    for row in p["ratios"]:
        data.append((row["scope"],row["endpoint"],row["pairs"],
                     f"{n(row['repair_ms'],1)} / {n(row['repair_p90_ms'],1)}",
                     f"{n(row['full_ms'],1)} / {n(row['full_p90_ms'],1)}",
                     f"{n(row['ratio'],2)} [{interval((row['lo'],row['hi']),2)}]"))
    body += "\n"+table(
        "Historical local end-to-end repair vs rebuild",
        ["Change","Boundary","Pairs","DART-EV median / p90 (ms)","Rebuild median / p90 (ms)","Paired ratio [95% interval]"],
        data,
        f"{state} the historical 1.5× local end-to-end goal with lower endpoint above one. "
        "Step 7 sealed 1.239× / 2.119× lifecycle ratios remain INVALID as equal-service evidence."
        + fair_campaign_note(s))
    text(folder/"T03_computational_performance.md",body)
    # T04 simulated prediction / feasibility
    rows=[]
    summary=metrics(s)
    for cohort,item in summary:
        c=item["classification"]["joint"]
        arrival=item["errors"]["arrival_s"]; energy=item["errors"]["margin_wh"]
        rows.append((cohort,f"{c['valid']}/{c['n']}",n(arrival["medae"],1),n(energy["medae"],1),
                     f"{c['tp']} / {c['fp']} / {c['tn']} / {c['fn']}",
                     f"{c['fp']}/{c['tp']+c['fp']}" if (c['tp']+c['fp']) else "NA"))
    for scope_name,label in (("rank1_same_soc","Package 3 rank-1 same-SOC"),
                             ("rank2_same_soc","Package 3 rank-2 same-SOC"),
                             ("ordinary_common_soc_rank1","Package 3 ordinary R1"),
                             ("ordinary_common_soc_rank2","Package 3 ordinary R2"),
                             ("near_reserve_stress_rank1","Package 3 near-reserve R1"),
                             ("near_reserve_stress_rank2","Package 3 near-reserve R2")):
        block=(package3.get("by_scope") or {}).get(scope_name)
        if not block:
            continue
        c=block["classification"]["joint"]; rc=block["classification"]["reserve"]
        arrival=block["errors"]["arrival_s"]; energy=block["errors"]["margin_wh"]
        rows.append((label,f"{block['valid']}/{block['planned']}",n(arrival["medae"],1),n(energy["medae"],1),
                     f"{c['tp']} / {c['fp']} / {c['tn']} / {c['fn']}",
                     f"{rc.get('fp',0)}/{rc.get('n',0)} reserve FP"))
    note=("MedAE = median absolute error. Joint counts are true feasible / false feasible / true infeasible / false infeasible. "
          "Package 3 rank-2 same-SOC reserve FP=0 among 16/16 true negatives means zero predicted-feasible cases — "
          "this is not a safety result and does not demonstrate reliable positive recommendations. "
          "Near-reserve stress retains false-feasible outcomes. Simulator scope only; not on-road validation.")
    text(folder/"T04_prediction_and_feasibility.md",table(
        "Simulated prediction and feasibility",
        ["Cohort","Valid / planned","Arrival MedAE (s)","Margin MedAE (Wh)","Joint TP/FP/TN/FN","Feasibility note"],
        rows,note))
    slots=list({(x["origin"],x["arm"]):x for x in s["thresholds"]}.values())
    access=[r for r in slots if r["status"]=="ok"]
    one=sum(bool(r["answers"]["sites"]) for r in access)
    two=sum(len(r["answers"]["sites"])>1 for r in access)
    return span_status(stretch),one,two


def fair_campaign_note(s):
    fair=s.get("fair_campaign")
    if not fair:
        return ""
    life=fair["lifecycle_clusters"]["ratios_vs_index_topk"]
    d=life["demand-driven"]; r=life["index-rebuild"]; f=life["forward"]
    return (f" Historical sealed fair campaign (108 jobs, {fair['jobs_ok']} ok, {fair['jobs_resource_limit']} resource_limit, "
            f"{fair['mismatch_total']} mismatches): lifecycle medians on-demand {d['median']:.3f}, "
            f"forward {f['median']:.3f}, rebuild {r['median']:.3f}. "
            "**Package 1 amendment:** the 1.239× / 2.119× lifecycle ratios are **INVALID as equal-service evidence** "
            "(timing defects A–D; `docs/timing_contract_correction.md`). "
            "Historical 1.5× goal remains missed. Unequal-service headlines are not confirmatory.")


def package2_campaign_note(s):
    package2=s.get("package2_campaign")
    if not package2:
        return ""
    designs=package2["lifecycle_designs"]
    life=designs["ratios_vs_index_topk"]
    design=designs.get("design_level_ratios_vs_index_topk") or {}
    dm=life.get("demand-maintained") or {}
    dmd=design.get("demand-maintained") or dm
    d=life["demand-driven"]; r=life["index-rebuild"]; f=life["forward"]; a=life["index-allsite"]
    c=package2["compression"]["by_S_k2"]
    long=package2["long_revision"]["sparse_local_U1"]
    long_life=(package2.get("long_revision_lifecycle_ratios_vs_index_topk") or {}).get("demand-maintained") or {}
    return (f" **Active confirmatory campaign (Package 2; timing contract package1-corrected-v1):** "
            f"{package2['jobs_ok']}/{package2['jobs_total']} ok, {package2['mismatch_total']} mismatches; "
            f"16 short scenario designs × 3 repeats on a shared historical-motion model. "
            f"Short-panel maintained-demand design median {dmd.get('median', float('nan')):.3f} "
            f"(wins {dmd.get('wins_gt1')}/{dmd.get('n')}); run median {dm.get('median', float('nan')):.3f}. "
            f"Fresh-graph demand {d['median']:.3f}; forward {f['median']:.3f}; rebuild {r['median']:.3f}; "
            f"all-site {a['median']:.3f}. Compression at S=100 k=2: label reduction "
            f"{c['100']['label_reduction_median']:.3f} (median S_x={c['100']['S_x_median_of_medians']:.0f}; "
            f"S=3 reduction 0). Amendment long-revision-demand-maintained-v1: sparse update-only "
            f"rebuild/repair {long['ratio_rebuild_over_repair_median']:.2f}; "
            f"100-revision full lifecycle maintained-demand/repair median "
            f"{long_life.get('median', float('nan')):.2f} "
            f"(wins {long_life.get('wins_gt1')}/{long_life.get('n')}). "
            f"Short-panel verdict {package2['verdict']}. "
            "Long localized revisions with repeated queries favor the index; short panels do not. "
            "Ratio direction baseline/DART-EV.")


def decisive_note(s):
    d=s.get("decisive")
    if not d:
        return ""
    p1,p2,p3=d["part1"],d["part2"],d["part3"]
    r=p1["repair_ratio_vs_fastest_other"]; a=p1["adaptive_ratio_vs_fastest_other"]
    rest={c["origins"]:c for c in p2["cumulative"]["restriction"]}
    return (f" A frozen decisive panel (8 sequences; configs/decisive_manifest.json) measured solver service only: "
            f"repair's median paired ratio to the fastest other exact method was {r['median']:.2f} "
            f"[{r['lo']:.2f}, {r['hi']:.2f}], and budget-limited repair {a['median']:.2f} "
            f"[{a['lo']:.2f}, {a['hi']:.2f}], so the budget rule was not retained. After one restriction repair, "
            f"answering eight origins took {rest[8]['index_total_ms']:.2f} ms of index queries against "
            f"{rest[8]['forward_total_ms']:.0f} ms for repeated on-demand search. A two-path menu overstated the "
            f"first-site starting charge by a median of {p3['gap_first_wh']['median']:.1f} Wh (largest "
            f"{p3['gap_first_wh']['max']:.1f} Wh; {p3['gap_first_wh']['n']} comparable cells, "
            f"{d.get('counts', {}).get('first_positive', '?')} positive and "
            f"{d.get('counts', {}).get('first_zero', '?')} zero) and missed an exactly "
            f"reachable site in {p3['menu_below_exact_cells']} of {p3['coverage_cells']} battery cells."
            + fresh_note(s))


def fresh_note(s):
    d=s.get("decisive") or {}
    fresh=d.get("part1_fresh_process")
    if not fresh:
        return ""
    r=fresh["repair_ratio_vs_fastest_other"]
    extra=s.get("decisive_extra") or {}
    text=(f" A fresh-process replication (120 workers, five repeats, serial) gave repair a median paired ratio of "
          f"{r['median']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] with no signature mismatch and peak memory "
          f"{fresh['peak_rss_mib_max']:.0f} MiB, confirming that update-service superiority is not claimed.")
    comp=extra.get("comparator")
    if comp:
        c=comp["counters"]
        text+=(f" The comparators themselves were verified on {c['graphs']} random graphs and {c['batches']} mixed "
               f"batches ({comp.get('mismatch_total', 0)} unexplained mismatches).")
    ext=extra.get("extensions")
    if ext:
        rest={c["origins"]:c for c in ext["horizon600"]["phases"]["restriction"]["cumulative"]}
        text+=(f" At a 600 s horizon ({ext['horizon600']['phases']['restriction']['states']:,} states), "
               f"eight origins after one repair took {rest[8]['index_total_ms']:.1f} ms of index queries against "
               f"{rest[8]['forward_total_ms']:.0f} ms on demand; with 50 (hypothetical) sites the same pattern held.")
    diag=extra.get("diagnostic")
    if diag:
        ok=sum(o["status"]=="valid" for o in diag["outcomes"])
        text+=(f" A bounded SUMO diagnostic replayed the exact and best refreshed-menu routes at 16,080 Wh on four "
               f"fresh paired draws: {ok}/{len(diag['outcomes'])} runs valid, both routes feasible on every draw, "
               f"so the menu gap is a modeled-completeness risk rather than a measured physical failure here.")
    return text


def span_status(stretch):
    if stretch is None:
        return "not evaluated"
    return "met" if stretch["ratio"]>=1.5 and stretch["lo"]>1 else "missed"


def supplemental_tables(s,folder,fresh,timings):
    where=folder/"tables/supplementary"
    rows=[]
    for cohort,item in metrics(s):
        for key,label in (("arrival_s","Arrival (s)"),("margin_wh","Margin (Wh)")):
            v=item["errors"][key]
            c=item["classification"]["joint"]
            rows.append((cohort,label,v["n"],n(v["mean_bias"],1),n(v["rmse"],1),n(v["p90ae"],1),
                         interval(v["interval"],1),pct(c["sensitivity"]),pct(c["specificity"])))
    miss=s["verification"]["prior_misses"]
    note=("The 95% percentile intervals resample whole draws. Prior false feasible records share one draw. " +
          " ".join(f"{r['case']} forecast/experienced gross {n(r['pred_gross_wh'])}/{n(r['gross_wh'])} Wh, "
                   f"regeneration {n(r['pred_regen_wh'])}/{n(r['regenerated_wh'])} Wh, "
                   f"margin {n(r['pred_margin_wh'],1)}/{n(r['actual_margin_wh'],1)} Wh, "
                   f"{r['stopped_s']} stopped and {r['internal_s']} connector ticks."
                   for r in miss))
    text(where/"ST01_validation_details.md",table("Secondary physical validation metrics",
         ["Cohort","Measure","N","Signed bias","RMSE","p90 error","Median 95% interval","Sensitivity","Specificity"],
         rows,note))
    rows=[]
    for step in (1,2,5):
        g=[r for r in s["grids"] if r["step_s"]==step]
        rows.append((step,len(g),n(median(r["padding_s"] for r in g),1),
                     n(percentile([r["padding_s"] for r in g],.9),1),
                     n(median(abs(r["threshold_difference_wh"]) for r in g),1),
                     n(median(r["absolute_error_s"] for r in g),1)))
    clock=table("Clock discretization on fixed development paths",
         ["Grid (s)","Paths","Median padding (s)","p90 padding (s)","Median threshold difference (Wh)",
          "Median actual arrival error (s)"],rows,
         "The reference propagates the forecast along the same path on a continuous clock. The numerical padding adds no physical idle energy.")
    clock+="\n"+table("Eight-origin search at 300 s compared with the 1 s index",
        ["Grid (s)","Origins","Membership or order changes","Witness path changes","Finite first pairs","Median absolute first threshold shift (Wh)"],
        [(r["step_s"],r["origins"],r["distinct_site_set_changes"],r["witness_changes"],
          r["comparable_first_sites"],n(r["med_abs_first_wh"],1)) for r in s["grid_checks"]],
        "Search witnesses can change with resolution. The fine discrete baseline and the continuous-clock fixed-route reference answer different questions.")
    text(where/"ST02_discretization_and_ablation.md",clock)
    p=s["performance"]
    all_methods=("DART-EV","FULL-K","REPAIR-S","FULL-S")
    rows=[]
    for phase in ("restriction","reopening","recent observations"):
        for method in all_methods:
            sample=[r for r in timings if r.get("phase")==phase and r["method"]==method and r["status"]=="ok"]
            parts=["forecast_input_ms","discovery_ms","mapping_ms","mutation_ms","label_ms","query_ms","serialization_ms"]
            rows.append(({"DART-EV":"DART-EV","FULL-K":"Full rebuild","REPAIR-S":"All-site repair","FULL-S":"All-site rebuild"}[method],
                         phase,len(sample),*(n(median(r[k] for r in sample),2) if sample else "Not evaluated" for k in parts)))
    amort=[]
    for row in p["amortization"]:
        advantage=row["threshold_query_ms"]-row["index_query_ms"]
        crossover=max(1,1+int(row["labels_ms"]/advantage)) if advantage>0 else "No observed break-even"
        amort.append((row["draw"]+1,n(row["setup_ms"],1),n(row["labels_ms"],1),n(row["threshold_query_ms"],1),
                      n(row["index_query_ms"],3),crossover))
    detail=table("Computation by path and phase",
        ["Method","Phase","N","Field (ms)","Discovery (ms)","Mapping (ms)","Mutation (ms)","Labels (ms)","Query (ms)","Serialize (ms)"],rows)
    detail+="\n"+table("Amortization of a single-origin threshold request",
        ["Draw","Common graph setup (ms)","Index build (ms)","Forward thresholds (ms)","Indexed witness query (ms)","Query break-even"],
        amort,"The forward baseline returns thresholds on the same graph. DART-EV also reconstructs its indexed paths. Break-even is a projection holding per-query time constant.")
    batches=read(SOURCE/"release_query_counts.json")
    rows=[]
    for count in (1,4,8):
        for method in ("forward","index"):
            selected=[r for r in batches if r["queries"]==count and r["method"]==method]
            query=median(r["query_ms"] for r in selected)
            total=median(r["graph_setup_ms"]+r["query_ms"]+(r["index_build_ms"] if method=="index" else 0)
                         for r in selected)
            rows.append((count,"Forward on demand" if method=="forward" else "Indexed witnesses",len(selected),
                         n(query,3),n(total,2)))
    detail+="\n"+table("Measured query batches on one development graph",
         ["Requests","Method","Process repetitions","Query batch (ms)","Total with setup (ms)"],rows,
         "The batches alternate two fixed origins on the same 300 s, 5 s grid graph. Neither method caches completed queries. "
         "All thresholds agree. The indexed method includes witness reconstruction and index construction in the applicable columns.")
    detail+="\n"+table("Localized source exposure",
        ["Sequence","Matched phases","Different time arcs","Median edits","New state mean","Median full-pipeline ratio"],
        [(r["draw"]+1,r["pairs"],r["changed"],n(r["median_changed_arcs"]),n(r["mean_added_states"],1),n(r["ratio"],2))
         for r in p["local_diagnostics"]],
        "The primary comparison includes every workload. A supplied corridor revision can lie outside the queried paths. "
        "Full rebuild avoids recomputing rows when the graph patch is empty.")
    c=s["cold_build"]
    detail+="\n"+table("Matched cold-build development request",
        ["Construction","Total (ms)","Expansion (ms)","Graph compile (ms)","Index (ms)","Peak (MiB)"],
        [(label,*(n(c[version][k],1) for k in ("total_ms","expansion_ms","compile_ms","labels_ms","peak_mib")))
         for version,label in (("previous","Earlier"),("online","Current"))],
        "The same two origins, 300 s horizon and 2 s grid produced identical responses in three matched process pairs. "
        "The separate profiler calls are excluded from these medians.")
    text(where/"ST03_benchmark_details.md",detail)


def captions(s):
    package2=s.get("package2_campaign") or {}
    by=(package2.get("compression") or {}).get("by_S_k2") or {}
    red100=100*by.get("100",{}).get("label_reduction_median",0)
    design=((package2.get("lifecycle_designs") or {}).get("design_level_ratios_vs_index_topk") or {}).get("demand-maintained") or {}
    long=package2.get("long_revision_lifecycle_ratios_vs_index_topk") or {}
    long_med=(long.get("demand-maintained") or {}).get("median")
    package3=s.get("package3_physical") or {}
    r1=((package3.get("by_scope") or {}).get("rank1_same_soc") or {}).get("errors",{}).get("arrival_s",{})
    r2=((package3.get("by_scope") or {}).get("rank2_same_soc") or {}).get("errors",{}).get("arrival_s",{})
    return [
        ("main/F01_method",
         "Illustrative toy DAG: forward travel accumulates energy cost; backward labels store the minimum starting charge for distinct sites A and B under a 2 Wh terminal reserve. After the B-bound arc rises from +4 to +6 Wh, only dirty ancestors are repaired (O: 7,8→7,10 Wh; J: 5,6→5,8 Wh). Top-k keeps the k lowest distinct-site thresholds."),
        ("main/F02_study_area",
         "Georeferenced Casablanca study map from Casablanca-SUMO v2.2 (OSM-derived, CC BY 4.0). Locator shows the verified city footprint and study bounding box; detail shows analyzed passenger roads, origins O1–O8, approach proxies S1–S3, and U1/U2 speed-restriction corridors with inset. Stations are street-approach proxies, not operational chargers."),
        ("main/F03_compression",
         f"Measured top-k label reduction at k=2 versus nominal site count S (panel a), reaching {red100:.1f}% at S=100. Panel b compares median all-site versus top-k stored labels; at S=100 these are 1,139,494 versus 241,993. Effective reachable counts S_x are reported under the figure, not on a dual axis. Label reduction is not total RAM."),
        ("main/F04_repeated_revisions",
         f"Matched 100-revision workloads with equivalent threshold queries after every revision. Panel a: median full lifecycle seconds for DART-EV, compressed rebuild, and maintained demand. Panel b: per-repeat maintained-demand/DART-EV ratios (diamonds = medians). Aggregate maintained-demand lifecycle median {n(long_med,2)}×. Update-only ratios stay in the tables."),
        ("main/F05_short_lifecycle",
         f"Design-level paired lifecycle ratios for all 16 short-panel designs across five comparators. Primary maintained-demand median {n(design.get('median'),3)}× with {design.get('wins_gt1')}/16 wins. Parity at 1. Three repeats per design are not independent demand draws. Verdict `{package2.get('verdict')}`."),
        ("main/F06_physical_validation",
         f"Package 3 simulated validation. Panel a: arrival MedAE by scope (rank-1/rank-2 same-SOC {n(r1.get('medae'),0)} s / {n(r2.get('medae'),0)} s) with prior matched improvement inset. Panel b: predicted versus experienced reserve margin; shaded false-feasible quadrant. Rank-2 same-SOC is 16/16 TN (not a positive-recommendation result); near-reserve stress retains FP."),
        ("supplementary/S01_discretization",
         "Clock padding versus minimum-charge difference on fixed development routes (dots = routes; diamond = median), and eight-origin horizon builds with resource limits marked explicitly rather than as zeros."),
        ("supplementary/S02_charging_access",
         "Signed change in minimum starting charge (restricted − recurring) by origin for rank-1 and rank-2 under the same physical grid. Unchanged thresholds sit on zero; the largest absolute change is annotated by rule."),
        ("supplementary/S03_validation_diagnostics",
         "Supplementary decision diagnostics: Package 3 reserve TP/FP/TN/FN stacks, and arrival MedAE across prior/corrected/fresh cohorts. External VED Leaf traces are plausibility only, not local validation."),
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


def fresh_sentence(d):
    fresh=(d or {}).get("part1_fresh_process")
    if not fresh:
        return ""
    r=fresh["repair_ratio_vs_fastest_other"]
    return (f" A fresh-process replication (120 workers, five repeats, serial) confirmed the update-service "
            f"picture (repair ratio {r['median']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}] against the fastest "
            f"alternative), and a four-draw SUMO diagnostic found both the exact and menu routes physically "
            f"feasible, so the menu gap is a completeness risk under the model, not a measured physical "
            f"failure on those draws.")


def fair_campaign_paragraph(s):
    note=fair_campaign_note(s).strip()
    return note if note else ""


def package2_campaign_paragraph(s):
    note=package2_campaign_note(s).strip()
    return note if note else ""


def step8_paragraph(s):
    step8=s.get("step8_physical") or {}
    if not step8:
        return ""
    r1=(step8.get("by_scope") or {}).get("rank1") or {}
    r2=(step8.get("by_scope") or {}).get("rank2") or {}
    late=step8.get("late_class_support") or {}
    c1=(r1.get("classification") or {}).get("joint") or {}
    c2=(r2.get("classification") or {}).get("joint") or {}
    return (f"Step 8 sealed both-rank / near-deadline panel (36/36 valid; paired seeds 290001–290011): "
            f"rank-1 arrival/margin MedAE {n((r1.get('errors') or {}).get('arrival_s',{}).get('medae'),1)} s / "
            f"{n((r1.get('errors') or {}).get('margin_wh',{}).get('medae'),1)} Wh "
            f"(joint {c1.get('tp')}/{c1.get('fp')}/{c1.get('tn')}/{c1.get('fn')}); "
            f"rank-2 MedAE {n((r2.get('errors') or {}).get('arrival_s',{}).get('medae'),1)} s / "
            f"{n((r2.get('errors') or {}).get('margin_wh',{}).get('medae'),1)} Wh "
            f"(joint {c2.get('tp')}/{c2.get('fp')}/{c2.get('tn')}/{c2.get('fn')}; "
            f"false feasible among predicted feasible "
            f"{c2.get('false_feasible_given_predicted_feasible')}). "
            f"Deadline stress: {late.get('predicted_late')} predicted late, {late.get('actual_late')} actual late. "
            "Reserve-buffer comparator deferred. Manuscript not updated.")


def package3_paragraph(s):
    package3=s.get("package3_physical") or {}
    if not package3:
        return ""
    r1=(package3.get("by_scope") or {}).get("rank1_same_soc") or {}
    r2=(package3.get("by_scope") or {}).get("rank2_same_soc") or {}
    c1=(r1.get("classification") or {}).get("joint") or {}
    c2=(r2.get("classification") or {}).get("joint") or {}
    stress=(package3.get("by_scope") or {}).get("near_reserve_stress_rank2") or {}
    c_s=(stress.get("classification") or {}).get("reserve") or {}
    return (f"Package 3 fresh same-SOC physical panel ({package3.get('overall',{}).get('valid')}/"
            f"{package3.get('overall',{}).get('planned')} valid; seeds 291001–291015; "
            f"lock {package3.get('lock_sealed_utc')}; predictor "
            f"{(package3.get('predictor') or {}).get('method')} retained): "
            f"rank-1 same-SOC arrival/margin MedAE {n((r1.get('errors') or {}).get('arrival_s',{}).get('medae'),1)} s / "
            f"{n((r1.get('errors') or {}).get('margin_wh',{}).get('medae'),1)} Wh "
            f"(joint {c1.get('tp')}/{c1.get('fp')}/{c1.get('tn')}/{c1.get('fn')}); "
            f"rank-2 same-SOC MedAE {n((r2.get('errors') or {}).get('arrival_s',{}).get('medae'),1)} s / "
            f"{n((r2.get('errors') or {}).get('margin_wh',{}).get('medae'),1)} Wh "
            f"(joint {c2.get('tp')}/{c2.get('fp')}/{c2.get('tn')}/{c2.get('fn')}; "
            f"reserve FP={package3.get('rank2_same_soc_reserve_fp')}). "
            f"Near-reserve stress rank-2 reserve FP={c_s.get('fp')}/{c_s.get('n')}. "
            "Simulator scope only; no field/safety claim. Step 8 deposits unchanged.")


def results_text(root,s,caption_rows,status,access):
    package2=s.get("package2_campaign") or {}
    package3=s.get("package3_physical") or {}
    by=(package2.get("compression") or {}).get("by_S_k2") or {}
    red=by.get("100",{}).get("label_reduction_median")
    design=((package2.get("lifecycle_designs") or {}).get("design_level_ratios_vs_index_topk") or {}).get("demand-maintained") or {}
    long_med=((package2.get("long_revision_lifecycle_ratios_vs_index_topk") or {}).get("demand-maintained") or {}).get("median")
    r2=((package3.get("by_scope") or {}).get("rank2_same_soc") or {})
    stress=((package3.get("by_scope") or {}).get("near_reserve_stress_rank2") or {}).get("classification",{}).get("reserve") or {}
    a,b=s["prior_effect"]["arrival_s"],s["prior_effect"]["margin_wh"]
    guides={
        "main/F01_method":("What DART-EV computes",
            "Shows exact distinct-site thresholds and causal repair on a toy DAG. It does not claim these Wh values are Casablanca measurements."),
        "main/F02_study_area":("Where the study was run",
            "Identifies Casablanca, the analyzed passenger footprint, origins, approach proxies and U1/U2 speed corridors. It does not imply the full city network was simulated."),
        "main/F03_compression":("Does top-k reduce stored work?",
            f"Reports measured label reduction up to {n(100*(red or 0),1)}% at S=100 with explicit label counts. It does not claim total RAM savings."),
        "main/F04_repeated_revisions":("When does the index pay off?",
            f"Full-lifecycle advantage under 100 localized revisions with repeated queries (aggregate maintained-demand median {n(long_med,2)}×). Update-only costs are not interchangeable with lifecycle totals."),
        "main/F05_short_lifecycle":("Is DART-EV always faster?",
            f"Honest short-panel result: maintained-demand design median {n(design.get('median'),3)}× ({design.get('wins_gt1')}/16). Negative primary comparison is intentional evidence."),
        "main/F06_physical_validation":("How accurate are simulated thresholds?",
            f"Package 3 arrival errors and reserve margins, plus prior matched improvement. Rank-2 same-SOC {r2.get('classification',{}).get('reserve',{}).get('tn')}/"
            f"{r2.get('classification',{}).get('reserve',{}).get('n')} TN is not a positive safety result; stress FP={stress.get('fp')}/{stress.get('n')}."),
    }
    doc=["# DART-EV results","",
         "Authoritative scientific reading guide for the frozen method. Manuscript under `paper/` is researcher-owned and not updated here. "
         "Reproduce numbers from `results/source/` and `results/source/validated_claims.json`.","",
         "## Headline findings","",
         f"1. **Exactness.** Package 2 completed {package2.get('jobs_ok')}/{package2.get('jobs_total')} jobs with "
         f"{package2.get('mismatch_total')} threshold mismatches under corrected equal-service accounting.",
         f"2. **Distinct-site compression.** At nominal S=100 and k=2, median label reduction {n(red,3)} "
         f"({n(100*(red or 0),1)}%) with median effective reachable sites S_x="
         f"{n(by.get('100',{}).get('S_x_median_of_medians'),0)}. S=3 shows 0% reduction.",
         f"3. **Repeated revisions.** On 100-revision matched workloads with equivalent queries, full-lifecycle "
         f"maintained-demand / DART-EV median {n(long_med,2)}× (12/12 timing repetitions across 4 workload designs).",
         f"4. **Honest limits.** Short maintained-demand design median {n(design.get('median'),3)}× "
         f"({design.get('wins_gt1')}/16) → `{package2.get('verdict')}`. "
         f"Prior matched forecast MedAE improved {n(a['old'],1)}→{n(a['corrected'])} s and "
         f"{n(b['old'])}→{n(b['corrected'],1)} Wh, but near-reserve stress still yields false-feasible cases. "
         "Step 7 1.239×/2.119× remain INVALID as equal-service evidence. Historical 1.5× local goal remains missed.",
         "","## Main figures",""]
    for path,caption in caption_rows:
        if not path.startswith("main/"):
            continue
        title,matter=guides.get(path,("Figure",""))
        doc.extend([f"### {path.split('/')[1]} — {title}","",
                    f"![{caption}](figures/{path}.png)","",
                    caption,"",
                    f"**Reading note.** {matter}","",])
    doc.extend(["## Main tables",""])
    for name in ("T01_study_and_exactness.md","T02_compression.md",
                 "T03_computational_performance.md","T04_prediction_and_feasibility.md"):
        doc.append(f"- [{name[:-3].replace('_',' ')}](tables/main/{name})")
    doc.extend(["","## Supplementary figures and tables",""])
    for path,caption in caption_rows:
        if path.startswith("supplementary/"):
            doc.append(f"- [{path.split('/')[1].replace('_',' ')}](figures/{path}.png) — {caption}")
    for name in ("ST01_validation_details.md","ST02_discretization_and_ablation.md",
                 "ST03_benchmark_details.md"):
        doc.append(f"- [{name[:-3].replace('_',' ')}](tables/supplementary/{name})")
    doc.extend(["","[Complete captions](figures/CAPTIONS.md) · [Checked numeric sources](source/) · "
                "[Audit receipts](verification/) · [Final inventory](../docs/final_release_inventory.md)","",
                "Road geometry is observational. Demand and EV outcomes are simulated. Three street proxies establish "
                "modeled approach eligibility. Station operations and local on-road battery behavior remain unmeasured.",""])
    text(root/"RESULTS.md","\n".join(doc))


def build(root):
    science,prior,fresh,timings=analyze()
    root.mkdir(parents=True,exist_ok=True)
    (root/"source").mkdir(exist_ok=True)
    write(root/"source/release_summary.json",science)
    write_csv(root/"source/physical_cases.csv",fresh)
    state,first,second=main_tables(science,root)
    supplemental_tables(science,root,fresh,timings)
    caption_rows=captions(science)
    image_dir=root/"figures"
    text(image_dir/"CAPTIONS.md","# Figure captions\n\n"+"\n\n".join(
        f"## {key.split('/')[1].replace('_',' ')}\n\n{caption}" for key,caption in caption_rows)+"\n")
    render(image_dir,science,prior,fresh)
    tex_numbers(science,root,state)
    results_text(root,science,caption_rows,state,(first,second))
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
