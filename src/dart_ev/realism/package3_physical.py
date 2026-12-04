"""Package 3 fresh same-SOC physical validation (historical_motion retained).

Commands: preflight | freeze | seal | run | analyze
Preserves Step 8 and prior deposits. Predictor unchanged.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
import shutil
from pathlib import Path
from time import perf_counter_ns

import yaml

from dart_ev.incremental.schema import digest, read, write
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.models import Field
from dart_ev.realism.online import OnlineFootprint, OnlineIndex, millis
from dart_ev.realism.physical_validation_step8 import (
    RESERVE_WH, ablation_on_sealed, build_rows as step8_build_rows)
from dart_ev.realism.replay import control_specs, run_controls, run_probes
from dart_ev.realism.release_study import estimate, inputs, prepared, route_at
from dart_ev.realism.statistics import confusion, errors
from dart_ev.release_analysis import raw_one

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL_PATH = ROOT / "configs/physical_validation_package3.yaml"
LOCK_PATH = ROOT / "configs/physical_validation_package3.lock.json"
WORK = ROOT / "tmp/package3-physical"
OUT = ROOT / "results/source/package3_physical"
RECEIPT = ROOT / "results/verification/package3_physical_receipt.json"
DIAGNOSIS = OUT / "diagnosis_step8_rank2.md"
CAPACITY_WH = 26800


def load_protocol():
    return yaml.safe_load(PROTOCOL_PATH.read_text(encoding="utf-8"))


def sha256_bytes(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_lock():
    if not LOCK_PATH.is_file():
        raise ValueError("freeze the Package 3 protocol first")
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
        "kind": "package3 preflight control",
        "case": case,
        "seed": protocol["validation"]["seeds"][0],
        "arm": "R",
        "manifest_sha256": controls[case]["manifest_sha256"],
        "note": "development control only; not confirmatory",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "preflight.json", receipt)
    print(json.dumps(receipt, indent=1))
    return receipt


def freeze():
    protocol = load_protocol()
    if not (OUT / "preflight.json").is_file():
        raise ValueError("run preflight before freeze")
    if not DIAGNOSIS.is_file():
        raise ValueError("diagnosis_step8_rank2.md required before freeze")
    if protocol["predictor"]["change"] != "none":
        raise ValueError("Package 3 freeze expects predictor.change=none")
    if protocol["reserve_buffer"]["status"] != "deferred":
        raise ValueError("reserve buffer must remain deferred without sealed calibration")
    inp = inputs()
    prepared(inp)
    if LOCK_PATH.is_file():
        print(json.dumps({"status": "already_frozen",
                          "sealed_utc": json.loads(LOCK_PATH.read_text(encoding="utf-8"))["sealed_utc"]},
                         indent=1))
        return
    files = {
        "configs/physical_validation_package3.yaml": PROTOCOL_PATH,
        "configs/release.lock.json": ROOT / "configs/release.lock.json",
        "results/source/package3_physical/diagnosis_step8_rank2.md": DIAGNOSIS,
        "results/source/step8_physical/summary.json": ROOT / "results/source/step8_physical/summary.json",
    }
    sealed = {
        "schema": 1,
        "kind": "package3_physical_lock",
        "status": "frozen-awaiting-execution",
        "sealed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "predictor": protocol["predictor"],
        "reserve_buffer": protocol["reserve_buffer"],
        "files": {name: {"sha256": sha256_bytes(path), "bytes": path.stat().st_size}
                  for name, path in files.items()},
        "notes": "Frozen before Package 3 confirmatory outcomes; historical_motion retained.",
    }
    LOCK_PATH.write_bytes((json.dumps(sealed, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({"status": "frozen", "sealed_utc": sealed["sealed_utc"]}, indent=1))


def seal_plans(inp, jobs, protocol):
    release, _, _, topology, _, _ = inp
    fit, models, vehicle = prepared(inp)
    v = protocol["validation"]
    capacity = vehicle["capacity_wh"]
    release_limits = release["limits"]
    plans, predictions, attempts = [], [], []
    for job in jobs:
        i = job["index"]
        origin = topology["origins"][i % len(topology["origins"])]
        issue = v["issue_s"][i % 2]
        deadline = v["search_horizon"]
        condition = job["condition"]
        arm = job["arm"]
        event = None if arm == "R" else topology["corridors"][arm]
        field = Field(topology, models, vehicle, fit, [], condition, issue, event)
        fp = OnlineFootprint(topology)
        id_base = f"{job['draw']}-{arm}"
        base = {
            "draw": job["draw"], "arm": arm, "condition": condition,
            "origin": origin, "issue_s": issue, "seed": job["spec"]["seed"],
            "seed_index": i, "predictor": "historical_motion",
        }
        row = None
        for grid in v["search_grids"]:
            started = perf_counter_ns()
            try:
                index = OnlineIndex(fp, field, [origin], deadline, grid, release_limits, k=v["k"])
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
        seed_i = i
        if row is None or len(row["sites"]) < 1:
            for scope in ("rank1_same_soc", "rank2_same_soc"):
                plans.append(base | {"id": f"{id_base}-{scope}", "scope": scope,
                                     "budget_s": deadline, "deadline_s": issue + deadline,
                                     "predeclared_status": "resource_limit" if row is None else "no_witness",
                                     "no_witness": row is not None})
            print("sealed", id_base, "unavailable", flush=True)
            continue
        sites = row["sites"]
        paths = row["paths"]
        thresholds = row["threshold_wh"]
        margin = v["matched_margin_wh"] * (1 if i % 4 < 2 else -1)
        # Same-SOC charge anchored on rank-1 threshold (Package 3 correction).
        charge_same = max(models["reserve_wh"], thresholds[0] + margin)
        grid = attempts[-1]["grid_s"]
        route1 = route_at(topology, paths[0], sites[0], origin, id_base + "-rank1-route")
        pred1 = estimate(field, route1, grid, charge_same)
        if abs(pred1["threshold_wh"] - thresholds[0]) > 1e-7:
            raise ValueError("rank1 witness path replay disagrees with index threshold")
        plan1 = base | {
            "id": id_base + "-rank1_same_soc", "scope": "rank1_same_soc", "rank": 1,
            "budget_s": deadline, "deadline_s": issue + deadline,
            "route": route1, "grid_s": grid, "initial_soc": charge_same / capacity,
            "site": sites[0], "threshold_wh": thresholds[0],
            "matched_margin_wh": margin, "common_charge_wh": charge_same,
            "question": "near_threshold_rank1_same_soc_anchor",
        }
        plans.append(plan1)
        predictions.append({"id": plan1["id"], **pred1})

        if len(sites) < 2 or sites[0] == sites[1]:
            plans.append(base | {
                "id": id_base + "-rank2_same_soc", "scope": "rank2_same_soc", "rank": 2,
                "budget_s": deadline, "deadline_s": issue + deadline,
                "insufficient_sites": True, "no_witness": True,
                "question": "rank2_same_soc_as_rank1",
            })
        else:
            route2 = route_at(topology, paths[1], sites[1], origin, id_base + "-rank2-route")
            pred2 = estimate(field, route2, grid, charge_same)
            # Threshold check is against index threshold for site2; charge is shared.
            if abs(pred2["threshold_wh"] - thresholds[1]) > 1e-7:
                raise ValueError("rank2 witness path replay disagrees with index threshold")
            plan2 = base | {
                "id": id_base + "-rank2_same_soc", "scope": "rank2_same_soc", "rank": 2,
                "budget_s": deadline, "deadline_s": issue + deadline,
                "route": route2, "grid_s": grid, "initial_soc": charge_same / capacity,
                "site": sites[1], "threshold_wh": thresholds[1],
                "matched_margin_wh": margin, "common_charge_wh": charge_same,
                "rank1_site": sites[0],
                "question": "rank2_same_soc_as_rank1",
                "note": "True same initial charge as rank1_same_soc (not threshold2+margin).",
            }
            plans.append(plan2)
            predictions.append({"id": plan2["id"], **pred2})

        if seed_i in v["scopes_deadline_seed_indices"]:
            offset = v["deadline_offsets_s"][(i // 2) % 2]
            budget_d = max(30, int(pred1["elapsed_s"]) + offset)
            plan_d = base | {
                "id": id_base + "-rank1_deadline", "scope": "rank1_deadline", "rank": 1,
                "budget_s": budget_d, "deadline_s": issue + budget_d,
                "route": route1, "grid_s": grid, "initial_soc": charge_same / capacity,
                "site": sites[0], "threshold_wh": thresholds[0],
                "deadline_offset_s": offset, "pred_arrival_s_at_seal": pred1["elapsed_s"],
                "matched_margin_wh": margin, "common_charge_wh": charge_same,
                "question": "selected_path_deadline_stress",
            }
            plans.append(plan_d)
            predictions.append({"id": plan_d["id"], **pred1,
                                "deadline_offset_s": offset, "stressed_budget_s": budget_d})

        if len(sites) >= 2 and seed_i in v["scopes_ordinary_seed_indices"]:
            charge_ord = max(thresholds[0], thresholds[1]) + v["ordinary_headroom_wh"]
            charge_ord = min(capacity, max(models["reserve_wh"], charge_ord))
            for rank, site, path, thresh, route_suffix in (
                (1, sites[0], paths[0], thresholds[0], "ord1"),
                (2, sites[1], paths[1], thresholds[1], "ord2"),
            ):
                route = route_at(topology, path, site, origin, f"{id_base}-{route_suffix}-route")
                pred = estimate(field, route, grid, charge_ord)
                scope = f"ordinary_common_soc_rank{rank}"
                plan = base | {
                    "id": f"{id_base}-{scope}", "scope": scope, "rank": rank,
                    "budget_s": deadline, "deadline_s": issue + deadline,
                    "route": route, "grid_s": grid, "initial_soc": charge_ord / capacity,
                    "site": site, "threshold_wh": thresh,
                    "common_charge_wh": charge_ord,
                    "question": "ordinary_use_both_ranks_common_soc",
                }
                plans.append(plan)
                predictions.append({"id": plan["id"], **pred})

        if len(sites) >= 2 and seed_i in v["scopes_stress_seed_indices"]:
            charge_stress = max(models["reserve_wh"],
                                max(thresholds[0], thresholds[1]) + v["matched_margin_wh"])
            for rank, site, path, thresh, route_suffix in (
                (1, sites[0], paths[0], thresholds[0], "stress1"),
                (2, sites[1], paths[1], thresholds[1], "stress2"),
            ):
                route = route_at(topology, path, site, origin, f"{id_base}-{route_suffix}-route")
                pred = estimate(field, route, grid, charge_stress)
                scope = f"near_reserve_stress_rank{rank}"
                plan = base | {
                    "id": f"{id_base}-{scope}", "scope": scope, "rank": rank,
                    "budget_s": deadline, "deadline_s": issue + deadline,
                    "route": route, "grid_s": grid, "initial_soc": charge_stress / capacity,
                    "site": site, "threshold_wh": thresh,
                    "common_charge_wh": charge_stress,
                    "question": "near_reserve_both_ranks_common_soc",
                }
                plans.append(plan)
                predictions.append({"id": plan["id"], **pred})

        print("sealed", id_base, "sites", sites[:2], "same_soc_wh", charge_same, flush=True)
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
                  "condition": j["condition"], "seed": j["spec"]["seed"]} for j in jobs],
        "sealed_utc": datetime.now(timezone.utc).isoformat(),
        "predictor": protocol["predictor"],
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
    prior_seal = read(seal_path)
    if prior_seal["lock_sealed_utc"] != lock["sealed_utc"]:
        raise ValueError("forecast seal / lock mismatch")
    if prior_seal["plan_sha256"] != digest(prior_seal["evidence"]):
        raise ValueError("forecast evidence digest drift")
    if "controls" not in prior_seal:
        prior_seal["controls"] = claims
        write(seal_path, prior_seal)
    elif prior_seal["controls"] != claims:
        raise ValueError("control manifests no longer match seal")
    frozen = prior_seal["evidence"]
    runnable = [p for p in frozen["plans"] if "route" in p]
    print("starting sealed probes", len(runnable), "/", len(frozen["plans"]), flush=True)
    rows = run_probes(raw, replay, runnable, jobs, controls, design)
    # Attach predeclared non-runnable slots.
    seen = {r["id"] for r in rows}
    for plan in frozen["plans"]:
        if plan["id"] in seen:
            continue
        rows.append({
            "id": plan["id"], "draw": plan["draw"], "arm": plan["arm"],
            "scope": plan.get("scope"), "condition": plan["condition"],
            "budget_s": plan.get("budget_s"), "issue_s": plan["issue_s"],
            "status": plan.get("predeclared_status") or (
                "no_witness" if plan.get("no_witness") else "not_run"),
            "initial_soc": plan.get("initial_soc"),
        })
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


def analyze():
    lock = verify_lock()
    protocol = load_protocol()
    forecasts = read(OUT / "forecasts.json")
    outcomes = read(OUT / "outcomes.json")
    if forecasts["plan_sha256"] != digest(forecasts["evidence"]):
        raise ValueError("forecast digest drift")
    if outcomes["plan_sha256"] != forecasts["plan_sha256"]:
        raise ValueError("outcomes do not bind sealed plan")
    # Reuse Step 8 row builder (works for any scope with predictions).
    rows = step8_build_rows(forecasts, outcomes)
    write(OUT / "cases.json", {"rows": rows, "plan_sha256": forecasts["plan_sha256"]})

    by_scope = defaultdict(list)
    for row in rows:
        by_scope[row.get("scope") or "unknown"].append(row)

    def scope_metrics(subset):
        valid = [r for r in subset if r["status"] == "valid"]
        late = sum(1 for r in valid if r.get("actual_time") is False)
        cls = {key: confusion(valid, key) for key in ("joint", "time", "reserve")}
        # Explicit rates; undefined if denominator zero.
        for key, block in cls.items():
            tp, fp, tn, fn = block["tp"], block["fp"], block["tn"], block["fn"]
            block["fp_given_predicted_feasible"] = (
                None if (tp + fp) == 0 else fp / (tp + fp))
            block["fp_given_actual_infeasible"] = (
                None if (fp + tn) == 0 else fp / (fp + tn))
        return {
            "planned": len(subset),
            "status": dict(Counter(r["status"] for r in subset)),
            "valid": len(valid),
            "actual_late": late,
            "errors": {
                key: errors([r[f"error_{key}"] for r in valid if f"error_{key}" in r])
                for key in ("arrival_s", "margin_wh", "gross_wh", "regen_wh")
            },
            "classification": cls,
            "draws": sorted({r["draw"] for r in subset}),
        }

    scope_summary = {scope: scope_metrics(subset) for scope, subset in sorted(by_scope.items())}
    overall = scope_metrics(rows)

    # Same-SOC pairs: rank1/rank2 must share initial_soc when both valid.
    same_soc_pairs = []
    by_pair = defaultdict(dict)
    for plan in forecasts["evidence"]["plans"]:
        if plan.get("scope") in {"rank1_same_soc", "rank2_same_soc"} and "initial_soc" in plan:
            by_pair[f"{plan['draw']}-{plan['arm']}"][plan["scope"]] = plan
    for key, scopes in by_pair.items():
        if "rank1_same_soc" in scopes and "rank2_same_soc" in scopes:
            a, b = scopes["rank1_same_soc"], scopes["rank2_same_soc"]
            same_soc_pairs.append({
                "pair": key,
                "soc_equal": abs(a["initial_soc"] - b["initial_soc"]) < 1e-12,
                "sites_distinct": a.get("site") != b.get("site"),
                "charge_wh": a.get("common_charge_wh"),
            })
    same_soc_ok = all(p["soc_equal"] and p["sites_distinct"] for p in same_soc_pairs)

    # Same-SOC physical feasibility counts among valid paired probes.
    case_by_id = {r["id"]: r for r in rows}
    feasible_both = 0
    modeled_both = 0
    paired_valid = 0
    for key, scopes in by_pair.items():
        if "rank1_same_soc" not in scopes or "rank2_same_soc" not in scopes:
            continue
        r1 = case_by_id.get(scopes["rank1_same_soc"]["id"])
        r2 = case_by_id.get(scopes["rank2_same_soc"]["id"])
        if not r1 or not r2 or r1["status"] != "valid" or r2["status"] != "valid":
            continue
        paired_valid += 1
        if r1.get("pred_reserve") and r2.get("pred_reserve"):
            modeled_both += 1
        if r1.get("actual_reserve") and r2.get("actual_reserve"):
            feasible_both += 1

    inp = inputs()
    abl = ablation_on_sealed(inp, forecasts["evidence"]["plans"],
                             forecasts["evidence"]["predictions"])
    write(OUT / "ablations.json", {"rows": abl, "note": "predictor-only; same sealed routes"})

    checked = {}
    readbacks = []
    raw_root = WORK / "physical"
    seal_proxy = {
        "evidence": forecasts["evidence"],
        "sealed_utc": forecasts["sealed_utc"],
        "controls": forecasts.get("controls") or {},
    }
    for case in outcomes["results"]:
        if case["status"] != "valid" or "physical" not in case:
            continue
        readbacks.append(raw_one(raw_root, case, case["physical"], checked, seal_proxy))
    write(OUT / "raw_readback.json", {
        "count": len(readbacks), "prefixes": len(checked), "readbacks": readbacks,
    })

    r2 = scope_summary.get("rank2_same_soc", {})
    r2_arrival = (r2.get("errors") or {}).get("arrival_s") or {}
    r2_reserve = (r2.get("classification") or {}).get("reserve") or {}
    verdict = "PACKAGE3_PHYSICAL_COMPLETE"
    if not same_soc_ok:
        verdict = "PACKAGE3_SAME_SOC_CONTRACT_FAILURE"
    if overall["valid"] == 0:
        verdict = "PACKAGE3_NO_VALID_PROBES"

    receipt = {
        "kind": "package3 physical validation receipt",
        "lock_sealed_utc": lock["sealed_utc"],
        "predictor": protocol["predictor"],
        "reserve_buffer": protocol["reserve_buffer"],
        "seeds": protocol["validation"]["seeds"],
        "jobs_controls": len(forecasts.get("controls") or {}),
        "plans": len(forecasts["evidence"]["plans"]),
        "predictions": len(forecasts["evidence"]["predictions"]),
        "overall": overall,
        "by_scope": scope_summary,
        "same_soc_pairs": same_soc_pairs,
        "same_soc_contract_ok": same_soc_ok,
        "same_soc_replayed_alternatives": {
            "paired_valid": paired_valid,
            "physically_feasible_both": feasible_both,
            "modeled_feasible_both": modeled_both,
            "disagreement_modeled_vs_physical_both": modeled_both - feasible_both,
        },
        "raw_readbacks": len(readbacks),
        "ablation_rows": len(abl),
        "step8_unchanged": True,
        "diagnosis": "results/source/package3_physical/diagnosis_step8_rank2.md",
        "ratio_units": "physical Wh; arrival seconds from issue",
        "traffic_independence": "paired_demand_draws",
        "simulator_scope": (
            "Casablanca geometry observed; demand and battery trajectories simulated; "
            "three sites are approach proxies; charger operation/queue unknown."
        ),
        "verdict": verdict,
        "rank2_same_soc_arrival_medae_s": r2_arrival.get("medae"),
        "rank2_same_soc_reserve_fp": r2_reserve.get("fp"),
        "conclusion": (
            f"Package 3 panel: {overall['planned']} planned, {overall['valid']} valid; "
            f"same-SOC contract ok={same_soc_ok}; predictor retained (historical_motion); "
            f"reserve buffer deferred. Rank2 same-SOC arrival MedAE="
            f"{r2_arrival.get('medae')}; reserve FP={r2_reserve.get('fp')}."
        ),
    }
    write(RECEIPT, receipt)
    write(OUT / "summary.json", receipt)
    conclusion = OUT / "scientific_conclusion.md"
    conclusion.write_text(
        f"# Package 3 physical conclusion\n\n"
        f"**Verdict:** `{verdict}`\n\n"
        f"{receipt['conclusion']}\n\n"
        f"Predictor: historical_motion retained (see diagnosis). "
        f"No field/safety claim. Step 8 deposits unchanged.\n",
        encoding="utf-8")
    print(json.dumps({
        "verdict": verdict,
        "overall_status": overall["status"],
        "by_scope_valid": {s: v["valid"] for s, v in scope_summary.items()},
        "same_soc_ok": same_soc_ok,
        "readbacks": len(readbacks),
        "rank2_medae": r2_arrival.get("medae"),
        "rank2_fp": r2_reserve.get("fp"),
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
