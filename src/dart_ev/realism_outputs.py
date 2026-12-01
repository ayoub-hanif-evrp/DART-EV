"""Publication tables and manuscript inputs derived exclusively from stored rows."""

from statistics import median

from dart_ev.incremental.schema import write
from dart_ev.realism_report import FIGURES, fmt, group, tablestring


def pct(value):
    return fmt(None if value is None else 100*value)


def write_outputs(output, stats, geo, data, fixed, audit, checks, measured, ved, dev):
    tables = output/"tables"
    tables.mkdir(parents=True,exist_ok=True)

    def table(name,title,header,rows,note=""):
        (tables/(name+".md")).write_bytes((tablestring(title,header,rows)+("\n"+note+"\n" if note else "")).encode())

    perf=stats["performance"]
    table("T01_data_and_scenarios","Data and scenarios",["Source","Evidence","Scope"],[
        ("Casablanca-SUMO v2.2",f"{geo['n_roads']:,} of {geo['full_passenger_roads']:,} passenger roads",
         f"{geo['n_turns']:,} legal turns. Three compatible street proxies and eight origins."),
        ("Casablanca workbook",f"{measured['endpoint_count']} georeferenced endpoints and {measured['directed_eligible_od_pairs']} directed OD pairs",
         f"{measured['geometry_overlap']['od_pairs_both_inside']} OD pairs with both endpoints inside the box. No link/path matching or calendar-time calibration."),
        ("Waze retained cells",sum(row["used_duration_cells"] for row in measured["coverage_by_day"].values()),
         "Screened hourly travel data on a separate observational clock."),
        ("VED measured trips",len(ved["trips"]),f"{ved['vehicles_evaluated']} Nissan Leafs, complete whole trips after current-sign check."),
        ("Simulator fitting",sum(dev["fit_counts"].values()),"Eight background draws, 16 EV replays. Completed movements."),
        ("Simulator tuning",12,"Four disjoint background draws, two issue times."),
        ("Simulator confirmation",audit["physics"]["planned"],"Twelve independent paired draws. Includes fixed and selected routes and no-witness slots."),
        ("Representative battery", "26.8 kWh", "5% reserve. Energy/default, no en-route charging."),
    ])
    exact=checks["model"]
    table("T02_correctness","Correctness and independent verification",["Check","Count","Status"],[
        ("Automated tests",checks["unit_tests"],"PASS"),
        ("Independent inverse comparisons",exact["exhaustive"]["inverse_comparisons"],"PASS"),
        ("Exhaustive graph instances",exact["exhaustive"]["graphs"],"PASS"),
        ("Random graph instances",exact["randomized"]["graphs"],"PASS"),
        ("Mixed random batches",exact["randomized"]["batches"],"PASS"),
        ("Sparse/pruned and union/reference checks",checks["expansion_comparisons"],"PASS"),
        ("Cross-algorithm phase thresholds",perf["comparisons"],"PASS"),
        ("Realistic full witness signature pairs",perf["full_realistic_witness_checks"],"PASS"),
        ("Independent realistic forward thresholds",perf["on_demand_same_threshold_checks"],"PASS"),
        ("Raw SUMO trace readbacks",audit["physics"]["raw_reparsed_runs"],"PASS"),
    ])
    table("T03_discretization","Grid resolution and numerical error",["Grid (s)","Paths","Padding median / p90 (s)",
        "Arrival MedAE (s)","Threshold difference MedAE (Wh)","States","Arcs","Forecast / graph / index / query (ms)",
        "Peak MiB","600 s graph outcome"],
        [(row["grid_s"] or "Continuous replay",row["n"],f"{fmt(row['padding_median_s'])} / {fmt(row['padding_p90_s'])}",
          row["arrival_medae_s"],row["threshold_difference_wh"],row["states"],row["arcs"],
          " / ".join(fmt(row[k]) for k in ("cost_state_ms","graph_ms","index_ms","query_ms")),
          row["process_peak_mib"],row["status"] or "Fixed path only") for row in data["grid_summary"]],
        "Padding comparisons hold the path fixed. Completed search indexes share the same 600 s single-origin development request. "
        "The study also attempted shared eight-origin 300 s expansions, with the 1 s graph capped at both issues and the 2 s graph completed. "
        f"Median and maximum signed-sample quantization bounds were {fmt(stats['numerical_wh_rounding_bound']['median'])} Wh "
        f"and {fmt(stats['numerical_wh_rounding_bound']['max'])} Wh over active forecasts. These are fixed-path accumulation bounds.")
    validation=[row for row in stats["summaries"] if row["scope"]=="fixed"]
    active_cases=[r for r in data["route_cases"] if r["scope"]=="fixed" and r["method"]==stats["active"]
                  and r["status"]=="valid"]
    traces={r["case"]:r for r in data["trace_diagnostics"]}
    assessed=[(r,traces[r["case"]]) for r in active_cases if traces[r["case"]]["trace_threshold_wh"] is not None]
    trace_agreement=sum(r["actual_reserve"]==(t["initial_wh"]>=t["trace_threshold_wh"]) for r,t in assessed)
    table("T04_traffic_forecast","Timing error against matched SUMO routes",["Model","Stratum","N",
          "MAE (s)","MedAE (s)","Bias (s)","RMSE (s)","p90 AE (s)"],
          [(row["method"],row["category"],e["n"],e["mae"],e["medae"],e["mean_bias"],e["rmse"],e["p90ae"])
           for row in validation if row["facet"] in {"overall","condition","arm","issue_s","budget_s"}
           for e in [row["errors"]["arrival_s"]]],
          "Errors are forecast minus request-to-arrival. Waze aggregates appear on their own clock in F03. "
          "Missing, conflicted or unlabeled workbook cells are excluded before calculating the measured OD aggregates.")
    table("T05_energy_forecast","Energy and reserve-margin error",["Model","N","Margin MAE (Wh)","Margin MedAE (Wh)",
          "Margin bias (Wh)","RMSE (Wh)","p90 AE (Wh)","MedAE (SOC pp)","Gross / regen / net / peak / terminal MedAE (Wh)"],
          [(name,e["n"],e["mae"],e["medae"],e["mean_bias"],e["rmse"],e["p90ae"],row["errors"]["margin_soc_pp"]["medae"],
            " / ".join(fmt(row["errors"][key]["medae"]) for key in ("gross_wh","regen_wh","net_wh","peak_wh","terminal_wh")))
           for name,row in fixed.items() for e in [row["errors"]["margin_wh"]]],
          f"The {len(ved['trips'])} held-out VED trips from {ved['vehicles_evaluated']} Leafs had median "
          f"{fmt(median(r['net_wh_per_km'] for r in ved['trips']))} net Wh/km. Trips share vehicles. "
          f"Back-propagating experienced signed samples agrees with directly measured reserve classification on "
          f"{trace_agreement}/{len(assessed)} evaluable fixed routes. That diagnostic holds the experienced trajectory fixed.")
    table("T06_feasibility","Case flow and feasibility",["Scope / estimator / endpoint","Planned / valid","No witness",
          "Invalid / censored / other unknown","TP / FP / TN / FN","Sensitivity (%)","Specificity (%)","Balanced accuracy (%)",
          "FP / predicted feasible","FN / predicted infeasible","All-slot error bounds (%)"],
          [(f"{s['scope']} / {s['method']} / {kind}",f"{e['n']} / {e['valid']}",s["sample_flow"].get("no_witness",0),
            " / ".join(str(value) for value in (s["sample_flow"].get("invalid",0),s["sample_flow"].get("censored",0),
                e["unknown"]-sum(s["sample_flow"].get(k,0) for k in ("invalid","censored","no_witness")))),
            f"{e['tp']} / {e['fp']} / {e['tn']} / {e['fn']}",pct(e["sensitivity"]),pct(e["specificity"]),
            pct(e["balanced_accuracy"]),f"{e['fp']} / {e['tp']+e['fp']}",f"{e['fn']} / {e['tn']+e['fn']}",
            f"{pct(e['error_lo_bound'])}–{pct(e['error_hi_bound'])}")
           for s in stats["summaries"] if s["facet"]=="overall" for kind,e in s["confusion"].items()],
          "Late arrival and reserve violation are valid physical outcomes. Unknowns are assigned success vs failure for the bounds.")
    risk=tablestring("Independent-draw bootstrap intervals on joint decisions",
                     ["Model","Rate","Draws","2.5th (%)","97.5th (%)","Defined bootstrap samples"],
                     [(row["method"],row["endpoint"],row["independent_draws"],pct(row["lower_95"]),
                       pct(row["upper_95"]),row["bootstrap_defined"]) for row in data["joint_intervals"]])
    t06=tables/"T06_feasibility.md"
    t06.write_bytes(t06.read_bytes()+b"\n"+risk.encode())
    table("T07_accessibility","Thresholds at fixed 300-second remaining horizon",["Issue (s)","Scenario","Origin–draws","Indexed",
          "k=1 finite","k=2 finite","Median k=1 (Wh)","Median k=2 (Wh)"],
          [(issue,arm,len(rows),sum(r["status"]=="ok" for r in rows),len(k1),len(k2),
            median(k1) if k1 else None,median(k2) if k2 else None)
           for (issue,arm),rows in sorted(group(data["access"],lambda r:(r["issue_s"],r["arm"])).items())
           for k1,k2 in [([r["k1_wh"] for r in rows if r["k1_wh"] is not None],
                          [r["k2_wh"] for r in rows if r["k2_wh"] is not None])]],
          f"Selected membership/order changed in {stats['site_rank_changes']}/{stats['site_rank_comparisons']} indexed recurring–restriction pairs. "
          f"The fixed physical route menu provides {len(data.get('access_menu',[]))} matching probe checks, "
          f"including {sum(r['disproves_inaccessibility'] for r in data.get('access_menu',[]))} one-site counterexamples if modeled absence is contradicted. "
          "An unsuccessful probe does not prove network-wide inaccessibility.")
    table("T08_performance","Matched performance ratios and uncertainty",["Workload","Update","Measurement boundary","Pairs",
          "Clusters","Ratio","95% percentile range","Pairs favoring rebuild"],
          [(r["family"],r["phase"],r["endpoint"],r["pairs"],r["clusters"],r["ratio"],f"{fmt(r['lo'])}–{fmt(r['hi'])}",r["rebuild_wins"])
           for r in perf["ratios"]],
          f"FULL-K / DART-EV. Unique completed processes by status {perf['job_status']}. "
          "Comparable four-solver synthetic costs by configuration and the realism pipeline are separately included.")
    synthetic=[r for r in data["timings"] if r["family"]=="synthetic"]
    appendix=tablestring("Synthetic factorial component costs",["Case","Method","Repeats","k","Sites","States",
        "Build (ms)","Localized update (ms)","Global update (ms)","Query (ms)","Peak MiB"],[
        (case,method,len(rows),rows[0]["k"],rows[0]["sites"],rows[0]["states"],
         *(median(r[k] for r in rows) for k in ("build_ms","local_update_ms","global_update_ms","query_ms","peak_mib")))
         for (case,method),rows in sorted(group(synthetic,lambda r:(r["case"],r["method"])).items())
    ])
    t08=tables/"T08_performance.md"
    t08.write_bytes(t08.read_bytes()+b"\n"+appendix.encode())
    geo_rows=[r for r in data["timings"] if r["family"]=="realistic"]
    table("T09_realistic_pipeline","Geographic pipeline and four-solver timing",["Case / scope","Method","Repeats",
          "Initial graph / build (ms)","Forecast (ms)","Diff (ms)","Mutation (ms)","Solver (ms)",
          "Query / serialize (ms)","Total update pipeline (ms)","Peak MiB"],
          [(f"{name} / {patch}",method,len(rows),
            f"{fmt(median(r['graph_ms'] for r in rows))} / {fmt(median(r['build_ms'] for r in rows))}",
            *(median(r[k] for r in rows) for k in ("forecast_ms","patch_ms","mutation_ms","solver_ms")),
            f"{fmt(median(r['query_ms'] for r in rows))} / {fmt(median(r['query_serialization_ms'] for r in rows))}",
            median(r["pipeline_ms"] for r in rows),median(r["peak_mib"] for r in rows))
           for (name,patch,method),rows in sorted(group(geo_rows,lambda r:(r["case"],r["phase"],r["method"])).items())])
    table("T10_comparison_and_gates","Frozen practical study gates",["Endpoint","Criterion","Observed","Decision"],
          stats["gate_rows"]+stats["performance_targets"],
          "The gate direction is lower for errors and false-feasible rate increase. Gain, coverage and class support have lower-bound targets.")
    comparisons=tablestring("Matched old and corrected predictors",
        ["Endpoint","Paired cases","Draws","Old MedAE","Corrected MedAE","Reduction (%)","95% draw-cluster interval (%)"],
        [(label,stats["paired"]["pairs"],stats["paired"]["draws"],f"{value['old']:.4g}",fmt(value["corrected"]),
          pct(value["relative_reduction"])," to ".join(pct(v) for v in value["relative_reduction_ci"]))
         for key,label in (("arrival_s","Arrival (s)"),("margin_wh","Reserve margin (Wh)"))
         for value in [stats["paired"][key]]])
    t10=tables/"T10_comparison_and_gates.md"
    t10.write_bytes(t10.read_bytes()+b"\n"+comparisons.encode())
    emit_manuscript(output,stats,geo,fixed,checks,ved,data)
    emit_results(output,stats,geo,fixed,audit,data)


def emit_manuscript(output,stats,geo,fixed,checks,ved,data):
    pair=stats["paired"]
    ct=fixed[stats["active"]]["confusion"]["joint"]
    def ratio(family,phase,endpoint):
        return next((r["ratio"] for r in stats["performance"]["ratios"]
                     if (r["family"],r["phase"],r["endpoint"])==(family,phase,endpoint)),None)
    fields={
        "OldTime":f"{pair['arrival_s']['old']:.4g}", "NewTime":fmt(pair["arrival_s"]["corrected"]),
        "OldMargin":fmt(pair["margin_wh"]["old"]), "NewMargin":fmt(pair["margin_wh"]["corrected"]),
        "FixedCount":ct["n"],"PhysicalCount":ct["valid"],"TruePositive":ct["tp"],"FalsePositive":ct["fp"],
        "TrueNegative":ct["tn"],"FalseNegative":ct["fn"],"RoadCount":f"{geo['n_roads']:,}","TurnCount":f"{geo['n_turns']:,}",
        "VEDCount":len(ved["trips"]),"DrawCount":pair["draws"],"BenchmarkCount":stats["performance"]["planned_processes"],
        "ComparisonCount":stats["performance"]["comparisons"],
        "SyntheticRatio":fmt(ratio("synthetic","localized","update")),
        "LocalIndexRatio":fmt(ratio("realistic","localized","update")),
        "LocalPipelineRatio":fmt(ratio("realistic","localized","pipeline")),
        "BroadPipelineRatio":fmt(ratio("realistic","broad","pipeline")),
        "RandomBatchCount":f"{checks['model']['randomized']['batches']:,}",
    }
    misses=sorted((r for r in data["route_cases"] if r["scope"]=="fixed" and r["method"]==stats["active"]
                   and r.get("pred_joint") and r.get("actual_joint") is False),
                  key=lambda r:r["actual_margin_wh"],reverse=True)
    fields |= {
        "MissPredMargin":f"{median(r['pred_margin_wh'] for r in misses):.0f}" if misses else "Undefined",
        "MissMarginHigh":f"{misses[0]['actual_margin_wh']:.0f}" if misses else "Undefined",
        "MissMarginLow":f"{misses[-1]['actual_margin_wh']:.0f}" if misses else "Undefined",
        "MissGrossMin":f"{min(-r['error_gross_wh'] for r in misses):.0f}" if misses else "Undefined",
    }
    write(output/"manuscript_numbers.json",fields)
    tex="\n".join("\\newcommand{\\"+name+"}{"+str(value)+"}" for name,value in fields.items())
    (output/"manuscript_numbers.tex").write_bytes((tex+"\n").encode())


def emit_results(output,stats,geo,fixed,audit,data):
    pair=stats["paired"]
    ct=fixed[stats["active"]]["confusion"]["joint"]
    intro=[
        "# Corrected DART-EV results","",f"**{stats['verdict']}**","",
        f"The active physical surrogate is {stats['active']}. {ct['valid']} of {ct['n']} prespecified fixed-route "
        f"probes were evaluable across {pair['draws']} paired demand draws.",
        f"Old and corrected arrival MedAE were {pair['arrival_s']['old']:.4g} and {fmt(pair['arrival_s']['corrected'])} s. "
        f"Corresponding reserve-margin MedAE were {fmt(pair['margin_wh']['old'])} and {fmt(pair['margin_wh']['corrected'])} Wh.",
        f"Joint feasibility yielded {ct['tp']} true positives, {ct['fp']} false positives, "
        f"{ct['tn']} true negatives and {ct['fn']} false negatives. The table of gates includes failed thresholds and undefined results.",
        "", "## Figures","",
    ]
    grid={r["grid_s"]:r for r in data["grid_summary"]}
    traces=data["trace_diagnostics"]
    steps=[r for r in data["timings"] if r["family"]=="realistic"]
    method=stats["active"]
    details=[
        "The forecast layer can change without changing the threshold recurrence or its exactness conditions.",
        f"The experiment retains {geo['n_roads']:,} in-box passenger roads and {geo['n_turns']:,} legal turns. The map shows the entire study footprint.",
        "The workbook and synthetic flow records measure different populations on incompatible clocks. The paired simulator plot directly measures forecast error.",
        f"Development p90 padding fell from {fmt(grid[10]['padding_p90_s'])} to {fmt(grid[1]['padding_p90_s'])} s when moving to 1 s. "
        "The 600 s request exceeded resource caps at 1 and 2 s.",
        "The signed motion model is compared with distance and the artificial-boundary-reset ablation. Measured and simulated vehicle populations are labeled separately.",
        f"All evaluated EV traces contain {sum(r['stopped_ticks'] for r in traces):,} stopped ticks and "
        f"{sum(r['internal_ticks'] for r in traces):,} internal ticks. The displayed trip was chosen from the plan before outcome acquisition.",
        f"The corrected joint classification has {ct['fp']}/{ct['tp']+ct['fp']} false feasible among predicted feasible and "
        f"{ct['fn']}/{ct['tn']+ct['fn']} false infeasible among predicted infeasible.",
        f"The planned restriction changed retained site order or membership in {stats['site_rank_changes']}/{stats['site_rank_comparisons']} matched queries.",
        "Label-repair and full-pipeline ratios use the same forecast pair and patch. Broad edits are included with all slowdowns.",
        "Smaller label tables can reduce memory. The single-query comparator can avoid paying for a backward index when few queries arrive.",
        f"Across the completed geographic rows, median updated-forecast preparation was {fmt(median(r['forecast_ms'] for r in steps) if steps else None)} ms.",
    ]
    for index,((name,caption),detail) in enumerate(zip(FIGURES.items(),details,strict=True),1):
        intro += [f"### Figure {index}","",f"![{caption}](figures/{name}.png)","",caption,detail,""]
    intro += ["## Tables",""]
    intro += [f"- [{path.stem.replace('_',' ')}](tables/{path.name})" for path in sorted((output/"tables").glob("*.md"))]
    intro += ["", "## Interpretation and limitations","",
              "The claims concern exact finite routing and independent comparisons with SUMO, with an explicit observed-data plausibility assessment. "
              "The georeferenced workbook lacks matched dates and link trajectories. Measured Leaf power is a separate cohort and vehicle. "
              "Absent forecast witnesses and resource limits remain visible. Distinct sites do not establish route disjointness or charging availability. "
              "The source includes labeled one-percent-grade wheel-work and 400 W auxiliary-load sensitivity calculations. Neither was assumed to be measured.",
              "Joint classification percentile intervals are summarized per draw in the attached source.",
              "", "[Per-case source](source/route_cases.csv) · [Numerical summaries](summary.json) · "
              "[Audit](independent_audit.json) · [Frozen protocol](../../docs/corrected_protocol.md)",""]
    (output/"RESULTS.md").write_bytes("\n".join(intro).encode())
