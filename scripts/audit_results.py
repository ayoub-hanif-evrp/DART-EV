"""Independently cross-check packaged primary results, with optional raw XML readback."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from dart_ev.incremental.benchmark import load_protocol
from dart_ev.incremental.schema import read, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-raw", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config, _ = load_protocol(root, "configs/experiment.yaml")
    output = root / "results/final"
    raw = read(output / "benchmark_timings.json")
    bench = read(output / "benchmark_summary.json")
    pairs = defaultdict(dict)
    seeds = {row["id"]: row["seed"] for row in config["benchmark"]["cases"]}
    for job in raw["jobs"]:
        if job["status"] != "ok" or job["method"] not in {"FULL-K", "DART-EV"}:
            continue
        update = next(row for row in job["rows"] if row["phase"] == "localized")
        pairs[job["case"], job["repeat"]][job["method"]] = update["diff_ns"] + update["update_ns"]
    clusters = defaultdict(list)
    for (case, _), pair in pairs.items():
        if pair.keys() == {"FULL-K", "DART-EV"}:
            clusters[seeds[case]].append(pair["FULL-K"] / pair["DART-EV"])
    result = median(median(values) for values in clusters.values())
    primary = next(row for row in bench["phases"] if row["phase"] == "localized")
    if primary["paired_e2e_ratio"] != result:
        raise ValueError("publication primary benchmark statistic differs")
    plan = read(output / "application_plan.json")["plan"]
    observed = {row["case_id"]: row for row in read(output / "application_outcomes.json")["outcomes"]}
    predicted = {row["case_id"]: row.get("predicted_feasible") for row in plan["plans"]}
    confusion = Counter((predicted[ident], row["experienced_feasible"]) for ident, row in observed.items()
                        if row["status"] == "valid")
    validation = read(output / "application_summary.json")["summary"][0]
    if (validation["false_feasible"], validation["false_infeasible"], validation["valid"]) != (
        confusion[True, False], confusion[False, True], sum(confusion.values())
    ):
        raise ValueError("publication SUMO confusion matrix differs")
    if args.with_raw:
        from dart_ev.incremental.independent_audit import audit_raw

        print(audit_raw(root, config))
    receipt = {
        "localized_pair_ratio": result, "seed_clusters": len(clusters), "valid_sumo": sum(confusion.values()),
        "forecast_label_counts": [{"predicted": p, "observed": o, "n": n} for (p, o), n in sorted(confusion.items())],
    }
    target = output / "verification/compact_audit.json"
    if (output / "output_manifest.json").exists():
        if read(target) != receipt:
            raise ValueError("sealed compact audit differs from recalculated results")
    else:
        write(target, receipt)
    print(f"Verified primary paired ratio on {len(clusters)} clusters and {sum(confusion.values())} physical outcomes")


if __name__ == "__main__":
    main()
