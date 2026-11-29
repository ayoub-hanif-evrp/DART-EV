#!/usr/bin/env python3
"""Rebuild all decision tables and review contrasts from original route-level evidence."""

from __future__ import annotations

import itertools
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t
from stage5_1_p5_archive import require, save
from stage5_1_p5_forecasts import METHODS
from stage5_1_p5_raw import bind_file, keyed, load
from stage5_1_verify_raw import canonical_hash, lanes

ARMS = ("R", "U")
DEADLINES = (300, 600, 900, 1200, 1800)
LEVELS = (0.08, 0.10, 0.15, 0.30)


def inference(series, bootstrap=False):
    values = list(series.values())
    n = len(values)
    average, sd = mean(values), stdev(values)
    half = float(t.isf(0.025, n-1))*sd/math.sqrt(n)
    answer = {"draws_s": series, "n": n, "df": n-1, "mean_s": average, "sd_s": sd,
              "t95_s": [average-half, average+half], "positive": sum(v > 0 for v in values),
              "zero": sum(v == 0 for v in values), "negative": sum(v < 0 for v in values)}
    if bootstrap:
        rng = random.Random(524001)
        estimates = []
        for _ in range(10_000):
            weights = Counter(int(rng.random()*n) for _ in range(n))
            estimates.append(math.fsum(values[i]*times for i, times in weights.items())/n)
        estimates.sort()
        answer["bootstrap95_s"] = [estimates[249], estimates[9749]]
        answer["bootstrap_seed"] = 524001
        answer["bootstrap_repetitions"] = 10_000
        answer["draws_per_resample"] = n
    return answer


class Comparison:
    def __init__(self):
        self.failures = []
        self.counts = Counter()
        self.maximum = defaultdict(float)

    def check(self, scope, key, original, rebuilt):
        self.counts[scope] += 1
        if type(original) in (int, float) and type(rebuilt) in (int, float):
            delta = abs(original-rebuilt)
            self.maximum[scope] = max(self.maximum[scope], delta)
            same = delta <= 1e-9
        else:
            same = original == rebuilt
        if not same:
            self.failures.append({"severity": "material", "scope": scope, "key": key, "original": original, "reconstructed": rebuilt})


def verify_geometry(root, plan, comparison):
    geometry = load(root/plan["geometry_source"])
    connector = {(x["from"], x["to"]): x for x in geometry["legal_connector_witnesses"]}
    network = lanes(root/plan["network_repository_path"])
    result = {}
    vehicle = plan["vehicle"]
    rate = vehicle["alpha_kwh_per_km"]/(1000*vehicle["usable_capacity_kwh"])
    for route in plan["routes"]:
        key, edges = route["key"], route["edges"]
        steps = [connector[prior, current] for prior, current in itertools.pairwise(edges)]
        external = math.fsum(plan["edge_geometry"][e]["length_m"] for e in edges)
        internal = 0.0
        for row in steps:
            metres = sum(network[l][0] for l in row["lane_ids"])
            seconds = sum(network[l][0]/network[l][1] for l in row["lane_ids"])
            comparison.check("connector_length_m", key, row["internal_distance_m"], float(metres))
            comparison.check("connector_time_s", key, row["free_flow_s"], float(seconds))
            internal += float(metres)
        comparison.check("route_geometry", key, route["external_distance_m"], external)
        comparison.check("route_geometry", key, route["included_internal_distance_m"], internal)
        comparison.check("route_geometry", key, route["common_internal_allowance_s"], math.fsum(s["free_flow_s"] for s in steps))
        comparison.check("path_hash", key, route["path_hash"], canonical_hash(edges))
        thresholds = {"external": vehicle["reserve_soc"]+external*rate, "connector": vehicle["reserve_soc"]+(external+internal)*rate}
        comparison.check("critical_soc", key, route["external_only_critical_soc"], thresholds["external"])
        comparison.check("critical_soc", key, route["primary_critical_soc"], thresholds["connector"])
        result[key] = thresholds
    return result


def cases_for_setting(plan, menu, observed, forecasts, thresholds, comparison, name, soc, k, lex, geom, published):
    locked = keyed(plan["routes"], "key")
    result, deadlines, ties = {}, defaultdict(Counter), Counter()
    horizon = plan["config"]["loss_horizon_s"]
    for case in published:
        d, o = (case[key] for key in ("draw", "origin"))
        arms = {}
        for arm in ARMS:
            lookup = {}
            for route in menu[o]:
                key = f"{d}_{arm}_{route}"
                if thresholds[route][geom] <= soc+1e-9:
                    physical = observed[key]
                    issued = forecasts[key]
                    require((issued["draw"], issued["arm"], issued["route"], issued["origin"], issued["site_id"], issued["path_hash"])
                            == (d, arm, route, o, locked[route]["site_id"], locked[route]["path_hash"]), "original forecast identity mismatch")
                    lookup[route] = (physical, issued["sensitivities"].get(name, issued["prediction_s"]))
            sites = defaultdict(list)
            for route in lookup:
                sites[locked[route]["site_id"]].append(route)
            stored = case["arms"][arm]
            if len(sites) < k:
                comparison.check("structural_infeasibility", f"{name}/{d}/{o}/{arm}", stored, None)
                continue
            require(all(x[0]["status"] == "valid" for x in lookup.values()), "observed unknown losses need separate bounds review")
            loss = {key: min(horizon, x[0]["request_to_arrival_s"]) for key,x in lookup.items()}
            oracle = sorted(min(loss[r] for r in values) for values in sites.values())[k-1]
            candidates = [p for group in itertools.combinations(sorted(sites), k) for p in itertools.product(*(sites[site] for site in group))]
            ref = f"{name}/{d}/{o}/{arm}"
            comparison.check("oracle", ref, stored["oracle_s"], [oracle,oracle])
            comparison.check("oracle_coverage", ref, stored["complete_oracle"], True)
            comparison.check("feasible_route_count", ref, stored["route_count"], len(lookup))
            comparison.check("candidate_sets", ref, stored["choice_count"], len(candidates))
            policies = {}
            for m in METHODS:
                def criterion(pair, lookup=lookup, m=m):
                    scores = [lookup[r][1][m] for r in pair]
                    return max(scores), min(scores), tuple((locked[r]["site_id"],locked[r]["path_hash"]) for r in pair)

                best = min(candidates, key=lambda p: (criterion(p)[0],criterion(p)[1] if lex else 0,criterion(p)[2]))
                upper, lower, _ = criterion(best)
                equal_best = [p for p in candidates if criterion(p)[0] == upper]
                best_min = min(criterion(p)[1] for p in equal_best)
                selected_loss = max(loss[r] for r in best)
                regret = selected_loss-oracle
                require(regret >= 0, "negative reconstructed regret")
                status = stored["methods"][m]
                comparison.check("route_selection", ref+"/"+m, status["routes"], sorted(best))
                comparison.check("execution_selection", ref+"/"+m, status["selected"], sorted(lookup[r][0]["execution_id"] for r in best))
                comparison.check("site_selection", ref+"/"+m, status["sites"], sorted(locked[r]["site_id"] for r in best))
                comparison.check("selection_ties", ref+"/"+m, status["minimax_ties"], len(equal_best))
                comparison.check("selected_loss", ref+"/"+m, status["selected_loss_s"], [selected_loss,selected_loss])
                comparison.check("regret", ref+"/"+m, status["regret_s"], regret)
                comparison.check("regret_bounds", ref+"/"+m, status["regret_bounds_s"], [regret,regret])
                ties["tied"] += len(equal_best) > 1
                ties["larger_selected_minimum"] += lower > best_min
                for deadline in DEADLINES:
                    request = max(lookup[r][0]["request_to_arrival_s"] for r in best) <= deadline
                    motion = max(lookup[r][0]["duration_s"] for r in best) <= deadline
                    forecast = upper <= deadline
                    comparison.check("deadline", ref+"/"+m+f"/{deadline}", status["deadline"][str(deadline)],
                                     {"actual_request": request,"actual_in_motion": motion,"prediction_in_motion": forecast})
                    counter = deadlines[f"{arm}:{m}:{deadline}"]
                    counter["feasible"] += 1
                    counter[f"actual_request:{'success' if request else 'failure'}"] += 1
                    counter[f"actual_in_motion:{'success' if motion else 'failure'}"] += 1
                    counter[f"motion_confusion:{int(forecast)}:{int(motion)}"] += 1
                policies[m] = {"regret_s": regret,"loss_s": selected_loss,"routes": sorted(best)}
            arms[arm] = policies
        if len(arms) != 2:
            comparison.check("paired_eligibility", f"{name}/{d}/{o}", case["paired"], None)
            continue
        benefits, components = {}, {}
        for arm, methods in arms.items():
            benefits[arm] = mean(methods[f"H-{m}"]["regret_s"]-methods[f"C-{m}"]["regret_s"] for m in ("A","T"))
        value = benefits["U"]-benefits["R"]
        for m in ("A","T"):
            components[m] = (arms["U"][f"H-{m}"]["regret_s"]-arms["U"][f"C-{m}"]["regret_s"]
                             -arms["R"][f"H-{m}"]["regret_s"]+arms["R"][f"C-{m}"]["regret_s"])
        loss_only = sum(arms[a][m]["loss_s"]*(1 if (a=="U")==m.startswith("H") else -1) for a in ARMS for m in METHODS[:-1])/2
        for field, rebuilt in (("regret_s", value),("selected_loss_s",loss_only),("bounds_s",[value,value])):
            comparison.check("paired_interaction", f"{name}/{d}/{o}/{field}", case["paired"][field], rebuilt)
        comparison.check("oracle_cancellation", f"{name}/{d}/{o}", value, loss_only)
        result[d,o] = {"interaction_s": value,"benefits":benefits,"arms":arms,"by_primitive":components}
    return result, dict(deadlines), dict(ties)


def mean_by_draw(cases, draws, getter, origins=None):
    out = {}
    for draw in draws:
        rows = [getter(row) for (d, o), row in cases.items() if d == draw and (origins is None or o in origins)]
        if rows:
            out[draw] = mean(rows)
    return out


def compare_inference(auditor, what, original, new):
    for field, expected in (("mean_s",new["mean_s"]),("sd_s",new["sd_s"]),("degrees_of_freedom",new["df"]),
                            ("bootstrap_draws_per_resample",new["n"]),("bootstrap_repetitions",10_000)):
        auditor.check("draw_inference", what+"/"+field, original[field], expected)
    for column in ("t95_s", "bootstrap95_s"):
        for n, (a,b) in enumerate(zip(original[column],new[column],strict=True)):
            auditor.check("draw_inference", what+f"/{column}/{n}", a,b)
    for draw, value in new["draws_s"].items():
        auditor.check("draw_arithmetic", what+"/"+draw, original["draw_values_s"][draw], value)


def audit(root):
    folder = root/"results/stage5_1"
    raw, out = folder/"raw/p4-confirmatory-v1", folder/"p5"
    archive = load(out/"full_archive_audit.json")
    require(archive["status"] == "VERIFIED_FULL_P4_ARCHIVE" and load(out/"raw_audit.json")["status"] == "PASS"
            and load(out/"forecast_audit.json")["status"] == "PASS", "numerical audit needs all raw prerequisites")
    index = load(folder/"p4/full_archive_index.json")["members"]
    plan, forecast, original, secondary = (load(bind_file(raw/path, path, index)) for path in ("plan.json","predictions.json","decisions.json","secondary.json"))
    summary = load(bind_file(folder/"p4/statistical_analysis.json", "compact/statistical_analysis.json", index))
    forecasts = keyed(forecast["predictions"], "key")
    observed = {x["run"]: x for x in load(raw/"p5_reconstructed_runs.json") if x["route"]}
    require(set(observed) == set(forecasts) and len(observed) == len(plan["planned_core"]), "raw-clock and issued-forecast keys differ")
    draws = [row["id"] for row in plan["staged_draws"]]
    menu = defaultdict(list)
    groups = defaultdict(set)
    for route in plan["routes"]:
        menu[route["origin"]].append(route["key"])
        groups[route["exposure"]].add(route["origin"])
    compare = Comparison()
    thresholds = verify_geometry(root,plan,compare)
    settings = {"primary":(0.30,2,False,"connector"),"lexicographic":(0.30,2,True,"connector"),"single_site":(0.30,1,False,"connector"),
                "historical_one_draw":(0.30,2,False,"connector"),"common_H_T_fallback":(0.30,2,False,"connector")}
    settings.update({f"soc{int(s*100)}":(s,2,False,"connector") for s in LEVELS[:-1]})
    settings.update({f"external_soc{int(s*100)}":(s,2,False,"external") for s in LEVELS})
    require(set(settings) == set(original) == set(summary), "wrong P4 sensitivity scope")
    panels, endpoints = {}, {}
    for name, (soc,k,lex,geom) in settings.items():
        require({(c["draw"],c["origin"]) for c in original[name]} == set(itertools.product(draws,menu))
                and len(original[name]) == len(draws)*len(menu), "no exact case registry")
        cases, deadlines, ties = cases_for_setting(plan,menu,observed,forecasts,thresholds,compare,name,soc,k,lex,geom,original[name])
        series = mean_by_draw(cases,draws,lambda z:z["interaction_s"])
        inferred = inference(series,True)
        endpoint = [inferred["mean_s"]]*2
        compare.check("complete_coverage",name,summary[name]["complete_oracle_cases"],len(cases))
        compare.check("selected_coverage",name,summary[name]["known_selected_cases"],len(cases))
        compare.check("all_feasible_bounds",name,summary[name]["all_feasible_bounds_s"],endpoint)
        compare.check("aggregate_deadlines",name,secondary["deadline_curves"][name],deadlines)
        compare_inference(compare,name,summary[name]["primary_interval"],inferred)
        compare_inference(compare,name+"/selected",summary[name]["selected_only_interval"],inferred)
        panels[name] = cases
        endpoints[name] = {"inference":inferred,"feasible_paired_cases":len(cases),"planned_paired_cases":len(draws)*len(menu),
                           "feasible_origins":sorted({o for _,o in cases}),"deadlines":deadlines,"ties":ties}
    primary = panels["primary"]
    for component in ("A","T","T_minus_A"):
        infer = inference(mean_by_draw(primary,draws,lambda row, component=component: row["by_primitive"]["T"]-row["by_primitive"]["A"]
                                                 if component=="T_minus_A" else row["by_primitive"][component]),True)
        compare_inference(compare,component,summary["primary"]["primitive_interactions"][component],infer)
        endpoints["primary"].setdefault("primitive_interactions",{})[component] = infer
    by_arm = {a: inference(mean_by_draw(primary,draws,lambda row, a=a:row["benefits"][a])) for a in ARMS}
    by_origin = {o: inference(mean_by_draw(primary,draws,lambda row:row["interaction_s"],{o})) for o in menu}
    by_exposure = {kind: inference(mean_by_draw(primary,draws,lambda row:row["interaction_s"],origins)) for kind,origins in groups.items()}
    two_minus_one = inference({d:endpoints["primary"]["inference"]["draws_s"][d]-endpoints["single_site"]["inference"]["draws_s"][d] for d in draws})
    exposed_minus_comparison = inference({d:by_exposure["exposed"]["draws_s"][d]-by_exposure["unexposed"]["draws_s"][d] for d in draws})
    practical_n = len(draws)*len(menu)
    methods, effects = {}, {}
    for arm in ARMS:
        for method in METHODS:
            regret = mean(row["arms"][arm][method]["regret_s"] for row in primary.values())
            valid = [row for row in observed.values() if row["arm"] == arm]
            cells = defaultdict(list)
            for row in valid:
                p = forecasts[row["run"]]
                cells[row["draw"],p["origin"]].append(p["prediction_s"][method]-row["duration_s"])
            mae = mean(mean(map(abs, values)) for values in cells.values())
            bias = mean(mean(values) for values in cells.values())
            old = secondary["same_route_errors"]["factorial"][f"{arm}:{method}"]["equal_origin_and_draw_metrics"]
            compare.check("accuracy",f"{arm}:{method}/MAE",old["mae_s"],mae)
            compare.check("accuracy",f"{arm}:{method}/bias",old["bias_s"],bias)
            total = sum(x["external_distance_m"] for x in plan["routes"])*len(draws)
            methods[f"{arm}:{method}"] = {"mean_regret_s":regret,"regret_cases":practical_n,"route_mae_s":mae,"bias_s":bias,
                                           "route_outcomes":len(valid),"fallback_length_share":sum(forecasts[row["run"]]["support"][method]["fallback_m"] for row in valid)/total,
                                           "common_support_length_share":sum(forecasts[row["run"]]["all_core_supported_m"] for row in valid)/total}
        for pair, stored in secondary["regret_comparisons"].items():
            side,label = pair.split(":",1)
            if side != arm:
                continue
            method, baseline = label.split("_vs_")
            def diff(row, arm=arm, baseline=baseline, method=method):
                regrets = row["arms"][arm]
                return regrets[baseline]["regret_s"] - regrets[method]["regret_s"]

            observed_effect = inference(mean_by_draw(primary,draws,diff),True)
            compare_inference(compare,pair,stored["effect_s"],observed_effect)
            effects[pair] = {"inference":observed_effect,"cases":len(primary),
                             "by_origin":{o:mean_by_draw(primary,draws,diff,{o}) for o in menu},
                             "without_1499539057":inference(mean_by_draw(primary,draws,diff,set(menu)-{"1499539057"}))}
    approach = {}
    for kind, routes in {"short":("q09","q11"),"long":("q03","q05")}.items():
        records, ages, values = [], [], {}
        for draw in draws:
            paired = []
            for route in routes:
                a,b = (observed[f"{draw}_{arm}_{route}"] for arm in ARMS)
                spans = [[s["duration_s"] for s in row["corridor_segments"]] for row in (a,b)]
                age = [min(s["entry_s"] for s in row["corridor_segments"])-plan["config"]["cutoff_s"] for row in (a,b)]
                change = sum(spans[1])-sum(spans[0])
                paired.append(change)
                ages.extend(age)
                records.append({"draw":draw,"route":route,"entry_age_R_s":age[0],"entry_age_U_s":age[1],"experienced_U_minus_R_s":change,
                                "C_A_forecast_U_minus_R_s":forecasts[b["run"]]["corridor_prediction_s"]["C-A"]-forecasts[a["run"]]["corridor_prediction_s"]["C-A"]})
            values[draw] = mean(paired)
        stats = inference(values,True)
        compare_inference(compare,kind,secondary["corridor_exposure"][kind]["experienced_interaction_s"],stats)
        approach[kind] = {"inference":stats,"paired_routes":len(records),"age_range_s":[min(ages),max(ages)],"records":records,
                          "negative_draws_despite_positive_C_A_forecast":sum(values[d]<0 and all(r["C_A_forecast_U_minus_R_s"]>0 for r in records if r["draw"]==d) for d in draws)}
    contributions = {o: by_origin[o]["mean_s"]/sum(row["mean_s"] for row in by_origin.values()) for o in menu}
    effect = {"settings":endpoints,"freshness_by_arm":by_arm,"per_origin":by_origin,"origin_contribution_fraction":contributions,
              "exposure_origins":{k:sorted(v) for k,v in groups.items()},"by_exposure":by_exposure,
              "post_confirmatory_exploratory":{"two_site_minus_one_site":two_minus_one,"exposed_minus_comparison":exposed_minus_comparison},
              "baselines":methods,"paired_baselines":effects,"approaches":approach,
              "long_to_short_draw_sd_ratio":approach["long"]["inference"]["sd_s"]/approach["short"]["inference"]["sd_s"],
              "unique_origins":len(menu),"independent_draws":len(draws)}
    save(out/"verified_tables.json",effect)
    save(out/"statistical_discrepancies.json",compare.failures)
    save(out/"numerical_audit.json",{"status":"PASS" if not compare.failures else "MATERIAL_REVIEW_REQUIRED",
         "checks":dict(compare.counts),"max_abs_differences":dict(compare.maximum),"tolerance":1e-9,"discrepancies":len(compare.failures)})
    require(not compare.failures,"numerical discrepancies retained for review")
    print("P5 statistics independently reproduced",dict(compare.counts),flush=True)


if __name__ == "__main__":
    audit(Path.cwd())
