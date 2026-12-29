"""Held-out SUMO checks near current-model energy thresholds.

Cases are sealed from frozen origins and predicted witnesses before any probe
outcome is observed. Simulator results are not used to change margins.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from dart_ev.flagship.final_scientific_validation import CAPACITY_WH, ISSUE, ORIGINS, OUT, RESERVE_WH
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.schema import checksum, digest, read
from dart_ev.realism.release_study import archive_root
from dart_ev.realism.replay import run_controls, run_probes

ROOT = Path(__file__).resolve().parents[3]
SEAL = OUT / "experiment_d" / "cases_sealed.json"
RAW = ROOT / "tmp" / "final-scientific-sumo"
FOLLOW_UP = 600
SEEDS = {"normal": 691101, "rush_hour": 691105}


def _a_rows():
    path = OUT / "experiment_a" / "rows.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [row for row in rows if row.get("panel") == "frozen_origins" and row.get("status") == "ok"]


def seal_cases():
    if SEAL.exists():
        raise SystemExit("SUMO cases already sealed")
    origins = [row["origin"] for row in json.loads(ORIGINS.read_text(encoding="utf-8"))["origins"][:4]]
    index = {(row["origin"], row["condition"], row["horizon_s"]): row for row in _a_rows()}
    cases = []
    for origin in origins:
        for condition in ("normal", "rush_hour"):
            for rank in (1, 2):
                chosen = None
                for horizon in (300, 600, 900):
                    row = index.get((origin, condition, horizon))
                    if row and len(row["ranks"]) >= rank:
                        chosen = (horizon, row, row["ranks"][rank - 1])
                        break
                case_id = f"{origin}-{condition}-r{rank}"
                if chosen is None:
                    cases.append({
                        "id": case_id, "origin": origin, "condition": condition, "rank": rank,
                        "status": "no_witness", "deadline_extended": False,
                    })
                    continue
                horizon, row, rank_row = chosen
                threshold = rank_row["threshold_wh"]
                charges = []
                for offset in (-50.0, 50.0):
                    charge = threshold + offset
                    admissible = RESERVE_WH <= charge <= CAPACITY_WH
                    charges.append({
                        "offset_wh": offset,
                        "charge_wh": charge,
                        "admissible": admissible,
                        "predicted_feasible": bool(admissible and charge + 1e-9 >= threshold),
                    })
                cases.append({
                    "id": case_id,
                    "origin": origin,
                    "condition": condition,
                    "rank": rank,
                    "status": "sealed",
                    "horizon_s": horizon,
                    "deadline_extended": horizon != 300,
                    "site": rank_row["site"],
                    "threshold_wh": threshold,
                    "predicted_arrival_s": rank_row["arrival_s"],
                    "edges": rank_row["edges"],
                    "arrival_pos_m": rank_row["arrival_pos_m"],
                    "station_edge": rank_row["station_edge"],
                    "seed": SEEDS[condition],
                    "charges": charges,
                    "n_time_only": row["n_time_only"],
                    "n_energy_feasible": row["n_energy_feasible"],
                })
    payload = {
        "sealed_before_simulator_outcomes": True,
        "predictor": "current flagship 5 s model, issue 900 s, three curated access proxies",
        "validation_seeds": SEEDS,
        "fitting_seeds_excluded": [691001, 691003, 691005, 691007],
        "offset_wh": 50,
        "origins": origins,
        "cases": cases,
        "note": (
            "Each simulated trip follows one reconstructed witness. Failure of that route "
            "does not prove every route to the site is infeasible. This is SUMO simulation, "
            "not field validation, and it does not establish operational safety."
        ),
    }
    write_lf_json(SEAL, payload)
    print("sealed", len(cases), "cases", sum(1 for c in cases if c["status"] == "sealed"), "with witnesses")


def _replay_config():
    baseline = yaml.safe_load((ROOT / "configs/experiment.yaml").read_text(encoding="utf-8"))
    return {key: baseline[key] for key in ("vehicle", "physics", "binary_version")} | {
        "experiment": {"max_run_seconds": 420}
    }


def run_sealed():
    sealed = json.loads(SEAL.read_text(encoding="utf-8"))
    geometry = read(ROOT / "datasets/casablanca_sumo/geometry.json")
    replay = _replay_config()
    RAW.mkdir(parents=True, exist_ok=True)
    jobs = []
    monitored = sorted({edge for case in sealed["cases"] if case.get("edges") for edge in case["edges"]})
    for condition, seed in SEEDS.items():
        source = ROOT / geometry["demands"][condition]
        if checksum(source) != geometry["demand_sha256"][condition]:
            raise SystemExit(f"demand checksum mismatch: {condition}")
        destination = RAW / "demand" / f"{condition}.rou.xml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        demand = _demand(source, destination, seed, 45)
        draw = f"fsv-{condition}"
        jobs.append({
            "draw": draw, "arm": "R", "condition": condition,
            "spec": {
                "network": str(ROOT / geometry["network"]),
                "demand": str(destination),
                "network_sha256": geometry["network_sha256"],
                "demand_sha256": demand["sha256"],
                "seed": seed + 1,
                "end": 3480,
                "state_at": [ISSUE],
                "event": [],
                "measure_edges": monitored,
            },
        })
    topology = read(archive_root() / "network.json")
    controls = run_controls(RAW, replay, topology, jobs, 2)
    plans = []
    job_table = {(job["draw"], job["arm"]): job for job in jobs}
    for case in sealed["cases"]:
        if case["status"] != "sealed":
            continue
        for charge in case["charges"]:
            trip_id = f"{case['id']}-{'below' if charge['offset_wh'] < 0 else 'above'}"
            if not charge["admissible"]:
                plans.append({
                    "id": trip_id, "draw": f"fsv-{case['condition']}", "arm": "R",
                    "predeclared_status": "inadmissible_charge",
                    "case": case["id"], "charge_wh": charge["charge_wh"],
                })
                continue
            plans.append({
                "id": trip_id,
                "draw": f"fsv-{case['condition']}",
                "arm": "R",
                "issue_s": ISSUE,
                "deadline_s": ISSUE + case["horizon_s"],
                "initial_soc": charge["charge_wh"] / CAPACITY_WH,
                "route": {
                    "edges": case["edges"],
                    "arrival_pos_m": case["arrival_pos_m"],
                },
                "case": case["id"],
                "origin": case["origin"],
                "condition": case["condition"],
                "rank": case["rank"],
                "site": case["site"],
                "horizon_s": case["horizon_s"],
                "threshold_wh": case["threshold_wh"],
                "charge_wh": charge["charge_wh"],
                "offset_wh": charge["offset_wh"],
                "predicted_arrival_s": case["predicted_arrival_s"],
                "predicted_feasible": charge["predicted_feasible"],
                "predicted_energy_wh": case["threshold_wh"] - RESERVE_WH,
            })
    write_lf_json(OUT / "experiment_d" / "probe_plan.json", {"plans": plans})
    outcomes = run_probes(RAW, replay, plans, jobs, controls, {"followup_s": FOLLOW_UP, "worker_count": 2})
    rows = []
    for outcome in outcomes:
        physical = outcome.get("physical") or {}
        summary = outcome.get("summary") or {}
        status = outcome.get("status")
        minimum = summary.get("minimum_wh", physical.get("minimum_wh"))
        arrival = summary.get("arrival_s", physical.get("request_to_arrival_s"))
        reserve_ok = None if minimum is None else minimum >= RESERVE_WH
        deadline_ok = None if arrival is None else arrival <= outcome.get("deadline_s", ISSUE)
        # arrival_s from adjudicate is absolute clock; request_to_arrival is elapsed.
        elapsed = physical.get("request_to_arrival_s")
        if elapsed is None and summary.get("arrival_s") is not None:
            elapsed = summary["arrival_s"] - ISSUE
        observed_feasible = None
        if status == "valid" and minimum is not None and elapsed is not None:
            observed_feasible = bool(minimum >= RESERVE_WH and elapsed <= outcome["horizon_s"])
            deadline_ok = elapsed <= outcome["horizon_s"]
        rows.append({
            "id": outcome["id"],
            "status": status,
            "case": outcome.get("case"),
            "origin": outcome.get("origin"),
            "condition": outcome.get("condition"),
            "rank": outcome.get("rank"),
            "horizon_s": outcome.get("horizon_s"),
            "charge_wh": outcome.get("charge_wh"),
            "offset_wh": outcome.get("offset_wh"),
            "threshold_wh": outcome.get("threshold_wh"),
            "predicted_feasible": outcome.get("predicted_feasible"),
            "predicted_arrival_s": outcome.get("predicted_arrival_s"),
            "predicted_energy_wh": outcome.get("predicted_energy_wh"),
            "simulated_arrival_s": elapsed,
            "minimum_wh": minimum,
            "reserve_ok": reserve_ok,
            "deadline_ok": deadline_ok,
            "observed_feasible": observed_feasible,
            "reason": outcome.get("reason") or physical.get("reason"),
            "prefix_matched": outcome.get("prefix_matched"),
        })
    write_lf_json(OUT / "experiment_d" / "outcomes.json", {
        "seal_sha256": sha256_file(SEAL),
        "n": len(rows),
        "rows": rows,
    })
    print("sumo outcomes", len(rows))


if __name__ == "__main__":
    import sys
    if sys.argv[1] == "seal":
        seal_cases()
    elif sys.argv[1] == "run":
        run_sealed()
    else:
        raise SystemExit("seal|run")
