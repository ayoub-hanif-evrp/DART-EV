"""Compact corrected-study reporting and byte-exact numerical reproduction."""

from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import random
from statistics import median

from dart_ev.incremental.schema import checksum, digest, read, write
from dart_ev.realism.audit import performance
from dart_ev.realism.statistics import aggregate, join, pair_bootstrap, percentile
from dart_ev.realism.study import load_lock

FIGURES = {
    "F01_algorithm": "Causal movement profiles feed the exact finite graph, whose site thresholds are repaired under a fixed deadline.",
    "F02_network": "All legal passenger roads and internal connectors inside the geographic box are eligible. Triangles identify compatible street-access proxies.",
    "F03_traffic_calibration": "Waze OD estimates and simulated held-out cohorts appear on separate clocks. Only the simulated and forecast paths are directly matched.",
    "F04_grid_sensitivity": "Padding and threshold differences use matched paths with a continuous-clock forecast replay reference. Expansion caps are marked explicitly.",
    "F05_energy_validation": "Gross, recovered and net energy and minimum reserve margins use held-out simulator trips. VED supplies a separate measured vehicle cohort.",
    "F06_vehicle_trace": "The planned representative trip shows per-second motion, signed energy and battery. Forecast battery follows the ordered movement samples.",
    "F07_feasibility": "Physical failures remain in the counts. Selected-route coverage includes unavailable witnesses. Error rates show the exact numerator and denominator by synthetic condition.",
    "F08_charging_access": "Same 300-second remaining deadline at both issue times. The absence of a finite modeled threshold is marked explicitly.",
    "F09_update_latency": "Ratios above one favor repair. Workload clusters, rather than process repeats, define the uncertainty interval.",
    "F10_scalability": "Build time, memory and break-even with an independent forward threshold query include measured setup costs and graph size.",
    "F11_pipeline_latency": "Forecast assembly is shared by repair and rebuild. Component boundaries separate diff, mutation, labels and query serialization.",
}

FIGURE_SOURCES = (
    ("summary.json",),
    ("network_display.json",),
    ("source/waze_hourly.csv","source/route_cases.csv"),
    ("source/grid_summary.csv","source/grid_pairs.csv"),
    ("source/route_cases.csv","source/measured_ev.csv"),
    ("source/traces.csv","source/forecast_trace.csv"),
    ("summary.json","source/route_cases.csv"),
    ("source/access.csv","network_display.json"),
    ("source/ratios.csv",),
    ("source/timings.csv",),
    ("source/timings.csv",),
)


def group(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def fmt(value):
    if value is None:
        return "Undefined"
    return f"{value:.3g}" if isinstance(value, float) else str(value)


def tablestring(title, columns, rows):
    lines = ["# " + title, "", "| " + " | ".join(columns) + " |",
             "| " + " | ".join("---" for _ in columns) + " |"]
    lines.extend("| " + " | ".join(fmt(v) for v in row) + " |" for row in rows)
    return "\n".join(lines) + "\n"


def csv_out(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True, separators=(",", ":")) if isinstance(v, (list, dict))
                             else v for k, v in row.items()})


def grid_summary(dev):
    index = {row["grid_s"]: row for row in dev["indexes"]}
    output = []
    for step, rows in sorted(group(dev["resolution"], lambda r:r["grid_s"]).items()):
        value = index.get(step, {})
        output.append({
            "grid_s":step, "n":len(rows), "padding_median_s":median(r["padding_s"] for r in rows),
            "padding_p90_s":percentile([r["padding_s"] for r in rows], .9),
            "arrival_medae_s":median(abs(r["model_elapsed_s"]-r["actual_elapsed_s"]) for r in rows),
            "threshold_difference_wh":median(abs(r["threshold_minus_continuous_wh"]) for r in rows),
            **{k:value.get(k) for k in ("states","arcs","status","cost_state_ms","graph_ms","index_ms","query_ms","process_peak_mib")},
        })
    return output


def performance_rows(timings):
    output = []
    for r in timings["rows"]:
        if r["status"] != "ok":
            continue
        m = r["metrics"]
        values = {k:r[k] for k in ("family","method","repeat")}
        if r["family"] == "synthetic":
            output.append(values | {"case":r["case"]["id"], "k":m["k"], "sites":m["sites"], "states":m["states"],
                                    "arcs":m["arcs"], "build_ms":m["build_ns"]/1e6,
                                    "peak_mib":m["process_peak_rss_bytes"]/2**20,
                                    "query_ms":median(x["query_ns"] for x in m["rows"])/1e6,
                                    "local_update_ms":next((x["diff_ns"]+x["update_ns"])/1e6
                                                           for x in m["rows"] if x["phase"]=="localized"),
                                    "global_update_ms":next((x["diff_ns"]+x["update_ns"])/1e6
                                                            for x in m["rows"] if x["phase"]=="global")})
            continue
        output.append(values | {"case":r["id"], "phase":r["scope"], "k":r["k"], "step_s":r["step_s"],
                                "forecast_ms":r["forecast_update_ms"], "forecast_initial_ms":r["forecast_initial_ms"],
                                "pipeline_ms":r["forecast_update_ms"]+m["patch_ms"]+m["update_ms"]+
                                m["query_ms"]+m["query_serialization_ms"],
                                "forward_ms":m["on_demand"]["query_ms"] if m["on_demand"] else None,
                                **{k:m[k] for k in ("graph_ms","build_ms","patch_ms","update_ms","mutation_ms","solver_ms",
                                                    "query_ms","query_serialization_ms","peak_mib","states","arcs","labels")}})
    return output


def assess(active, old, paired, settings):
    results = []
    def check(name, val, limit, lower):
        success = val is not None and (val >= limit if lower else val <= limit)
        results.append((name, limit, val, "NOT TESTABLE" if val is None else "PASS" if success else "FAIL"))
    conf = active["confusion"]["joint"]
    old_conf = old["confusion"]["joint"]
    check("Arrival MedAE (s)", active["errors"]["arrival_s"]["medae"], settings["medae_arrival_s"], False)
    check("Reserve margin MedAE (Wh)", active["errors"]["margin_wh"]["medae"], settings["medae_margin_wh"], False)
    for name in ("arrival_s", "margin_wh"):
        check("Paired error reduction " + name, paired[name]["relative_reduction"], settings["relative_reduction"], True)
    check("Fixed-route coverage", conf["coverage"], settings["minimum_fixed_coverage"], True)
    check("Observed positives and negatives, minimum", min(conf["tp"]+conf["fn"],conf["tn"]+conf["fp"]),1,True)
    for key,name,limit,lower in (
        ("false_feasible_given_predicted_feasible","False feasible rate increase",settings["peak_false_feasible_delta"],False),
        ("balanced_accuracy","Balanced accuracy gain",0,True),
    ):
        a,b=conf[key],old_conf[key]
        check(name,None if a is None or b is None else a-b,limit,lower)
    return results


def fixed_access_checks(access, observed):
    """Physical existence counterexamples on the shared horizon and exact SOC."""
    index = {(x["draw"],x["arm"],x["issue_s"],x["origin"]):x for x in access if x["status"]=="ok"}
    result = []
    for row in observed:
        if row["scope"] != "fixed" or row["status"] != "valid":
            continue
        indexed = index.get((row["draw"],row["arm"],row["issue_s"],row["route"]["origin"]))
        if indexed is None:
            continue
        charge = 26800*row["initial_soc"]
        physical = row["physical"]
        experienced = physical["arrival_s"]-row["issue_s"] <= indexed["budget_s"] and physical["minimum_wh"] >= 1340
        value = indexed["k1_wh"]
        absent = value is None or value>charge
        result.append({
            "case":row["id"], "draw":row["draw"], "arm":row["arm"], "issue_s":row["issue_s"],
            "origin":row["route"]["origin"], "site":row["route"]["site"], "elapsed_s":physical["arrival_s"]-row["issue_s"],
            "initial_wh":charge, "minimum_wh":physical["minimum_wh"], "query_horizon_s":indexed["budget_s"],
            "forecast_k1_wh":value, "physically_feasible_on_tested_route":experienced,
            "disproves_inaccessibility":experienced and absent,
        })
    return result


def classification_intervals(cases, settings):
    result=[]
    for (method,scope),rows in group(cases,lambda r:(r["method"],r["scope"])).items():
        if scope!="fixed":
            continue
        draws=list(group(rows,lambda r:r["draw"]).values())
        counts=[]
        for samples in draws:
            pos = [r for r in samples if r["actual_joint"] is not None and r["pred_joint"]]
            neg = [r for r in samples if r["actual_joint"] is not None and not r["pred_joint"]]
            counts.append((sum(not r["actual_joint"] for r in pos),len(pos),
                           sum(r["actual_joint"] for r in neg),len(neg)))
        rng=random.Random(settings["bootstrap_seed"])
        boot=[tuple(map(sum,zip(*rng.choices(counts,k=len(counts))))) for _ in range(settings["bootstrap_reps"])]
        for name,offset in (("false_feasible",0),("false_infeasible",2)):
            ratios=[v[offset]/v[offset+1] for v in boot if v[offset+1]]
            result.append({"method":method,"endpoint":name,"independent_draws":len(draws),
                           "lower_95":percentile(ratios,.025),"upper_95":percentile(ratios,.975),
                           "bootstrap_defined":len(ratios)})
    return result


def trace_diagnostics(trace_rows, geo):
    rows=[]
    for trip in trace_rows:
        if trip["status"]!="valid":
            continue
        raw=trip["physical"]
        # A trace requirement holds this realized trajectory fixed.
        counter=raw["tripinfo_delta_wh"]
        delta=counter["gross_terminal_increment"]-counter["regen_terminal_increment"]
        demand=[frame[5] for frame in trip["ticks"]]+[delta]
        need=1340.
        for item in reversed(demand):
            need=max(1340.,need+item)
            if need>26800:
                need=None
                break
        event=geo["corridors"].get(trip["arm"])
        restricted=0 if event is None else sum(frame[1] in event["lanes"] and event["on"]<=frame[0]<event["off"]
                                               for frame in trip["ticks"])
        rows.append({"case":trip["id"],"arm":trip["arm"],"condition":trip["condition"],
                     "trace_threshold_wh":need,"initial_wh":26800*trip["initial_soc"],
                     "actual_minimum_wh":raw["minimum_wh"],"maximum_mps":max(frame[3] for frame in trip["ticks"]),
                     "internal_ticks":trip["summary"]["internal_seconds"],"stopped_ticks":trip["summary"]["stopped_seconds"],
                     "insertion_delay_s":raw["wait_s"],"restricted_lane_ticks":restricted,
                     "depleted_count":raw["tripinfo_depleted"]})
    return rows


def deliver(root, output=None):
    from dart_ev.realism_plots import render
    from dart_ev.realism_outputs import write_outputs

    root = Path(root).resolve()
    source = root/"results/corrected"
    dest = Path(output) if output else source
    protocol,lock = load_lock(root)
    forecast = read(source/"forecast_seal.json")
    obs = read(source/"outcomes.json")
    seal = forecast["evidence"]
    timing = read(source/"timings.json")
    if forecast["sha256"] != digest(seal) or forecast["sha256"] != obs["forecast_sha256"] or digest(lock) != timing["protocol_sha256"]:
        raise ValueError("source seals disagree")
    graph = read(source/"network_display.json")
    dev = read(source/"development.json")
    audit = read(source/"independent_audit.json")
    measured = read(source/"observed_traffic.json")
    ved = read(source/"external_energy.json")
    verification = read(source/"verification.json")
    cases = join(seal,obs["results"],26800,1340)
    summaries = aggregate(cases)
    fixed = {r["method"]:r for r in summaries if r["scope"]=="fixed" and r["facet"]=="overall"}
    active = protocol["active_method"]
    for key,row in fixed.items():
        other = audit["physics"]["models"][key]
        if (row["errors"]["arrival_s"]["medae"],row["errors"]["margin_wh"]["medae"], row["confusion"]["joint"]["fp"],
            row["confusion"]["joint"]["fn"]) != (other["arrival_medae_s"],other["margin_medae_wh"],
                                                 other["false_feasible"],other["false_infeasible"]):
            raise ValueError("independent companion audit differs")
    paired = pair_bootstrap(cases,active,protocol["acceptance"]["bootstrap_seed"],protocol["acceptance"]["bootstrap_reps"])
    gates = assess(fixed[active],fixed["old"],paired,protocol["acceptance"])
    perf = performance(timing,protocol)
    if perf != audit["performance"]:
        raise ValueError("benchmark aggregation differs from the independent audit")
    stats = {"active":active,"paired":paired,"gate_rows":gates,"summaries":summaries,"performance":perf,
             "verdict":"SUPPORTED_METHOD_AND_SIMULATION_APPLICATION" if all(r[-1]=="PASS" for r in gates)
             else "SUPPORTED_METHOD_LIMITED_APPLICATION"}
    stats["performance_targets"] = [
        (f"{r['family']} localized {r['endpoint']} ratio", "≥1.5 and lower interval >1", r["ratio"],
         "NOT TESTABLE" if r["ratio"] is None else "PASS" if r["ratio"]>=1.5 and r["lo"]>1 else "FAIL")
        for r in perf["ratios"] if r["phase"]=="localized"
    ]
    precision = [row["quantization_bound_wh"] for row in seal["predictions"] if row["method"]==active]
    stats["numerical_wh_rounding_bound"] = {"median":median(precision), "max":max(precision)}
    access = []
    for slab in seal["accessibility"]:
        tags = {key:slab[key] for key in ("draw","issue_s","arm","grid_s","budget_s","status")}
        queries = {row["origin"]:row for row in slab["queries"]}
        for origin in graph["origins"]:
            entry = queries.get(origin,{})
            needs = entry.get("threshold_wh",[])
            access.append(tags | {"origin":origin,"k1_wh":needs[0] if needs else None,
                                  "k2_wh":needs[1] if len(needs)>1 else None,"sites":entry.get("sites",[])})
    site_pairs = group(access,lambda r:(r["draw"],r["issue_s"],r["origin"]))
    comparable = [r for r in site_pairs.values() if len(r)==2 and all(x["status"]=="ok" for x in r)]
    stats["site_rank_comparisons"] = len(comparable)
    stats["site_rank_changes"] = sum(a["sites"]!=b["sites"] for a,b in comparable)
    with gzip.open(source/"traces.json.gz","rt",encoding="utf-8") as file:
        trace_rows = json.load(file)
        trace = next(row for row in trace_rows if row["id"]==protocol["trace_case"])
    fields = ("time_s","lane","metres","speed_mps","accel_mps2","signed_wh","battery_wh")
    datasets = {
        "route_cases":cases, "access":access, "grid_summary":grid_summary(dev), "grid_pairs":dev["resolution"],
        "timings":performance_rows(timing),"ratios":perf["ratios"],"waze_hourly":measured["zone_hour_speed_rows"],
        "measured_ev":ved["trips"],"traces":[dict(zip(fields,row)) for row in trace.get("ticks",[])],
        "forecast_trace":[dict(zip(("edge","child","clock_s","external_s","connector_s","request_wait_s","padding_s",
                                    "signed_deci_wh","support"),row)) for row in seal["detail"]],
        "flows":[{"draw_arm":key,**data} for key,data in sorted(obs["control_flow"].items())],
        "joint_intervals":classification_intervals(cases,protocol["acceptance"]),
        "access_menu":fixed_access_checks(access,obs["results"]),
        "trace_diagnostics":trace_diagnostics(trace_rows,graph),
        "illustrative_energy_sensitivity": [
            {"case":row["case"],"grade_plus_one_pct_wheel_wh":1015*9.80665*.01*row["metres"]/3600,
             "aux_plus_400_w_wh":400*(row["pred_arrival_s"]-row["padding_s"])/3600}
            for row in cases if row["scope"]=="fixed" and row["method"]==active
        ],
    }
    write(dest/"summary.json",stats)
    for name,rows in datasets.items():
        csv_out(dest/"source"/(name+".csv"),rows)
    render(dest,stats,graph,datasets,trace)
    from PIL import Image

    figure_metadata = {}
    for (stem,caption),inputs in zip(FIGURES.items(),FIGURE_SOURCES,strict=True):
        with Image.open(dest/"figures"/(stem+".png")) as image:
            size = list(image.size)
            dpi = round(image.info["dpi"][0])
        figure_metadata[stem] = {"caption":caption,"source":list(inputs),"resolution_px":size,"dpi":dpi}
    write(dest/"figure_metadata.json",figure_metadata)
    write_outputs(dest,stats,graph,datasets,fixed,audit,verification,measured,ved,dev)
    return stats


def reproduce(root):
    root=Path(root).resolve()
    source=root/"results/corrected"
    for name,member in read(source/"manifest.json")["files"].items():
        path=root/name
        if path.stat().st_size!=member["bytes"] or checksum(path)!=member["sha256"]:
            raise ValueError(f"release artifact checksum mismatch for {name}")
    dest=source/"reproduced"
    summary=deliver(root,dest)
    files=[*dest.glob("*.json"),*dest.glob("*.md"),*dest.glob("*.tex"),*(dest/"source").glob("*.csv"),
           *(dest/"tables").glob("*.md")]
    for path in files:
        if checksum(path)!=checksum(source/path.relative_to(dest)):
            raise ValueError(f"numerical reproduction differs for {path.name}")
    images=list((dest/"figures").glob("*.png"))
    vectors=list((dest/"figures").glob("*.pdf"))
    if len(images)!=11 or len(vectors)!=11:
        raise ValueError("eleven PNG/vector pairs must regenerate")
    return {"verdict":summary["verdict"],"byte_exact":len(files),"regenerated_figures":len(images),
            "regenerated_vectors":len(vectors)}
