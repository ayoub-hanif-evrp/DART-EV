"""Step 8 — sealed both-rank and near-deadline physical validation (R5).

Commands:
  preflight  one development control (seed 290001, arm R) before sealing
  freeze     write immutable lock after protocol + inputs hash
  seal       seal forecasts/plans before any held-out probe
  run        matched controls + sealed probes
  analyze    metrics, confusion, ablations, raw readback, receipt

Raw trees: tmp/step8-physical/. Compact deposits: results/source/step8_physical/
and results/verification/step8_physical_receipt.json.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys
from time import perf_counter_ns

import yaml

from dart_ev.incremental.schema import checksum, digest, read, write
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.models import METHODS, Field
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, millis
from dart_ev.realism.replay import control_specs, run_controls, run_probes
from dart_ev.realism.release_study import estimate, inputs, prepared, route_at, source_hash
from dart_ev.realism.statistics import confusion, errors
from dart_ev.release_analysis import raw_one

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL_PATH = ROOT / "configs/physical_validation_step8.yaml"
LOCK_PATH = ROOT / "configs/physical_validation_step8.lock.json"
WORK = ROOT / "tmp/step8-physical"
OUT = ROOT / "results/source/step8_physical"
RECEIPT = ROOT / "results/verification/step8_physical_receipt.json"
RESERVE_WH = 1340
CAPACITY_WH = 26800


def load_protocol():
    return yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))


def sha256_bytes(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_lock():
    if not LOCK_PATH.is_file():
        raise ValueError("freeze the Step 8 protocol first")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    errors_ = []
    for name, expected in lock["files"].items():
        path = ROOT / name
        if not path.is_file():
            errors_.append(f"missing {name}")
            continue
        if sha256_bytes(path) != expected["sha256"]:
            errors_.append(f"hash drift: {name}")
    if errors_:
        raise ValueError("; ".join(errors_))
    return lock


def settings_from(protocol, prior_generation):
    v = protocol["validation"]
    return prior_generation | {
        "test_seeds": v["seeds"],
        "issue_s": v["issue_s"],
        "worker_count": v["worker_count"],
    }


def preflight():
    """One development control only — sizing/connectivity, not confirmatory."""
    protocol = load_protocol()
    inp = inputs()
    _, prior, _, topology, full, replay = inp
    prepared(inp)
    raw = WORK / "preflight"
    if raw.exists():
        shutil.rmtree(raw)
    raw.mkdir(parents=True)
    design = settings_from(protocol, prior["generation"])
    design["test_seeds"] = [protocol["validation"]["seeds"][0]]
    jobs = control_specs(ROOT.resolve(), raw.resolve(), full, design, "test")
    jobs = [j for j in jobs if j["arm"] == "R"]
    controls = run_controls(raw, replay, topology, jobs, 1)
    case = next(iter(controls))
    receipt = {
        "kind": "step-8 preflight control",
        "case": case,
        "seed": protocol["validation"]["seeds"][0],
        "arm": "R",
        "manifest_sha256": controls[case]["manifest_sha256"],
        "flow": controls[case].get("flow"),
        "note": "development control only; not part of the confirmatory panel",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "preflight.json", receipt)
    print(json.dumps(receipt, indent=1))
    return receipt


def freeze():
    protocol = load_protocol()
    if not (OUT / "preflight.json").is_file():
        raise ValueError("run preflight before freeze")
    inp = inputs()
    prepared(inp)
    files = [
        "configs/physical_validation_step8.yaml",
        "configs/release.yaml",
        "configs/release.lock.json",
        "configs/corrected_protocol.yaml",
        "configs/experiment.yaml",
        "src/dart_ev/realism/physical_validation_step8.py",
        "src/dart_ev/realism/replay.py",
        "src/dart_ev/realism/release_study.py",
        "src/dart_ev/realism/models.py",
        "results/source/step8_physical/preflight.json",
    ]
    lock = {
        "schema": 1,
        "name": "physical-validation-step8",
        "status": "frozen",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "protocol": "configs/physical_validation_step8.yaml",
        "files": {name: {"bytes": (ROOT / name).stat().st_size,
                         "sha256": sha256_bytes(ROOT / name)} for name in files},
        "seeds": protocol["validation"]["seeds"],
        "scopes": protocol["validation"]["scopes"],
        "fit_sha256": checksum(ROOT / "tmp/final-release/fitted.json"),
        "reserve_buffer": protocol["reserve_buffer"],
        "note": "Immutable pre-outcome lock. Do not retune from Step 8 probe outcomes.",
    }
    if LOCK_PATH.exists():
        prior = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        # Allow re-freeze only if file set changed before confirmatory seal.
        if (WORK / "physical" / "probe_plan.json").exists():
            raise ValueError("cannot re-freeze after sealed probes exist")
    LOCK_PATH.write_bytes((json.dumps(lock, indent=1) + "\n").encode("utf-8"))
    print("frozen", lock["sealed_utc"], "seeds", lock["seeds"])
    return lock


def seal_plans(inp, jobs, protocol):
    """Seal rank1, rank2, and rank1_deadline plans before any probe outcomes."""
    release_limits = inp[0]["limits"]
    _, _, _, topology, _, _ = inp
    fit, models, vehicle = prepared(inp)
    v = protocol["validation"]
    fp = OnlineFootprint(topology)
    plans, predictions, attempts = [], [], []
    capacity = vehicle["capacity_wh"]
    deadline = v["search_horizon"]
    k = v["k"]
    for job in jobs:
        draw, arm, i = job["draw"], job["arm"], job["index"]
        origin = topology["origins"][i % len(topology["origins"])]
        issue = v["issue_s"][i % 2]
        event = None if arm == "R" else topology["corridors"][arm]
        field = Field(topology, models, vehicle, fit, [], job["condition"], issue, event)
        base = {"draw": draw, "arm": arm, "condition": job["condition"],
                "origin": origin, "issue_s": issue}
        id_base = f"{draw}-{arm}"
        row = None
        grid = None
        for grid in v["search_grids"]:
            started = perf_counter_ns()
            try:
                index = OnlineIndex(fp, field, [origin], deadline, grid, release_limits, k=k)
                metrics = index.build
                row = index.query()[0]
                del index
                attempts.append(base | {"id": id_base + "-index", "grid_s": grid,
                                        "status": "ok", "answers": row,
                                        "ms": millis(started), **metrics})
                break
            except IndexLimit as error:
                attempts.append(base | {"id": id_base + "-index", "grid_s": grid,
                                        "status": "resource_limit", "ms": millis(started),
                                        "states": error.states, "arcs": error.arcs})
        if row is None:
            for scope in v["scopes"]:
                plans.append(base | {"id": f"{id_base}-{scope}", "scope": scope,
                                     "budget_s": deadline, "deadline_s": issue + deadline,
                                     "predeclared_status": "resource_limit"})
            print("sealed", id_base, "resource_limit", flush=True)
            continue
        sites = row["sites"]
        paths = row["paths"]
        thresholds = row["threshold_wh"]
        if len(sites) < 1:
            for scope in v["scopes"]:
                plans.append(base | {"id": f"{id_base}-{scope}", "scope": scope,
                                     "budget_s": deadline, "deadline_s": issue + deadline,
                                     "no_witness": True})
            print("sealed", id_base, "no_witness", flush=True)
            continue
        # Rank-1.
        margin = v["matched_margin_wh"] * (1 if i % 4 < 2 else -1)
        charge1 = max(models["reserve_wh"], thresholds[0] + margin)
        route1 = route_at(topology, paths[0], sites[0], origin, id_base + "-rank1-route")
        pred1 = estimate(field, route1, grid, charge1)
        if abs(pred1["threshold_wh"] - thresholds[0]) > 1e-7:
            raise ValueError("rank1 witness path replay disagrees with index threshold")
        plan1 = base | {
            "id": id_base + "-rank1", "scope": "rank1", "rank": 1,
            "budget_s": deadline, "deadline_s": issue + deadline,
            "route": route1, "grid_s": grid, "initial_soc": charge1 / capacity,
            "site": sites[0], "threshold_wh": thresholds[0],
            "matched_margin_wh": margin,
            "question": "selected_witness_timely_prediction",
        }
        plans.append(plan1)
        predictions.append({"id": plan1["id"], **pred1})
        # Rank-2 (same initial state; distinct site; also availability-change evidence).
        if len(sites) < 2:
            plans.append(base | {
                "id": id_base + "-rank2", "scope": "rank2", "rank": 2,
                "budget_s": deadline, "deadline_s": issue + deadline,
                "insufficient_sites": True, "no_witness": True,
                "question": "second_site_alternative_same_initial_state",
            })
        else:
            if sites[0] == sites[1]:
                raise ValueError(f"rank1/rank2 sites not distinct: {sites}")
            charge2 = max(models["reserve_wh"], thresholds[1] + margin)
            route2 = route_at(topology, paths[1], sites[1], origin, id_base + "-rank2-route")
            pred2 = estimate(field, route2, grid, charge2)
            if abs(pred2["threshold_wh"] - thresholds[1]) > 1e-7:
                raise ValueError("rank2 witness path replay disagrees with index threshold")
            plan2 = base | {
                "id": id_base + "-rank2", "scope": "rank2", "rank": 2,
                "budget_s": deadline, "deadline_s": issue + deadline,
                "route": route2, "grid_s": grid, "initial_soc": charge2 / capacity,
                "site": sites[1], "threshold_wh": thresholds[1],
                "rank1_site_excluded": sites[0],
                "matched_margin_wh": margin,
                "exogenous_first_site_removed": True,
                "question": "second_site_alternative_same_initial_state",
                "note": "Not a sequential trip from rank1; same initial state. "
                        "Also the availability-change arm (first site modeled ineligible).",
            }
            plans.append(plan2)
            predictions.append({"id": plan2["id"], **pred2})
        # Selected-path deadline stress (separate question; can arrive late).
        offset = v["deadline_offsets_s"][(i // 2) % 2]
        budget_d = max(30, int(pred1["elapsed_s"]) + offset)
        plan_d = base | {
            "id": id_base + "-rank1_deadline", "scope": "rank1_deadline", "rank": 1,
            "budget_s": budget_d, "deadline_s": issue + budget_d,
            "route": route1, "grid_s": grid, "initial_soc": charge1 / capacity,
            "site": sites[0], "threshold_wh": thresholds[0],
            "deadline_offset_s": offset, "pred_arrival_s_at_seal": pred1["elapsed_s"],
            "matched_margin_wh": margin,
            "question": "selected_path_fixed_route_deadline_stress",
        }
        plans.append(plan_d)
        predictions.append({"id": plan_d["id"], **pred1,
                            "deadline_offset_s": offset, "stressed_budget_s": budget_d})
        print("sealed", id_base, "sites", sites[:2], "grid", grid, flush=True)
    return {"plans": plans, "predictions": predictions, "index_attempts": attempts}


def seal():
    lock = verify_lock()
    protocol = load_protocol()
    inp = inputs()
    _, prior, _, _, full, _ = inp
    design = settings_from(protocol, prior["generation"])
    raw = WORK / "physical"
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "demand").mkdir(exist_ok=True)
    jobs = control_specs(ROOT.resolve(), raw.resolve(), full, design, "test")
    seal_path = OUT / "forecasts.json"
    if seal_path.exists():
        prior_seal = read(seal_path)
        if prior_seal.get("lock_sealed_utc") != lock["sealed_utc"]:
            raise ValueError("existing forecast seal does not match current lock")
        print("forecast seal already present", seal_path)
        return prior_seal
    frozen = seal_plans(inp, jobs, protocol)
    payload = {
        "evidence": frozen,
        "plan_sha256": digest(frozen),
        "lock_sealed_utc": lock["sealed_utc"],
        "protocol_sha256": sha256_bytes(PROTOCOL_PATH),
        "jobs": [{"draw": j["draw"], "arm": j["arm"], "index": j["index"],
                  "condition": j["condition"]} for j in jobs],
        "sealed_utc": datetime.now(timezone.utc).isoformat(),
        "scopes": protocol["validation"]["scopes"],
        "seeds": protocol["validation"]["seeds"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write(seal_path, payload)
    print("sealed plans", len(frozen["plans"]), "predictions", len(frozen["predictions"]))
    return payload


def run_panel():
    lock = verify_lock()
    protocol = load_protocol()
    inp = inputs()
    release, prior, _, topology, full, replay = inp
    if shutil.disk_usage(ROOT).free < release["limits"]["minimum_disk_gib"] * 2**30:
        raise MemoryError("simulation storage below the frozen floor")
    design = settings_from(protocol, prior["generation"])
    raw = WORK / "physical"
    raw.mkdir(parents=True, exist_ok=True)
    jobs = control_specs(ROOT.resolve(), raw.resolve(), full, design, "test")
    print("running", len(jobs), "matched controls", flush=True)
    controls = run_controls(raw, replay, topology, jobs, design["worker_count"])
    claims = {key: row["manifest_sha256"] for key, row in controls.items()}
    seal_path = OUT / "forecasts.json"
    if not seal_path.exists():
        raise ValueError("seal forecasts before run")
    prior_seal = read(seal_path)
    if prior_seal["lock_sealed_utc"] != lock["sealed_utc"]:
        raise ValueError("forecast seal / lock mismatch")
    if prior_seal["plan_sha256"] != digest(prior_seal["evidence"]):
        raise ValueError("forecast evidence digest drift")
    # Bind controls into the seal once (first run).
    if "controls" not in prior_seal:
        prior_seal["controls"] = claims
        write(seal_path, prior_seal)
    elif prior_seal["controls"] != claims:
        raise ValueError("control manifests no longer match seal")
    frozen = prior_seal["evidence"]
    print("starting sealed probes", len(frozen["plans"]), flush=True)
    rows = run_probes(raw, replay, frozen["plans"], jobs, controls, design)
    compact = [{k: v for k, v in row.items() if k != "ticks"} for row in rows]
    traces = {row["id"]: row["ticks"] for row in rows if "ticks" in row}
    (OUT / "traces.json.gz").write_bytes(
        gzip.compress(json.dumps(traces, separators=(",", ":"), sort_keys=True).encode(), mtime=0))
    write(OUT / "outcomes.json", {
        "plan_sha256": digest(frozen),
        "lock_sealed_utc": lock["sealed_utc"],
        "results": compact,
        "flow": {key: row.get("flow") for key, row in controls.items()},
    })
    print("outcomes", dict(Counter(f"{r.get('scope')}/{r['status']}" for r in rows)), flush=True)
    return compact


def ablation_on_sealed(inp, plans, predictions):
    """Recompute ablation predictors on sealed routes — no new SUMO."""
    _, _, _, topology, _, _ = inp
    fit, models, vehicle = prepared(inp)
    by_pred = {p["id"]: p for p in predictions}
    rows = []
    for plan in plans:
        if plan.get("predeclared_status") or plan.get("no_witness") or "route" not in plan:
            continue
        field = Field(topology, models, vehicle, fit, [], plan["condition"],
                      plan["issue_s"], None if plan["arm"] == "R" else topology["corridors"][plan["arm"]])
        charge = plan["initial_soc"] * vehicle["capacity_wh"]
        sealed = by_pred.get(plan["id"], {})
        for method, (traffic, energy, grid) in METHODS.items():
            try:
                forecast = field.path(plan["route"]["edges"], plan["route"]["arrival_pos_m"],
                                      grid, traffic, energy, charge)
            except Exception as error:  # noqa: BLE001 — record unavailable methods
                rows.append({"id": plan["id"], "scope": plan["scope"], "method": method,
                             "status": "unavailable", "reason": str(error)[:200]})
                continue
            rows.append({
                "id": plan["id"], "scope": plan["scope"], "method": method,
                "status": "ok",
                "elapsed_s": forecast["elapsed_s"],
                "min_wh": forecast["min_wh"],
                "threshold_wh": forecast["threshold_wh"],
                "sealed_historical_motion_elapsed_s": sealed.get("elapsed_s"),
                "sealed_historical_motion_min_wh": sealed.get("min_wh"),
            })
    return rows


def build_rows(forecasts, outcomes):
    plans = {p["id"]: p for p in forecasts["evidence"]["plans"]}
    predictions = {p["id"]: p for p in forecasts["evidence"]["predictions"]}
    rows = []
    for case in outcomes["results"]:
        plan = plans[case["id"]]
        row = {k: case.get(k) for k in (
            "id", "draw", "arm", "scope", "condition", "budget_s", "status",
            "grid_s", "initial_soc")}
        row["rank"] = plan.get("rank")
        row["site"] = plan.get("site")
        row["question"] = plan.get("question")
        row["deadline_offset_s"] = plan.get("deadline_offset_s")
        forecast = predictions.get(case["id"], {})
        if forecast:
            row |= {
                "pred_arrival_s": forecast["elapsed_s"],
                "pred_margin_wh": forecast["min_wh"] - RESERVE_WH,
                "pred_gross_wh": forecast["gross_wh"],
                "pred_regen_wh": forecast["regen_wh"],
                "pred_time": forecast["elapsed_s"] <= case["budget_s"],
                "pred_reserve": forecast["min_wh"] >= RESERVE_WH,
            }
            row["pred_joint"] = row["pred_time"] and row["pred_reserve"]
        if case["status"] == "valid":
            sample = case["physical"]
            elapsed = sample["arrival_s"] - case["issue_s"]
            minimum = sample["minimum_wh"]
            row |= {
                "actual_arrival_s": elapsed,
                "actual_margin_wh": minimum - RESERVE_WH,
                "actual_gross_wh": sample["gross_wh"],
                "actual_regen_wh": sample["regenerated_wh"],
                "actual_net_wh": sample.get("net_wh"),
                "actual_peak_wh": sample.get("peak_wh"),
                "actual_minimum_wh": minimum,
                "actual_time": elapsed <= case["budget_s"],
                "actual_reserve": minimum >= RESERVE_WH,
            }
            row["actual_joint"] = row["actual_time"] and row["actual_reserve"]
            for key in ("arrival_s", "margin_wh", "gross_wh", "regen_wh"):
                row[f"error_{key}"] = row[f"pred_{key}"] - row[f"actual_{key}"]
        rows.append(row)
    return rows


def analyze():
    lock = verify_lock()
    protocol = load_protocol()
    forecasts = read(OUT / "forecasts.json")
    outcomes = read(OUT / "outcomes.json")
    if forecasts["plan_sha256"] != digest(forecasts["evidence"]):
        raise ValueError("forecast digest drift")
    if outcomes["plan_sha256"] != forecasts["plan_sha256"]:
        raise ValueError("outcomes do not bind sealed plan")
    rows = build_rows(forecasts, outcomes)
    write(OUT / "cases.json", {"rows": rows, "plan_sha256": forecasts["plan_sha256"]})

    by_scope = defaultdict(list)
    for row in rows:
        by_scope[row.get("scope") or "unknown"].append(row)

    def scope_metrics(subset):
        valid = [r for r in subset if r["status"] == "valid"]
        late = sum(1 for r in valid if r.get("actual_time") is False)
        return {
            "planned": len(subset),
            "status": dict(Counter(r["status"] for r in subset)),
            "valid": len(valid),
            "actual_late": late,
            "errors": {
                key: errors([r[f"error_{key}"] for r in valid if f"error_{key}" in r])
                for key in ("arrival_s", "margin_wh", "gross_wh", "regen_wh")
            },
            "classification": {key: confusion(valid, key) for key in ("joint", "time", "reserve")},
            "draws": sorted({r["draw"] for r in subset}),
        }

    scope_summary = {scope: scope_metrics(subset) for scope, subset in sorted(by_scope.items())}
    overall = scope_metrics(rows)

    # Rank-1 vs rank-2 site distinctness check on sealed plans.
    pairs = defaultdict(dict)
    for plan in forecasts["evidence"]["plans"]:
        if plan.get("scope") in {"rank1", "rank2"} and "site" in plan:
            pairs[f"{plan['draw']}-{plan['arm']}"][plan["scope"]] = plan["site"]
    distinct = []
    for key, sites in pairs.items():
        if "rank1" in sites and "rank2" in sites:
            distinct.append({"pair": key, "rank1": sites["rank1"], "rank2": sites["rank2"],
                             "distinct": sites["rank1"] != sites["rank2"]})
    distinct_ok = all(d["distinct"] for d in distinct) if distinct else False

    # Ablations on sealed routes (no new SUMO).
    inp = inputs()
    abl = ablation_on_sealed(inp, forecasts["evidence"]["plans"],
                             forecasts["evidence"]["predictions"])
    write(OUT / "ablations.json", {"rows": abl, "note": "predictor-only; same sealed routes"})

    # Independent raw readback for every valid probe.
    checked = {}
    readbacks = []
    raw_root = WORK / "physical"
    seal_proxy = {
        "evidence": forecasts["evidence"],
        "sealed_utc": forecasts["sealed_utc"],
        "controls": forecasts.get("controls") or {},
    }
    for case in outcomes["results"]:
        if case["status"] != "valid":
            continue
        readbacks.append(raw_one(raw_root, case, case["physical"], checked, seal_proxy))
    write(OUT / "raw_readback.json", {
        "count": len(readbacks), "prefixes": len(checked), "readbacks": readbacks,
    })

    # Late-class support.
    deadline_rows = by_scope.get("rank1_deadline", [])
    late_support = {
        "rank1_deadline_valid": sum(1 for r in deadline_rows if r["status"] == "valid"),
        "actual_late": sum(1 for r in deadline_rows
                           if r["status"] == "valid" and r.get("actual_time") is False),
        "predicted_late": sum(1 for r in deadline_rows
                              if r["status"] == "valid" and r.get("pred_time") is False),
        "note": "Selected witnesses under the indexed horizon remain timely by construction; "
                "late class is sought under sealed deadline stress only.",
    }

    prior_fp_note = (
        "Historical 144-route joint confusion retains two false-feasible outcomes "
        "from one paired draw; they remain visible and are not overwritten."
    )

    verdict = "STEP8_PANEL_COMPLETE"
    if not distinct_ok and distinct:
        verdict = "STEP8_RANK_DISTINCTNESS_FAILURE"
    if overall["valid"] == 0:
        verdict = "STEP8_NO_VALID_PROBES"

    receipt = {
        "kind": "step-8 physical validation receipt",
        "lock_sealed_utc": lock["sealed_utc"],
        "seeds": protocol["validation"]["seeds"],
        "scopes": protocol["validation"]["scopes"],
        "jobs_controls": len(forecasts.get("controls") or {}),
        "plans": len(forecasts["evidence"]["plans"]),
        "predictions": len(forecasts["evidence"]["predictions"]),
        "overall": overall,
        "by_scope": scope_summary,
        "rank_site_pairs": distinct,
        "rank_sites_all_distinct": distinct_ok,
        "late_class_support": late_support,
        "raw_readbacks": len(readbacks),
        "ablation_rows": len(abl),
        "reserve_buffer": protocol["reserve_buffer"],
        "prior_false_feasible_note": prior_fp_note,
        "ratio_units": "physical Wh; arrival seconds from issue",
        "traffic_independence": "paired_demand_draws",
        "verdict": verdict,
        "conclusion": (
            f"Step 8 sealed panel: {overall['planned']} planned probes, "
            f"{overall['valid']} valid, status={overall['status']}. "
            f"Both ranks attempted; rank sites distinct={distinct_ok}. "
            f"Deadline-stress actual late={late_support['actual_late']}. "
            f"Reserve-buffer evaluation deferred. {prior_fp_note}"
        ),
    }
    write(RECEIPT, receipt)
    write(OUT / "summary.json", receipt)
    print(json.dumps({
        "verdict": verdict,
        "overall_status": overall["status"],
        "by_scope_valid": {s: v["valid"] for s, v in scope_summary.items()},
        "late": late_support,
        "distinct_ok": distinct_ok,
        "readbacks": len(readbacks),
    }, indent=1))
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["preflight", "freeze", "seal", "run", "analyze"])
    args = parser.parse_args(argv)
    if args.command == "preflight":
        preflight()
    elif args.command == "freeze":
        freeze()
    elif args.command == "seal":
        seal()
    elif args.command == "run":
        run_panel()
    elif args.command == "analyze":
        analyze()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
