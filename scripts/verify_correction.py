"""Independently reconcile the headline manuscript inputs using the compact case and timing logs."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median


def read_csv(folder, name):
    with (folder / "source" / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def read_json(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def main():
    folder = Path(__file__).resolve().parents[1] / "results" / "corrected"
    cases = [r for r in read_csv(folder, "route_cases") if r["scope"] == "fixed"]
    old = [r for r in cases if r["method"] == "old"]
    new = [r for r in cases if r["method"] == "historical_motion"]
    if Counter(r["case"] for r in old) != Counter(r["case"] for r in new):
        raise ValueError("headlines must use the same fixed-route cases")
    valid = [r for r in new if r["status"] == "valid"]
    counts = Counter((r["pred_joint"], r["actual_joint"]) for r in valid)
    misses = [r for r in valid if (r["pred_joint"], r["actual_joint"]) == ("True", "False")]
    timings = read_json(folder, "timings")
    jobs = defaultdict(dict)
    for row in timings["rows"]:
        if row["status"] != "ok":
            raise ValueError("reconcile any failed jobs before using the full planned denominator")
        if row["family"] == "synthetic":
            key = ("synthetic", row["case"]["id"], "localized", row["repeat"])
        else:
            key = ("realistic", row["id"], row["scope"], row["repeat"])
        jobs[key][row["method"]] = row
    pairs = defaultdict(lambda: defaultdict(list))
    phase_comparisons = 0
    for (family, case, scope, _), methods in jobs.items():
        repair, full = (methods[m] for m in ("DART-EV", "FULL-K"))
        if family == "synthetic":
            seed = repair["case"]["seed"]
            phase_comparisons += (len(methods) - 1) * len(repair["metrics"]["rows"])
            values = []
            for job in (repair, full):
                phase = next(r for r in job["metrics"]["rows"] if r["phase"] == scope)
                values.append(phase["diff_ns"] + phase["update_ns"])
            pairs[(family, scope, "update")][seed].append(values[1] / values[0])
        else:
            phase_comparisons += len(methods) - 1
            update, pipeline = [], []
            for job in (repair, full):
                m = job["metrics"]
                elapsed = m["patch_ms"] + m["update_ms"]
                update.append(elapsed)
                pipeline.append(elapsed + job["forecast_update_ms"] + m["query_ms"] + m["query_serialization_ms"])
            for endpoint, (repair_time, full_time) in (("update", update), ("pipeline", pipeline)):
                pairs[(family, scope, endpoint)][case].append(full_time / repair_time)

    def speed_ratio(family, scope, endpoint):
        return f"{median(median(cluster) for cluster in pairs[family,scope,endpoint].values()):.3g}"

    def median_error(rows, measurement, digits):
        return f"{median(abs(float(r['error_' + measurement])) for r in rows if r['status']=='valid'):.{digits}g}"

    geo = read_json(folder, "network_display")
    verification = read_json(folder, "verification")
    claimed = read_json(folder, "manuscript_numbers")
    expected = {
        "OldTime": median_error(old, "arrival_s", 4),
        "NewTime": median_error(new, "arrival_s", 3),
        "OldMargin": median_error(old, "margin_wh", 3),
        "NewMargin": median_error(new, "margin_wh", 3),
        "FixedCount": len(new),
        "PhysicalCount": len(valid),
        "TruePositive": counts["True", "True"],
        "FalsePositive": counts["True", "False"],
        "TrueNegative": counts["False", "False"],
        "FalseNegative": counts["False", "True"],
        "DrawCount": len({r["draw"] for r in valid}),
        "RoadCount": f"{geo['n_roads']:,}",
        "TurnCount": f"{geo['n_turns']:,}",
        "VEDCount": len(read_csv(folder, "measured_ev")),
        "BenchmarkCount": len(timings["rows"]),
        "ComparisonCount": phase_comparisons,
        "SyntheticRatio": speed_ratio("synthetic", "localized", "update"),
        "LocalIndexRatio": speed_ratio("realistic", "localized", "update"),
        "LocalPipelineRatio": speed_ratio("realistic", "localized", "pipeline"),
        "BroadPipelineRatio": speed_ratio("realistic", "broad", "pipeline"),
        "RandomBatchCount": f"{verification['model']['randomized']['batches']:,}",
        "MissPredMargin": f"{median(float(r['pred_margin_wh']) for r in misses):.0f}",
        "MissMarginHigh": f"{max(float(r['actual_margin_wh']) for r in misses):.0f}",
        "MissMarginLow": f"{min(float(r['actual_margin_wh']) for r in misses):.0f}",
        "MissGrossMin": f"{min(-float(r['error_gross_wh']) for r in misses):.0f}",
    }
    if expected != claimed:
        differences = {k: (v, claimed.get(k)) for k, v in expected.items() if v != claimed.get(k)}
        raise ValueError(f"independent manuscript values disagree: {differences}")
    tex = (folder / "manuscript_numbers.tex").read_text(encoding="utf-8")
    for key, value in expected.items():
        if rf"\newcommand{{\{key}}}{{{value}}}" not in tex.splitlines():
            raise ValueError(f"LaTeX numeric value differs for {key}")
    print(json.dumps({"manuscript_fields": len(expected), "timing_processes": len(timings["rows"]),
                      "fixed_cases": len(valid), "phase_comparisons": phase_comparisons}, sort_keys=True))


if __name__ == "__main__":
    main()
