"""Development, sealed forecasts, evaluation, and analysis entry points."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from math import sqrt
from statistics import mean, stdev

from scipy.stats import t

from dart_ev.stage7.campaign import controls, draws_for, probes, run_home
from dart_ev.stage7.common import (
    CONFIG,
    OUTPUT,
    RAW,
    ROOT,
    digest,
    load_sumo,
    read,
    require,
    save,
    sha,
)
from dart_ev.stage7.decision import CREDIBLE, contrast, energy_budget, joined_cases
from dart_ev.stage7.design import draw_plan, prepare_demand
from dart_ev.stage7.models import (
    ENTRY_GRID,
    FIXED_GRID,
    causal_view,
    combine,
    energy_fit,
    peak_forecast,
    route_times,
)

DEV_ARMS = ("R", "U1")
EVAL_ARMS = ("R", "U2")
ENERGY_SPECS = {
    "E-HT": ("H-TD", "historical"),
    "E-fixed": ("H+C-fixed", "full"),
    "E-entry": ("H+C-entry", "full"),
    "E-duration": ("H+C-entry", "duration"),
}


def gates():
    require((OUTPUT/"engineering.json").is_file(), "engineering verification is required")
    require(read(OUTPUT/"engineering.json")["status"] == "PASS_REAL_LOW_SOC", "physical truth gate closed")
    require((OUTPUT/"preflight.json").is_file(), "evidence preservation preflight is required")
    require(read(OUTPUT/"manipulation.json")["status"] == "PASS", "manipulation gate closed")


def develop(geometry, config):
    gates()
    routes = [r for r in geometry["routes"] if not r["heldout_origin"]]
    for split in ("training", "validation"):
        draws = draws_for(geometry, config, split)
        matched = controls(geometry,config,draws,DEV_ARMS,retry=True)
        labels = probes(geometry,config,draws,DEV_ARMS,routes,matched,retry=True)
        counts = Counter(row["status"] for row in labels)
        save(OUTPUT/f"{split}.json", {"draws":draws,"counts":dict(counts),"labels":labels,
                                     "routes":[r["route"] for r in routes]})
        require(counts["valid"] + counts["censored"] >= .95*len(labels), f"development route evidence incomplete: {counts}")
        print(split, counts, flush=True)


def soc_screen(development, routes, config):
    by_case = defaultdict(list)
    for label in development:
        menu = by_case[label["draw"],label["arm"],routes[label["route"]]["origin"]]
        if label["status"] == "valid":
            menu.append(label["physical"]["peak_wh"])
    require(by_case, "no valid development menus to screen SOC")

    def scan(grid):
        small = [number for number in grid if number<.20]
        ranks = []
        for start in range(len(small)-2):
            band = small[start:start+3]
            mixed = []
            feasible_cases = 0
            for soc in band:
                budget = energy_budget(config["vehicle"],soc)
                for (_, _, origin), labels in by_case.items():
                    if not labels:
                        continue
                    feasible_cases += min(labels) <= budget
                    if min(labels)<=budget<max(labels):
                        mixed.append(origin)
            total = len(band)*len(by_case)
            ranks.append({"band":band,"eligible_cases":total,"mixed_cases":len(mixed),
                          "feasible_cases":feasible_cases,"mixed_origins":len(set(mixed)),
                          "mixed_share":len(mixed)/total,"feasible_share":feasible_cases/total})
        return sorted(ranks,key=lambda r:(-r["mixed_share"],-r["mixed_origins"],r["band"]))

    exp = config["experiment"]
    grid = exp["soc_grid"]
    initial = scan(grid)
    qualified = lambda row: row["mixed_share"] >= exp["eligible_mixed_share"] and row["feasible_share"] >= exp["eligible_feasible_share"]
    passing = [row for row in initial if qualified(row)]
    retry = []
    if not passing:
        grid = sorted(set(grid)|{.07,.09,.11,.13,.14})
        retry = scan(grid)
        passing = [row for row in retry if qualified(row)]
    result = {"original_grid":exp["soc_grid"],"grid":grid,"original":initial,"registered_refinement":retry,
              "selected":passing[0] if passing else None,"route_sets":len(by_case),
              "route_sets_without_valid_labels":sum(not values for values in by_case.values())}
    save(OUTPUT/"soc_screen.json",result)
    return result


def sources(geometry, training):
    rows = []
    for draw in training:
        require(draw["split"] == "training", "historical profile donors must be in training")
        path = run_home(geometry,draw,"R","full") / "profile-view.json"
        rows.append({"draw":draw["draw"],"archetype":draw["archetype"],
                     "source":path.relative_to(ROOT).as_posix(),"source_sha256":sha(path),
                     "observations":read(path)})
    return rows


def historical(geometry, bank, draw, cutoff, *, exclude=()):
    eligible = [row for row in bank if row["draw"] not in exclude]
    matched = [row for row in eligible if row["archetype"]==draw["archetype"]]
    return combine(matched if len(matched)>=3 else eligible, geometry["geometry"],cutoff)


def times(geometry, draw, arm, routes, config, history, fixed, entry):
    exp = config["experiment"]
    path = run_home(geometry,draw,arm,"stopped")/"forecast-view.json"
    protected = read(path)
    require(set(protected)=={"stopped_identity","stopped_files","view"}, "invalid causal evidence wrapper")
    view = causal_view(protected["view"],exp["cutoff_s"],geometry["geometry"].keys())
    rows = route_times(routes,geometry["geometry"],view,history,exp["request_s"],exp["cutoff_s"],fixed=fixed,entry=entry)
    return [forecast | {"draw":draw["draw"],"arm":arm,"route":route,"view_sha256":sha(path)}
            for route, forecast in rows.items()]


def truth_index(rows):
    return {(r["draw"],r["arm"],r["route"]):r for r in rows}


def key(row):
    return row["draw"],row["arm"],row["route"]


def tune_time(geometry,config,bank,validation,routes):
    truth = truth_index(validation["labels"])
    options = []
    for fixed, entry in [(fixed,ENTRY_GRID[0]) for fixed in FIXED_GRID] + [(FIXED_GRID[0],entry) for entry in ENTRY_GRID]:
        errors = defaultdict(list)
        for draw in validation["draws"]:
            profile = historical(geometry,bank,draw,config["experiment"]["cutoff_s"])
            for arm in DEV_ARMS:
                for row in times(geometry,draw,arm,routes,config,profile,fixed,entry):
                    observed = truth[key(row)]
                    if observed["status"]!="valid":
                        continue
                    for method in ("H+C-fixed","H+C-entry"):
                        errors[method,draw["draw"]].append(abs(observed["physical"]["motion_s"]-row["times"][method]))
        means = {method:mean(mean(errors[method,d["draw"]]) for d in validation["draws"])
                 for method in ("H+C-fixed","H+C-entry")}
        options.append({"fixed":fixed,"entry":entry,"validation_draw_MAE":means})
    fixed = min(options[:len(FIXED_GRID)],key=lambda r:(r["validation_draw_MAE"]["H+C-fixed"],r["fixed"]))["fixed"]
    entry = min(options[len(FIXED_GRID):],key=lambda r:(r["validation_draw_MAE"]["H+C-entry"],r["entry"]))["entry"]
    return {"fixed":fixed,"entry":entry,"validation_candidates":options}


def model_rows(geometry,config,bank,draws,routes,hyper,truth,*,exclude=()):
    lookup = {route["route"]:route for route in routes}
    rows = []
    for draw in draws:
        if draw["draw"] in exclude:
            continue
        history = historical(geometry,bank,draw,config["experiment"]["cutoff_s"],exclude=(*exclude,draw["draw"]))
        for arm in DEV_ARMS:
            forecasts = times(geometry,draw,arm,routes,config,history,hyper["fixed"],hyper["entry"])
            for forecast in forecasts:
                observation = truth[key(forecast)]
                if observation["status"]=="valid":
                    record=observation["physical"]
                    rows.append({"draw":draw["draw"],"route":lookup[forecast["route"]],
                                 "prediction":forecast,"peak_wh":record["peak_wh"],"motion_s":record["motion_s"],
                                 "request_to_arrival_s":record["request_to_arrival_s"]})
    return rows


def predict_energy(forecast,route,coefficients,config):
    results = {"E-D":peak_forecast("E-D",route,0.,[],config["vehicle"])}
    for name,(time_method,feature_level) in ENERGY_SPECS.items():
        results[name] = peak_forecast(feature_level,route,forecast["times"][time_method],
                                      coefficients[name],config["vehicle"])
    return forecast | {"energy_wh":results}


def coefficients(records):
    return {name:energy_fit(records,method=spec[0],feature_level=spec[1]) for name,spec in ENERGY_SPECS.items()}


def train(geometry,config,bank,training,routes,hyper):
    truth = truth_index(training["labels"])
    records = model_rows(geometry,config,bank,training["draws"],routes,hyper,truth)
    fitted = coefficients(records)
    residual = defaultdict(list)
    empirical = defaultdict(list)
    for row in records:
        if row["prediction"]["arm"]=="R":
            empirical[row["route"]["route"]].append([row["request_to_arrival_s"],row["peak_wh"]])
    for hold in training["draws"]:
        name = hold["draw"]
        # Each training prediction contributing to this fold excludes its own draw and this outer draw.
        rest = model_rows(geometry,config,bank,training["draws"],routes,hyper,truth,exclude=(name,))
        fit_without = coefficients(rest)
        for row in records:
            if row["draw"]!=name:
                continue
            predicted = predict_energy(row["prediction"],row["route"],fit_without,config)
            for time_method,energy_method in (("H-TD","E-HT"),("H+C-fixed","E-fixed"),("H+C-entry","E-entry"),
                                              ("H+C-entry","E-HT"),("H+C-entry","E-duration")):
                residual[f"{time_method}/{energy_method}"].append(
                    [row["request_to_arrival_s"]-predicted["times"][time_method],
                     row["peak_wh"]-predicted["energy_wh"][energy_method],name])
    return {"coefficients":fitted,
            "residuals":{k:[pair[:2] for pair in values] for k,values in residual.items()},
            "residual_draw_ids":{k:[pair[2] for pair in values] for k,values in residual.items()},
            "historical_route":dict(empirical),"hyper":hyper}


def predict(geometry,config,bank,fitted,draws,routes,arms):
    by_route = {route["route"]:route for route in routes}
    predicted = []
    for draw in draws:
        history=historical(geometry,bank,draw,config["experiment"]["cutoff_s"])
        for arm in arms:
            raw=times(geometry,draw,arm,routes,config,history,fitted["hyper"]["fixed"],fitted["hyper"]["entry"])
            predicted.extend(predict_energy(row,by_route[row["route"]],fitted["coefficients"],config) for row in raw)
    return predicted


def violation_precision(cases, baseline, band, n_test):
    menus = defaultdict(dict)
    for row in cases:
        if row["soc"] in band and row["arm"] == "U1" and row["policy"] in (baseline, "proposed"):
            menus[row["draw"],row["origin"],row["soc"]][row["policy"]] = row
    paired = defaultdict(list)
    for (draw, _, _), options in menus.items():
        a, b = (options[name]["reserve_violation"] for name in (baseline, "proposed"))
        lo = int(a is True) - int(b is not False)
        hi = int(a is not False) - int(b is True)
        if options[baseline]["route"] == options["proposed"]["route"]:
            lo = hi = 0
        paired[draw].append((lo,hi))
    by_draw = {draw:[mean(item[i] for item in rows) for i in (0,1)] for draw,rows in sorted(paired.items())}
    complete = [lo for lo,hi in by_draw.values() if lo == hi]
    sd = None
    if len(complete) == len(by_draw) and len(complete) > 1:
        sd = stdev(complete)
    return {"validation_draw_bounds":by_draw,"validation_sd":sd,"interpretation_pp":5,
            "half_width_pp":100*float(t.ppf(.975,n_test-1))*sd/sqrt(n_test) if sd is not None else None}


def development_diagnostics(geometry, training, validation, predictions):
    catalog={r["route"]:r for r in geometry["routes"]}
    data=defaultdict(dict)
    for row in training["labels"]:
        if row["status"]=="valid":
            data[row["draw"],catalog[row["route"]]["origin"],row["route"]][row["arm"]]=row["physical"]
    panels=defaultdict(list)
    for (draw,origin,route),arms in data.items():
        if set(arms)==set(DEV_ARMS):
            panels[draw,origin].append((route,arms))
    changes=[]
    for (draw,origin),menu in sorted(panels.items()):
        if len(menu)<2:
            continue
        fastest=[min(menu,key=lambda r:(r[1][arm]["request_to_arrival_s"],r[0]))[0] for arm in DEV_ARMS]
        efficient=[min(menu,key=lambda r:(r[1][arm]["peak_wh"],r[0]))[0] for arm in DEV_ARMS]
        changes.append({"draw":draw,"origin":origin,"valid_shared_routes":len(menu),
                        "fastest_routes":fastest,"least_peak_routes":efficient})
    outcomes = truth_index(validation["labels"])
    fits = defaultdict(list)
    for row in predictions:
        o=outcomes[key(row)]
        if o["status"]=="valid":
            for fields,units,observed in (("times","s","motion_s"),("energy_wh","Wh","peak_wh")):
                for name,estimate in row[fields].items():
                    fits[row["arm"],name,units,row["draw"]].append(estimate-o["physical"][observed])
    aggregated=defaultdict(list)
    for (arm,name,unit,_),errors in fits.items():
        aggregated[arm,name,unit].append({"abs":mean(map(abs,errors)),"signed":mean(errors)})
    summary=[{"arm":arm,"method":name,"unit":unit,"draws":len(results),
              "mae":mean(r["abs"] for r in results),"bias":mean(r["signed"] for r in results)}
             for (arm,name,unit),results in sorted(aggregated.items())]
    save(OUTPUT/"development_diagnostics.json",{"paired_route_order":changes,"validation_forecast_summary":summary,
            "fastest_route_changed_menus":sum(a["fastest_routes"][0]!=a["fastest_routes"][1] for a in changes),
            "least_peak_route_changed_menus":sum(a["least_peak_routes"][0]!=a["least_peak_routes"][1] for a in changes)})


def fit(geometry, config):
    gates()
    training, validation = (read(OUTPUT/f"{split}.json") for split in ("training","validation"))
    route_list = [row for row in geometry["routes"] if not row["heldout_origin"]]
    allowed = {row["route"]:row for row in route_list}
    for name, cohort in (("training",training),("validation",validation)):
        expected = {(d["draw"],arm,route) for d in cohort["draws"] for arm in DEV_ARMS for route in allowed}
        require(all(d["split"]==name for d in cohort["draws"]) and
                len(cohort["draws"])==config["experiment"][f"{name}_draws"] and
                len(cohort["labels"])==len(expected) and {key(row) for row in cohort["labels"]}==expected,
                f"missing, duplicated or held-out inputs in the {name} cohort")
    require({d["draw"] for d in training["draws"]}.isdisjoint(d["draw"] for d in validation["draws"]),
            "development fitting and selection overlap")
    screen = soc_screen(training["labels"],allowed,config)
    bank = sources(geometry,training["draws"])
    hyper = tune_time(geometry,config,bank,validation,route_list)
    fitted = train(geometry,config,bank,training,route_list,hyper)
    predictions = predict(geometry,config,bank,fitted,validation["draws"],route_list,DEV_ARMS)
    cases,_ = joined_cases(predictions,validation["labels"],geometry,fitted,config,screen["grid"])
    development_diagnostics(geometry,training,validation,predictions)
    save(OUTPUT/"history_bank.json",bank)
    save(OUTPUT/"validation_forecasts.json",predictions)
    save(OUTPUT/"validation_decisions.json",cases)
    require(screen["selected"], "energy-criticality gate failed in the initial grid and one prespecified refinement")
    band = screen["selected"]["band"]
    losses = defaultdict(list)
    for case in cases:
        if case["soc"] in band:
            losses[case["policy"],case["draw"]].append(case["bounds"][1])
    scores = {name:mean(mean(v) for (policy,_),v in losses.items() if policy==name) for name in sorted({k[0] for k in losses})}
    baseline = min(CREDIBLE,key=lambda name:(scores[name],name))
    test_n = config["experiment"]["test_draws"]
    precision = contrast(cases,baseline,"proposed",band,"U1",config["experiment"]["bootstrap_seed"],bootstrap=False)
    precision_basis = "exact matched losses" if precision["exact"] else "common complete-oracle sensitivity"
    planning = precision["exact"] or precision["complete_oracle_sensitivity"]
    sd = planning.get("sd")
    width = float(t.ppf(.975,test_n-1))*sd/sqrt(test_n) if sd is not None else None
    resources = training["labels"]+validation["labels"]
    duration = sorted(r["wall_s"] for r in resources if r["wall_s"] is not None)
    raw_bytes = sorted(r["bytes"] for r in resources if r["bytes"])
    npr = len(geometry["routes"])*test_n*len(EVAL_ARMS)
    projected = {"probe_executions":npr,"controls":test_n*len(EVAL_ARMS)*2,"reserve_fraction":config["experiment"]["min_free_fraction"],
                 "probe_p50_s":duration[len(duration)//2],"probe_p90_s":duration[int(len(duration)*.9)],
                 "probe_p90_bytes":raw_bytes[int(len(raw_bytes)*.9)],"ci_half_width_target_s":20,
                 "ci_half_width_proxy_s":width,"ci_half_width_proxy_basis":precision_basis,
                 "ci_half_width_proxy_validation_draws":planning.get("n",0)}
    projected["probe_projected_bytes"] = npr*projected["probe_p90_bytes"]
    projected["probe_projected_wall_h"] = npr*projected["probe_p90_s"]/config["experiment"]["workers"]/3600
    projected["loss_interpretation_s"] = 30
    projected["reserve_violation_precision"] = violation_precision(cases,baseline,band,test_n)
    disk=shutil.disk_usage(ROOT)
    projected["disk_free_bytes_at_fit"] = disk.free
    current_bytes = sum(path.stat().st_size for path in RAW.rglob("*") if path.is_file())
    projected["archive_and_controls_allowance_bytes"] = current_bytes+projected["probe_projected_bytes"]+4_000_000_000
    projected["working_bytes_at_fit"] = current_bytes
    projected["planning_comparison"]=[
        {"test_draws":n,"probe_executions":len(geometry["routes"])*n*len(EVAL_ARMS),
         "probe_hours_p90":projected["probe_projected_wall_h"]*n/test_n,
         "ci_half_width_s":float(t.ppf(.975,n-1))*sd/sqrt(n) if sd is not None else None}
        for n in (20,24,30)]
    require(disk.free-projected["probe_projected_bytes"]-projected["archive_and_controls_allowance_bytes"] >=
            disk.total*projected["reserve_fraction"],
            "measured allocation violates working disk reserve")
    result = fitted | {"baseline":baseline,"band":band,"grid":screen["grid"],"validation_mean_loss":scores,
                       "validation_contrast":precision,"allocation":projected,"fit_draws":[d["draw"] for d in training["draws"]],
                       "selection_draws":[d["draw"] for d in validation["draws"]],"fit_route_ids":sorted(allowed),
                       "energy_model_design":"nonnegative ridge, grouped OOF residual pairs"}
    save(OUTPUT/"fitted.json",result)
    print("Locked candidate comparison",baseline,"vs proposed; validation",scores[baseline],scores["proposed"],"SOC",band,flush=True)
    print("Allocation",projected,flush=True)
    return result


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT).decode().strip()


def code_paths():
    stage = ("src/dart_ev/stage7","scripts","tests")
    protocol=[ROOT/"prompts/PROMPT_07_DART_EV_SCIENTIFIC_EXTENSION.md",
              ROOT/"reports/stage7/PROTOCOL.md",ROOT/"reports/stage7/EXECUTION_AND_STATISTICS.md"]
    return [CONFIG,*protocol,*sorted(p for group in stage for p in (ROOT/group).glob("*.py")
                                    if group==stage[0] or "stage7" in p.name)]


def code_hash(path):
    return digest(path.read_text(encoding="utf-8"))


def lock(geometry,config):
    gates()
    require(not (OUTPUT/"lock.json").exists() and not (RAW/"evaluation-started.json").exists(),
            "evaluation lock already exists; resume the committed experiment")
    require(not any((OUTPUT/name).exists() for name in ("predictions.json","outcomes.json","issued_forecasts.json")),
            "unexpected evaluation evidence before the lock")
    fitted = read(OUTPUT/"fitted.json")
    qualification=read(OUTPUT/"development_audit.json")
    require(qualification["result"]=="PASS" and qualification["primary_soc"]==fitted["band"]
            and qualification["selected_baseline"]==fitted["baseline"],"independent development qualification differs")
    files = code_paths()
    for file in files:
        relative=file.relative_to(ROOT).as_posix()
        committed=subprocess.check_output(["git","show",f"HEAD:{relative}"],cwd=ROOT).decode("utf-8")
        require(file.read_text(encoding="utf-8") == committed.replace("\r\n","\n"),
                f"lock requires committed source bytes: {relative}")
    all_draws = draw_plan(config["experiment"])
    test = [prepare_demand(geometry,row,config["experiment"]["jitter_s"]) for row in all_draws if row["split"]=="test"]
    require(len(test)==config["experiment"]["test_draws"] and all(row["draw"] not in fitted["fit_draws"] for row in test),
            "evaluation split membership differs")
    plan = [(row["draw"],arm,route["route"]) for row in test for arm in EVAL_ARMS for route in geometry["routes"]]
    inherited=read(OUTPUT/"preflight.json")
    require(sha(load_sumo())==inherited["sumo"]["sha256"],"SUMO executable differs from inherited preflight")
    payload = {"utc":datetime.now(UTC).isoformat(),"code_commit":git("rev-parse","HEAD"),
               "source_hashes":{p.relative_to(ROOT).as_posix():code_hash(p) for p in files},
               "geometry_sha256":sha(OUTPUT/"geometry-panel-v1.json"),"fit_sha256":sha(OUTPUT/"fitted.json"),
               "development_hashes":{name:sha(OUTPUT/name) for name in (
                   "training.json","validation.json","validation_forecasts.json","validation_decisions.json","history_bank.json",
                   "soc_screen.json","development_diagnostics.json","development_audit.json")},
               "input_hashes":{"sumo":inherited["sumo"]["sha256"],"casablanca":geometry["network_sha256"],
                               "source_demands":geometry["demand_sha256"],"preflight":sha(OUTPUT/"preflight.json")},
               "allocations":fitted["allocation"],"seeds":all_draws,"test":test,"arms":list(EVAL_ARMS),
               "plan":plan,"band":fitted["band"],"baseline":fitted["baseline"],"config":config,
               "features":{"traffic":"stopped control rows and distinct historical fitted draws",
                 "energy":"distance, predicted time, junction count and speed proxy","eligibility":"5% reserve, joint scenarios"},
               "coverage":{"minimum_run":.95,"minimum_oracle":.90}}
    save(OUTPUT/"SPLIT_MANIFEST.json",{"draws":all_draws,"heldout_origins":geometry["heldout_origins"],"test_arms":EVAL_ARMS,
                                      "development_arms":DEV_ARMS,"label_fit_scope":fitted["fit_draws"]})
    save(OUTPUT/"lock.json",payload | {"lock_id":digest(payload)})
    print("Candidate lock",digest(payload),"requires a commit before forecasts",flush=True)


def require_lock(config):
    raw=OUTPUT/"lock.json"
    registered=read(raw)
    expectedID=registered.pop("lock_id")
    require(digest(registered)==expectedID,"lock fingerprint differs")
    require(read(raw)==json.loads(git("show","HEAD:results/stage7/lock.json")),"evaluation requires committed lock")
    require(registered["config"]==config,"configuration differs from the lock")
    require(registered["geometry_sha256"]==sha(OUTPUT/"geometry-panel-v1.json")
            and registered["fit_sha256"]==sha(OUTPUT/"fitted.json"),"geometry or fitted artifact changed")
    require(sha(load_sumo())==registered["input_hashes"]["sumo"] and
            sha(OUTPUT/"preflight.json")==registered["input_hashes"]["preflight"],"pinned execution inputs changed")
    for name,value in registered["development_hashes"].items():
        require(sha(OUTPUT/name)==value,f"development evidence differs from evaluation lock: {name}")
    for name,value in registered["source_hashes"].items():
        require(code_hash(ROOT/name)==value,f"code differs from evaluation lock: {name}")
    return registered | {"lock_id":expectedID}


def forecast(geometry, config):
    registered=require_lock(config)
    issued=OUTPUT/"issued_forecasts.json"
    if issued.is_file():
        stamp=read(issued)
        require(stamp["lock_id"]==registered["lock_id"] and stamp["results_sha256"]==sha(OUTPUT/"predictions.json"),
                "issued forecasts differ on resume")
        return
    require(not (RAW/"evaluation-started.json").is_file(),"cannot issue from scratch after evaluation started")
    matched = controls(geometry,config,registered["test"],EVAL_ARMS,retry=True)
    fitted=read(OUTPUT/"fitted.json")
    predictions=predict(geometry,config,read(OUTPUT/"history_bank.json"),fitted,registered["test"],
                        geometry["routes"],EVAL_ARMS)
    require(set(map(key,predictions))=={tuple(r) for r in registered["plan"]},"forecast plan differs")
    save(OUTPUT/"predictions.json",predictions)
    draw_details={row["draw"]:row for row in registered["test"]}
    corridor=geometry["corridors"]["U2"]["edges"]
    control_rows=[]
    for (draw,arm),group in sorted(matched.items()):
        here=run_home(geometry,draw_details[draw],arm,"stopped")/"forecast-view.json"
        current=read(here)["view"]["current"]
        control_rows.append({"draw":draw,"arm":arm,"stopped":group["stopped"]["identity"],"full":group["full"]["identity"],
                             "full_state":group["full"]["physical"]["state_hashes"],
                             "full_event":group["full"]["physical"]["prefix_hashes"],
                             "u2_corridor_window":[sum(current[edge][i] for edge in corridor) for i in range(4)]})
    save(OUTPUT/"evaluation_controls.json",control_rows)
    save(issued,{"lock_id":registered["lock_id"],"issued_utc":datetime.now(UTC).isoformat(),
                 "results_sha256":sha(OUTPUT/"predictions.json"),"controls_sha256":sha(OUTPUT/"evaluation_controls.json"),
                 "route_costs":len(predictions)})


def evaluate(geometry,config):
    registered=require_lock(config)
    issued=read(OUTPUT/"issued_forecasts.json")
    require(issued["lock_id"]==registered["lock_id"] and issued["results_sha256"]==sha(OUTPUT/"predictions.json")
            and issued["controls_sha256"]==sha(OUTPUT/"evaluation_controls.json"),"issued evidence differs")
    if not (RAW/"evaluation-started.json").is_file():
        save(RAW/"evaluation-started.json",{"lock_id":registered["lock_id"],"issued":issued,
                                            "started_utc":datetime.now(UTC).isoformat()})
    else:
        require(read(RAW/"evaluation-started.json")["issued"]==issued,"issued forecasts changed after exposure")
    matched = controls(geometry,config,registered["test"],EVAL_ARMS,retry=True)
    outcomes = probes(geometry,config,registered["test"],EVAL_ARMS,geometry["routes"],matched,retry=True)
    require(set(map(key,outcomes))=={tuple(row) for row in registered["plan"]},"executed plan differs")
    save(OUTPUT/"outcomes.json",outcomes)
    counts=Counter(row["status"] for row in outcomes)
    print("Evaluation recorded",len(outcomes),"planned outcomes",counts,flush=True)


def analyze(geometry,config):
    registered=require_lock(config)
    predictions,observed,fitted=(read(OUTPUT/file) for file in ("predictions.json","outcomes.json","fitted.json"))
    cases,calibration=joined_cases(predictions,observed,geometry,fitted,config,fitted["grid"])
    baseline=fitted["baseline"]
    effect=contrast(cases,baseline,"proposed",fitted["band"],"U2",config["experiment"]["bootstrap_seed"])
    counts=Counter(row["status"] for row in observed)
    alive=(counts["valid"]+counts["censored"])/len(observed)
    coverage={arm:mean(row["oracle_complete"] for row in cases if row["arm"]==arm and row["policy"]=="proposed")
              for arm in EVAL_ARMS}
    require(effect["baseline"]==registered["baseline"],"comparison differs from the lock")
    save(OUTPUT/"decisions.json",cases)
    save(OUTPUT/"calibration.json",calibration)
    save(OUTPUT/"primary.json",effect | {"counts":dict(counts),"coverage":coverage,"run_coverage":alive,
                                        "lock_id":registered["lock_id"]})
    print("Primary paired effect",effect["exact"],"bounds",effect["bounds"],flush=True)


def resume(geometry,config):
    if not (OUTPUT/"fitted.json").is_file():
        develop(geometry,config)
        fit(geometry,config)
    require_lock(config)
    forecast(geometry,config)
    if not (OUTPUT/"outcomes.json").is_file():
        evaluate(geometry,config)
    analyze(geometry,config)
