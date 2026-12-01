"""Independent result verification from sealed requests, logs and raw signed ticks."""

from collections import Counter, defaultdict
from datetime import datetime
import gzip
import json
from pathlib import Path
from statistics import median

from dart_ev.incremental.independent_audit import _prefix, _trip_singles, verify_trace
from dart_ev.incremental.schema import digest, read, write
from .statistics import paired_ratio
from .study import load_lock


def need(condition, message):
    if not condition:
        raise ValueError(message)


def performance(timings, protocol):
    grouped = defaultdict(dict)
    for row in timings["rows"]:
        case = row["case"]["id"] if row["family"] == "synthetic" else row["id"]
        scope = "all" if row["family"] == "synthetic" else row["scope"]
        key = row["family"], case, scope, row["repeat"]
        need(row["method"] not in grouped[key], "duplicate performance job")
        grouped[key][row["method"]] = row
    ratios = defaultdict(list)
    comparisons = real_witness = forward = 0
    for (family, case, scope, repeat), methods in grouped.items():
        successes = {m:p for m,p in methods.items() if p["status"] == "ok"}
        if len(successes) < 2:
            continue
        if family == "synthetic":
            data = {m:{r["phase"]:r for r in p["metrics"]["rows"]} for m,p in successes.items()}
            seed = next(iter(successes.values()))["case"]["seed"]
            reference = next(iter(data.values()))
            for other in list(data.values())[1:]:
                need(reference.keys() == other.keys(), "missing benchmark phase")
                for phase, row in other.items():
                    need(reference[phase]["thresholds_sha256"] == row["thresholds_sha256"],
                         "synthetic threshold mismatch")
                    comparisons += 1
            if {"DART-EV","FULL-K"} <= data.keys():
                for phase, (fast,full) in ((phase,(row,data["FULL-K"][phase])) for phase,row in data["DART-EV"].items()):
                    need(fast["retained_witness_sha256"] == full["retained_witness_sha256"], "synthetic witness mismatch")
                    ratios[(family,phase,"update")].append((seed,(full["diff_ns"]+full["update_ns"])/
                                                          (fast["diff_ns"]+fast["update_ns"])))
        else:
            common = next(iter(successes.values()))["metrics"]
            for item in list(successes.values())[1:]:
                need(common["before"] == item["metrics"]["before"] and common["after"] == item["metrics"]["after"],
                     "realistic threshold mismatch")
                comparisons += 1
            if {"DART-EV","FULL-K"} <= successes.keys():
                a,b = successes["DART-EV"],successes["FULL-K"]
                need(a["sha256"] == b["sha256"], "different forecast inputs")
                fast, full = a["metrics"], b["metrics"]
                need(fast["witness"] == full["witness"], "realistic witness mismatch")
                real_witness += 1
                forward += fast["on_demand"] is not None
                t1 = fast["patch_ms"]+fast["update_ms"]
                t2 = full["patch_ms"]+full["update_ms"]
                full_cost = b["forecast_update_ms"]+full["query_ms"]+full["query_serialization_ms"]
                repair_cost = a["forecast_update_ms"]+fast["query_ms"]+fast["query_serialization_ms"]
                ratios[(family,scope,"update")].append((case,t2/t1))
                ratios[(family,scope,"pipeline")].append((case,(t2+full_cost)/(t1+repair_cost)))
    results = []
    settings = protocol["acceptance"]
    for (family,scope,endpoint), values in sorted(ratios.items()):
        results.append({"family":family,"phase":scope,"endpoint":endpoint,
                        "rebuild_wins":sum(x < 1 for _,x in values),
                        **paired_ratio(values,settings["bootstrap_seed"],settings["bootstrap_reps"])})
    return {"planned_processes":timings["planned"],"job_status":dict(Counter(r["status"] for r in timings["rows"])),
            "input_status":dict(Counter(r["status"] for r in timings["inputs"])),
            "comparisons":comparisons,"full_realistic_witness_checks":real_witness,
            "on_demand_same_threshold_checks":forward,"ratios":results}


def physics(root, *, raw=False):
    output = root / "results/corrected"
    campaign = read(output / "forecast_seal.json")
    seal = campaign["evidence"]
    result = read(output / "outcomes.json")
    need(campaign["sha256"] == digest(seal) == result["forecast_sha256"], "forecast/outcome seal mismatch")
    with gzip.open(output / "traces.json.gz", "rt", encoding="utf-8") as source:
        trace_rows = {row["id"]: row for row in json.load(source)}
    controls = {}
    probabilities = defaultdict(list)
    tested = 0
    traces_checked = 0
    plan_hash = digest(seal["plans"])
    prediction = defaultdict(list)
    for projected in seal["predictions"]:
        prediction[projected["case"]].append(projected)
    for case in result["results"]:
        ident = case["id"]
        need(trace_rows[ident]["status"] == case["status"], "trace package coverage differs")
        if case["status"] != "valid":
            continue
        tested += 1
        observed = case["physical"]
        ticks = trace_rows[ident]["ticks"]
        initial = 26800*case["initial_soc"]
        terminal = observed["terminal_capacity_wh"]
        physical_min = min(initial, terminal, *(tick[6] for tick in ticks))
        elapsed = observed["arrival_s"]-case["issue_s"]
        need(abs(physical_min-observed["minimum_wh"]) <= .002, "physical minimum mismatch")
        actual = elapsed <= case["budget_s"] and physical_min >= 1340
        if raw:
            base = output / "raw/test"
            probe = base / "probe" / ident
            plan = read(probe / "manifest.json")
            need(plan["spec"]["specification_sha256"] == plan_hash, "simulator case did not bind the frozen plan")
            need(datetime.fromisoformat(plan["started_utc"]) >= datetime.fromisoformat(campaign["sealed_utc"]),
                 "probe started before forecasts were sealed")
            direction = case["draw"]+"-"+case["arm"]
            anchor = base / "control" / direction
            background = read(anchor / "manifest.json")
            state_key = direction,case["issue_s"]
            base_prefix = controls.get(state_key)
            if base_prefix is None:
                base_prefix = _prefix(anchor,background,case["issue_s"])[0]
                controls[state_key] = base_prefix
            phys, event = _prefix(probe, plan, case["issue_s"])
            need(phys == base_prefix, "independently parsed physical prefix mismatch")
            identity = "dart-ev-validation-probe"
            need(not any(name == identity for k in ("teleport_start","teleport_end") for _,name in event[k]),
                 "unexpected probe teleport")
            seen, final, route, depart = _trip_singles(probe, plan, {
                "destination_pos_m":case["route"]["arrival_pos_m"], "path_edges":case["route"]["edges"],
            })
            independent = verify_trace(seen,final,26800,initial)
            need(abs(physical_min-independent) <= .002 and observed["arrival_s"] == final[0] and
                 observed["depart_s"] == depart,"independent terminal accounting disagrees")
            traces_checked += 1
        if case["scope"] != "fixed":
            continue
        for method in prediction[ident]:
            key = method["method"]
            pred_joint = method["elapsed_s"] <= case["budget_s"] and method["min_wh"] >= 1340
            probabilities[key].append((method["elapsed_s"]-elapsed,method["min_wh"]-physical_min,pred_joint,actual))
    return {
        "planned":len(result["results"]), "valid_all":tested,"raw_reparsed_runs":traces_checked,
        "models":{key:{"cases":len(rows),"arrival_medae_s":median(abs(a) for a,_,_,_ in rows),
                       "margin_medae_wh":median(abs(b) for _,b,_,_ in rows),
                       "false_feasible":sum(p and not a for _,_,p,a in rows),
                       "false_infeasible":sum(not p and a for _,_,p,a in rows)} for key,rows in probabilities.items()},
    }


def run(root, include_raw=False):
    root = Path(root).resolve()
    protocol,lock = load_lock(root)
    output = root / "results/corrected"
    timing = read(output / "timings.json")
    need(timing["protocol_sha256"] == digest(lock), "timings do not bind the frozen protocol")
    report = {"performance":performance(timing,protocol),"physics":physics(root,raw=include_raw)}
    write(output / "independent_audit.json",report)
    return report
