"""Describe the registered secondary outcomes and physical changes in matched draws."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean, median

from stage7_tables import PLOT, export, groups

from dart_ev.stage7.common import OUTPUT, read, save
from dart_ev.stage7.decision import contrast, interval


def indexed(rows, fields):
    return {tuple(row[name] for name in fields):row for row in rows}


def optionally_mean(values):
    items = list(values)
    return mean(items) if items else None


def physical_pairing(config, geom, model, rows):
    reserve= config["vehicle"]["reserve_soc"]
    capacity=config["vehicle"]["capacity_wh"]
    u2=set(geom["corridors"]["U2"]["edges"])
    route_index={r["route"]:r for r in geom["routes"]}
    points=indexed((r for r in rows if r["status"]=="valid"),("draw","arm","route"))
    pairs=[]
    for (draw,arm,route),shocked in points.items():
        base=points.get((draw,"R",route))
        if arm!="U2" or base is None:
            continue
        a,b=(r["physical"] for r in (base,shocked))
        delta=b["peak_wh"]-a["peak_wh"]
        record={"draw":draw,"route":route,"origin":route_index[route]["origin"],
                "u2_exposed":bool(set(route_index[route]["edges"])&u2),"peak_r_wh":a["peak_wh"],"peak_u2_wh":b["peak_wh"],
                "change_peak_wh":delta,"critical_soc_change_pp":100*delta/capacity}
        for key in ("motion_s","request_to_arrival_s","wait_s","gross_wh","regenerated_wh","net_wh"):
            if key in a and key in b:
                record[f"change_{key}"]=b[key]-a[key]
        for soc in model["grid"]:
            budget=capacity*(soc-reserve)
            record[f"flip_at_{soc:g}"]=int(b["peak_wh"]<=budget)-int(a["peak_wh"]<=budget)
        pairs.append(record)
    export(PLOT,"matched_energy_and_time",pairs)
    relevant=[r for r in pairs if abs(r["change_peak_wh"])>=2 and any(r[f"flip_at_{soc:g}"] for soc in model["band"])]
    exposed=[r for r in relevant if r["u2_exposed"]]
    count_draws=len({r["draw"] for r in exposed})
    count_origins=len({r["origin"] for r in exposed})
    return {"matched_route_draws":len(pairs),"primary_band_changed_routes":len(relevant),
            "exposed_changed_routes":len(exposed),"exposed_changed_draws":count_draws,
            "exposed_changed_origins":count_origins,"repeated_threshold_met":count_draws>=3 and count_origins>=2,
            "exposed_change_wh_median":median(r["change_peak_wh"] for r in pairs if r["u2_exposed"])
            if any(r["u2_exposed"] for r in pairs) else None,
            "exposed_change_wh_range":[min(r["change_peak_wh"] for r in exposed),max(r["change_peak_wh"] for r in exposed)]
            if exposed else None}


def verify_calibration(rows):
    partitions=groups((r | {"support_group":"below 50%" if r["support"]<.5 else "at least 50%",
                             "risk_bin":"0–10%" if r["risk"]<=.1 else "10–50%" if r["risk"]<=.5 else "50–100%"}
                       for r in rows),("arm","policy","soc","support_group","risk_bin"))
    output=[]
    for key,bucket in sorted(partitions.items()):
        seen=[r for r in bucket if r["unsafe"] is not None]
        within_draw=groups(seen,("draw",))
        draw_points=[mean(r["unsafe"]-r["risk"] for r in items) for items in within_draw.values()]
        numeric=interval(draw_points,0,bootstrap=False)
        output.append(dict(zip(("arm","policy","soc","support","risk_bin"),key,strict=True)) |
                      {"planned":len(bucket),"classified":len(seen),"draws":len(within_draw),
                       "mean_probability":optionally_mean(r["risk"] for r in seen),
                       "observed_violation_share":optionally_mean(r["unsafe"] for r in seen),
                       "brier":optionally_mean((int(r["unsafe"])-r["risk"])**2 for r in seen),
                       "equal_draw_calibration_error":numeric.get("mean"),"t95":numeric.get("t95"),
                       "eligible":sum(r["eligible"] for r in bucket),
                       "false_feasible":sum(r["eligible"] and r["unsafe"] for r in seen),
                       "false_infeasible":sum(not r["eligible"] and not r["unsafe"] for r in seen)})
    export(PLOT,"risk_calibration",output)
    return output


def matched_corridor(controls):
    index=indexed(controls,("draw","arm"))
    rows=[]
    for draw in sorted({row["draw"] for row in controls}):
        details={"draw":draw}
        for arm in ("R","U2"):
            n,weighted,count,total=index[draw,arm]["u2_corridor_window"]
            details.update({f"{arm}_sampled_vehicle_s":n,f"{arm}_completed_passages":count,
                            f"{arm}_speed_mps":weighted/n if n else None,
                            f"{arm}_mean_completed_transit_s":total/count if count else None})
        if details["R_speed_mps"] and details["U2_speed_mps"] is not None:
            details["relative_cutoff_speed_change"]=details["U2_speed_mps"]/details["R_speed_mps"]-1
        rows.append(details)
    export(PLOT,"matched_eval_corridor",rows)
    shifts=[r["relative_cutoff_speed_change"] for r in rows if "relative_cutoff_speed_change" in r]
    return {"draws":len(rows),"valid_paired_speed":len(shifts),
            "median_relative_speed_change":median(shifts) if shifts else None,
            "draws_below_minus_20pct":sum(x<=-.20 for x in shifts)}


def decision_comparisons(lock, model, arr, cases):
    baseline=model["baseline"]
    cfg=lock["config"]["experiment"]
    primary=[r for r in cases if r["arm"]=="U2" and r["soc"] in model["band"] and
             r["policy"] in (baseline,"proposed")]
    panels=groups(primary,("draw","origin","soc"))
    bydraw=defaultdict(list)
    shifted=0
    for (draw,_,_),items in sorted(panels.items()):
        by_method={row["policy"]:row for row in items}
        a,b=(by_method[name] for name in (baseline,"proposed"))
        changed=a["route"]!=b["route"]
        shifted+=changed
        x,y=(p["reserve_violation"] for p in (a,b))
        breach=[int(x is True)-int(y is not False),int(x is not False)-int(y is True)] if changed else [0,0]
        bydraw[draw].append(breach)
    all_draws=[tuple(mean(row[i] for row in values) for i in (0,1)) for values in bydraw.values()]
    known=all(lo==hi for lo,hi in all_draws)
    breach_ci=interval([100*lo for lo,_ in all_draws],0,bootstrap=False) if known else None
    bounds=[100*mean(row[i] for row in all_draws) for i in (0,1)]
    conditional=[row for row in primary if row["oracle_reachable"] and row["oracle_complete"]]
    conditional_estimate=contrast(conditional,baseline,"proposed",model["band"],"U2",cfg["bootstrap_seed"],bootstrap=False)
    coverage=[]
    for key,rows in sorted(groups(cases,("draw","arm","origin","soc","policy")).items()):
        coverage.append(dict(zip(("draw","arm","origin","soc","policy"),key,strict=True)) |
                        {"selected_known":sum(r["bounds"][0]==r["bounds"][1] for r in rows),"requests":len(rows),
                         "oracle_complete":sum(r["oracle_complete"] for r in rows),"oracle_reachable":sum(
                             r["oracle_reachable"] for r in rows)})
    export(PLOT,"case_coverage",coverage)
    export(PLOT,"locked_decision_ecdf",[{"draw":r["draw"],"origin":r["origin"],"soc":r["soc"],"policy":r["policy"],
                                        "loss_lower_s":r["bounds"][0],"loss_upper_s":r["bounds"][1],
                                        "regret_lower_s":r["regret_bounds"][0],"regret_upper_s":r["regret_bounds"][1]}
                                       for r in primary])
    return {"menu_pairs":len(panels),"changed_top_choice":shifted,"reserve_violation_difference_pp":breach_ci,
            "reserve_difference_bounds_pp":bounds,"conditional_known_reachable":conditional_estimate,
            "observed_execution_wall_s":sum(r["wall_s"] for r in arr if r["wall_s"] is not None)}


def main():
    lock,model,geom,rows,cases,risk=(read(OUTPUT/name) for name in
        ("lock.json","fitted.json","geometry-panel-v1.json","outcomes.json","decisions.json","calibration.json"))
    results={"physical":physical_pairing(lock["config"],geom,model,rows),
             "decision":decision_comparisons(lock,model,rows,cases),
             "corridor":matched_corridor(read(OUTPUT/"evaluation_controls.json")),
             "calibration_strata":len(verify_calibration(risk))}
    save(OUTPUT/"diagnostics.json",results)
    print("Completed paired boundary, risk calibration, and outcome coverage diagnostics.",flush=True)


if __name__=="__main__":
    main()
