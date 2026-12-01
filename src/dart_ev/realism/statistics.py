"""Frozen endpoints and independent-draw uncertainty for matched experiments."""

from collections import Counter, defaultdict
import math
import random
from statistics import mean, median


def percentile(values, p):
    ordered = sorted(values)
    if not ordered:
        return None
    x = (len(ordered)-1)*p
    i = int(x)
    return ordered[i] + (ordered[min(i+1, len(ordered)-1)]-ordered[i])*(x-i)


def paired_ratio(entries, seed, repetitions):
    clusters = defaultdict(list)
    for key, value in entries:
        clusters[key].append(value)
    if not clusters:
        return {"clusters": 0, "pairs": 0, "ratio": None, "lo": None, "hi": None}
    values = [median(clusters[key]) for key in sorted(clusters)]
    # Match the baseline's integer rounding levels exactly using percentile
    # resampling of cluster medians. Each inner repetition stays in its cluster.
    rng = random.Random(seed)
    bootstrap = [median(rng.choices(values, k=len(values))) for _ in range(repetitions)]
    return {"clusters": len(values), "pairs": len(entries), "ratio": median(values),
            "lo": percentile(bootstrap, .025), "hi": percentile(bootstrap, .975)}


def errors(values):
    if not values:
        return {"n": 0, "mean_bias": None, "mae": None, "medae": None, "rmse": None, "p90ae": None}
    absolute = list(map(abs, values))
    return {"n": len(values), "mean_bias": mean(values), "mae": mean(absolute), "medae": median(absolute),
            "rmse": math.sqrt(mean(x*x for x in values)), "p90ae": percentile(absolute, .90)}


def divide(a, b):
    return a/b if b else None


def confusion(predictions, key):
    pairs = Counter((row.get("pred_" + key), row.get("actual_" + key)) for row in predictions)
    tp, fp, tn, fn = (pairs[True, True], pairs[True, False], pairs[False, False], pairs[False, True])
    known = tp+fp+tn+fn
    unknown = len(predictions)-known
    sen, spec = divide(tp, tp+fn), divide(tn, tn+fp)
    pos_unknown, neg_unknown = pairs[True, None], pairs[False, None]
    return {
        "n": len(predictions), "valid": known, "unknown": unknown, "coverage": divide(known, len(predictions)),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "sensitivity": sen, "specificity": spec,
        "balanced_accuracy": (sen+spec)/2 if sen is not None and spec is not None else None,
        "false_feasible_given_predicted_feasible": divide(fp, tp+fp),
        "false_infeasible_given_predicted_infeasible": divide(fn, tn+fn),
        "false_feasible_lo_bound": divide(fp, tp+fp+pos_unknown),
        "false_feasible_hi_bound": divide(fp+pos_unknown, tp+fp+pos_unknown),
        "error_lo_bound": divide(fp+fn, len(predictions)),
        "error_hi_bound": divide(fp+fn+unknown, len(predictions)),
        "lost_known_pred_negative": neg_unknown,
    }


def pair_bootstrap(rows, active, seed, repetitions):
    table = defaultdict(dict)
    for row in rows:
        if row["scope"] == "fixed" and row["status"] == "valid" and row["method"] in {"old", active}:
            table[(row["draw"], row["case"])][row["method"]] = row
    clusters = defaultdict(list)
    for (draw, _), value in table.items():
        if len(value) == 2:
            clusters[draw].append((value["old"], value[active]))
    if not clusters:
        return {"pairs": 0, "draws": 0}

    def metrics(items):
        summarize = {}
        for column in ("arrival_s", "margin_wh"):
            baseline, new = (median(abs(pair[i]["error_" + column]) for pair in items) for i in (0, 1))
            summarize[column] = {"old": baseline, "corrected": new,
                                 "relative_reduction": 1-new/baseline if baseline else None,
                                 "absolute_reduction": baseline-new}
        return summarize

    cluster_rows = [clusters[key] for key in sorted(clusters)]
    results = metrics([item for group in cluster_rows for item in group])
    rng = random.Random(seed)
    boot = [metrics([item for group in rng.choices(cluster_rows, k=len(cluster_rows)) for item in group])
            for _ in range(repetitions)]
    for name, data in results.items():
        ratios = [group[name]["relative_reduction"] for group in boot if group[name]["relative_reduction"] is not None]
        data["relative_reduction_ci"] = [percentile(ratios, .025), percentile(ratios, .975)]
    return {"pairs": sum(map(len, cluster_rows)), "draws": len(clusters), **results}


def join(seal, outcomes, capacity, reserve):
    actual = {row["id"]: row for row in outcomes}
    if len(actual) != len(outcomes) or set(actual) != {row["id"] for row in seal["plans"]}:
        raise ValueError("planned and observed cases disagree")
    seen = set()
    rows = []
    for predicted in seal["predictions"]:
        case, name = predicted["case"], predicted["method"]
        if (case, name) in seen:
            raise ValueError("duplicate forecast label")
        seen.add((case, name))
        row = actual[case]
        measured = row["physical"] if row["status"] == "valid" else {}
        elapsed, margin = measured.get("arrival_s"), measured.get("minimum_wh")
        actual_arrival = elapsed-row["issue_s"] if elapsed is not None else None
        actual_margin = margin-reserve if margin is not None else None
        pred_arrival = predicted["elapsed_s"]
        pred_margin = predicted["min_wh"]-reserve
        out = {"case": case, "draw": row["draw"], "arm": row["arm"], "condition": row["condition"],
               "scope": row["scope"], "issue_s": row["issue_s"], "budget_s": row["budget_s"], "method": name,
               "initial_soc": row["initial_soc"], "status": row["status"], "route": row["route"]["id"],
               "metres": row["route"]["metres"], "fore_route_moves": len(row["route"]["edges"]),
               "wait_s": measured.get("wait_s"), "stopped_s": row.get("summary", {}).get("stopped_seconds"),
               "internal_s": row.get("summary", {}).get("internal_seconds"),
               "pred_time": pred_arrival <= row["budget_s"], "pred_reserve": pred_margin >= 0,
               "actual_time": None if actual_arrival is None else actual_arrival <= row["budget_s"],
               "actual_reserve": None if actual_margin is None else actual_margin >= 0,
               "padding_s": predicted["padding_s"], "coverage": predicted["coverage"],
               "observed_terminal_clipped": measured.get("clipped_steps"), "depleted": measured.get("tripinfo_depleted"),
               }
        out["pred_joint"] = out["pred_time"] and out["pred_reserve"]
        out["actual_joint"] = None if actual_arrival is None else out["actual_time"] and out["actual_reserve"]
        comparisons = {
            "arrival_s": (pred_arrival, actual_arrival), "margin_wh": (pred_margin, actual_margin),
            "margin_soc_pp": (100*pred_margin/capacity, None if actual_margin is None else 100*actual_margin/capacity),
            "gross_wh": (predicted["gross_wh"], measured.get("gross_wh")),
            "regen_wh": (predicted["regen_wh"], measured.get("regenerated_wh")),
            "net_wh": (predicted["net_wh"], measured.get("net_wh")),
            "peak_wh": (predicted["peak_wh"], measured.get("peak_wh")),
            "terminal_wh": (predicted["final_wh"], measured.get("terminal_capacity_wh")),
        }
        for variable, (a,b) in comparisons.items():
            out["pred_"+variable] = a
            out["actual_"+variable] = b
            out["error_"+variable] = None if b is None else a-b
        rows.append(out)
    for row in outcomes:
        if row["status"] in {"no_witness", "resource_limit"}:
            rows.append({"case": row["id"], "draw": row["draw"], "arm": row["arm"], "condition": row["condition"],
                         "scope": row["scope"], "method": row["method"], "status": row["status"]})
    return rows


def aggregate(rows):
    groups = defaultdict(list)
    for row in rows:
        for facet, category in (("overall", "all"), ("condition", row["condition"]), ("arm", row["arm"]),
                                ("budget_s", str(row.get("budget_s", "unknown"))),
                                ("issue_s", str(row.get("issue_s", "unknown")))):
            groups[(row["scope"], row["method"], facet, category)].append(row)
    bins = []
    for (scope, method, facet, category), cases in sorted(groups.items()):
        bins.append({"scope": scope, "method": method, "facet": facet, "category": category,
                     "sample_flow": dict(Counter(row["status"] for row in cases)),
                     "draws": len({row["draw"] for row in cases}),
                     "errors": {key: errors([row["error_"+key] for row in cases if row.get("error_"+key) is not None])
                                for key in ("arrival_s", "margin_wh", "margin_soc_pp", "gross_wh", "regen_wh",
                                            "net_wh", "peak_wh", "terminal_wh")},
                     "confusion": {key: confusion(cases, key) for key in ("time", "reserve", "joint")}})
    return bins
