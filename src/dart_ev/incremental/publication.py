"""Numerical summaries, deterministic publication displays, and compact reproduction."""

from collections import Counter, defaultdict
import csv
from pathlib import Path
import random
from statistics import median, quantiles

from .benchmark import METHODS, PHASES, load_protocol
from .schema import checksum, digest, read, write


def group(rows, key):
    buckets = defaultdict(list)
    for row in rows:
        buckets[key(row)].append(row)
    return buckets


def percentile(values, q):
    if len(values) < 2:
        return values[0] if values else None
    return quantiles(values, n=200, method="inclusive")[int(q * 2) - 1]


def _verify_panel(raw, config, protocol):
    settings = config["benchmark"]
    cases = {row["id"]: row for row in settings["cases"]}
    expected = {(case, repeat, method) for case in cases for repeat in range(settings["repetitions"]) for method in METHODS}
    jobs = raw["jobs"]
    covered = {(row["case"], row["repeat"], row["method"]) for row in jobs}
    if covered != expected or len(jobs) != len(expected) or raw["protocol_sha256"] != digest(protocol):
        raise ValueError("performance panel and protocol differ")
    comparisons = 0
    for repeats in group(jobs, lambda row: (row["case"], row["repeat"])).values():
        complete = [row for row in repeats if row["status"] == "ok"]
        if not complete:
            continue
        first = complete[0]
        for job in complete:
            if tuple(row["phase"] for row in job["rows"]) != PHASES:
                raise ValueError("benchmark patch sequence differs")
            for name in ("input_sha256", "initial_thresholds_sha256", "arcs", "states", "sites", "k"):
                if job[name] != first[name]:
                    raise ValueError(f"benchmark mismatch in {name}")
            for left, right in zip(job["rows"], first["rows"], strict=True):
                for name in ("thresholds_sha256", "query_thresholds_sha256", "changed_arcs", "changed_terminals"):
                    if left[name] != right[name]:
                        raise ValueError(f"benchmark mismatch in {name}")
                if left["changed_signatures"] > left["recomputed"] or left["recomputed"] > job["states"]:
                    raise ValueError("invalid repair recomputation statistics")
                if job["method"] != first["method"]:
                    comparisons += 1
        by_method = {job["method"]: job for job in complete}
        if {"FULL-K", "DART-EV"} <= by_method.keys():
            for a, b in zip(by_method["FULL-K"]["rows"], by_method["DART-EV"]["rows"], strict=True):
                if a["retained_witness_sha256"] != b["retained_witness_sha256"]:
                    raise ValueError("compressed witness identities differ from full rebuild")
    return {"planned_jobs": len(expected), "completed_jobs": sum(job["status"] == "ok" for job in jobs),
            "matched_threshold_comparisons": comparisons, "job_statuses": dict(Counter(row["status"] for row in jobs))}


def _benchmark_summary(raw, config):
    cases = {row["id"]: row for row in config["cases"]}
    completed = [job for job in raw["jobs"] if job["status"] == "ok"]
    all_rows, builds, pairs = [], [], []
    for job in completed:
        keys = {key: job[key] for key in ("case", "method", "repeat", "states", "arcs", "sites", "k")}
        all_rows.extend(row | keys for row in job["rows"])
        total = job["build_ns"] + job["prep_ns"] + sum(
            row["diff_ns"] + row["update_ns"] + row["query_ns"] for row in job["rows"]
        )
        builds.append(keys | {"prep_ns": job["prep_ns"], "build_ns": job["build_ns"],
                              "peak_bytes": job["process_peak_rss_bytes"], "initial_peak_bytes": job["initial_peak_rss_bytes"],
                              "amortized_total_ns": total, "amortized_per_patch_ns": total / len(PHASES)})
    for matched in group(all_rows, lambda row: (row["case"], row["repeat"], row["phase"])).values():
        indexed = {row["method"]: row for row in matched}
        if not {"DART-EV", "FULL-K"} <= indexed.keys():
            continue
        dart, full = indexed["DART-EV"], indexed["FULL-K"]
        pairs.append({
            "case": dart["case"], "repeat": dart["repeat"], "phase": dart["phase"], "seed": cases[dart["case"]]["seed"],
            "changed_arcs": dart["changed_arcs"], "physical_links_changed": dart["modified_physical_links"],
            "dart_update_ms": dart["update_ns"] / 1e6, "full_update_ms": full["update_ns"] / 1e6,
            "dart_total_ms": (dart["diff_ns"] + dart["update_ns"]) / 1e6,
            "full_total_ms": (full["diff_ns"] + full["update_ns"]) / 1e6,
            "update_ratio": full["update_ns"] / dart["update_ns"],
            "change_ratio": (full["diff_ns"] + full["update_ns"]) / (dart["diff_ns"] + dart["update_ns"]),
            "states": dart["states"], "recomputed": dart["recomputed"], "changed_signatures": dart["changed_signatures"],
            "predecessor_touches": dart["predecessor_touches"], "max_queue": dart["max_queue"],
        })
    phases = []
    rng = random.Random(config["bootstrap_seed"])
    for phase in PHASES:
        rows = [row for row in pairs if row["phase"] == phase]
        clusters = group(rows, lambda row: row["seed"])
        cluster_ratios = [median(row["change_ratio"] for row in clusters[key]) for key in sorted(clusters)]
        if not rows:
            continue
        samples = [median(rng.choices(cluster_ratios, k=len(cluster_ratios)))
                   for _ in range(config["bootstrap_repetitions"])]
        phases.append({"phase": phase, "pairs": len(rows), "seed_clusters": len(cluster_ratios),
                       "paired_e2e_ratio": median(cluster_ratios),
                       "paired_update_only_ratio": median(median(row["update_ratio"] for row in cluster)
                                                          for cluster in clusters.values()),
                       "lower_95": percentile(samples, 2.5), "upper_95": percentile(samples, 97.5),
                       "slowdowns": sum(row["change_ratio"] < 1 for row in rows),
                       "dart_median_ms": median(row["dart_total_ms"] for row in rows),
                       "dart_p90_ms": percentile([row["dart_total_ms"] for row in rows], 90),
                       "dart_p95_ms": percentile([row["dart_total_ms"] for row in rows], 95) if len(rows) >= 20 else None,
                       "full_median_ms": median(row["full_total_ms"] for row in rows),
                       "full_p90_ms": percentile([row["full_total_ms"] for row in rows], 90),
                       "full_p95_ms": percentile([row["full_total_ms"] for row in rows], 95) if len(rows) >= 20 else None})
    return {"phases": phases, "pairs": pairs, "builds": builds, "updates": all_rows}


def _application_summary(sealed, observed, traces):
    plan = sealed["plan"]
    if sealed["sha256"] != digest(plan) or any(sealed["sha256"] != body["plan_sha256"] for body in (observed, traces)):
        raise ValueError("application outputs do not bind to a common forecast plan")
    if len(observed["outcomes"]) != len(plan["plans"]):
        raise ValueError("application case count differs")
    result = {row["case_id"]: row for row in observed["outcomes"]}
    sourced = {row["case_id"]: row for row in traces["traces"]}
    output = []
    for case in plan["plans"]:
        actual = result[case["case_id"]]
        row = {key: case.get(key) for key in (
            "case_id", "draw", "arm", "issue_s", "condition", "origin", "site", "desired_rank",
            "battery_wh", "forecast_threshold_wh", "predicted_margin_wh", "predicted_feasible", "predicted_arrival_s",
        )} | {"status": actual["status"], "attempt_scheduled": case["status"] == "planned"}
        if actual["status"] == "valid":
            trace = sourced[case["case_id"]]
            seen = min(case["battery_wh"], trace["terminal"][1], *(tick[2] for tick in trace["ticks"]))
            experienced = seen >= case["reserve_wh"] and trace["terminal"][0] <= case["deadline_s"]
            if (experienced != actual["experienced_feasible"] or trace["terminal"][0] != actual["actual_arrival_s"]
                    or abs(seen - case["reserve_wh"] - actual["actual_margin_wh"]) > .002):
                raise ValueError("compact trace and classification mismatch")
            row |= {
                "experienced_feasible": experienced, "reserve_failed": seen < case["reserve_wh"],
                "arrived_after_deadline": trace["terminal"][0] > case["deadline_s"],
                "actual_margin_wh": actual["actual_margin_wh"], "actual_arrival_s": actual["actual_arrival_s"],
                "arrival_error_s": case["predicted_arrival_s"] - actual["actual_arrival_s"],
                "margin_error_wh": case["predicted_margin_wh"] - actual["actual_margin_wh"],
                "fixed_trace_threshold_wh": actual["trace_threshold_wh"],
                "forecast_grid_padding_s": case["predicted_arrival_s"] - case["issue_s"] - trace["unrounded_model_motion_s"],
                "unrounded_model_motion_s": trace["unrounded_model_motion_s"],
            }
        output.append(row)
    resolved = [row for row in output if row["status"] == "valid"]
    if set(sourced) != {row["case_id"] for row in resolved}:
        raise ValueError("compact trace coverage differs")
    summaries = []
    for scope, cohort in [("overall", output), *sorted(group(output, lambda row: row["arm"]).items())]:
        actual = [row for row in cohort if row["status"] == "valid"]
        attempted = [row for row in cohort if row["attempt_scheduled"]]
        false_feasible = sum(row["predicted_feasible"] and not row["experienced_feasible"] for row in actual)
        false_infeasible = sum(not row["predicted_feasible"] and row["experienced_feasible"] for row in actual)
        unknown = len(attempted) - len(actual)
        denominator = len(attempted)
        summaries.append({
            "scope": scope, "slots": len(cohort), "routed": denominator, "valid": len(actual),
            "no_route": len(cohort) - denominator, "unknown": unknown,
            "predicted_yes": sum(bool(row["predicted_feasible"]) for row in attempted),
            "actual_yes": sum(row["experienced_feasible"] for row in actual),
            "false_feasible": false_feasible, "false_infeasible": false_infeasible,
            "error_rate_lower": (false_feasible + false_infeasible) / denominator if denominator else None,
            "error_rate_upper": (false_feasible + false_infeasible + unknown) / denominator if denominator else None,
            "arrival_medae_s": median([abs(row["arrival_error_s"]) for row in actual]) if actual else None,
            "margin_medae_wh": median([abs(row["margin_error_wh"]) for row in actual]) if actual else None,
            "median_grid_padding_s": median([row["forecast_grid_padding_s"] for row in actual]) if actual else None,
            "median_signed_margin_error_wh": median([row["margin_error_wh"] for row in actual]) if actual else None,
        })
    maps = [row | {"k1_wh": row["thresholds_wh"][0] if row["thresholds_wh"] else None,
                   "k2_wh": row["thresholds_wh"][1] if len(row["thresholds_wh"]) > 1 else None} for row in plan["maps"]]
    return {"summary": summaries, "outcomes": output, "maps": maps, "updates": plan["updates"], "sites": plan["sites"],
            "forecasts": plan["forecasts"]}


def csv_file(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _table(path, title, labels, rows, note):
    header = "| " + " | ".join(labels) + " |"
    lines = [f"# {title}", "", header, "| " + " | ".join("---" for _ in labels) + " |"]
    lines.extend("| " + " | ".join(str(value) for value in row) + " |" for row in rows)
    lines.extend(["", note, ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("\n".join(lines).encode("utf-8"))


def tables(output, exact, audit, bench, app):
    folder = output / "tables"
    _table(folder / "T01_exactness.md", "Exactness checks", ["Check", "Verified"],
           [("Compact, direct and forward inverses", exact["exhaustive"]["inverse_comparisons"]),
            ("Exhaustive time-expanded graphs", exact["exhaustive"]["graphs"]),
            ("Random graphs", exact["randomized"]["graphs"]), ("Random batches", exact["randomized"]["batches"]),
            ("Model witnesses", exact["exhaustive"]["witnesses"] + exact["randomized"]["witnesses"]),
            ("Matched full/repair patch comparisons", audit["matched_threshold_comparisons"])],
           "Graph checks compare exact threshold values and witnesses. Cross-algorithm performance checks run outside timing.")
    _table(folder / "T02_latency.md", "Matched update latency", ["Patch", "Pairs", "DART median/p90 (ms)",
           "FULL-K median/p90 (ms)", "Cluster median ratio [95% interval]", "DART slowdowns"],
           [(r["phase"], r["pairs"], f"{r['dart_median_ms']:.3f}/{r['dart_p90_ms']:.3f}",
             f"{r['full_median_ms']:.3f}/{r['full_p90_ms']:.3f}",
             f"{r['paired_e2e_ratio']:.2f} [{r['lower_95']:.2f}, {r['upper_95']:.2f}]", r["slowdowns"])
            for r in bench["phases"]], "End to end includes patch creation, validation and index update. Ratios above one favor repair.")
    builds = group(bench["builds"], lambda x: (x["case"], x["method"]))
    _table(folder / "T03_scalability.md", "Build and peak memory", ["Case", "Method", "States", "Arcs", "Sites", "k",
           "Build median (ms)", "Peak median (MiB)", "Amortized per patch (ms)"],
           [(case, method, rows[0]["states"], rows[0]["arcs"], rows[0]["sites"], rows[0]["k"],
             f"{median([r['build_ns'] for r in rows])/1e6:.2f}",
             f"{median([r['peak_bytes'] for r in rows])/2**20:.1f}",
             f"{median([r['amortized_per_patch_ns'] for r in rows])/1e6:.2f}")
            for (case, method), rows in sorted(builds.items())],
           "Lifetime process peak includes the runtime, graph, labels, patch allocation, queries and consistency fingerprinting.")
    groups = group(bench["pairs"], lambda x: x["phase"])
    _table(folder / "T04_affected_states.md", "Repair propagation", ["Patch", "Median arc edits", "Median states recomputed",
           "Median signatures changed", "Median predecessor touches", "Max queue"],
           [(phase, median([r["changed_arcs"] for r in pairs]), median([r["recomputed"] for r in pairs]),
             median([r["changed_signatures"] for r in pairs]), median([r["predecessor_touches"] for r in pairs]),
             max(r["max_queue"] for r in pairs)) for phase, pairs in groups.items()],
           "The precedence queue recomputes a marked state even if its retained signature stays unchanged.")
    _table(folder / "T05_sumo_validation.md", "Casablanca matched replay", ["Arm", "Slots", "Valid", "No route", "Unknown",
           "Forecast feasible", "Experienced feasible", "False feasible", "False infeasible",
           "Median absolute arrival error (s)", "Median absolute margin error (Wh)"],
           [(r["scope"], r["slots"], r["valid"], r["no_route"], r["unknown"], r["predicted_yes"], r["actual_yes"],
             r["false_feasible"], r["false_infeasible"],
             f"{r['arrival_medae_s']:.1f}", f"{r['margin_medae_wh']:.1f}") for r in app["summary"]],
           "The classification is descriptive over directly simulated, routed slots. No-route slots lack a physical counterfactual.")
    groups = group(app["maps"], lambda x: (x["issue_s"], x["arm"]))
    _table(folder / "T06_access.md", "Distinct-site charging access", ["Issue (s)", "Arm", "Origin-draws",
           "k=1 finite", "k=2 finite", "Median finite k=1 (Wh)", "Median finite k=2 (Wh)"],
           [(issue, arm, len(rows), len(k1 := [r["k1_wh"] for r in rows if r["k1_wh"] is not None]),
             len(k2 := [r["k2_wh"] for r in rows if r["k2_wh"] is not None]),
             median(k1) if k1 else "—", median(k2) if k2 else "—") for (issue, arm), rows in sorted(groups.items())],
           "Access refers to frozen deterministic forecasts and the same absolute deadline at both issue times.")


def report(root, target=None):
    from .plots import figures

    root = Path(root).resolve()
    release = root / "results/final"
    if target is None:
        target = release / "reproduced" if (release / "output_manifest.json").exists() else release
    output = Path(target)
    config, protocol = load_protocol(root, "configs/experiment.yaml")
    exact = read(release / "verification/model_exactness.json")
    timings = read(release / "benchmark_timings.json")
    audit = _verify_panel(timings, config, protocol)
    bench = _benchmark_summary(timings, config["benchmark"])
    sealed = read(release / "application_plan.json")
    observed = read(release / "application_outcomes.json")
    import gzip
    import json

    with gzip.open(release / "verification/application_trace_samples.json.gz", "rt", encoding="utf-8") as stream:
        traces = json.load(stream)
    app = _application_summary(sealed, observed, traces)
    write(output / "benchmark_summary.json", {"verification": audit, "phases": bench["phases"]})
    write(output / "application_summary.json", {"summary": app["summary"], "verified_forecasts": len(traces["forecasts"])})
    assets = {
        "performance_pairs": bench["pairs"], "performance_builds": bench["builds"],
        "performance_updates": bench["updates"], "application_cases": app["outcomes"],
        "charging_access": app["maps"], "application_repairs": app["updates"],
    }
    for name, rows in assets.items():
        csv_file(output / "source" / (name + ".csv"), rows)
    tables(output, exact, audit, bench, app)
    with gzip.open(release / "verification/application_geometry.json.gz", "rt", encoding="utf-8") as stream:
        geometry = json.load(stream)
    figures(output, exact, bench, app, geometry)
    return audit | {"application_valid": app["summary"][0]["valid"], "application_slots": app["summary"][0]["slots"]}


def reproduce(root, config_path):
    root = Path(root).resolve()
    _, protocol = load_protocol(root, config_path)
    result_dir = root / "results/final"
    manifest = read(result_dir / "output_manifest.json")
    if manifest["protocol_sha256"] != digest(protocol):
        raise ValueError("release does not match the immutable protocol")
    for name, record in manifest["files"].items():
        path = root / name
        if not path.is_file() or path.stat().st_size != record["bytes"] or checksum(path) != record["sha256"]:
            raise ValueError(f"packaged evidence mismatch: {name}")
    repro = result_dir / "reproduced"
    summary = report(root, repro)
    exact = sorted([*repro.glob("*.json"), *repro.glob("tables/*.md"), *repro.glob("source/*.csv")])
    for result in exact:
        if checksum(result) != checksum(result_dir / result.relative_to(repro)):
            raise ValueError(f"numerical reproduction differs: {result.name}")
    for result in repro.glob("figures/*"):
        if result.stat().st_size < 1000:
            raise ValueError(f"missing regenerated figure: {result.name}")
    return summary | {"manifest_files": len(manifest["files"]), "numeric_files_exact": len(exact),
                      "regenerated_figure_files": len(list(repro.glob("figures/*")))}
