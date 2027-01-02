"""Final scientific revision: validation, reanalysis and additional simulation.

Historical deposits are read and never rewritten. The core algorithm and energy
model are unchanged. New traffic seeds are frozen before any new held-out
outcome is observed.
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from dart_ev.flagship.final_scientific_experiments import (
    LIMITS,
    LIMITS_FINE,
    LIMITS_LONG,
)
from dart_ev.flagship.final_scientific_sumo import FOLLOW_UP, _replay_config
from dart_ev.flagship.final_scientific_validation import (
    CAPACITY_WH,
    ISSUE,
    PLACEMENT_SEED,
    RESERVE_WH,
    TICKS,
)
from dart_ev.flagship.fresh_graph import (
    compare_representations,
    expand_fresh,
    reachable_representation,
)
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.independent_forward import replay_witness
from dart_ev.flagship.io_lf import sha256_file, sha256_lf_normalized, write_lf_json
from dart_ev.flagship.reviewer_extension import COMPLEMENT_BLOCKS, K, _load_frozen, fields_for_trace
from dart_ev.flagship.reviewer_followup import _outcome_row
from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.index import Index
from dart_ev.incremental.schema import checksum, read
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.models import snap
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, graph_signature
from dart_ev.realism.package2_campaign import _site_topology, build_context
from dart_ev.realism.release_study import archive_root
from dart_ev.realism.replay import run_controls, run_probes

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / "configs" / "flagship" / "final_revision"
OUT = ROOT / "results" / "flagship" / "final_revision"
RAW = ROOT / "tmp" / "final-revision-sumo"
FOLLOW = ROOT / "results" / "flagship" / "reviewer_followup"
FOLLOW_CFG = ROOT / "configs" / "flagship" / "reviewer_followup"
REVIEW2 = ROOT / "results" / "flagship" / "review2"
CATALOG = ROOT / "results"

PHASES = (0, 10, 12, 13, 14, 15, 20, 29, 30)
STEPS = (1, 2, 5)
SITES = (3, 25)
QUERIES = (4, 8)
MATERIALIZED = 8
MARGINS = (0, 25, 50, 100, 150)
CHARGES = (1742.0, 1800.0, 1900.0, 2000.0, 26800.0)
SMALL_GAPS = (25.0, 50.0, 100.0)
EXPECTED_GAPS = {
    "normal": {"n": 22, "median": 229.3},
    "rush_hour": {"n": 21, "median": 237.2},
    "combined": {"n": 43, "median": 237.2},
}
EXPECTED_REVERSAL_GAPS = (20.4, 47.3, 64.7, 67.2)
EXPECTED_SECOND = {
    1742.0: (0, 0, 0),
    1800.0: (4, 4, 2),
    1900.0: (12, 9, 4),
    2000.0: (19, 13, 5),
    26800.0: (21, 13, 5),
}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _write_csv(path: Path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def _read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _machine():
    extra = {}
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json)"],
            text=True, timeout=20,
        )
        extra = json.loads(out)
    except Exception:
        extra = {"note": "Win32_Processor query unavailable"}
    ram = None
    try:
        ram_out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
            text=True, timeout=20,
        )
        ram = int(ram_out.strip())
    except Exception:
        ram = None
    sumo = None
    try:
        sumo = subprocess.check_output(["sumo", "--version"], text=True, timeout=20).splitlines()[0]
    except Exception:
        sumo = "unavailable"
    return {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_platform": platform.processor() or "unknown",
        "cpu_observed": extra,
        "logical_processors": os.cpu_count(),
        "ram_bytes": ram,
        "sumo": sumo,
        "timer": "perf_counter_ns",
        "worker_threads": {
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        },
        "observed_at": _now(),
    }


def _pad(values, k=K):
    out = list(values)[:k]
    while len(out) < k:
        out.append(None)
    return out


def _limits_for_step(step):
    if step in (1, 2):
        return dict(LIMITS_FINE)
    return dict(LIMITS)


def _quartiles(values):
    if not values:
        return {"n": 0, "min": None, "q1": None, "median": None, "q3": None, "max": None,
                "mean": None, "iqr": None}
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        q1 = q3 = xs[0]
    else:
        q1, _, q3 = statistics.quantiles(xs, n=4, method="inclusive")
    return {
        "n": len(xs),
        "min": xs[0],
        "q1": q1,
        "median": statistics.median(xs),
        "q3": q3,
        "max": xs[-1],
        "mean": statistics.fmean(xs),
        "iqr": q3 - q1,
    }


def _bootstrap_mean(values, repetitions, seed):
    if not values:
        return {"n": 0, "mean": None, "ci_low": None, "ci_high": None}
    rng = random.Random(seed)
    xs = [float(v) for v in values]
    means = []
    for _ in range(repetitions):
        sample = [xs[rng.randrange(len(xs))] for _ in xs]
        means.append(statistics.fmean(sample))
    means.sort()
    lo = means[int(0.025 * repetitions)]
    hi = means[min(repetitions - 1, int(0.975 * repetitions))]
    return {"n": len(xs), "mean": statistics.fmean(xs), "ci_low": lo, "ci_high": hi}


def _round1(value):
    if value is None:
        return None
    return round(float(value) + 1e-12, 1)


def freeze():
    protocol_path = CFG / "protocol.json"
    protocol = _read_json(protocol_path)
    n_cfg = (
        len(protocol["correctness"]["sites"])
        * len(protocol["correctness"]["steps_s"])
        * len(protocol["correctness"]["queries"])
        * len(protocol["correctness"]["blocks"])
        * len(protocol["correctness"]["phases"])
    )
    if n_cfg != 432:
        raise SystemExit(f"correctness design is {n_cfg}, expected 432")
    seeds = []
    for row in protocol["traffic_realizations"]["realizations"]:
        seeds.extend([
            row["normal_demand_seed"], row["normal_simulation_seed"],
            row["rush_hour_demand_seed"], row["rush_hour_simulation_seed"],
        ])
    if len(seeds) != len(set(seeds)):
        raise SystemExit("realization seeds are not unique")
    excluded = set(protocol["traffic_realizations"]["excluded_seeds"])
    if excluded.intersection(seeds):
        raise SystemExit("realization seeds collide with excluded historical seeds")
    if any(sim != demand + 1 for row in protocol["traffic_realizations"]["realizations"]
           for demand, sim in (
               (row["normal_demand_seed"], row["normal_simulation_seed"]),
               (row["rush_hour_demand_seed"], row["rush_hour_simulation_seed"]),
           )):
        raise SystemExit("simulation seed must equal demand seed plus one")
    manifest_path = CFG / "manifest.json"
    if manifest_path.exists():
        existing = _read_json(manifest_path)
        if existing.get("protocol_sha256") != sha256_lf_normalized(protocol_path):
            raise SystemExit("frozen protocol hash changed; refuse to rewrite the freeze")
        print("already frozen", existing["frozen_at"])
        return existing
    payload = {
        "frozen_at": _now(),
        "status": "frozen-before-new-outcomes",
        "protocol_sha256": sha256_lf_normalized(protocol_path),
        "traces_sha256": sha256_file(ROOT / "configs/flagship/reviewer_extension/traces.json"),
        "sealed_sha256": sha256_lf_normalized(FOLLOW_CFG / "sumo_cases_sealed.json"),
        "pairs_derived_sha256": sha256_file(REVIEW2 / "tables" / "pairs_derived.csv"),
        "grid_rows_sha256": sha256_file(FOLLOW / "grids" / "rows.jsonl"),
        "n_correctness_configurations": 432,
        "seeds": protocol["traffic_realizations"]["realizations"],
        "machine": _machine(),
        "protocol": protocol,
        "forecast_leakage_rule": (
            "Held-out demand and simulation seeds do not rebuild the fitted forecast. "
            "Prescribed routes remain the sealed forecast witnesses."
        ),
    }
    write_lf_json(manifest_path, payload)
    print("frozen", payload["frozen_at"])
    return payload


def _require_frozen():
    manifest = CFG / "manifest.json"
    if not manifest.exists():
        raise SystemExit("protocol is not frozen")
    payload = _read_json(manifest)
    if payload.get("protocol_sha256") != sha256_lf_normalized(CFG / "protocol.json"):
        raise SystemExit("protocol hash does not match the freeze")
    return payload


def _gap_panel(rows, label):
    complete = [row for row in rows if row.get("q2_wh") is not None]
    missing = [row for row in rows if row.get("q2_wh") is None]
    gaps = [row["gap_wh"] for row in complete]
    summary = _quartiles(gaps)
    summary.update({
        "panel": label,
        "n_observations": len(rows),
        "n_complete_pairs": len(complete),
        "n_missing_second": len(missing),
        "n_gap_le_25": sum(1 for g in gaps if g <= 25.0),
        "n_gap_le_50": sum(1 for g in gaps if g <= 50.0),
        "n_gap_le_100": sum(1 for g in gaps if g <= 100.0),
        "label": "reanalyzed",
    })
    return summary, complete, missing


def analyze_gaps():
    _require_frozen()
    out = OUT / "gaps"
    out.mkdir(parents=True, exist_ok=True)
    derived = _read_csv(REVIEW2 / "tables" / "pairs_derived.csv")
    sealed = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    pair_rows = []
    for row in derived:
        gap = float(row["rank2_threshold_wh"]) - float(row["rank1_threshold_wh"])
        pair_rows.append({
            "panel": "original_600s_sumo",
            "origin": row["origin"],
            "condition": row["condition"],
            "q1_wh": float(row["rank1_threshold_wh"]),
            "q2_wh": float(row["rank2_threshold_wh"]),
            "gap_wh": gap,
            "e1_wh": float(row["rank1_required_wh"]),
            "e2_wh": float(row["rank2_required_wh"]),
            "reversal": row["simulated_order_reversal"] == "True",
            "label": "reanalyzed",
        })
    original_obs = []
    cases = {(case["origin"], case["condition"], case["rank"]): case for case in sealed["cases"]}
    for origin in sorted({case["origin"] for case in sealed["cases"]}):
        for condition in ("normal", "rush_hour"):
            first = cases[(origin, condition, 1)]
            second = cases[(origin, condition, 2)]
            original_obs.append({
                "condition": condition,
                "q2_wh": None if second["status"] != "sealed" else second["threshold_wh"],
                "gap_wh": None if second["status"] != "sealed" or first["status"] != "sealed"
                else second["threshold_wh"] - first["threshold_wh"],
            })
    summaries = []
    discrepancies = []
    for cond, expected in (("normal", EXPECTED_GAPS["normal"]), ("rush_hour", EXPECTED_GAPS["rush_hour"])):
        summary, _, _ = _gap_panel([r for r in original_obs if r["condition"] == cond], f"original_600s_{cond}")
        summaries.append(summary)
        if summary["n_complete_pairs"] != expected["n"] or _round1(summary["median"]) != expected["median"]:
            discrepancies.append({
                "kind": "expected_gap",
                "condition": cond,
                "expected": expected,
                "observed_n": summary["n_complete_pairs"],
                "observed_median": summary["median"],
            })
    summary, _, _ = _gap_panel(original_obs, "original_600s_combined")
    summaries.append(summary)
    if summary["n_complete_pairs"] != 43 or _round1(summary["median"]) != 237.2:
        discrepancies.append({"kind": "expected_gap", "condition": "combined", "observed": summary})

    reversals = [row for row in pair_rows if row["reversal"]]
    reversal_gaps = sorted(_round1(row["gap_wh"]) for row in reversals)
    if tuple(reversal_gaps) != tuple(sorted(EXPECTED_REVERSAL_GAPS)):
        discrepancies.append({
            "kind": "expected_reversal_gaps",
            "expected": list(EXPECTED_REVERSAL_GAPS),
            "observed": reversal_gaps,
        })

    matched = []
    by_origin = defaultdict(dict)
    for row in pair_rows:
        by_origin[row["origin"]][row["condition"]] = row
    for origin, pair in sorted(by_origin.items()):
        if "normal" in pair and "rush_hour" in pair:
            matched.append({
                "origin": origin,
                "gap_normal_wh": pair["normal"]["gap_wh"],
                "gap_rush_wh": pair["rush_hour"]["gap_wh"],
                "difference_rush_minus_normal_wh": pair["rush_hour"]["gap_wh"] - pair["normal"]["gap_wh"],
            })
    matched_summary = _quartiles([row["difference_rush_minus_normal_wh"] for row in matched])
    matched_summary.update({"panel": "original_600s_matched_traffic", "n_matched_origins": len(matched)})

    grid_rows = _read_jsonl(FOLLOW / "grids" / "rows.jsonl")
    grid_pairs = []
    for row in grid_rows:
        ranks = row.get("ranks") or []
        rec = {
            "panel": f"{row['panel']}_300s",
            "origin": row["origin"],
            "condition": row["condition"],
            "step_s": row["step_s"],
            "q1_wh": ranks[0]["threshold_wh"] if len(ranks) >= 1 else None,
            "q2_wh": ranks[1]["threshold_wh"] if len(ranks) >= 2 else None,
            "gap_wh": None if len(ranks) < 2 else ranks[1]["threshold_wh"] - ranks[0]["threshold_wh"],
            "label": "reanalyzed",
        }
        grid_pairs.append(rec)
        if rec["q2_wh"] is not None:
            rec["gap_wh"] = rec["q2_wh"] - rec["q1_wh"]

    resolution_summaries = []
    for panel in ("primary", "new_stratified"):
        for condition in ("normal", "rush_hour"):
            for step in STEPS:
                subset = [r for r in grid_pairs if r["panel"] == f"{panel}_300s"
                          and r["condition"] == condition and r["step_s"] == step]
                summary, complete, missing = _gap_panel(
                    [{"q2_wh": r["q2_wh"], "gap_wh": r["gap_wh"]} for r in subset],
                    f"{panel}_300s_{condition}_{step}s",
                )
                summary.update({"step_s": step, "condition": condition, "origin_panel": panel})
                resolution_summaries.append(summary)

    matched_resolution = []
    keyed = {(r["origin"], r["condition"], r["step_s"]): r for r in grid_pairs}
    origins = sorted({r["origin"] for r in grid_pairs})
    for origin in origins:
        for condition in ("normal", "rush_hour"):
            rows = [keyed.get((origin, condition, step)) for step in STEPS]
            if any(row is None for row in rows):
                continue
            if all(row["q2_wh"] is not None for row in rows):
                matched_resolution.append({
                    "origin": origin,
                    "condition": condition,
                    "gap_1s_wh": rows[0]["gap_wh"],
                    "gap_2s_wh": rows[1]["gap_wh"],
                    "gap_5s_wh": rows[2]["gap_wh"],
                    "gap_5s_minus_1s_wh": rows[2]["gap_wh"] - rows[0]["gap_wh"],
                })

    long_rows = _read_jsonl(FOLLOW / "grids" / "new_origins_600s.jsonl")
    long_pairs = []
    for row in long_rows:
        ranks = row.get("ranks") or []
        long_pairs.append({
            "panel": "new_stratified_600s",
            "origin": row["origin"],
            "condition": row["condition"],
            "step_s": 5,
            "q1_wh": ranks[0]["threshold_wh"] if ranks else None,
            "q2_wh": ranks[1]["threshold_wh"] if len(ranks) >= 2 else None,
            "gap_wh": None if len(ranks) < 2 else ranks[1]["threshold_wh"] - ranks[0]["threshold_wh"],
            "label": "reanalyzed",
        })
    for condition in ("normal", "rush_hour"):
        subset = [r for r in long_pairs if r["condition"] == condition]
        summary, _, _ = _gap_panel(
            [{"q2_wh": r["q2_wh"], "gap_wh": r["gap_wh"]} for r in subset],
            f"new_600s_{condition}",
        )
        summaries.append(summary)
    summary, _, _ = _gap_panel(
        [{"q2_wh": r["q2_wh"], "gap_wh": r["gap_wh"]} for r in long_pairs],
        "new_600s_combined",
    )
    summaries.append(summary)

    reversal_vs_gap = []
    for row in pair_rows:
        e1 = row["e1_wh"] - row["q1_wh"]
        e2 = row["e2_wh"] - row["q2_wh"]
        reversal_vs_gap.append({
            **row,
            "error_gap_wh": e1 - e2,
            "reversal_condition": (e1 - e2) > row["gap_wh"],
            "stored_reversal": row["reversal"],
            "condition_matches_stored": ((e1 - e2) > row["gap_wh"]) == row["reversal"],
        })
    if not all(row["condition_matches_stored"] for row in reversal_vs_gap):
        discrepancies.append({"kind": "reversal_condition_mismatch"})

    _write_csv(out / "original_pairs.csv", pair_rows, list(pair_rows[0]))
    _write_csv(out / "original_summaries.csv", summaries, list(summaries[0]))
    _write_csv(out / "matched_traffic.csv", matched, list(matched[0]) if matched else ["origin"])
    _write_csv(out / "grid_pairs.csv", grid_pairs, list(grid_pairs[0]))
    _write_csv(out / "resolution_summaries.csv", resolution_summaries, list(resolution_summaries[0]))
    if matched_resolution:
        _write_csv(out / "matched_resolution.csv", matched_resolution, list(matched_resolution[0]))
    _write_csv(out / "new_600s_pairs.csv", long_pairs, list(long_pairs[0]))
    _write_csv(out / "reversal_vs_gap.csv", reversal_vs_gap, list(reversal_vs_gap[0]))
    payload = {
        "label": "reanalyzed",
        "original_summaries": summaries,
        "matched_traffic": matched_summary,
        "n_matched_origins": len(matched),
        "n_matched_resolution": len(matched_resolution),
        "resolution_summaries": resolution_summaries,
        "reversal_gaps_wh": reversal_gaps,
        "n_reversals": len(reversals),
        "discrepancies": discrepancies,
        "small_gap_bins_wh": list(SMALL_GAPS),
        "quartile_method": "statistics.quantiles inclusive",
    }
    write_lf_json(out / "summary.json", payload)
    print("gaps discrepancies", len(discrepancies), "reversals", reversal_gaps)
    return payload


def analyze_margins():
    _require_frozen()
    out = OUT / "margins"
    out.mkdir(parents=True, exist_ok=True)
    derived = _read_csv(REVIEW2 / "tables" / "pairs_derived.csv")
    direct = {(row["origin"], row["condition"]): row for row in _read_csv(REVIEW2 / "tables" / "pairs_direct50.csv")}
    rows = []
    class_mismatch = []
    reversal_mismatch = []
    for row in derived:
        q1 = float(row["rank1_threshold_wh"])
        q2 = float(row["rank2_threshold_wh"])
        e1_req = float(row["rank1_required_wh"])
        e2_req = float(row["rank2_required_wh"])
        gap = q2 - q1
        err1 = e1_req - q1
        err2 = e2_req - q2
        m_min = max(0.0, err2, err1 - gap)
        reversal = (err1 - err2) > gap
        stored_rev = row["simulated_order_reversal"] == "True"
        if reversal != stored_rev:
            reversal_mismatch.append({"origin": row["origin"], "condition": row["condition"]})
        rec = {
            "origin": row["origin"],
            "condition": row["condition"],
            "q1_wh": q1,
            "q2_wh": q2,
            "p_wh": gap,
            "e1_wh": e1_req,
            "e2_wh": e2_req,
            "error1_wh": err1,
            "error2_wh": err2,
            "m_min_wh": m_min,
            "reversal": reversal,
            "capacity_ok_q2_plus_150": (RESERVE_WH <= q2 + 150.0 <= CAPACITY_WH),
            "label": "reanalyzed",
        }
        for margin in MARGINS:
            charge = q2 + margin
            admissible = RESERVE_WH <= charge <= CAPACITY_WH
            if e1_req <= charge and e2_req <= charge:
                predicted = "both"
            elif e1_req <= charge:
                predicted = "only_first"
            elif e2_req <= charge:
                predicted = "only_second"
            else:
                predicted = "neither"
            stored = row[f"m{margin}_class"]
            rec[f"m{margin}_predicted"] = predicted
            rec[f"m{margin}_stored"] = stored
            rec[f"m{margin}_charge_wh"] = charge
            rec[f"m{margin}_admissible"] = admissible
            rec[f"m{margin}_match"] = predicted == stored
            rec[f"m{margin}_from_mmin"] = bool(admissible and margin + 1e-12 >= m_min and e1_req <= charge and e2_req <= charge)
            if predicted != stored:
                class_mismatch.append({
                    "origin": row["origin"], "condition": row["condition"],
                    "margin_wh": margin, "predicted": predicted, "stored": stored,
                })
        observed = direct.get((row["origin"], row["condition"]))
        rec["direct50_class"] = None if observed is None else observed["direct_class"]
        rec["direct50_agree_stored"] = None if observed is None else observed["agree"] == "True"
        rec["direct50_agree_predicted"] = None if observed is None else observed["direct_class"] == rec["m50_predicted"]
        rec["direct50_rank1_deadline_ok"] = None if observed is None else (
            observed["rank1_arrival_s"] not in ("", None) and float(observed["rank1_arrival_s"]) <= 600.0
        )
        rec["direct50_rank2_deadline_ok"] = None if observed is None else (
            observed["rank2_arrival_s"] not in ("", None) and float(observed["rank2_arrival_s"]) <= 600.0
        )
        rec["direct50_rank1_status"] = None if observed is None else observed["rank1_status"]
        rec["direct50_rank2_status"] = None if observed is None else observed["rank2_status"]
        rows.append(rec)

    counts = {margin: {"both": 0, "only_first": 0, "only_second": 0, "neither": 0} for margin in MARGINS}
    for rec in rows:
        for margin in MARGINS:
            counts[margin][rec[f"m{margin}_predicted"]] += 1
    mmin_summary = _quartiles([rec["m_min_wh"] for rec in rows])
    payload = {
        "label": "reanalyzed",
        "n_pairs": len(rows),
        "n_class_mismatch": len(class_mismatch),
        "n_reversal_mismatch": len(reversal_mismatch),
        "n_capacity_violations": sum(1 for rec in rows if not rec["capacity_ok_q2_plus_150"]),
        "n_direct50_agree_predicted": sum(1 for rec in rows if rec["direct50_agree_predicted"]),
        "n_direct50_deadline_fail_either": sum(
            1 for rec in rows
            if rec["direct50_rank1_deadline_ok"] is False or rec["direct50_rank2_deadline_ok"] is False
        ),
        "m50_plus50_classifications_match": len(class_mismatch) == 0 and all(rec["m50_match"] for rec in rows),
        "predicted_counts": counts,
        "m_min": mmin_summary,
        "class_mismatches": class_mismatch,
        "reversal_mismatches": reversal_mismatch,
        "n_mmin_zero": sum(1 for rec in rows if rec["m_min_wh"] <= 1e-12),
        "n_mmin_le_50": sum(1 for rec in rows if rec["m_min_wh"] <= 50.0),
        "n_mmin_le_100": sum(1 for rec in rows if rec["m_min_wh"] <= 100.0),
        "n_mmin_le_150": sum(1 for rec in rows if rec["m_min_wh"] <= 150.0),
    }
    _write_csv(out / "pair_margins.csv", rows, list(rows[0]))
    write_lf_json(out / "summary.json", payload)
    print("margins class mismatches", len(class_mismatch), "m50 match", payload["m50_plus50_classifications_match"])
    return payload


def analyze_accessibility():
    _require_frozen()
    out = OUT / "accessibility"
    out.mkdir(parents=True, exist_ok=True)
    rows = _read_jsonl(FOLLOW / "grids" / "rows.jsonl")
    if len(rows) != 192:
        raise SystemExit(f"expected 192 grid rows, found {len(rows)}")
    set_identical = sum(1 for row in rows if set(row["time_only_sites"]) == set(row["energy_feasible_sites"]))
    count_identical = sum(1 for row in rows if row["n_time_only"] == row["n_energy_feasible"])
    order_identical = sum(1 for row in rows if row["time_only_sites"] == row["energy_feasible_sites"])
    observations = []
    for row in rows:
        time_sites = set(row["time_only_sites"])
        thresholds = {item["site"]: item["threshold_wh"] for item in row["site_thresholds"]}
        rec = {
            "origin": row["origin"],
            "panel": row["panel"],
            "condition": row["condition"],
            "step_s": row["step_s"],
            "n_time_only": row["n_time_only"],
            "n_energy_feasible_full": row["n_energy_feasible"],
            "time_equals_full_energy_set": time_sites == set(row["energy_feasible_sites"]),
            "excluded_by_deadline_n": 3 - len(time_sites),
            "label": "reanalyzed",
        }
        for charge in CHARGES:
            energy_sites = [site for site, need in thresholds.items() if need <= charge]
            rec[f"n_sites_{int(charge)}"] = len(energy_sites)
            rec[f"at_least_one_{int(charge)}"] = len(energy_sites) >= 1
            rec[f"at_least_two_{int(charge)}"] = len(energy_sites) >= 2
            rec[f"excluded_by_energy_{int(charge)}"] = len(time_sites) - len([s for s in energy_sites if s in time_sites])
        observations.append(rec)

    counts = []
    discrepancies = []
    for step in STEPS:
        subset = [row for row in observations if row["step_s"] == step]
        for charge in CHARGES:
            n1 = sum(1 for row in subset if row[f"at_least_one_{int(charge)}"])
            n2 = sum(1 for row in subset if row[f"at_least_two_{int(charge)}"])
            counts.append({
                "step_s": step,
                "charge_wh": charge,
                "n_origin_condition": len(subset),
                "n_at_least_one": n1,
                "n_at_least_two": n2,
                "n_deadline_excluded_sites": sum(row["excluded_by_deadline_n"] for row in subset),
                "n_energy_excluded_sites": sum(row[f"excluded_by_energy_{int(charge)}"] for row in subset),
            })
    for charge, expected in EXPECTED_SECOND.items():
        observed = tuple(
            next(row["n_at_least_two"] for row in counts if row["step_s"] == step and row["charge_wh"] == charge)
            for step in STEPS
        )
        if observed != expected:
            discrepancies.append({"charge_wh": charge, "expected": expected, "observed": observed})

    by_key = {(row["origin"], row["condition"], row["step_s"]): row for row in observations}
    discretization = []
    for origin, condition, step in sorted({(r["origin"], r["condition"], r["step_s"]) for r in observations}):
        fine = by_key[(origin, condition, 1)]
        here = by_key[(origin, condition, step)]
        discretization.append({
            "origin": origin,
            "condition": condition,
            "step_s": step,
            "time_only_1s": fine["n_time_only"],
            "time_only_step": here["n_time_only"],
            "lost_time_sites": fine["n_time_only"] - here["n_time_only"],
            "second_full_1s": fine["at_least_two_26800"],
            "second_full_step": here["at_least_two_26800"],
            "lost_second_full": bool(fine["at_least_two_26800"] and not here["at_least_two_26800"]),
        })

    payload = {
        "label": "reanalyzed",
        "n_observations": len(rows),
        "n_set_identical_time_and_full_energy": set_identical,
        "n_count_identical": count_identical,
        "n_order_identical": order_identical,
        "order_differs_because_energy_sorts_by_threshold": order_identical != set_identical,
        "counts": counts,
        "discrepancies": discrepancies,
        "expected_second_counts_match": not discrepancies,
    }
    _write_csv(out / "observations.csv", observations, list(observations[0]))
    _write_csv(out / "counts.csv", counts, list(counts[0]))
    _write_csv(out / "discretization.csv", discretization, list(discretization[0]))
    write_lf_json(out / "summary.json", payload)
    print("accessibility set-identical", set_identical, "/", len(rows), "count match", not discrepancies)
    return payload


def _movement_rows(field, edges, arrival_pos, step):
    detail = field.path(edges, arrival_pos, step, "historical", "motion", details=True)
    period = field.config["bin_s"]
    rows = []
    for i, item in enumerate(detail["path_trace"]):
        edge, child, clock, road, internal, wait, padding, samples, label = item
        duration = road + internal + wait
        insertion = field.motion["insertion_s"].get(field.condition, 0.) if i == 0 else 0.
        lookup = clock + insertion
        active = bool(field.event and edge in field.event["edges"] and field.event["on"] <= lookup < field.event["off"])
        rows.append({
            "i": i,
            "edge": edge,
            "child": child,
            "clock_s": clock,
            "lookup_s": lookup,
            "bin": int(lookup // period),
            "event_active": active,
            "duration_s": duration,
            "rounded_s": snap(duration, step),
            "samples": samples,
            "first": i == 0,
            "last": child is None,
        })
    return detail, rows


def _grouped_elapsed(movements, step):
    if not movements:
        return 0.0, 0
    groups = []
    current = [movements[0]]
    for prev, item in zip(movements, movements[1:]):
        merge = (
            not prev["first"]
            and not prev["last"]
            and not item["first"]
            and not item["last"]
            and prev["bin"] == item["bin"]
            and prev["event_active"] == item["event_active"]
        )
        if merge:
            current.append(item)
        else:
            groups.append(current)
            current = [item]
    groups.append(current)
    elapsed = 0.0
    for group in groups:
        elapsed += snap(sum(item["duration_s"] for item in group), step)
    return elapsed, len(groups)


def analyze_rounding():
    _require_frozen()
    out = OUT / "rounding"
    out.mkdir(parents=True, exist_ok=True)
    ctx, base, _ = None, None, None
    context = build_context()
    base, _ = _site_topology(context, 3, PLACEMENT_SEED)
    field_cache = {}

    def field_for(origin, condition):
        key = (origin, condition)
        if key not in field_cache:
            topo = topology_with_origins(base, [origin])
            field_cache[key] = make_field(topo, context["fit"], context["config"], context["vehicle"], condition, ISSUE)
        return field_cache[key]

    witnesses = []
    for row in _read_jsonl(FOLLOW / "grids" / "rows.jsonl"):
        for rank in row.get("ranks") or []:
            witnesses.append({
                "panel": f"{row['panel']}_300s",
                "origin": row["origin"],
                "condition": row["condition"],
                "horizon_s": 300,
                "step_s": row["step_s"],
                "rank": rank["rank"],
                "site": rank["site"],
                "edges": rank["edges"],
                "arrival_pos_m": rank["arrival_pos_m"],
                "threshold_wh": rank["threshold_wh"],
                "arrival_s": rank["arrival_s"],
            })
    sealed = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    for case in sealed["cases"]:
        if case["status"] != "sealed":
            continue
        witnesses.append({
            "panel": "new_600s",
            "origin": case["origin"],
            "condition": case["condition"],
            "horizon_s": 600,
            "step_s": 5,
            "rank": case["rank"],
            "site": case["site"],
            "edges": case["edges"],
            "arrival_pos_m": case["arrival_pos_m"],
            "threshold_wh": case["threshold_wh"],
            "arrival_s": case["predicted_arrival_s"],
        })

    def evaluate(witness, stored_check):
        field = field_for(witness["origin"], witness["condition"])
        detail, movements = _movement_rows(field, witness["edges"], witness["arrival_pos_m"], witness["step_s"])
        grouped, n_groups = _grouped_elapsed(movements, witness["step_s"])
        physical = detail["unrounded_lookup_s"]
        movement_rounded = detail["elapsed_s"]
        total_rounded = snap(physical, witness["step_s"])
        horizon = witness["horizon_s"]
        rec = {
            "panel": witness["panel"],
            "origin": witness["origin"],
            "condition": witness["condition"],
            "horizon_s": horizon,
            "step_s": witness["step_s"],
            "rank": witness["rank"],
            "site": witness["site"],
            "n_movements": len(movements),
            "n_groups": n_groups,
            "physical_s": physical,
            "movement_rounded_s": movement_rounded,
            "grouped_rounded_s": grouped,
            "total_rounded_s": total_rounded,
            "movement_penalty_s": movement_rounded - physical,
            "grouped_penalty_s": grouped - physical,
            "total_round_penalty_s": total_rounded - physical,
            "movement_slack_s": horizon - movement_rounded,
            "grouped_slack_s": horizon - grouped,
            "physical_slack_s": horizon - physical,
            "movement_feasible": movement_rounded <= horizon,
            "grouped_feasible": grouped <= horizon,
            "physical_feasible": physical <= horizon,
            "total_round_feasible": total_rounded <= horizon,
            "stored_arrival_s": witness.get("arrival_s"),
            "arrival_matches_stored": (
                None if not stored_check else abs(movement_rounded - witness["arrival_s"]) < 1e-9
            ),
            "samples_preserved": True,
            "label": "newly_measured_fixed_route_diagnostic",
        }
        rec["feasibility_changed_by_grouping"] = rec["movement_feasible"] != rec["grouped_feasible"]
        rec["feasibility_changed_by_total_round"] = rec["movement_feasible"] != rec["total_round_feasible"]
        return rec

    rows = []
    for i, witness in enumerate(witnesses, 1):
        rows.append(evaluate(witness, True))
        if i % 50 == 0:
            print("rounding", i, "/", len(witnesses), flush=True)

    grid_index = {(row["panel"], row["origin"], row["condition"], row["step_s"]): row
                  for row in _read_jsonl(FOLLOW / "grids" / "rows.jsonl")}
    lost_rows = []
    for panel in ("primary", "new_stratified"):
        origins = sorted({row["origin"] for row in grid_index.values() if row["panel"] == panel})
        for origin in origins:
            for condition in ("normal", "rush_hour"):
                fine = grid_index[(panel, origin, condition, 1)]
                coarse = grid_index[(panel, origin, condition, 5)]
                for rank in (1, 2):
                    if len(fine.get("ranks") or []) < rank:
                        continue
                    if len(coarse.get("ranks") or []) >= rank:
                        continue
                    witness = fine["ranks"][rank - 1]
                    rec = evaluate({
                        "panel": f"{panel}_lost_1s_route_at_5s",
                        "origin": origin,
                        "condition": condition,
                        "horizon_s": 300,
                        "step_s": 5,
                        "rank": rank,
                        "site": witness["site"],
                        "edges": witness["edges"],
                        "arrival_pos_m": witness["arrival_pos_m"],
                        "arrival_s": None,
                    }, False)
                    rec["fine_arrival_s"] = witness["arrival_s"]
                    rec["fine_slack_s"] = 300 - witness["arrival_s"]
                    lost_rows.append(rec)

    summaries = []
    for panel in sorted({row["panel"] for row in rows}):
        for step in sorted({row["step_s"] for row in rows if row["panel"] == panel}):
            subset = [row for row in rows if row["panel"] == panel and row["step_s"] == step]
            summaries.append({
                "panel": panel,
                "step_s": step,
                "n_witnesses": len(subset),
                "median_movement_penalty_s": statistics.median(row["movement_penalty_s"] for row in subset),
                "median_grouped_penalty_s": statistics.median(row["grouped_penalty_s"] for row in subset),
                "median_total_round_penalty_s": statistics.median(row["total_round_penalty_s"] for row in subset),
                "median_movement_slack_s": statistics.median(row["movement_slack_s"] for row in subset),
                "n_movement_infeasible": sum(1 for row in subset if not row["movement_feasible"]),
                "n_grouped_rescues": sum(1 for row in subset if (not row["movement_feasible"]) and row["grouped_feasible"]),
                "n_total_round_rescues": sum(1 for row in subset if (not row["movement_feasible"]) and row["total_round_feasible"]),
                "n_physical_infeasible": sum(1 for row in subset if not row["physical_feasible"]),
                "n_arrival_mismatch": sum(1 for row in subset if row["arrival_matches_stored"] is False),
                "median_n_movements": statistics.median(row["n_movements"] for row in subset),
            })
    lost_summary = {
        "n_lost_ranks": len(lost_rows),
        "n_physical_feasible": sum(1 for row in lost_rows if row["physical_feasible"]),
        "n_movement_feasible": sum(1 for row in lost_rows if row["movement_feasible"]),
        "n_grouped_feasible": sum(1 for row in lost_rows if row["grouped_feasible"]),
        "n_total_round_feasible": sum(1 for row in lost_rows if row["total_round_feasible"]),
        "n_grouped_rescues": sum(1 for row in lost_rows if (not row["movement_feasible"]) and row["grouped_feasible"]),
        "n_total_round_rescues": sum(1 for row in lost_rows if (not row["movement_feasible"]) and row["total_round_feasible"]),
        "median_movement_penalty_s": None if not lost_rows else statistics.median(row["movement_penalty_s"] for row in lost_rows),
        "median_grouped_penalty_s": None if not lost_rows else statistics.median(row["grouped_penalty_s"] for row in lost_rows),
        "median_fine_slack_s": None if not lost_rows else statistics.median(row["fine_slack_s"] for row in lost_rows),
    }
    payload = {
        "label": "newly_measured_fixed_route_diagnostic",
        "limitation": (
            "Graph-level movement aggregation is not applied. Merging movements would change "
            "time-expanded clocks and successor feasibility, which is a different routing problem. "
            "This diagnostic freezes each witness, its ordered energy samples and destination, "
            "and changes only the elapsed-time rounding rule."
        ),
        "grouping_rule": (
            "The origin movement and the terminal movement stay unmerged. Consecutive interior "
            "movements merge only when they share the original forecast bin and event-active flag. "
            "Energy samples are not recomputed."
        ),
        "n_witnesses": len(rows),
        "summaries": summaries,
        "lost_rank_fixed_route": lost_summary,
        "n_arrival_mismatch": sum(1 for row in rows if row["arrival_matches_stored"] is False),
        "n_feasibility_changed_by_grouping": sum(1 for row in rows if row["feasibility_changed_by_grouping"]),
        "n_feasibility_changed_by_total_round": sum(1 for row in rows if row["feasibility_changed_by_total_round"]),
    }
    _write_csv(out / "witness_rounding.csv", rows, list(rows[0]))
    _write_csv(out / "summaries.csv", summaries, list(summaries[0]))
    if lost_rows:
        _write_csv(out / "lost_rank_rounding.csv", lost_rows, list(lost_rows[0]))
    write_lf_json(out / "summary.json", payload)
    print("rounding witnesses", len(rows), "lost", len(lost_rows),
          "grouped rescues", lost_summary["n_grouped_rescues"])
    return payload


def _distinct_sites(sites):
    finite = [site for site in sites if site is not None]
    return len(finite) == len(set(finite))


def _tie_compatible(live_ranks, live_sites, fresh_ranks, fresh_sites):
    """Accept site-identity differences only inside genuine threshold ties.

    Unique thresholds must keep the same site. Tied thresholds may reorder
    sites, but the multiset of site identities at that threshold must match.
    """
    if live_ranks != fresh_ranks:
        return False
    if len(live_sites) != len(live_ranks) or len(fresh_sites) != len(fresh_ranks):
        return False
    live_by = {}
    fresh_by = {}
    for rank_q, live_site, fresh_site in zip(live_ranks, live_sites, fresh_sites):
        if rank_q is None:
            if live_site is not None or fresh_site is not None:
                return False
            continue
        if live_site is None or fresh_site is None:
            return False
        live_by.setdefault(rank_q, []).append(live_site)
        fresh_by.setdefault(rank_q, []).append(fresh_site)
    for rank_q, live_group in live_by.items():
        if sorted(str(site) for site in live_group) != sorted(str(site) for site in fresh_by.get(rank_q, [])):
            return False
    return True


def _retained_witness_errors(index, graph, source, ranks, sites):
    errors = []
    for rank, (need, site) in enumerate(zip(ranks, sites), start=1):
        if need is None:
            continue
        try:
            witness = index.witness(source, site)
        except ValueError as err:
            errors.append({"kind": "retained_witness", "rank": rank, "site": site, "error": str(err)})
            continue
        if int(witness["threshold_wh"]) != int(need):
            errors.append({
                "kind": "retained_witness_threshold",
                "rank": rank,
                "site": site,
                "witness": witness["threshold_wh"],
                "label": need,
            })
        try:
            replay_witness(graph, source, int(need), witness["arc_ids"], site)
        except ValueError as err:
            errors.append({"kind": "retained_witness_replay", "rank": rank, "site": site, "error": str(err)})
    return errors


def _correctness_job_path(sites, step, block):
    return OUT / "correctness" / "jobs" / f"s{sites}_t{step}_{block}.json"


def run_correctness_job(sites, step, block, force=False):
    path = _correctness_job_path(sites, step, block)
    if path.exists() and not force:
        return _read_json(path)
    _, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    trace = traces[block]
    materialized = trace["origins_ordered"][:MATERIALIZED]
    ctx = build_context()
    base, _ = _site_topology(ctx, sites, PLACEMENT_SEED)
    n_sites = len(base["stations"])
    if n_sites != sites:
        payload = {"status": "site_count_mismatch", "sites": sites, "observed": n_sites, "step_s": step, "block": block}
        write_lf_json(path, payload)
        return payload
    topo = topology_with_origins(base, materialized)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = _limits_for_step(step)
    seq = [field0] + list(fields)
    try:
        live = OnlineIndex(footprint, field0, materialized, 300, step, limits, k=K)
    except IndexLimit as err:
        payload = {
            "status": "resource_limit", "sites": sites, "step_s": step, "block": block,
            "states": err.states, "arcs": err.arcs, "limits": limits,
        }
        write_lf_json(path, payload)
        return payload
    checks = []
    for phase in range(0, len(fields) + 1):
        if phase:
            try:
                live.update(fields[phase - 1], traffic="historical", rebuild=False)
            except IndexLimit as err:
                for volume in QUERIES:
                    checks.append({
                        "sites": sites, "step_s": step, "block": block, "n_queried": volume,
                        "phase": phase, "status": "resource_limit",
                        "states": err.states, "arcs": err.arcs, "errors": [{"kind": "update_limit"}],
                    })
                break
        if phase not in PHASES:
            continue
        field = seq[phase]
        try:
            built, fresh_rep = expand_fresh(footprint, field, materialized, 300, step, limits)
        except IndexLimit as err:
            try:
                built, fresh_rep = expand_fresh(footprint, field, materialized, 300, step, dict(LIMITS_LONG))
                limits_used = dict(LIMITS_LONG)
            except IndexLimit as err2:
                for volume in QUERIES:
                    checks.append({
                        "sites": sites, "step_s": step, "block": block, "n_queried": volume,
                        "phase": phase, "status": "resource_limit",
                        "states": err2.states, "arcs": err2.arcs, "errors": [{"kind": "fresh_limit"}],
                    })
                continue
        else:
            limits_used = limits
        live_rep = reachable_representation(live.index.graph, live.sources)
        graph_mismatches = compare_representations(live_rep, fresh_rep)
        sig_ok = graph_signature(live.index.graph) == graph_signature(built["graph"])
        allsite = Index(built["graph"], K, all_sites=True)
        cache = ProbeCache(built["graph"])
        for volume in QUERIES:
            errors = []
            queried = materialized[:volume]
            for origin in queried:
                live_source = live.sources[origin]
                fresh_source = built["sources"][origin]
                live_labels = live.index.labels(live_source)
                live_ranks = _pad([lab.need_wh for lab in live_labels])
                live_sites = _pad([lab.site for lab in live_labels])
                fresh_labels = allsite.labels(fresh_source)
                fresh_ranks = _pad([lab.need_wh for lab in fresh_labels])
                fresh_sites = _pad([lab.site for lab in fresh_labels])
                if live_ranks != fresh_ranks:
                    errors.append({
                        "origin": origin, "kind": "threshold_mismatch",
                        "live": live_ranks, "fresh": fresh_ranks,
                    })
                elif live_sites != fresh_sites:
                    if not _tie_compatible(live_ranks, live_sites, fresh_ranks, fresh_sites):
                        errors.append({
                            "origin": origin, "kind": "identity_mismatch_without_tie",
                            "live_sites": live_sites, "fresh_sites": fresh_sites,
                        })
                if not _distinct_sites(live_sites):
                    errors.append({"origin": origin, "kind": "duplicate_site", "sites": live_sites})
                cert = certify_ranks(built["graph"], fresh_source, live_ranks, live_sites, K, cache)
                if cert:
                    errors.append({"origin": origin, "kind": "certificate", "errors": cert})
                witness_errors = _retained_witness_errors(live.index, live.index.graph, live_source, live_ranks, live_sites)
                if witness_errors:
                    errors.append({"origin": origin, "kind": "retained_witness", "errors": witness_errors})
            status = "ok"
            if graph_mismatches or not sig_ok or errors:
                status = "mismatch"
            checks.append({
                "sites": sites,
                "step_s": step,
                "block": block,
                "n_queried": volume,
                "phase": phase,
                "status": status,
                "fresh_graph_match": not graph_mismatches,
                "graph_mismatches": graph_mismatches,
                "signature_match": sig_ok,
                "limits": limits_used,
                "n_reachable": fresh_rep["n_reachable"],
                "errors": errors,
            })
            print(sites, step, block, volume, phase, status, "errors", len(errors), flush=True)
        del built, allsite, cache, live_rep, fresh_rep
        gc.collect()
    payload = {
        "status": "ok" if checks and all(check["status"] == "ok" for check in checks) else "mismatch",
        "sites": sites,
        "step_s": step,
        "block": block,
        "n_sites_inventory": n_sites,
        "n_checks": len(checks),
        "checks": checks,
        "outside_performance_clock": True,
    }
    if len(checks) != 18:
        payload["status"] = "incomplete"
    write_lf_json(path, payload)
    return payload


def run_correctness(force=False):
    _require_frozen()
    jobs = []
    for sites in SITES:
        for step in (5, 2, 1):
            for block in COMPLEMENT_BLOCKS:
                print("correctness", sites, step, block, flush=True)
                jobs.append(run_correctness_job(sites, step, block, force=force))
    checks = []
    for job in jobs:
        checks.extend(job.get("checks") or [])
    discrepancies = [check for check in checks if check.get("status") != "ok"]
    payload = {
        "label": "newly_measured",
        "n_expected": 432,
        "n_checks": len(checks),
        "n_ok": sum(1 for check in checks if check.get("status") == "ok"),
        "n_mismatch": sum(1 for check in checks if check.get("status") == "mismatch"),
        "n_resource_limit": sum(1 for check in checks if check.get("status") == "resource_limit"),
        "n_incomplete_jobs": sum(1 for job in jobs if job.get("status") == "incomplete"),
        "hardcoded_three_site_check_replaced": True,
        "outside_performance_clock": True,
        "discrepancies": discrepancies,
        "status": "ok" if len(checks) == 432 and not discrepancies else "incomplete_or_mismatch",
        "machine": _machine(),
    }
    write_lf_json(OUT / "correctness" / "summary.json", payload)
    print("correctness", payload["n_ok"], "/", payload["n_checks"], payload["status"])
    return payload


def seal_realization_cases():
    _require_frozen()
    seal_path = CFG / "sumo_cases_sealed.json"
    if seal_path.exists():
        return _read_json(seal_path)
    original = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    protocol = _read_json(CFG / "protocol.json")
    payload = {
        "sealed_before_new_simulator_outcomes": True,
        "source_seal_sha256": sha256_lf_normalized(FOLLOW_CFG / "sumo_cases_sealed.json"),
        "forecast_unchanged": True,
        "routes": "copied from the original sealed forecast witnesses",
        "deadline_s": 600,
        "cases": original["cases"],
        "n_sealed": original["n_sealed"],
        "n_no_witness": original["n_no_witness"],
        "realizations": protocol["traffic_realizations"]["realizations"],
    }
    write_lf_json(seal_path, payload)
    print("sealed realization cases", payload["n_sealed"])
    return payload


def _realization_jobs(raw: Path, realization, monitored):
    geometry = read(ROOT / "datasets/casablanca_sumo/geometry.json")
    jobs = []
    for condition, demand_seed, sim_seed in (
        ("normal", realization["normal_demand_seed"], realization["normal_simulation_seed"]),
        ("rush_hour", realization["rush_hour_demand_seed"], realization["rush_hour_simulation_seed"]),
    ):
        source = ROOT / geometry["demands"][condition]
        if checksum(source) != geometry["demand_sha256"][condition]:
            raise SystemExit(f"demand checksum mismatch: {condition}")
        destination = raw / "demand" / f"{condition}.rou.xml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        demand = _demand(source, destination, demand_seed, 45)
        jobs.append({
            "draw": f"fr-{realization['id']}-{condition}",
            "arm": "R",
            "condition": condition,
            "spec": {
                "network": str(ROOT / geometry["network"]),
                "demand": str(destination),
                "network_sha256": geometry["network_sha256"],
                "demand_sha256": demand["sha256"],
                "seed": sim_seed,
                "end": 3480,
                "state_at": [ISSUE],
                "event": [],
                "measure_edges": list(monitored),
            },
        })
    return jobs


def _plan(case, trip_id, charge, realization_id):
    return {
        "id": trip_id,
        "draw": f"fr-{realization_id}-{case['condition']}",
        "arm": "R",
        "issue_s": ISSUE,
        "deadline_s": ISSUE + case["horizon_s"],
        "initial_soc": charge / CAPACITY_WH,
        "route": {"edges": case["edges"], "arrival_pos_m": case["arrival_pos_m"]},
        "case": case["id"],
        "origin": case["origin"],
        "condition": case["condition"],
        "rank": case["rank"],
        "horizon_s": case["horizon_s"],
        "threshold_wh": case["threshold_wh"],
        "charge_wh": charge,
        "realization": realization_id,
    }


def run_realization(realization_id):
    _require_frozen()
    sealed = seal_realization_cases()
    protocol = _read_json(CFG / "protocol.json")
    realization = next(row for row in protocol["traffic_realizations"]["realizations"] if row["id"] == realization_id)
    out = OUT / "traffic" / realization_id
    marker = out / "complete.json"
    if marker.exists():
        print("realization already complete", realization_id)
        return _read_json(marker)
    raw = RAW / realization_id
    raw.mkdir(parents=True, exist_ok=True)
    replay = _replay_config()
    monitored = sorted({edge for case in sealed["cases"] if case.get("edges") for edge in case["edges"]})
    jobs = _realization_jobs(raw, realization, monitored)
    topology = read(archive_root() / "network.json")
    started = datetime.now(timezone.utc)
    controls = run_controls(raw, replay, topology, jobs, 2)
    screen_raw = raw / "screen"
    screen_raw.mkdir(parents=True, exist_ok=True)
    plans = []
    for case in sealed["cases"]:
        if case["status"] != "sealed":
            continue
        if not case["screen_admissible"]:
            plans.append({
                "id": f"{realization_id}-{case['id']}-screen",
                "draw": f"fr-{realization_id}-{case['condition']}",
                "arm": "R",
                "predeclared_status": "inadmissible_charge",
                "case": case["id"],
                "charge_wh": case["screen_charge_wh"],
            })
            continue
        plans.append(_plan(case, f"{realization_id}-{case['id']}-screen", case["screen_charge_wh"], realization_id))
    screen_outcomes = run_probes(screen_raw, replay, plans, jobs, controls, {"followup_s": FOLLOW_UP, "worker_count": 2})
    screen_rows = [_outcome_row(row) | {"wave": "screen", "realization": realization_id} for row in screen_outcomes]
    write_lf_json(out / "screen.json", {"n": len(screen_rows), "rows": screen_rows})

    estimates = []
    screen_by_case = {row["case"]: row for row in screen_rows}
    for case in sealed["cases"]:
        if case["status"] != "sealed" or not case["screen_admissible"]:
            estimates.append({"case": case["id"], "status": case["status"], "realization": realization_id})
            continue
        screen = screen_by_case.get(case["id"])
        if not screen or screen["status"] != "valid" or screen["minimum_wh"] is None:
            estimates.append({
                "case": case["id"],
                "status": screen["status"] if screen else "missing",
                "realization": realization_id,
            })
            continue
        required = screen["charge_wh"] + RESERVE_WH - screen["minimum_wh"]
        estimates.append({
            "case": case["id"],
            "realization": realization_id,
            "status": "estimated",
            "required_entry_wh": required,
            "model_threshold_wh": case["threshold_wh"],
            "signed_error_wh": required - case["threshold_wh"],
            "screen_charge_wh": screen["charge_wh"],
            "screen_minimum_wh": screen["minimum_wh"],
            "rank": case["rank"],
            "origin": case["origin"],
            "condition": case["condition"],
            "reserve_ok_at_screen": screen["reserve_ok"],
            "deadline_ok_at_screen": screen["deadline_ok"],
            "observed_feasible_at_screen": screen["observed_feasible"],
        })
    write_lf_json(out / "estimates.json", {"rows": estimates})

    common_plans = []
    cases = {(case["origin"], case["condition"], case["rank"]): case for case in sealed["cases"]}
    for origin in sorted({case["origin"] for case in sealed["cases"]}):
        for condition in ("normal", "rush_hour"):
            first = cases[(origin, condition, 1)]
            second = cases[(origin, condition, 2)]
            if first["status"] != "sealed" or second["status"] != "sealed":
                continue
            charge = second["threshold_wh"] + 50.0
            if not (RESERVE_WH <= charge <= CAPACITY_WH):
                continue
            common_plans.append(_plan(first, f"{realization_id}-{first['id']}-common50", charge, realization_id))
    common_raw = raw / "common50"
    common_raw.mkdir(parents=True, exist_ok=True)
    if common_plans:
        common_outcomes = run_probes(common_raw, replay, common_plans, jobs, controls,
                                     {"followup_s": FOLLOW_UP, "worker_count": 2})
        common_rows = [_outcome_row(row) | {"wave": "common50", "realization": realization_id} for row in common_outcomes]
    else:
        common_rows = []
    write_lf_json(out / "common50.json", {"n": len(common_rows), "rows": common_rows})
    elapsed_s = (datetime.now(timezone.utc) - started).total_seconds()
    payload = {
        "realization": realization_id,
        "wave": realization["wave"],
        "status": "complete",
        "elapsed_s": elapsed_s,
        "n_screen": len(screen_rows),
        "n_estimated": sum(1 for row in estimates if row.get("status") == "estimated"),
        "n_common50": len(common_rows),
        "n_technical_failure": sum(1 for row in screen_rows + common_rows if row.get("status") == "technical_failure"),
        "seeds": realization,
        "forecast_rebuilt": False,
    }
    write_lf_json(marker, payload)
    print("realization", realization_id, "elapsed_s", round(elapsed_s, 1), "failures", payload["n_technical_failure"])
    return payload


def run_sumo_wave(wave):
    protocol = _read_json(CFG / "protocol.json")
    rows = []
    for realization in protocol["traffic_realizations"]["realizations"]:
        if realization["wave"] != wave:
            continue
        rows.append(run_realization(realization["id"]))
    write_lf_json(OUT / "traffic" / f"wave{wave}_summary.json", {"wave": wave, "rows": rows})
    return rows


def _classify(pass1, pass2):
    if pass1 and pass2:
        return "both"
    if pass1 and not pass2:
        return "only_first"
    if (not pass1) and pass2:
        return "only_second"
    return "neither"


def analyze_traffic():
    _require_frozen()
    protocol = _read_json(CFG / "protocol.json")
    sealed = seal_realization_cases()
    out = OUT / "traffic"
    completed = []
    route_rows = []
    pair_rows = []
    realization_rows = []
    for realization in protocol["traffic_realizations"]["realizations"]:
        marker = out / realization["id"] / "complete.json"
        if not marker.exists():
            continue
        completed.append(realization["id"])
        estimates = {row["case"]: row for row in _read_json(out / realization["id"] / "estimates.json")["rows"]}
        screens = {row["case"]: row for row in _read_json(out / realization["id"] / "screen.json")["rows"]}
        commons = {row["case"]: row for row in _read_json(out / realization["id"] / "common50.json")["rows"]}
        for case in sealed["cases"]:
            if case["status"] != "sealed":
                continue
            est = estimates.get(case["id"], {})
            screen = screens.get(case["id"], {})
            route_rows.append({
                "realization": realization["id"],
                "wave": realization["wave"],
                "case": case["id"],
                "origin": case["origin"],
                "condition": case["condition"],
                "rank": case["rank"],
                "threshold_wh": case["threshold_wh"],
                "required_entry_wh": est.get("required_entry_wh"),
                "signed_error_wh": est.get("signed_error_wh"),
                "estimate_status": est.get("status"),
                "screen_status": screen.get("status"),
                "screen_reserve_ok": screen.get("reserve_ok"),
                "screen_deadline_ok": screen.get("deadline_ok"),
                "screen_observed_feasible": screen.get("observed_feasible"),
                "label_estimate": "analytically_estimated",
                "label_screen": "directly_simulated",
            })
        cases = {(case["origin"], case["condition"], case["rank"]): case for case in sealed["cases"]}
        for origin in sorted({case["origin"] for case in sealed["cases"]}):
            for condition in ("normal", "rush_hour"):
                first = cases[(origin, condition, 1)]
                second = cases[(origin, condition, 2)]
                missing_second = second["status"] != "sealed"
                rec = {
                    "realization": realization["id"],
                    "origin": origin,
                    "condition": condition,
                    "missing_second": missing_second,
                    "q1_wh": first.get("threshold_wh"),
                    "q2_wh": None if missing_second else second.get("threshold_wh"),
                    "gap_wh": None if missing_second else second["threshold_wh"] - first["threshold_wh"],
                }
                if missing_second or first["status"] != "sealed":
                    rec.update({"complete_pair": False})
                    pair_rows.append(rec)
                    continue
                e1 = estimates.get(first["id"], {})
                e2 = estimates.get(second["id"], {})
                rec["complete_pair"] = e1.get("status") == "estimated" and e2.get("status") == "estimated"
                if rec["complete_pair"]:
                    rec["e1_wh"] = e1["required_entry_wh"]
                    rec["e2_wh"] = e2["required_entry_wh"]
                    rec["error1_wh"] = e1["required_entry_wh"] - first["threshold_wh"]
                    rec["error2_wh"] = e2["required_entry_wh"] - second["threshold_wh"]
                    rec["reversal"] = e1["required_entry_wh"] > e2["required_entry_wh"]
                    rec["m_min_wh"] = max(0.0, rec["error2_wh"], rec["error1_wh"] - rec["gap_wh"])
                    rec["reversal_condition"] = (rec["error1_wh"] - rec["error2_wh"]) > rec["gap_wh"]
                    for margin in MARGINS:
                        charge = second["threshold_wh"] + margin
                        rec[f"est_m{margin}"] = _classify(
                            e1["required_entry_wh"] <= charge, e2["required_entry_wh"] <= charge
                        )
                screen1 = screens.get(first["id"], {})
                screen2 = screens.get(second["id"], {})
                common1 = commons.get(first["id"], {})
                rec["direct50_rank2_feasible"] = screen2.get("observed_feasible")
                rec["direct50_rank1_feasible"] = common1.get("observed_feasible")
                rec["direct50_class"] = None
                rec["direct50_deadline_fail"] = (
                    screen2.get("deadline_ok") is False or common1.get("deadline_ok") is False
                )
                if common1.get("status") == "valid" and screen2.get("status") == "valid":
                    rec["direct50_class"] = _classify(bool(common1.get("observed_feasible")),
                                                     bool(screen2.get("observed_feasible")))
                rec["screen50_rank1_class_not_common"] = screen1.get("observed_feasible")
                pair_rows.append(rec)

        for condition in ("normal", "rush_hour"):
            cond_routes = [row for row in route_rows if row["realization"] == realization["id"]
                           and row["condition"] == condition and row["estimate_status"] == "estimated"]
            cond_pairs = [row for row in pair_rows if row["realization"] == realization["id"]
                          and row["condition"] == condition]
            complete_pairs = [row for row in cond_pairs if row.get("complete_pair")]
            signed1 = [row["signed_error_wh"] for row in cond_routes if row["rank"] == 1]
            signed2 = [row["signed_error_wh"] for row in cond_routes if row["rank"] == 2]
            realization_rows.append({
                "realization": realization["id"],
                "condition": condition,
                "n_estimated_rank1": len(signed1),
                "n_estimated_rank2": len(signed2),
                "mae_rank1_wh": None if not signed1 else statistics.fmean(abs(v) for v in signed1),
                "mae_rank2_wh": None if not signed2 else statistics.fmean(abs(v) for v in signed2),
                "median_signed_rank1_wh": None if not signed1 else statistics.median(signed1),
                "median_signed_rank2_wh": None if not signed2 else statistics.median(signed2),
                "n_reserve_violation_screen": sum(
                    1 for row in route_rows
                    if row["realization"] == realization["id"] and row["condition"] == condition
                    and row["screen_reserve_ok"] is False
                ),
                "n_deadline_fail_screen": sum(
                    1 for row in route_rows
                    if row["realization"] == realization["id"] and row["condition"] == condition
                    and row["screen_deadline_ok"] is False
                ),
                "n_complete_pairs": len(complete_pairs),
                "n_missing_second": sum(1 for row in cond_pairs if row["missing_second"]),
                "n_reversals": sum(1 for row in complete_pairs if row.get("reversal")),
                "n_direct_both": sum(1 for row in complete_pairs if row.get("direct50_class") == "both"),
                "n_direct_only_first": sum(1 for row in complete_pairs if row.get("direct50_class") == "only_first"),
                "n_direct_only_second": sum(1 for row in complete_pairs if row.get("direct50_class") == "only_second"),
                "n_direct_neither": sum(1 for row in complete_pairs if row.get("direct50_class") == "neither"),
                "n_est_both_m50": sum(1 for row in complete_pairs if row.get("est_m50") == "both"),
                "n_direct_deadline_fail": sum(1 for row in complete_pairs if row.get("direct50_deadline_fail")),
            })

    bootstrap_seed = protocol["traffic_realizations"]["bootstrap_seed"]
    reps = protocol["traffic_realizations"]["bootstrap_repetitions"]
    summaries = []
    for condition in ("normal", "rush_hour"):
        subset = [row for row in realization_rows if row["condition"] == condition]
        if not subset:
            continue
        summaries.append({
            "condition": condition,
            "n_realizations": len(subset),
            "mae_rank1": _bootstrap_mean([row["mae_rank1_wh"] for row in subset if row["mae_rank1_wh"] is not None], reps, bootstrap_seed),
            "mae_rank2": _bootstrap_mean([row["mae_rank2_wh"] for row in subset if row["mae_rank2_wh"] is not None], reps, bootstrap_seed + 1),
            "median_signed_rank1": _bootstrap_mean([row["median_signed_rank1_wh"] for row in subset if row["median_signed_rank1_wh"] is not None], reps, bootstrap_seed + 2),
            "median_signed_rank2": _bootstrap_mean([row["median_signed_rank2_wh"] for row in subset if row["median_signed_rank2_wh"] is not None], reps, bootstrap_seed + 3),
            "reserve_violations": _bootstrap_mean([row["n_reserve_violation_screen"] for row in subset], reps, bootstrap_seed + 4),
            "reversals": _bootstrap_mean([row["n_reversals"] for row in subset], reps, bootstrap_seed + 5),
            "direct_both": _bootstrap_mean([row["n_direct_both"] for row in subset], reps, bootstrap_seed + 6),
            "complete_pairs": [row["n_complete_pairs"] for row in subset],
            "missing_second": [row["n_missing_second"] for row in subset],
        })
    reversal_gaps = [
        {"realization": row["realization"], "origin": row["origin"], "condition": row["condition"],
         "gap_wh": row["gap_wh"], "reversal": row.get("reversal")}
        for row in pair_rows if row.get("complete_pair")
    ]
    payload = {
        "label": "newly_measured",
        "completed_realizations": completed,
        "n_completed": len(completed),
        "target_per_condition": protocol["traffic_realizations"]["target_per_condition"],
        "first_wave_per_condition": protocol["traffic_realizations"]["first_wave_per_condition"],
        "experimental_unit": "traffic realization",
        "routes_are_not_independent_replications": True,
        "original_experiment_preserved": True,
        "summaries": summaries,
        "n_route_rows": len(route_rows),
        "n_pair_rows": len(pair_rows),
    }
    if route_rows:
        _write_csv(out / "route_rows.csv", route_rows, list(route_rows[0]))
    if pair_rows:
        _write_csv(out / "pair_rows.csv", pair_rows, list(pair_rows[0]))
    if realization_rows:
        _write_csv(out / "realization_summaries.csv", realization_rows, list(realization_rows[0]))
    if reversal_gaps:
        _write_csv(out / "gap_reversal_rows.csv", reversal_gaps, list(reversal_gaps[0]))
    write_lf_json(out / "summary.json", payload)
    print("traffic analyzed", completed)
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("command")
    parser.add_argument("--wave", type=int, default=1)
    parser.add_argument("--realization")
    parser.add_argument("--sites", type=int)
    parser.add_argument("--step", type=int)
    parser.add_argument("--block")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "freeze":
        freeze()
    elif args.command == "gaps":
        analyze_gaps()
    elif args.command == "margins":
        analyze_margins()
    elif args.command == "accessibility":
        analyze_accessibility()
    elif args.command == "rounding":
        analyze_rounding()
    elif args.command == "correctness":
        if args.sites and args.step and args.block:
            run_correctness_job(args.sites, args.step, args.block, force=args.force)
        else:
            run_correctness(force=args.force)
    elif args.command == "seal-sumo":
        seal_realization_cases()
    elif args.command == "sumo":
        if args.realization:
            run_realization(args.realization)
        else:
            run_sumo_wave(args.wave)
    elif args.command == "analyze-traffic":
        analyze_traffic()
    else:
        raise SystemExit("freeze|gaps|margins|accessibility|rounding|correctness|seal-sumo|sumo|analyze-traffic")


if __name__ == "__main__":
    main()
