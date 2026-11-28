#!/usr/bin/env python3
"""Preflight, seal and execute only the P4 confirmatory phase."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace
from datetime import datetime, timezone
from threading import Event

from dart_ev.paths import project_root
from dart_ev.stage5_1.diagnostics import _frames, _read, cutoff_edge_hash
from dart_ev.stage5_1.evidence import file_hash, fingerprint, normalized_text_hash, write_json
from dart_ev.stage5_1.p3_manipulation import demand_routes, inspect_control, paired_window, teleport_fraction
from dart_ev.stage5_1.p3_r1_analysis import predictions
from dart_ev.stage5_1.p3_r1_observations import entry_cohorts, probe_geometry
from dart_ev.stage5_1.p4_analysis import design, evaluate
from dart_ev.stage5_1.p4_diagnostics import secondary
from dart_ev.stage5_1.panel import jitter_demand
from dart_ev.stage5_1.simulator import run
from stage5_1_p3_r1 import BIND, P2_TRAINING, check_freeze, load_yaml, spec_of
from stage5_1_p3_r1_review import verify_outcomes, verify_predictions
from stage5_1_p4_verify import verify

RAW = "results/stage5_1/raw/p4-confirmatory-v1"
COMPACT = "results/stage5_1/p4"
CONFIG = "configs/stage5_1_p4.yaml"
FROZEN = (*BIND, CONFIG, "reports/stage5_1/P4_PROTOCOL.md", "scripts/stage5_1_p4.py", "scripts/stage5_1_p4_verify.py",
          "scripts/stage5_1_p4_artifacts.py", "scripts/stage5_1_p3_r1_archive.py", "src/dart_ev/stage5_1/p4_analysis.py", "src/dart_ev/stage5_1/p4_diagnostics.py",
          "tests/test_stage5_1_p4.py", "results/stage5_1/p4/approval.json")


def read(path):
    return json.loads(path.read_bytes())


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def now():
    return datetime.now(timezone.utc)


def committed(root, commit, path):
    return git(root, "show", f"{commit}:{path}").decode("utf-8").replace("\r\n", "\n")


def binding(root):
    return {path: normalized_text_hash(root / path) for path in FROZEN}


def resources(root, cfg, pilot):
    free = shutil.disk_usage(root).free
    choices = []
    for number, label in ((cfg["preferred_draws"], "preferred"), (cfg["fallback_draws"], "fallback")):
        budget = cfg[f"{label}_budget"]
        core, controls = number * 56, number * 4
        rates = pilot["budget"]
        p90bytes = rates["core"]["p90_raw_bytes"]*core + rates["controls"]["p90_raw_bytes"]*controls
        p90hours = (rates["core"]["p90_runtime_s"]*core + rates["controls"]["p90_runtime_s"]*controls)/(3600*cfg["processes_max"])
        required = sum(budget.values())*10**9
        choices.append({"draws": number, "core": core, "controls": controls, "budget": {**budget, "wall_h": cfg["wall_h"]},
                        "minimum_free_bytes": required, "p90_per_process_projection_raw_bytes": p90bytes,
                        "p90_per_process_projection_wall_h": p90hours,
                        "feasible": free >= required and p90bytes <= budget["raw_gb"]*10**9 and p90hours <= cfg["wall_h"]})
    selected = next((item for item in choices if item["feasible"]), None)
    return {"checked_utc": now().isoformat(), "workspace_free_bytes": free, "choices": choices, "selected": selected}


def preflight(root):
    if (root / RAW).exists() or (root / COMPACT / "lock.json").exists():
        raise ValueError("preflight must precede confirmatory exposure")
    cfg = load_yaml(root / CONFIG)
    reviewed = cfg["reviewed_pilot_commit"]
    approval = read(root / COMPACT / "approval.json")
    if approval["reviewed_commit"] != reviewed or approval["conditional_authorization"] != cfg["authorization"]:
        raise ValueError("approval record differs from P4 configuration")
    git(root, "merge-base", "--is-ancestor", reviewed, "HEAD")
    pilot_plan, pilot_id = check_freeze(root)
    prefix = "results/stage5_1/p3_r1"
    inputs = {name: json.loads(committed(root, reviewed, f"{prefix}/{name}.json")) for name in (
        "pilot_summary", "factorial_predictions", "execution_outcomes", "paired_decisions", "freeze",
    )}
    if inputs["freeze"]["freeze_id"] != pilot_id or pilot_plan != inputs["freeze"]["plan"]:
        raise ValueError("pilot plan does not match the accepted checkpoint")
    prediction = inputs["factorial_predictions"]["predictions"]
    physical = inputs["execution_outcomes"]["entries"]
    draws, origins, _, panels, estimates = evaluate(pilot_plan, prediction, physical)
    audit = verify(pilot_plan, prediction, physical, panels, estimates)
    pilot = inputs["pilot_summary"]
    old, new = pilot["primary"], estimates["primary"]
    inference = new["primary_interval"]
    if not (inference["draw_values_s"] == {d: row["delta_s"] for d, row in old["draws"].items()}
            and abs(inference["mean_s"]-old["mean_s"]) < 1e-9 and new["complete_oracle_cases"] == old["complete_oracle"]
            and new["known_selected_cases"] == old["known_selected"] and new["all_feasible_bounds_s"] == old["bounds_s"]
            and all(abs(a-b)<1e-9 for a, b in zip(inference["t95_s"], pilot["precision"]["small_sample_95pct_t_interval_s"], strict=True))):
        raise ValueError("generalized analysis does not reproduce the frozen pilot primary result")
    stored_cells = {(row["draw"], row["origin"]): row["cases"] for row in inputs["paired_decisions"]["cases"]}
    for identity, cell in panels["primary"].items():
        for arm, result in cell["arms"].items():
            prior = stored_cells[identity][f"soc30_primary_{arm}"]["methods"]
            if any(sorted(x["execution_id"] for x in prior[m]["selected_pair"]) != r["selected"] or prior[m]["regret_s"] != r["regret_s"]
                   for m, r in result["methods"].items()):
                raise ValueError("generalized primary selection differs from committed pilot")
    from dart_ev.stage5_1.p4_diagnostics import baseline_comparisons, rule_sensitivity

    bench = baseline_comparisons(panels["primary"], draws, origins)
    ties = rule_sensitivity(panels["primary"], panels["lexicographic"])["counts"]
    if (ties["decisions"], ties["multiple_minimax_optima"], ties["hash_pair_has_higher_minimum"]) != (150, 92, 63):
        raise ValueError("reviewer's pilot tie counts were not reproduced")
    write_json(root / COMPACT / "preflight.json", {"status": "PASS_COMMITTED_PILOT_REANALYSIS", "pilot_commit": reviewed,
        "binding": binding(root), "primary": new, "independent_audit": audit, "tie_audit": ties,
        "baseline_checks": {k: bench[k] for k in ("R:C-A_vs_H-A", "U:C-A_vs_H-A", "R:C-A_vs_H-T", "U:C-A_vs_H-T")},
        "resources": resources(root, cfg, pilot), "test_demand_generated": False})


def make_lock(root):
    raw, out = root / RAW, root / COMPACT
    if raw.exists() or (out / "lock.json").exists():
        raise ValueError("P4 lock must precede all evaluation demand and runs")
    cfg = load_yaml(root / CONFIG)
    preflight = read(out / "preflight.json")
    if preflight["status"] != "PASS_COMMITTED_PILOT_REANALYSIS" or preflight["binding"] != binding(root):
        raise ValueError("preflight evidence does not bind current code and inputs")
    preflight_path = f"{COMPACT}/preflight.json"
    test_path = f"{COMPACT}/preflight_tests.json"
    for relative in (*FROZEN, preflight_path, test_path):
        if committed(root, "HEAD", relative) != (root / relative).read_text(encoding="utf-8"):
            raise ValueError(f"preflight and its test evidence must be committed: {relative}")
    tests = read(root / test_path)
    if tests["failed"] != 0 or tests["focused_passed"] < 1 or tests["binding"] != binding(root):
        raise ValueError("committed tests do not verify the final implementation")
    plan, pilot_id = check_freeze(root)
    pilot_summary = json.loads(committed(root, cfg["reviewed_pilot_commit"], "results/stage5_1/p3_r1/pilot_summary.json"))
    provision = resources(root, cfg, pilot_summary)
    if not provision["selected"]:
        raise ValueError("both approved allocations exceed verified resource provision")
    alloc = provision["selected"]
    parent_yaml = load_yaml(root / "configs/stage5_1_p2.yaml")["demand"]
    reserved = parent_yaml["proposed_confirmatory"] + parent_yaml["sealed_contingency"]
    draws = [{"id": f"test{index:02d}", "demand_seed": cfg["seed_namespace"]["demand_base"]+index,
              "behavior_seed": cfg["seed_namespace"]["behavior_base"]+index} for index in range(1, alloc["draws"]+1)]
    if draws[:cfg["reserved_seed_pairs"]] != reserved:
        raise ValueError("reserved evaluation seeds changed")
    integration = load_yaml(root / "configs/stage5_1.yaml")["integration"]
    registries = parent_yaml["training"] + parent_yaml["pilot"] + plan["staged_draws"] + integration["draws"]
    known = {row[k] for row in registries for k in ("demand_seed", "behavior_seed")}
    known.update([integration["fixture_demand_seed"], *integration["fixture_behavior_seeds"]])
    all_seeds = [row[k] for row in draws for k in ("demand_seed", "behavior_seed")]
    if len(set(all_seeds)) != len(all_seeds) or set(all_seeds) & known:
        raise ValueError("reused confirmatory seed or overlap with developmental data")
    controls, core = [], []
    cutoff = plan["config"]["cutoff_s"]
    horizon = plan["config"]["decision_s"] + plan["config"]["loss_horizon_s"]
    for draw in draws:
        for arm in ("R", "U"):
            label = draw["id"]
            row = {"draw": label, "arm": arm, "demand_seed": draw["demand_seed"], "behavior_seed": draw["behavior_seed"],
                   "demand": f"inputs/{label}.rou.xml"}
            controls.extend({**row, "run": f"{label}_{arm}_{stop}", "horizon_s": stop, "probe_count": 0}
                            for stop in (cutoff, plan["continuing_end_s"]))
            core.extend({**row, "run": f"{label}_{arm}_{r['key']}", "horizon_s": horizon, "route": r["key"]} for r in plan["routes"])
    core.sort(key=lambda row: (row["route"], row["draw"], row["arm"]))
    plan.update(phase="P4_CONFIRMATORY", staged_draws=draws, planned_runs=controls, planned_core=core, planned_diagnostics=[])
    plan["config"] = {**plan["config"], "authorization": cfg["authorization"], "version": cfg["version"], "draws": draws,
                      "budget": alloc["budget"]}
    plan["execution"] = {**plan["execution"], "processes_max": cfg["processes_max"]}
    if len(core) != alloc["core"] or len(controls) != alloc["controls"]:
        raise ValueError("allocation differs from the inherited physical panel")
    design(plan)
    body = {"authorization": cfg["authorization"], "preflight_commit": git(root, "rev-parse", "HEAD").decode().strip(),
            "reviewed_pilot_commit": cfg["reviewed_pilot_commit"], "pilot_freeze": pilot_id, "resource_provision": provision,
            "file_sha256": {**binding(root), preflight_path: normalized_text_hash(root / preflight_path),
                                 test_path: normalized_text_hash(root / test_path)}, "plan": plan}
    write_json(out / "lock.json", {**body, "lock_id": fingerprint(body)})


def load_lock(root):
    relative = f"{COMPACT}/lock.json"
    text = (root / relative).read_text(encoding="utf-8")
    if committed(root, "HEAD", relative) != text:
        raise ValueError("the exact final approval lock must be committed before launch")
    record = json.loads(text)
    identity = record.pop("lock_id")
    if (fingerprint(record) != identity or any(normalized_text_hash(root / f) != h for f, h in record["file_sha256"].items())):
        raise ValueError("P4 frozen files or lock digest changed")
    inherited, pilot_id = check_freeze(root)
    if pilot_id != record["pilot_freeze"] or any(record["plan"][key] != inherited[key] for key in (
        "routes", "event_lanes", "event_timing_s", "monitor_edges", "vehicle", "estimators", "network_sha256", "training",
    )):
        raise ValueError("P4 no longer shares the reviewed design and simulator inputs")
    design(record["plan"])
    return record, identity


def ledger(path):
    if not path.is_file():
        return {}
    values = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["key"] in values:
                raise ValueError("duplicate process in execution ledger")
            values[row["key"]] = row
    return values


def measure(raw, started, budget, known, active):
    size = sum(row.get("raw_bytes", 0) for row in known.values())
    size += sum(p.stat().st_size for p in (raw / "inputs").glob("*.xml"))
    for job in active:
        for p in (raw / "runs" / job["run"]).glob("*"):
            try:
                size += p.stat().st_size
            except FileNotFoundError:
                continue
    elapsed = (now()-started).total_seconds()
    free = shutil.disk_usage(raw).free
    keep = sum(budget[key] for key in ("archive_gb", "temporary_gb", "free_reserve_gb"))*10**9
    return {"wall_seconds": elapsed, "simulator_raw_bytes": size, "free_bytes": free,
            "wall_ok": elapsed < budget["wall_h"]*3600,
            "raw_ok": size < budget["raw_gb"]*10**9-200_000_000, "working_space_ok": free >= keep}


def execute(root, plan, lock, jobs, label, baselines=None):
    raw = root / RAW
    path = raw / f"{label}_ledger.jsonl"
    prior = ledger(path)
    by_key = {row["run"]: row for row in jobs}
    if set(prior)-by_key.keys() or any(row["status"] == "error" for row in prior.values()):
        raise ValueError("execution ledger contains an unknown or failed job")
    for key, row in prior.items():
        if file_hash(raw / "runs" / key / "manifest.json") != row["manifest_sha256"]:
            raise ValueError("resumption would use altered execution records")
    all_records = {**ledger(raw / "control_ledger.jsonl"), **prior}
    cfg = plan["config"]
    started = datetime.fromisoformat(read(raw / "attempt_utc.json")["started"])
    options = load_yaml(root / "configs/stage5_1.yaml")["integration"]
    stop = Event()
    waiting = iter(item for item in jobs if item["run"] not in prior)

    def simulate(item):
        directory = raw / "runs" / item["run"]
        if directory.exists() and not (directory / "manifest.json").is_file():
            raise ValueError("unsealed partial job retained for review")
        spec = replace(spec_of(root, plan, item), directory=directory, demand=raw / item["demand"], environment=f"p4_{item['arm']}")
        result = run(spec, options, plan["vehicle"], version=cfg["version"], protocol_hash=lock, stop=stop)
        outcome = result["outcome"]
        row = {"key": item["run"], "status": outcome["status"] if outcome else "control",
               "outcome": outcome, "wall_s": result["manifest"]["wall_s"],
               "manifest_sha256": file_hash(directory / "manifest.json"),
               "raw_bytes": sum(file.stat().st_size for file in directory.iterdir())}
        if outcome is not None:
            expected = baselines[item["draw"], item["arm"]]
            observed = predecision(directory, plan)
            if observed != expected:
                raise ValueError("material predecision state, event or cutoff mismatch")
            row["predecision_sha256"] = fingerprint(observed)
            if outcome["status"] == "invalid" and outcome["reason"] != "teleported":
                raise ValueError(f"material physical probe validation defect: {outcome['reason']}")
        elif baselines is not None:
            raise ValueError("expected a route injection but found a control")
        return row

    failure = None
    with path.open("a", encoding="utf-8", newline="\n") as stream, ThreadPoolExecutor(max_workers=plan["execution"]["processes_max"]) as pool:
        active = {}
        while True:
            resource = measure(raw, started, cfg["budget"], all_records, active.values())
            if not all(resource[k] for k in ("wall_ok", "raw_ok", "working_space_ok")):
                failure = failure or "frozen resource stop"
                stop.set()
            if not stop.is_set():
                while len(active) < plan["execution"]["processes_max"] and (item := next(waiting, None)) is not None:
                    active[pool.submit(simulate, item)] = item
            if not active:
                break
            ready, _ = wait(active, timeout=3, return_when=FIRST_COMPLETED)
            for future in ready:
                item = active.pop(future)
                try:
                    row = future.result()
                except Exception as error:
                    folder = raw / "runs" / item["run"]
                    row = {"key": item["run"], "status": "error", "reason": str(error),
                           "raw_bytes": sum(f.stat().st_size for f in folder.glob("*") if f.is_file())}
                    if (folder / "manifest.json").is_file():
                        row["manifest_sha256"] = file_hash(folder / "manifest.json")
                    failure = failure or f"{item['run']}: {error}"
                    stop.set()
                all_records[row["key"]] = prior[row["key"]] = row
                stream.write(json.dumps(row, sort_keys=True) + "\n")
                print(label, len(prior), len(jobs), row["key"], row["status"], row.get("reason", ""), flush=True)
            if ready:
                stream.flush()
                os.fsync(stream.fileno())
    write_json(raw / f"{label}_status.json", {"recorded": len(prior), "planned": len(jobs), "failure": failure,
               "missing": sorted(by_key.keys()-prior.keys()), "resources": measure(raw, started, cfg["budget"], all_records, [])})
    if failure or len(prior) != len(jobs):
        raise RuntimeError(failure or "planned jobs are missing")
    return prior


def predecision(directory, plan):
    cfg = plan["config"]
    time = cfg["decision_s"]
    return [_read(directory, "samples.json")["states"][str(time)], _frames(directory)[:time],
            cutoff_edge_hash(directory, cfg["cutoff_s"], cfg["observation_window_s"])]


def no_probe_audit(root, plan):
    raw = root / RAW
    windows, matched = [], {}
    start, end = plan["event_timing_s"]
    cutoff, followup = plan["config"]["cutoff_s"], plan["continuing_end_s"]
    for draw_info in plan["staged_draws"]:
        draw = draw_info["id"]
        items = {row["run"]: inspect_control(raw, row, plan) for row in plan["planned_runs"] if row["draw"] == draw}
        preconditions = set()
        for arm in ("R", "U"):
            short, long = (items[f"{draw}_{arm}_{t}"] for t in (cutoff, followup))
            if (short["frames"] != long["frames"][:cutoff] or short["samples"]["states"][str(cutoff)] != long["samples"]["states"][str(cutoff)]
                    or long["recovery_followup_steps"] < 60 or cutoff_edge_hash(short["directory"], cutoff, 300) != cutoff_edge_hash(long["directory"], cutoff, 300)):
                raise ValueError("material no-probe cutoff replay or lane recovery defect")
            for record in (short, long):
                preconditions.add(fingerprint([record["samples"]["states"][str(start-1)], record["frames"][:start]]))
            matched[draw, arm] = predecision(long["directory"], plan)
        if len(preconditions) != 1:
            raise ValueError("material R/U difference before physical intervention")
        case = paired_window(items[f"{draw}_R_{cutoff}"], items[f"{draw}_U_{cutoff}"],
                             demand_routes(raw / "inputs" / f"{draw}.rou.xml"), plan, cutoff)
        case["draw"] = draw
        case["background_teleports"] = {arm: teleport_fraction(items[f"{draw}_{arm}_{followup}"], end) for arm in ("R", "U")}
        windows.append(case)
    write_json(root / COMPACT / "manipulation_by_draw.json", {"status": "PHYSICAL_INTEGRITY_VERIFIED",
               "draws": windows, "informational_qualification_count": sum(row["qualifies"] for row in windows), "excluded_draws": []})
    write_json(root / COMPACT / "entry_cohorts.json", entry_cohorts(raw, {**plan, "draws": [r["id"] for r in plan["staged_draws"]]}))
    return matched


def execute_locked(root, record, lock_id):
    raw, out = root / RAW, root / COMPACT
    plan = record["plan"]
    if (raw / "STOP.json").exists():
        raise ValueError("attempt stopped and is sealed for independent review")
    if not raw.exists():
        if shutil.disk_usage(root).free < record["resource_provision"]["selected"]["minimum_free_bytes"]:
            raise ValueError("workspace free capacity fell below the frozen provision before exposure")
        (raw / "inputs").mkdir(parents=True, exist_ok=False)
        write_json(raw / "attempt_utc.json", {"started": now().isoformat(), "lock_id": lock_id})
    generated = {}
    locked_plan_path = raw / "plan.json"
    if locked_plan_path.exists():
        previous = read(locked_plan_path)
        generated = previous.pop("draws")
        identity = previous.pop("protocol_sha256")
        if previous != plan or identity != lock_id or any(file_hash(raw / "inputs" / f"{d}.rou.xml") != h["sha256"] for d, h in generated.items()):
            raise ValueError("existing demand bytes differ from frozen attempt")
    else:
        if any((raw / "inputs").glob("*.xml")):
            raise ValueError("unsealed demand generation interrupted")
        for draw in plan["staged_draws"]:
            generated[draw["id"]] = jitter_demand(root / plan["source_demand"], raw / "inputs" / f"{draw['id']}.rou.xml", draw["demand_seed"], 45)
        if len({row["sha256"] for row in generated.values()}) != len(plan["staged_draws"]) or any(x["vehicles"] != 6000 for x in generated.values()):
            raise ValueError("evaluation demand realizations differ from the frozen generator")
        write_json(locked_plan_path, {**plan, "draws": generated, "protocol_sha256": lock_id})
    try:
        execute(root, plan, lock_id, plan["planned_runs"], "control")
        baseline = no_probe_audit(root, {**plan, "protocol_sha256": lock_id})
        prediction_path = raw / "predictions.json"
        issued_path = raw / "predictions_issued.json"
        if not issued_path.exists():
            if (raw / "core_ledger.jsonl").exists():
                raise ValueError("core probes exist before the forecast issue record")
            forecast = predictions(raw, root / P2_TRAINING, plan)
            audit = verify_predictions(plan, forecast, raw, root / P2_TRAINING)
            write_json(prediction_path, forecast)
            write_json(out / "independent_forecast_audit.json", audit)
            write_json(issued_path, {"sha256": file_hash(prediction_path), "issued_utc": now().isoformat(), "lock_id": lock_id})
        elif file_hash(prediction_path) != read(issued_path)["sha256"]:
            raise ValueError("issued estimates changed after exposure")
        execute(root, plan, lock_id, plan["planned_core"], "core", baseline)
    except Exception as error:
        write_json(raw / "STOP.json", {"status": "STOP_FOR_REVIEW", "reason": str(error), "lock_id": lock_id})
        raise


def analyze(root, record, lock_id):
    raw, out = root / RAW, root / COMPACT
    plan = record["plan"]
    forecast_path = raw / "predictions.json"
    issue = read(raw / "predictions_issued.json")
    if file_hash(forecast_path) != issue["sha256"] or issue["lock_id"] != lock_id:
        raise ValueError("confirmatory forecast bytes lack original issuance")
    forecast = read(forecast_path)
    jobs = {row["run"]: row for row in plan["planned_core"]}
    routes = {row["key"]: row for row in plan["routes"]}
    execution = ledger(raw / "core_ledger.jsonl")
    entries = []
    for key, row in execution.items():
        item = jobs[key]
        route = routes[item["route"]]
        actual = row.get("outcome")
        geo = None
        if actual is not None:
            directory = raw / "runs" / key
            manifest = read(directory / "manifest.json")
            if file_hash(directory / "manifest.json") != row["manifest_sha256"] or datetime.fromisoformat(manifest["started_utc"]) < datetime.fromisoformat(issue["issued_utc"]):
                raise ValueError("physical reports differ from issued execution evidence")
            geo = probe_geometry(directory, route, actual, plan)
        entries.append({"key": key, "draw": item["draw"], "arm": item["arm"], "route": item["route"],
                        "origin": route["origin"], "site_id": route["site_id"], "path_hash": route["path_hash"],
                        "outcome": actual, "execution_id": actual["execution_id"] if actual else None,
                        "outcome_status": actual["status"] if actual else "missing", "observed_exposure": geo})
    bounds = load_yaml(root / CONFIG)["coverage_minimum"]
    draws, origins, cells, panels, summary = evaluate(plan, forecast["predictions"], entries, bounds)
    diagnostics = secondary(draws, origins, cells, panels)
    audit = verify(plan, forecast["predictions"], entries, panels, summary)
    # Fixed first/last draws at both arms plus the largest absolute C-A residual and all nonvalid probes.
    selection = {row["key"] for row in entries if row["route"] in ("q03", "q09", "q14") and row["draw"] in (draws[0], draws[-1])}
    observed = [row for row in entries if row["outcome_status"] == "valid"]
    by_forecast = {row["key"]: row for row in forecast["predictions"]}
    for arm in ("R", "U"):
        sample = [row for row in observed if row["arm"] == arm]
        if sample:
            selection.add(max(sample, key=lambda r: abs(by_forecast[r["key"]]["prediction_s"]["C-A"]-r["outcome"]["duration_s"]))["key"])
    selection.update(row["key"] for row in entries if row["outcome_status"] not in ("missing", "valid"))
    chosen = [row for row in entries if row["key"] in selection and row["outcome"] is not None]
    audit["raw_probe_sample"] = verify_outcomes({**plan, "planned_core": [jobs[r["key"]] for r in chosen]}, raw, {"entries": chosen})
    audit["sample_job_ids"] = sorted(row["key"] for row in chosen)
    payload = {name: [{"draw": d, "origin": o, **case} for (d, o), case in table.items()] for name, table in panels.items()}
    for name, value in (("physical_outcomes", entries), ("decisions", payload), ("secondary", diagnostics)):
        write_json(raw / f"{name}.json", value)
    write_json(out / "statistical_analysis.json", summary)
    write_json(out / "independent_numerical_verification.json", audit)
    write_json(out / "execution_accounting.json", {"lock_id": lock_id,
               "control": read(raw / "control_status.json"), "core": read(raw / "core_status.json"),
               "recorded_probe_statuses": {status: sum(row["outcome_status"] == status for row in entries) for status in ("valid", "censored", "invalid", "missing")},
               "planned_core": len(jobs), "absent_core": len(jobs)-len(entries)})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=["preflight", "lock", "execute", "analyze"])
    phase = cli.parse_args().phase
    root = project_root()
    if phase == "preflight":
        preflight(root)
    elif phase == "lock":
        make_lock(root)
    elif phase == "execute":
        execute_locked(root, *load_lock(root))
    else:
        analyze(root, *load_lock(root))
