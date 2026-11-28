"""Execute and validate the bounded P1 panel. No later phase entry points."""

from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from dart_ev.energy.model import EnergyParams

from .diagnostics import (
    _edge_data, _frames, _read, background_metrics, compare_controls, cutoff_edge_hash, cutoff_traversals,
    fixture_measurements, state_difference,
)
from .evidence import file_hash, fingerprint, register_execution, write_json
from .measurement import soc_thresholds
from .outcomes import join_roles
from .panel import fixture_specs, freeze_run_plan, real_specs
from .simulator import PROBE_ID, run

logger = logging.getLogger(__name__)


def _execute(specs: dict, config: dict, protocol: str, results: dict, names: list[str]) -> None:
    options = config["integration"]
    with ThreadPoolExecutor(max_workers=options["max_workers"]) as pool:
        jobs = {pool.submit(run, specs[name], options, config["vehicle"], version=config["version"],
                            protocol_hash=protocol): name for name in names}
        for task in as_completed(jobs):
            name = jobs[task]
            try:
                results[name] = task.result()
                status = (results[name]["outcome"] or {}).get("status", "control")
                logger.info("P1 %s %s in %.2f s", name, status, results[name]["manifest"]["wall_s"])
            except Exception as error:
                logger.error("P1 %s failed: %s", name, error)
                results[name] = {"error": str(error)}


def _same_predecision(first, second, options) -> dict:
    sec = first.decision_s
    base = _read(first.directory, "samples.json")["states"][str(sec)]
    alternate = _read(second.directory, "samples.json")["states"][str(sec)]
    compare = state_difference(base, alternate, options["state_position_speed_tolerance"])
    frames_match = ([frame for frame in _frames(first.directory) if frame["t"] <= sec]
                    == [frame for frame in _frames(second.directory) if frame["t"] <= sec])
    aggregate_hashes = [cutoff_edge_hash(spec.directory, sec, options["observation_window_s"])
                        for spec in (first, second)]
    return {"state": compare, "event_frames_match": frames_match, "causal_edge_hashes": aggregate_hashes,
            "match": compare["base_fingerprint"] == compare["other_fingerprint"]
            and frames_match and aggregate_hashes[0] == aggregate_hashes[1]}


def _outcome_equal(first: dict, second: dict) -> bool:
    return ({k: v for k, v in first.items() if k != "execution_id"}
            == {k: v for k, v in second.items() if k != "execution_id"})


def _fixture_gate(specs: dict, results: dict, options: dict) -> dict:
    measurements = fixture_measurements(specs, options)
    outcomes = {name: result["outcome"] for name, result in results.items() if result["outcome"] is not None}
    expected = {
        "fixture_probe": ("valid", "verified_physical_traversal"),
        "fixture_repeat": ("valid", "verified_physical_traversal"),
        "fixture_other_seed": ("valid", "verified_physical_traversal"),
        "fixture_teleport": ("invalid", "teleported"),
        "fixture_censored": ("censored", "tracked_at_horizon"),
    }
    repeated = _same_predecision(specs["fixture_probe"], specs["fixture_repeat"], options)
    baseline = _same_predecision(specs["fixture_control"], specs["fixture_probe"], options)
    cutoff = _same_predecision(specs["fixture_control"], specs["fixture_cutoff"], options)
    seed_state = _same_predecision(specs["fixture_probe"], specs["fixture_other_seed"], options)
    teleport = specs["fixture_teleport"].directory
    log = (teleport / "stderr.log").read_text(encoding="utf-8")
    events = [row["t"] for row in _frames(teleport) if PROBE_ID in row["teleport_start"]]
    checks = {
        "expected_outcomes": all((outcomes[name]["status"], outcomes[name]["reason"]) == status for name, status in expected.items()),
        "reproducible_seed": repeated["match"] and _outcome_equal(outcomes["fixture_probe"], outcomes["fixture_repeat"]),
        "causal_background_matches_before_probe": baseline["match"] and cutoff["match"],
        "changed_seed_changes_realized_trajectory": not seed_state["match"],
        "teleport_confirmed_by_log_and_event": bool(events) and f"Teleporting vehicle '{PROBE_ID}'" in log,
        "actual_signal_queue_and_internal_edges": measurements["red_signal_steps"] > 0
        and measurements["probe_stopped_steps_on_in"] > 0
        and any(edge.startswith(":") for edge in measurements["probe_route_with_internal"]),
        "physical_clock": abs(measurements["sum_leg_duration_s"] - measurements["tripinfo_duration_s"]) <= options["clock_tolerance_s"],
        "aggregate_cutoff": measurements["cutoff_aggregate_equal"] and measurements["nonempty_aggregate_future_bins"] > 0,
    }
    return {"checks": checks, "predecision": {"repeat": repeated, "baseline": baseline, "cutoff": cutoff, "different_seed": seed_state},
            "probe_outcomes": outcomes, "measurements": measurements, "teleport_step_times": events}


def audit_panel(specs: dict, metadata: dict, results: dict, config: dict, fixture: dict) -> dict:
    opts = config["integration"]
    vehicles = config["vehicle"]
    groups = {}
    repeats = {}
    restore = {"fixture": fixture["measurements"]["restore_control"]}
    outcomes = {}
    roles = []
    registry: dict = {}
    for name, result in results.items():
        manifest = result["manifest"]
        if register_execution(registry, manifest["identity"]) != manifest["execution_id"]:
            raise ValueError(f"bad manifest execution identity: {name}")
        if result["outcome"] is not None:
            outcomes[name] = result["outcome"]

    for role in metadata["roles"]:
        outcome = outcomes[role["run"]]
        roles.append(dict(role, execution_id=outcome["execution_id"], path_hash=outcome["path_hash"]))
    active = sorted({role["run"] for role in roles})
    joined = join_roles(roles, [outcomes[name] for name in active])
    core_teleports = {
        name: out["reason"] for name, out in outcomes.items() if name in active and out["status"] != "valid"
    }
    full_rule = opts["clock_tolerance_s"]
    for case in sorted({role["case_id"] for role in roles}):
        n_control, n_cutoff = (f"{case}_{which}" for which in ("control", "cutoff"))
        control, cutoff = specs[n_control], specs[n_cutoff]
        control_metrics, control_durations = background_metrics(control.directory, control.decision_s, control.horizon_s)
        causal, counts = cutoff_traversals(cutoff.directory, opts, cutoff=cutoff.decision_s)
        rows = {"cutoff_vs_control": _same_predecision(cutoff, control, opts), "control_background": control_metrics,
                "cutoff_completed_window_n": len(causal), "cutoff_completed_window_hash": fingerprint(causal),
                "cutoff_background_traversal_counts": counts, "probes": {}}
        if control.restriction:
            event = _read(control.directory, "samples.json")["interventions"]
            step_data = _read(control.directory, "samples.json")["traffic_trace"]
            # The recurring and restricted branches use the exact same candidate edge.
            affected = control.restriction
            speeds = [(row["n"], row["speed_mps"]) for row in step_data if
                      affected.start_s < row["t"] <= affected.end_s and row["n"]]
            rows["intervention"] = {"realized_settings": event, "restricted_occupied_step_n": len(speeds),
                                    "restricted_vehicle_weighted_speed_mps": sum(n * speed for n, speed in speeds) /
                                    sum(n for n, speed in speeds) if speeds else None}
            corresponding = specs[n_control.replace("rush_restricted", "rush")]
            matched = [r["manifest"]["identity"] for r in (results[n_control], results[n_control.replace("rush_restricted", "rush")])]
            rows["intervention"]["matched_demand_and_seed"] = (
                matched[0]["demand_sha256"] == matched[1]["demand_sha256"]
                and matched[0]["behavior_seed"] == matched[1]["behavior_seed"]
            )
            for label, spec in (("recurring", corresponding), ("restricted", control)):
                measures = [edge for row in _edge_data(spec.directory, affected.start_s, affected.end_s)
                            for edge in row["edges"] if edge["id"] == affected.edge]
                weights = [float(edge["sampledSeconds"]) for edge in measures]
                rows["intervention"][f"{label}_edgedata_sampled_seconds"] = sum(weights)
                rows["intervention"][f"{label}_edgedata_speed_mps"] = (
                    sum(w * float(edge["speed"]) for w, edge in zip(weights, measures, strict=True)) / sum(weights)
                    if sum(weights) else None
                )
        case_runs = sorted({role["run"] for role in roles if role["case_id"] == case})
        for name in case_runs:
            probe = specs[name]
            compared, differences = background_metrics(probe.directory, probe.decision_s, probe.horizon_s)
            shared = sorted(differences.keys() & control_durations.keys())
            if shared:
                duration_delta = [differences[key] - control_durations[key] for key in shared]
                comparison = {"shared_physical_completions": len(shared), "mean_paired_duration_change_s": mean(duration_delta),
                              "max_abs_paired_duration_change_s": max(map(abs, duration_delta))}
            else:
                comparison = {"shared_physical_completions": 0, "mean_paired_duration_change_s": None,
                              "max_abs_paired_duration_change_s": None}
            rows["probes"][name] = {
                "predecision": _same_predecision(cutoff, probe, opts), "background": compared,
                "arrival_change": compared["arrivals"] - control_metrics["arrivals"],
                "departure_change": compared["departures"] - control_metrics["departures"], **comparison,
            }
        groups[case] = rows
        if f"{case}_repeat" in specs:
            repeat, candidate = f"{case}_repeat", f"{case}_site1"
            compare = _same_predecision(specs[candidate], specs[repeat], opts)
            repeats[case] = {"predecision": compare, "same_outcome": _outcome_equal(outcomes[candidate], outcomes[repeat])}
            alternate = f"{case}_restored_probe"
            durations = (outcomes[candidate].get("duration_s"), outcomes[alternate].get("duration_s"))
            request_times = (outcomes[candidate].get("request_to_arrival_s"), outcomes[alternate].get("request_to_arrival_s"))
            duration_match = all(t is not None for t in durations) and abs(durations[0] - durations[1]) <= full_rule
            request_match = all(t is not None for t in request_times) and abs(request_times[0] - request_times[1]) <= full_rule
            restore[case] = {
                "no_probe": compare_controls(control.directory, specs[f"{case}_restored_control"].directory, opts),
                "probe_replay_timing_s": list(durations), "request_to_arrival_replay_s": list(request_times),
                "matched_probe_within_clock_tolerance": duration_match and request_match,
                "restored_probe_status": outcomes[alternate]["status"],
            }
    restore["full_normal"] = compare_controls(specs["full_control"].directory, specs["full_restore"].directory, opts)
    restore_ok = restore["fixture"]["within_tolerance"] and restore["full_normal"]["within_tolerance"] and all(
        row["no_probe"]["within_tolerance"] and row["matched_probe_within_clock_tolerance"]
        for key, row in restore.items() if key not in ("fixture", "full_normal")
    )

    site_energy = {}
    surrogate = EnergyParams(vehicles["alpha_kwh_per_km"], vehicles["auxiliary_kw"])
    for site_id, route in metadata["sites"].items():
        energy = surrogate.edge_energy_kwh(route["distance_m"], 0)
        site_energy[site_id] = {
            "planned_external_distance_m": route["distance_m"], "modeled_energy_kwh": energy,
            **soc_thresholds(energy, energy, capacity_kwh=vehicles["usable_capacity_kwh"],
                             reserve_soc=vehicles["reserve_soc"], departure_soc=vehicles["departure_soc"],
                             tolerance=vehicles["soc_tolerance"]),
        }
    checks = {
        "fixture_checks": all(fixture["checks"].values()),
        "all_core_executions_accounted": len(active) == 12 and len(joined) == 24,
        "no_unknown_or_malformed_core_outcome": all(status in ("tracked_at_horizon", "teleported") for status in core_teleports.values()),
        "common_predecision_proven": all(row["cutoff_vs_control"]["match"] and all(
            probe["predecision"]["match"] for probe in row["probes"].values()) for row in groups.values()),
        "nonempty_causal_traversals_at_cutoff": all(row["cutoff_completed_window_n"] > 0 for row in groups.values()),
        "reproducible_replays": all(row["predecision"]["match"] and row["same_outcome"] for row in repeats.values()),
        "paired_perturbation_realized": all(
            row["intervention"]["matched_demand_and_seed"]
            and [event["active"] for event in row["intervention"]["realized_settings"]] == [True, False]
            and all(abs(speed / row["intervention"]["realized_settings"][1]["lanes"][lane] - opts["perturbation"]["speed_multiplier"]) < 1e-9
                    for lane, speed in row["intervention"]["realized_settings"][0]["lanes"].items())
            for row in groups.values() if "intervention" in row),
        "distinct_demand_and_behavior": (
            len({entry["sha256"] for entry in metadata["demand_files"].values()}) == 4
            and len({entry["behavior_seed"] for entry in opts["draws"]}) == 2
            and all(groups[f"draw1_{env}"]["cutoff_vs_control"]["state"]["base_fingerprint"]
                    != groups[f"draw2_{env}"]["cutoff_vs_control"]["state"]["base_fingerprint"]
                    for env in opts["environments"])
        ),
    }
    architecture = None
    if checks["common_predecision_proven"] and checks["reproducible_replays"]:
        architecture = "restore" if restore_ok else "verified_from_zero_replay"
    return {
        "checks": checks, "core_runs": active, "role_count": len(joined), "roles": roles,
        "probe_outcomes": outcomes, "cases": groups, "same_seed_repeats": repeats, "save_load_comparisons": restore,
        "restore_accepted": restore_ok, "execution_architecture": architecture,
        "fixture": fixture, "site_energy": site_energy,
        "run_manifest_sha256": {name: file_hash(specs[name].directory / "manifest.json") for name in results},
        "run_wall_s": {name: entry["manifest"]["wall_s"] for name, entry in results.items()},
    }


def run_integration(root: Path, config: dict, protocol: str, *, attempt: str, force: bool = False) -> dict:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", attempt):
        raise ValueError("attempt must contain only lowercase letters, digits or hyphens")
    if force:
        attempt += "-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    base = root / "results" / "stage5_1"
    raw = base / "raw" / attempt
    path = raw / "plan.json"
    options = config["integration"]
    profile = config["vehicle"]["profile"]
    fixtures, fixture_meta = fixture_specs(raw / "fixture", options, profile)
    reals, metadata = real_specs(raw / "real", options, profile)
    metadata.update(fixture_meta)
    specs = dict(fixtures, **reals)
    saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    materialized = freeze_run_plan(path if saved is None else raw / "candidate_plan.json", specs, metadata, config, protocol)
    if saved is not None and json.loads(json.dumps(materialized)) != saved:
        raise ValueError("planned inputs changed on resume; use a new attempt")
    results: dict = {}

    def execute(spec_group):
        _execute(specs, config, protocol, results, [name for name, spec in spec_group.items() if not spec.restore])
        if not any("error" in row for row in results.values()):
            _execute(specs, config, protocol, results, [name for name, spec in spec_group.items() if spec.restore])
        write_json(raw / "execution_results.json", results)

    summary = {"status": "BLOCKED", "attempt": attempt, "protocol_sha256": protocol}
    compact = base / f"integration_{attempt}"
    try:
        execute(fixtures)
        if any("error" in row for row in results.values()):
            raise ValueError("one or more fixture SUMO executions failed")
        fixture = _fixture_gate(fixtures, results, options)
        write_json(raw / "fixture_audit.json", fixture)
        if not all(fixture["checks"].values()):
            raise ValueError("fixture integrity failed; real panel execution blocked")
        execute(reals)
        if any("error" in row for row in results.values()):
            raise ValueError("one or more real SUMO executions failed")
        audit = audit_panel(specs, metadata, results, config, fixture)
        write_json(compact / "integration_audit.json", audit)
        summary["checks"] = audit["checks"]
        raw_check = subprocess.run(
            [sys.executable, str(root / "scripts" / "stage5_1_verify_raw.py"), str(path), str(compact)],
            cwd=root, text=True, capture_output=True, timeout=300, check=False,
        )
        (raw / "independent_verifier.log").write_text(raw_check.stdout + raw_check.stderr, encoding="utf-8")
        summary["independent_raw_checker_returncode"] = raw_check.returncode
        summary["execution_architecture"] = audit["execution_architecture"]
        summary["core_real_executions"] = len(audit["core_runs"])
        summary["sumo_processes"] = len(results)
        summary["raw_bytes"] = sum(p.stat().st_size for p in raw.rglob("*") if p.is_file())
        if all(summary["checks"].values()) and raw_check.returncode == 0:
            summary["status"] = "PASS_INTEGRITY"
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        summary["reason"] = str(error)
    write_json(compact / "status.json", summary)
    return summary
