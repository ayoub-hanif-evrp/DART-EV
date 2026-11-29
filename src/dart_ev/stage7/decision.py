"""Common energy-safe access loss, selection, and independent-draw summaries."""

from __future__ import annotations

from collections import defaultdict
from math import sqrt
from random import Random
from statistics import mean, median, stdev

import numpy as np
from scipy.stats import t

from dart_ev.stage7.common import require

POLICIES = {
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
CREDIBLE = ("HT-distance", "CT-distance", "historical-risk", "fixed-risk", "history-empirical")


def energy_budget(ev, soc):
    return ev["capacity_wh"]*(soc-ev["reserve_soc"])


def access_bounds(observation, budget, horizon):
    status = observation["status"]
    if status == "censored":
        return horizon, horizon
    if status != "valid":
        return 0., horizon
    outcome = observation["physical"]
    loss = min(horizon, outcome["request_to_arrival_s"]) if outcome["peak_wh"] <= budget else horizon
    return loss, loss


def metrics_from_choice(chosen, label, budget, horizon):
    if chosen is None:
        return {"bounds": [horizon, horizon], "status": "abstained", "safe_arrival": False,
                "reserve_violation": False, "safe_time_s": None}
    category = label["status"]
    if category == "valid":
        physical = label["physical"]
        breach = physical["peak_wh"] > budget
        safe = not breach and physical["request_to_arrival_s"] <= horizon
        observed = {"safe_arrival": safe, "reserve_violation": breach,
                    "safe_time_s": physical["request_to_arrival_s"] if safe else None}
    elif category == "censored":
        observed = {"safe_arrival": False, "reserve_violation": None, "safe_time_s": None}
    else:
        observed = {"safe_arrival": None, "reserve_violation": None, "safe_time_s": None}
    return observed | {"bounds": list(access_bounds(label, budget, horizon)), "status": category}


def scores(policy, forecast, fitted, budget, horizon, threshold):
    traffic, energy, strategy = POLICIES[policy]
    predicted_t = forecast["times"][traffic]
    predicted_e = forecast["energy_wh"][energy]
    if strategy == "point":
        return predicted_t, float(predicted_e>budget), predicted_e <= budget
    key = traffic + "/" + energy
    if strategy == "empirical" and forecast["route"] in fitted["historical_route"]:
        scenarios = np.asarray(fitted["historical_route"][forecast["route"]], dtype=float)
        projected_time, projected_energy = scenarios[:,0], scenarios[:,1]
    else:
        residuals = np.asarray(fitted["residuals"][key], dtype=float)
        projected_time = np.maximum(0., predicted_t+residuals[:,0])
        reserve_residual = residuals[:,1]
        if strategy == "shuffle":
            reserve_residual = np.random.default_rng(739105).permutation(reserve_residual)
        projected_energy = np.maximum(0., predicted_e+reserve_residual)
    unsafe = projected_energy > budget
    risk = float(np.mean(unsafe))
    elapsed = float(np.mean(np.where(unsafe, horizon, np.minimum(horizon, projected_time))))
    return elapsed, risk, strategy == "neutral" or risk <= threshold + 1.e-12


def joined_cases(predictions, labels, geometry, model, config, grid):
    expect = {(r["draw"], r["arm"], r["route"]): r for r in predictions}
    truth = {(r["draw"], r["arm"], r["route"]): r for r in labels}
    require(len(expect) == len(predictions) and len(truth) == len(labels) and expect.keys() == truth.keys(),
            "duplicate or unmatched forecast/outcome rows")
    required_times = {traffic for traffic,_,_ in POLICIES.values()}
    required_energy = {energy for _,energy,_ in POLICIES.values()}
    require(all(required_times <= row["times"].keys() and required_energy <= row["energy_wh"].keys()
                for row in predictions), "missing or swapped method fields in forecasts")
    index = {r["route"]:r for r in geometry["routes"]}
    cases = defaultdict(list)
    for key, forecast in expect.items():
        cases[key[0],key[1],index[key[2]]["origin"]].append((key,forecast,index[key[2]]))
    horizon = config["experiment"]["loss_horizon_s"]
    primary_guard = config["experiment"]["risk_primary"]
    registers = [(name,name,primary_guard) for name in POLICIES]
    registers += [(f"proposed-risk-{limit:g}", "proposed",limit) for limit in config["experiment"]["risk_sensitivity"]]
    decisions = []
    candidate_evidence = []
    for (draw, arm, origin), menu in sorted(cases.items()):
        for soc in grid:
            budget = energy_budget(config["vehicle"],soc)
            observed = {key[2]: access_bounds(truth[key],budget,horizon) for key,_,_ in menu}
            oracle = [min(result[n] for result in observed.values()) for n in (0,1)]
            known = all(a==b for a,b in observed.values())
            winners = [key[2] for key,_,_ in menu if metrics_from_choice(
                key, truth[key], budget, horizon)["safe_arrival"] is True]
            winning_sites = {index[key]["site"] for key in winners}
            site_losses = defaultdict(list)
            for route,bounds in observed.items():
                site_losses[index[route]["site"]].append(bounds)
            two_site_oracle = [sorted([min(row[n] for row in values) for values in site_losses.values()]
                                      + [horizon,horizon])[1] for n in range(2)]
            for label, policy, threshold in registers:
                ranked = []
                forecast_risks = {}
                for key, pred, route in menu:
                    score,risk,eligible = scores(policy,pred,model,budget,horizon,threshold)
                    forecast_risks[key[2]] = risk
                    if eligible:
                        ranked.append((round(score,10), key,route["site"]))
                    if label in ("proposed", "historical-risk", "fixed-risk"):
                        truth_row=truth[key]
                        unsafe = (truth_row["physical"]["peak_wh"] > budget) if truth_row["status"] == "valid" else None
                        candidate_evidence.append({"draw":draw,"arm":arm,"origin":origin,"route":key[2],"soc":soc,
                                                   "policy":label,"risk":risk,"unsafe":unsafe,"eligible":eligible,
                                                   "support":pred["anomaly_share"]})
                ranked.sort()
                chosen = ranked[0][1] if ranked else None
                second = next((other[1] for other in ranked[1:] if other[2]!=ranked[0][2]),None) if ranked else None
                case = metrics_from_choice(chosen, truth.get(chosen), budget, horizon)
                other = metrics_from_choice(second, truth.get(second), budget, horizon)
                first_range, second_range = case["bounds"],other["bounds"]
                combined=[max(first_range[i],second_range[i]) for i in range(2)]
                case |= {"draw":draw,"arm":arm,"origin":origin,"soc":soc,"policy":label,
                         "route":chosen[2] if chosen else None,"second":second[2] if second else None,
                         "risk":forecast_risks[chosen[2]] if chosen else None,"oracle":oracle, "oracle_complete":known,
                         "oracle_reachable":bool(winners),"known_safe_routes":len(winners),
                         "known_safe_sites":len(winning_sites), "menu_size":len(menu),
                         "regret_bounds":[max(0.,first_range[0]-oracle[1]),max(0.,first_range[1]-oracle[0])],
                         "two_site_bounds":combined, "two_site_oracle":two_site_oracle,
                         "two_site_regret_bounds":[max(0.,combined[0]-two_site_oracle[1]),
                                                   max(0.,combined[1]-two_site_oracle[0])],
                         "second_safe":other["safe_arrival"],"second_violation":other["reserve_violation"]}
                decisions.append(case)
    return decisions,candidate_evidence


def interval(values, seed, *, bootstrap=True):
    ordered = list(values)
    n = len(ordered)
    if n == 0:
        return {}
    mu = mean(ordered)
    std = stdev(ordered) if n>1 else None
    half = float(t.ppf(.975,n-1))*std/sqrt(n) if n>1 else None
    out = {"n":n,"mean":mu,"sd":std,"median":median(ordered),
           "t95":[mu-half,mu+half] if half is not None else None,
           "wins":sum(v>0 for v in ordered),"ties":sum(v==0 for v in ordered),"losses":sum(v<0 for v in ordered)}
    if bootstrap:
        rng = Random(seed)
        bank = sorted(mean(ordered[rng.randrange(n)] for _ in range(n)) for _ in range(10000))
        out["bootstrap95"] = [bank[249],bank[9749]]
        out["bootstrap_seed"] = seed
        out["bootstrap_reps"] = len(bank)
    return out


def contrast(cases, baseline, comparison, band, arm, seed, *, origin_subset=None, bootstrap=True):
    groups = defaultdict(dict)
    for case in cases:
        if (case["arm"]==arm and case["soc"] in band and case["policy"] in {baseline,comparison}
                and (origin_subset is None or case["origin"] in origin_subset)):
            key = case["draw"],case["origin"],case["soc"]
            groups[key][case["policy"]] = case
    by_draw = defaultdict(list)
    for (draw,origin,soc), options in groups.items():
        require(set(options)=={baseline,comparison},"unequal primary comparison membership")
        a,b = options[baseline],options[comparison]
        if a["route"]==b["route"]:
            bounds = [0.,0.]
        else:
            bounds = [a["bounds"][0]-b["bounds"][1],a["bounds"][1]-b["bounds"][0]]
        by_draw[draw].append((bounds, a["oracle_complete"], origin,soc))
    rows = []
    for draw, items in sorted(by_draw.items()):
        lo,hi = (mean(r[0][n] for r in items) for n in range(2))
        complete = [r[0][0] for r in items if r[1]]
        rows.append({"draw":draw,"lo":lo,"hi":hi,"known":lo==hi,"effect":lo if lo==hi else None,
                     "complete_effect":mean(complete) if complete else None,"cases":len(items)})
    known = [r["effect"] for r in rows if r["known"]]
    exact = interval(known,seed,bootstrap=bootstrap) if len(known)==len(rows) else {}
    complete = [r["complete_effect"] for r in rows if r["complete_effect"] is not None]
    identification = None
    if bootstrap and rows and not exact:
        endpoints = {bound:interval([r[bound] for r in rows],seed) for bound in ("lo","hi")}
        identification = {"lower_endpoint":endpoints["lo"],"upper_endpoint":endpoints["hi"],
                          "bootstrap_envelope":[endpoints["lo"]["bootstrap95"][0],endpoints["hi"]["bootstrap95"][1]]}
    return {"baseline":baseline,"comparison":comparison,"arm":arm,"rows":rows,"exact":exact,
            "bounds":[mean(r[k] for r in rows) for k in ("lo","hi")] if rows else None,
            "uncertain_effect_intervals":identification,
            "complete_oracle_sensitivity":interval(complete,seed,bootstrap=False)}
