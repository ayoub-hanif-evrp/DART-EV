"""Focused reviewer follow-up. Historical deposits are read, never rewritten."""

from __future__ import annotations

import argparse
import csv
import hashlib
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
from time import perf_counter_ns

import yaml

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.final_scientific_experiments import (
    LIMITS,
    LIMITS_FINE,
    LIMITS_LONG,
    _context,
    _path_padding,
    build_index,
    origin_record,
)
from dart_ev.flagship.final_scientific_sumo import FOLLOW_UP, _replay_config
from dart_ev.flagship.final_scientific_validation import (
    CAPACITY_WH,
    ISSUE,
    ORIGINS,
    PLACEMENT_SEED,
    RESERVE_WH,
    TICKS,
    VALIDATION_ORIGINS,
    _adjacency,
    _midpoint,
    nearest_site_free_flow,
)
from dart_ev.flagship.independent_certificate import ProbeCache
from dart_ev.flagship.io_lf import sha256_file, sha256_lf_normalized, write_lf_json
from dart_ev.flagship.optimized_forward import OptimizedForward
from dart_ev.flagship.reviewer_extension import (
    COMPLEMENT_BLOCKS,
    FORWARD_BLOCKS,
    K,
    STEP,
    _load_frozen,
    fields_for_trace,
)
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.schema import checksum, read
from dart_ev.incremental.sumo_trace import read_trace
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context
from dart_ev.realism.release_study import archive_root
from dart_ev.realism.replay import run_controls, run_probes

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / "configs" / "flagship" / "reviewer_followup"
OUT = ROOT / "results" / "flagship" / "reviewer_followup"
RAW = ROOT / "tmp" / "reviewer-followup-sumo"
FSV = ROOT / "results" / "flagship" / "final_scientific_validation"
TMP_SUMO = ROOT / "tmp" / "final-scientific-sumo"

ORIGIN_SEED = 2026123001
NEW_SEEDS = {"normal": 691201, "rush_hour": 691205}
STRATUM_TARGET = 8
COMMON_DEADLINE_S = 600
PRIMARY_DEADLINE_S = 300
CHARGE_MARKS = (1500.0, 1650.0, 1742.0, 1800.0)
MARGINS = (0, 25, 50, 100, 150, 200)
DEMAND_VOLUMES = (1, 2, 4, 8, 16, 32)
DEMAND_METHODS = ("index-topk", "demand-maintained", "selective-demand")
FORWARD_METHODS = ("index-topk", "demand-maintained", "forward-optimized")
REPEATS = 3
WORKER_TIMEOUT_S = 900
TIMING_CONTRACT = (
    "cold_ms includes graph construction, index or baseline initialization, "
    "and the initial query; lifecycle_ms = cold_ms + update_ms + query_ms"
)
SUPERSEDED_TIMING = OUT / "superseded_query_only_timing"


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha_rank(edge: str) -> str:
    return hashlib.sha256(f"{ORIGIN_SEED}|{edge}".encode()).hexdigest()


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
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def _machine():
    return {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "cpu": platform.processor() or "unknown",
        "logical_processors": os.cpu_count(),
        "timer": "perf_counter_ns",
        "worker_threads": {
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        },
        "memory_peak": "process peak working set on Windows",
    }


def select_new_origins(topology) -> dict:
    excluded = set(VALIDATION_ORIGINS) | {
        row["origin"] for row in _read_json(ORIGINS)["origins"]
    }
    sites = {row["edge"] for row in topology["stations"]}
    adj = _adjacency(topology)
    buckets = {"near": [], "mid": [], "far": []}
    unreachable = []
    for edge, road in topology["roads"].items():
        if edge in sites or edge in excluded or float(road[0]) < 80.0:
            continue
        seconds = nearest_site_free_flow(adj, sites, edge)
        if seconds is None:
            unreachable.append(edge)
            continue
        if seconds <= 60.0:
            buckets["near"].append((seconds, edge))
        elif seconds <= 150.0:
            buckets["mid"].append((seconds, edge))
        else:
            buckets["far"].append((seconds, edge))
    chosen, chosen_xy, shortfall = [], [], {}
    for name in ("near", "mid", "far"):
        ranked = sorted(buckets[name], key=lambda item: _sha_rank(item[1]))
        picked = []
        for seconds, edge in ranked:
            xy = _midpoint(topology["roads"][edge])
            if any(math.hypot(xy[0] - px, xy[1] - py) < 400.0 for px, py in chosen_xy):
                continue
            picked.append({
                "origin": edge,
                "stratum": name,
                "free_flow_nearest_site_s": round(seconds, 3),
                "midpoint_xy": [round(xy[0], 3), round(xy[1], 3)],
            })
            chosen_xy.append(xy)
            if len(picked) == STRATUM_TARGET:
                break
        if len(picked) < STRATUM_TARGET:
            shortfall[name] = {"wanted": STRATUM_TARGET, "got": len(picked)}
        chosen.extend(picked)
    return {
        "rule": (
            "Same candidate, stratum, hash-order and 400 m spacing rules as the "
            "frozen sensitivity panel. The eight primary origins and the eight "
            "frozen sensitivity origins are excluded. Selection uses free-flow "
            "time only and finishes before any energy threshold or SUMO outcome."
        ),
        "seed": ORIGIN_SEED,
        "excluded_origins": sorted(excluded),
        "stratum_counts_available": {key: len(val) for key, val in buckets.items()},
        "unreachable_candidates": len(unreachable),
        "shortfall": shortfall,
        "origins": chosen,
    }


def freeze():
    CFG.mkdir(parents=True, exist_ok=True)
    if (CFG / "protocol.json").exists() or (CFG / "origins.json").exists():
        raise SystemExit("reviewer follow-up is already frozen")
    ctx, base, placement = _context()
    selected = select_new_origins(base)
    origins = [row["origin"] for row in selected["origins"]]
    OnlineFootprint(topology_with_origins(base, origins))
    protocol = {
        "id": "flagship-reviewer-followup",
        "status": "frozen-before-new-outcomes",
        "frozen_at": _now(),
        "algorithm_unchanged": True,
        "issue_s": ISSUE,
        "placement_seed": PLACEMENT_SEED,
        "sites": 3,
        "k": 2,
        "capacity_wh": CAPACITY_WH,
        "reserve_wh": RESERVE_WH,
        "energy_ticks_per_wh": TICKS,
        "nominal_step_s": 5,
        "new_origin_seed": ORIGIN_SEED,
        "new_sumo_deadline_s": COMMON_DEADLINE_S,
        "new_sumo_seeds": NEW_SEEDS,
        "fitting_seeds_excluded": [691001, 691003, 691005, 691007],
        "prior_validation_seeds_excluded": [691101, 691105],
        "primary_origins": list(VALIDATION_ORIGINS),
        "sensitivity_origins": [row["origin"] for row in _read_json(ORIGINS)["origins"]],
        "new_origins": origins,
        "demand_volumes": list(DEMAND_VOLUMES),
        "demand_methods": list(DEMAND_METHODS),
        "forward_methods": list(FORWARD_METHODS),
        "placement": placement,
        "note": (
            "New SUMO cases use a common 600 s deadline for both ranks. "
            "Unreachable ranks stay visible. Failures are not replaced."
        ),
    }
    write_lf_json(CFG / "origins.json", selected)
    write_lf_json(CFG / "protocol.json", protocol)
    write_lf_json(CFG / "manifest.json", {
        "study": protocol["id"],
        "frozen_at": protocol["frozen_at"],
        "protocol_sha256": sha256_file(CFG / "protocol.json"),
        "origins_sha256": sha256_file(CFG / "origins.json"),
    })
    print("frozen", len(origins), "new origins", selected["shortfall"])
    return protocol


def _load_protocol():
    manifest = _read_json(CFG / "manifest.json")
    if sha256_lf_normalized(CFG / "protocol.json") != manifest["protocol_sha256"]:
        raise RuntimeError("protocol hash mismatch")
    if sha256_lf_normalized(CFG / "origins.json") != manifest["origins_sha256"]:
        raise RuntimeError("origins hash mismatch")
    return _read_json(CFG / "protocol.json"), _read_json(CFG / "origins.json")


def _median(values):
    values = list(values)
    return None if not values else statistics.median(values)


def extract_ledger():
    OUT.mkdir(parents=True, exist_ok=True)
    a_rows = _read_jsonl(FSV / "experiment_a" / "rows.jsonl")
    block = [row for row in a_rows if row.get("panel") == "block_positions"]
    by_origin = defaultdict(list)
    for row in block:
        by_origin[(row["origin"], row["condition"])].append(row)
    repeated = []
    for key, rows in sorted(by_origin.items()):
        ticks = {tuple((r["rank"], r["threshold_ticks"]) for r in row["ranks"]) for row in rows}
        repeated.append({
            "origin": key[0], "condition": key[1], "positions": len(rows),
            "identical_ranks": len(ticks) == 1,
        })
    charge_rows = list(csv.DictReader((FSV / "tables" / "accessibility_by_charge.csv").open(encoding="utf-8")))
    charge_1742 = [row for row in charge_rows if row["charge_wh"] == "1742"]
    unique = {}
    for condition in ("normal", "rush_hour"):
        subset = [row for row in block if row["condition"] == condition]
        equal = []
        for origin in VALIDATION_ORIGINS:
            ranks = next(row["ranks"] for row in subset if row["origin"] == origin)
            rank1 = ranks[0]["threshold_wh"] if ranks else None
            equal.append(rank1 is not None and rank1 <= 1742.0)
        unique[condition] = {
            "weighted_positions_rank1": sum(
                1 for row in subset if row["ranks"] and row["ranks"][0]["threshold_wh"] <= 1742.0
            ),
            "weighted_n": len(subset),
            "equal_origin_rank1": sum(equal),
            "equal_origin_n": len(VALIDATION_ORIGINS),
            "failed_origins": [origin for origin, ok in zip(VALIDATION_ORIGINS, equal) if not ok],
        }

    b_rows = [row for row in _read_jsonl(FSV / "experiment_b" / "rows.jsonl") if row.get("panel") == "time_step"]
    finite = {}
    for step in (1, 2, 5):
        subset = [row for row in b_rows if row["step_s"] == step]
        finite[str(step)] = {
            "n": len(subset),
            "rank1": sum(1 for row in subset if row.get("ranks")),
            "rank2": sum(1 for row in subset if len(row.get("ranks") or []) >= 2),
            "resource_limit": sum(1 for row in subset if row.get("status") == "resource_limit"),
        }

    ext_rows = _read_jsonl(ROOT / "results/flagship/reviewer_extension/run_production/rows.jsonl")
    panel_counts = defaultdict(int)
    method_counts = defaultdict(int)
    for row in ext_rows:
        panel_counts[row["panel"]] += 1
        method_counts[f"{row['panel']}:{row['method']}"] += 1
    correctness = _read_json(ROOT / "results/flagship/reviewer_extension/run_production/correctness.json")
    digest_coverage = {
        "blocks": sorted({c["block"] for c in correctness["checks"]}),
        "queries": sorted({c["n_queried"] for c in correctness["checks"]}),
        "phases": sorted({c["phase"] for c in correctness["checks"]}),
        "n_checks": correctness["n"],
        "all_ok": correctness["status"] == "ok",
    }

    memory_csv = list(csv.DictReader((ROOT / "results/source_data/inputs/memory_working_set.csv").open(encoding="utf-8")))
    memory = {}
    for seed in ("2026120401", "2026120402", "2026120403"):
        cell = {}
        for mode in ("graph-only", "topk", "allsite"):
            vals = [float(row["current_ws_mib"]) for row in memory_csv
                    if row["sites"] == "100" and row["mode"] == mode and row["seed"] == seed]
            labels = [int(row["retained_labels"]) for row in memory_csv
                      if row["sites"] == "100" and row["mode"] == mode and row["seed"] == seed]
            cell[mode] = {"current_ws_mib": _median(vals), "retained_labels": _median(labels)}
        topk, allsite = cell["topk"]["current_ws_mib"], cell["allsite"]["current_ws_mib"]
        cell["ws_reduction"] = None if not allsite else 1.0 - topk / allsite
        lab_t, lab_a = cell["topk"]["retained_labels"], cell["allsite"]["retained_labels"]
        cell["label_reduction_memory_panel"] = None if not lab_a else 1.0 - lab_t / lab_a
        memory[seed] = cell

    findings = _read_json(ROOT / "results/flagship/final_eval/run_final_eval/findings.json")
    inventory_100 = None
    cold_100_k2 = None
    for row in findings.get("blocks", []):
        if row.get("sites") == 100 and "methods" in row:
            inventory_100 = {
                "source": "results/flagship/final_eval/run_final_eval/findings.json blocks",
                "topk_repair_labels": row["methods"]["topk-repair"]["retained_labels_median"],
                "allsite_repair_labels": row["methods"]["allsite-repair"]["retained_labels_median"],
            }
            inventory_100["label_reduction"] = (
                1.0 - inventory_100["topk_repair_labels"] / inventory_100["allsite_repair_labels"]
            )
    for row in findings.get("rank", []):
        if row.get("sites") == 100 and row.get("k") == 2:
            cold_100_k2 = row | {"source": "results/flagship/final_eval/run_final_eval/findings.json rank"}

    timing = _timing_reanalysis()
    forward_table = list(csv.DictReader(
        (ROOT / "results/flagship/reviewer_extension/tables/forward_baseline.csv").open(encoding="utf-8")
    ))
    ledger = {
        "label": "reanalyzed",
        "experiment_a": {
            "source": "results/flagship/final_scientific_validation/experiment_a/rows.jsonl",
            "uses_complete_site_labels": True,
            "block_positions": len(block),
            "unique_origins": len(VALIDATION_ORIGINS),
            "repeated_origin_agreement": repeated,
            "repeated_origin_all_identical": all(row["identical_ranks"] for row in repeated),
            "charge_1742": unique,
            "accessibility_table": charge_1742,
        },
        "experiment_b_finite_ranks": finite,
        "reviewer_extension_jobs": {
            "n": len(ext_rows),
            "ok": sum(1 for row in ext_rows if row["status"] == "ok"),
            "panels": dict(panel_counts),
            "methods": dict(method_counts),
            "timing_repeats_are_not_independent_cases": True,
            "correctness": digest_coverage,
        },
        "memory": {
            "source": "results/source_data/inputs/memory_working_set.csv",
            "quantity": "current working set, MiB",
            "not_peak_rss": True,
            "not_scale_v1": True,
            "by_seed": memory,
        },
        "inventory_100_site_labels": inventory_100,
        "cold_100_site_k2": cold_100_k2,
        "timing_6239": timing,
        "original_forward_baseline_csv": forward_table,
    }
    write_lf_json(OUT / "ledger.json", ledger)
    print("ledger written")
    return ledger


def _timing_reanalysis():
    rows = [
        row for row in _read_jsonl(ROOT / "results/flagship/final_audit/run_corrected_timing/rows.jsonl")
        if row.get("status") == "ok" and row.get("method") in {"index-topk", "index-rebuild"}
        and row.get("family") in {"local_low", "local_high", "mixed", "broad"}
    ]
    out = {"aggregation": "median within block of 3 repeats, then median of paired rebuild/repair ratios"}
    for family in ("local_low", "local_high", "mixed", "broad"):
        family_rows = [row for row in rows if row.get("family") == family]
        if not family_rows:
            out[family] = {"n_rows": 0, "note": "no uncached rows under this family name"}
            continue
        blocks = sorted({row["block_id"] for row in family_rows})
        ratios = []
        detail = []
        for block in blocks:
            repair = [row for row in family_rows if row["block_id"] == block and row["method"] == "index-topk"]
            rebuild = [row for row in family_rows if row["block_id"] == block and row["method"] == "index-rebuild"]
            repair_s = _median(row["lifecycle_ms"] / 1000.0 for row in repair)
            rebuild_s = _median(row["lifecycle_ms"] / 1000.0 for row in rebuild)
            ratio = None if not repair_s else rebuild_s / repair_s
            if ratio is not None:
                ratios.append(ratio)
            work = [row.get("work") or {} for row in repair]
            rebuild_work = [row.get("work") or {} for row in rebuild]
            detail.append({
                "block": block,
                "n_repair": len(repair),
                "n_rebuild": len(rebuild),
                "repair_s": repair_s,
                "rebuild_s": rebuild_s,
                "ratio": ratio,
                "repair_cold_s": _median(row["cold_ms"] / 1000.0 for row in repair),
                "repair_update_s": _median(row["update_ms"] / 1000.0 for row in repair),
                "repair_query_s": _median(row["query_ms"] / 1000.0 for row in repair),
                "rebuild_cold_s": _median(row["cold_ms"] / 1000.0 for row in rebuild),
                "rebuild_update_s": _median(row["update_ms"] / 1000.0 for row in rebuild),
                "rebuild_query_s": _median(row["query_ms"] / 1000.0 for row in rebuild),
                "graph_noops": _median(item.get("graph_noops") for item in work),
                "answer_changes": _median(item.get("answer_changes") for item in work),
                "changed_arcs": _median(item.get("changed_arcs") for item in work),
                "repair_recomputed": _median(item.get("recomputed") for item in work),
                "rebuild_recomputed": _median(item.get("recomputed") for item in rebuild_work),
                "work_keys": sorted(work[0]) if work else [],
            })
        out[family] = {
            "n_blocks": len(ratios),
            "median_ratio": _median(ratios),
            "median_graph_noops": _median(row["graph_noops"] for row in detail),
            "median_answer_changes": _median(row["answer_changes"] for row in detail),
            "median_changed_arcs": _median(row["changed_arcs"] for row in detail),
            "median_repair_recomputed": _median(row["repair_recomputed"] for row in detail),
            "median_repair_s": _median(row["repair_s"] for row in detail),
            "median_rebuild_s": _median(row["rebuild_s"] for row in detail),
            "blocks": detail,
            "missing_counters": ["dirty_states", "unique_physical_roads"],
        }
    summary = _read_json(ROOT / "results/flagship/final_audit/run_corrected_timing/summary.json")
    out["summary_families"] = sorted(k for k in summary if k not in {"status", "verify", "n_rows", "n_ok", "blocks"})
    return out


def _probe_folder(trip_id: str) -> Path:
    folders = list((TMP_SUMO / "probe" / trip_id).glob("attempt-1-*"))
    if not folders:
        raise FileNotFoundError(trip_id)
    return folders[0]


def _trace_diagnostics(path: Path, start_wh: float):
    ticks = read_trace(path)
    capacities = [tick.capacity_wh for tick in ticks]
    signed = [tick.signed_wh for tick in ticks]
    minimum = min([start_wh, *capacities])
    clipped = any(cap >= CAPACITY_WH - 1e-6 for cap in capacities)
    return {
        "n_ticks": len(ticks),
        "minimum_wh": minimum,
        "minimum_includes_departure": True,
        "start_capacity_wh": ticks[0].capacity_wh,
        "end_capacity_wh": ticks[-1].capacity_wh,
        "clipped": clipped,
        "stops": sum(tick.speed < 0.1 for tick in ticks),
        "mean_abs_accel": statistics.mean(abs(tick.accel) for tick in ticks),
        "signed_sum_wh": sum(signed),
        "regen_ticks": sum(1 for tick in ticks if tick.regen_wh > 0),
        "elapsed_s": ticks[-1].time - ticks[0].time,
        "route_proxy": ticks[-1].pos,
        "speed": [tick.speed for tick in ticks],
        "capacity": capacities,
        "signed": signed,
        "time": [tick.time for tick in ticks],
        "lane": [tick.lane for tick in ticks],
        "pos": [tick.pos for tick in ticks],
        "accel": [tick.accel for tick in ticks],
    }


def reanalyze_sumo():
    OUT.mkdir(parents=True, exist_ok=True)
    sealed = _read_json(FSV / "experiment_d" / "cases_sealed.json")
    outcomes = _read_json(FSV / "experiment_d" / "outcomes.json")["rows"]
    by_id = {row["id"]: row for row in outcomes}
    pairs = []
    failures = []
    for case in sealed["cases"]:
        below = by_id[f"{case['id']}-below"]
        above = by_id[f"{case['id']}-above"]
        below_tr = _trace_diagnostics(_probe_folder(below["id"]) / "battery.xml.gz", below["charge_wh"])
        above_tr = _trace_diagnostics(_probe_folder(above["id"]) / "battery.xml.gz", above["charge_wh"])
        same_len = below_tr["n_ticks"] == above_tr["n_ticks"]
        speed_delta = None
        signed_delta = None
        if same_len:
            speed_delta = max(abs(a - b) for a, b in zip(below_tr["speed"], above_tr["speed"]))
            signed_delta = max(abs(a - b) for a, b in zip(below_tr["signed"], above_tr["signed"]))
        min_delta = above["minimum_wh"] - below["minimum_wh"]
        charge_delta = above["charge_wh"] - below["charge_wh"]
        required = above["charge_wh"] + RESERVE_WH - above["minimum_wh"]
        row = {
            "case": case["id"],
            "origin": case["origin"],
            "condition": case["condition"],
            "rank": case["rank"],
            "horizon_s": case["horizon_s"],
            "deadline_extended": case["deadline_extended"],
            "threshold_wh": case["threshold_wh"],
            "below_charge_wh": below["charge_wh"],
            "above_charge_wh": above["charge_wh"],
            "below_minimum_wh": below["minimum_wh"],
            "above_minimum_wh": above["minimum_wh"],
            "below_elapsed_s": below["simulated_arrival_s"],
            "above_elapsed_s": above["simulated_arrival_s"],
            "elapsed_equal": below["simulated_arrival_s"] == above["simulated_arrival_s"],
            "minimum_shift_wh": min_delta,
            "charge_shift_wh": charge_delta,
            "trajectory_same_length": same_len,
            "max_speed_delta": speed_delta,
            "max_signed_delta_wh": signed_delta,
            "below_clipped": below_tr["clipped"],
            "above_clipped": above_tr["clipped"],
            "charge_independent": bool(same_len and speed_delta is not None and speed_delta < 1e-6
                                       and signed_delta is not None and signed_delta < 1e-4),
            "required_entry_wh_from_above": required,
            "model_error_wh": required - case["threshold_wh"],
            "above_reserve_shortfall_wh": max(0.0, RESERVE_WH - above["minimum_wh"]),
            "above_false_feasible": bool(above["predicted_feasible"] and not above["observed_feasible"]),
            "below_false_infeasible": bool((not below["predicted_feasible"]) and below["observed_feasible"]),
            "above_stops": above_tr["stops"],
            "below_stops": below_tr["stops"],
            "above_mean_abs_accel": above_tr["mean_abs_accel"],
            "status_below": below["status"],
            "status_above": above["status"],
            "prefix_below": below["prefix_matched"],
            "prefix_above": above["prefix_matched"],
        }
        pairs.append(row)
        if row["above_false_feasible"] or row["below_false_infeasible"]:
            failures.append(row)
    rank1_fail = sum(1 for row in pairs if row["rank"] == 1 and row["above_false_feasible"])
    rank2_fail = sum(1 for row in pairs if row["rank"] == 2 and row["above_false_feasible"])
    rank2_extended_fail = sum(1 for row in pairs if row["rank"] == 2 and row["above_false_feasible"] and row["deadline_extended"])
    rank2_extended = sum(1 for row in pairs if row["rank"] == 2 and row["deadline_extended"])
    payload = {
        "label": "reanalyzed",
        "n_cases": len(pairs),
        "rank1_plus50_reserve_failures": rank1_fail,
        "rank2_plus50_reserve_failures": rank2_fail,
        "rank2_failures_with_extended_deadline": rank2_extended_fail,
        "rank2_extended_cases": rank2_extended,
        "pairs": pairs,
        "disagreements": failures,
    }
    write_lf_json(OUT / "sumo_original_pairs.json", payload)
    _write_csv(OUT / "tables" / "sumo_original_pairs.csv", pairs, list(pairs[0]))
    print("reanalyzed", len(pairs), "pairs", "rank1", rank1_fail, "rank2", rank2_fail)
    return payload


def _build_origin(origin, condition, horizon, step):
    ctx, base, _ = _context()
    topo = topology_with_origins(base, [origin])
    footprint = OnlineFootprint(topo)
    field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
    limits = LIMITS_FINE if step == 1 else (LIMITS_LONG if horizon > 300 else LIMITS)
    try:
        holder, build_ms = build_index(footprint, field, [origin], horizon, step, limits)
    except IndexLimit:
        if limits is LIMITS:
            holder, build_ms = build_index(footprint, field, [origin], horizon, step, LIMITS_FINE)
            limits = LIMITS_FINE
        else:
            raise
    record = origin_record(holder, footprint, field, origin, horizon, step, TICKS)
    record.update({
        "condition": condition,
        "horizon_s": horizon,
        "step_s": step,
        "build_ms": build_ms,
        "peak_rss_bytes": _memory(),
        "limits": limits,
        "status": "ok",
    })
    return holder, field, footprint, record


def seal_new_sumo():
    protocol, origins = _load_protocol()
    seal_path = CFG / "sumo_cases_sealed.json"
    if seal_path.exists():
        raise SystemExit("new SUMO cases already sealed")
    cases = []
    rows = []
    for item in origins["origins"]:
        origin = item["origin"]
        for condition in ("normal", "rush_hour"):
            try:
                _holder, _field, _fp, record = _build_origin(origin, condition, COMMON_DEADLINE_S, 5)
            except IndexLimit as err:
                rows.append({"origin": origin, "condition": condition, "status": "resource_limit",
                             "states": err.states, "arcs": err.arcs})
                for rank in (1, 2):
                    cases.append({
                        "id": f"{origin}-{condition}-r{rank}",
                        "origin": origin, "condition": condition, "rank": rank,
                        "status": "resource_limit", "stratum": item["stratum"],
                    })
                continue
            record["stratum"] = item["stratum"]
            record["status"] = "ok"
            rows.append(record)
            for rank in (1, 2):
                case_id = f"{origin}-{condition}-r{rank}"
                if len(record["ranks"]) < rank:
                    cases.append({
                        "id": case_id, "origin": origin, "condition": condition, "rank": rank,
                        "status": "no_witness", "horizon_s": COMMON_DEADLINE_S,
                        "stratum": item["stratum"], "n_time_only": record["n_time_only"],
                    })
                    continue
                rank_row = record["ranks"][rank - 1]
                charge = rank_row["threshold_wh"] + 50.0
                admissible = RESERVE_WH <= charge <= CAPACITY_WH
                cases.append({
                    "id": case_id,
                    "origin": origin,
                    "condition": condition,
                    "rank": rank,
                    "status": "sealed",
                    "stratum": item["stratum"],
                    "horizon_s": COMMON_DEADLINE_S,
                    "site": rank_row["site"],
                    "threshold_wh": rank_row["threshold_wh"],
                    "threshold_ticks": rank_row["threshold_ticks"],
                    "predicted_arrival_s": rank_row["arrival_s"],
                    "edges": rank_row["edges"],
                    "arrival_pos_m": rank_row["arrival_pos_m"],
                    "station_edge": rank_row["station_edge"],
                    "seed": NEW_SEEDS[condition],
                    "screen_charge_wh": charge,
                    "screen_admissible": admissible,
                    "n_time_only": record["n_time_only"],
                    "n_energy_feasible": record["n_energy_feasible"],
                })
    payload = {
        "sealed_before_simulator_outcomes": True,
        "deadline_s": COMMON_DEADLINE_S,
        "seeds": NEW_SEEDS,
        "cases": cases,
        "n_sealed": sum(1 for case in cases if case["status"] == "sealed"),
        "n_no_witness": sum(1 for case in cases if case["status"] == "no_witness"),
        "n_resource_limit": sum(1 for case in cases if case["status"] == "resource_limit"),
    }
    write_lf_json(seal_path, payload)
    _write_jsonl(OUT / "new_origin_witnesses.jsonl", rows)
    print("sealed", payload["n_sealed"], "no_witness", payload["n_no_witness"])
    return payload


def _sumo_jobs(raw: Path, seeds, monitored):
    geometry = read(ROOT / "datasets/casablanca_sumo/geometry.json")
    jobs = []
    for condition, seed in seeds.items():
        source = ROOT / geometry["demands"][condition]
        if checksum(source) != geometry["demand_sha256"][condition]:
            raise SystemExit(f"demand checksum mismatch: {condition}")
        destination = raw / "demand" / f"{condition}.rou.xml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        demand = _demand(source, destination, seed, 45)
        jobs.append({
            "draw": f"rf-{condition}", "arm": "R", "condition": condition,
            "spec": {
                "network": str(ROOT / geometry["network"]),
                "demand": str(destination),
                "network_sha256": geometry["network_sha256"],
                "demand_sha256": demand["sha256"],
                "seed": seed + 1,
                "end": 3480,
                "state_at": [ISSUE],
                "event": [],
                "measure_edges": list(monitored),
            },
        })
    return jobs


def _plan(case, trip_id, charge):
    return {
        "id": trip_id,
        "draw": f"rf-{case['condition']}",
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
    }


def _outcome_row(outcome):
    physical = outcome.get("physical") or {}
    summary = outcome.get("summary") or {}
    status = outcome.get("status")
    minimum = summary.get("minimum_wh", physical.get("minimum_wh"))
    elapsed = physical.get("request_to_arrival_s")
    if elapsed is None and summary.get("arrival_s") is not None:
        elapsed = summary["arrival_s"] - ISSUE
    observed = None
    if status == "valid" and minimum is not None and elapsed is not None:
        observed = bool(minimum >= RESERVE_WH and elapsed <= outcome["horizon_s"])
    return {
        "id": outcome["id"],
        "status": status,
        "case": outcome.get("case"),
        "origin": outcome.get("origin"),
        "condition": outcome.get("condition"),
        "rank": outcome.get("rank"),
        "horizon_s": outcome.get("horizon_s"),
        "charge_wh": outcome.get("charge_wh"),
        "threshold_wh": outcome.get("threshold_wh"),
        "simulated_arrival_s": elapsed,
        "minimum_wh": minimum,
        "reserve_ok": None if minimum is None else minimum >= RESERVE_WH,
        "deadline_ok": None if elapsed is None else elapsed <= outcome.get("horizon_s"),
        "observed_feasible": observed,
        "prefix_matched": outcome.get("prefix_matched"),
        "reason": outcome.get("reason") or physical.get("reason"),
        "route_length_m": physical.get("route_length_m"),
        "wait_s": physical.get("wait_s"),
    }


def run_new_sumo():
    protocol, _origins = _load_protocol()
    sealed = _read_json(CFG / "sumo_cases_sealed.json")
    RAW.mkdir(parents=True, exist_ok=True)
    replay = _replay_config()
    monitored = sorted({edge for case in sealed["cases"] if case.get("edges") for edge in case["edges"]})
    jobs = _sumo_jobs(RAW, NEW_SEEDS, monitored)
    topology = read(archive_root() / "network.json")
    controls = run_controls(RAW, replay, topology, jobs, 2)
    screen_raw = RAW / "screen"
    screen_raw.mkdir(parents=True, exist_ok=True)
    plans = []
    for case in sealed["cases"]:
        if case["status"] != "sealed":
            continue
        if not case["screen_admissible"]:
            plans.append({"id": f"{case['id']}-screen", "draw": f"rf-{case['condition']}", "arm": "R",
                          "predeclared_status": "inadmissible_charge", "case": case["id"],
                          "charge_wh": case["screen_charge_wh"]})
            continue
        plans.append(_plan(case, f"{case['id']}-screen", case["screen_charge_wh"]))
    screen_outcomes = run_probes(screen_raw, replay, plans, jobs, controls,
                                 {"followup_s": FOLLOW_UP, "worker_count": 2})
    screen_rows = [_outcome_row(row) | {"wave": "screen"} for row in screen_outcomes]
    write_lf_json(OUT / "sumo_new_screen.json", {"n": len(screen_rows), "rows": screen_rows})

    bracket_plans = []
    estimates = []
    screen_by_case = {row["case"]: row for row in screen_rows}
    for case in sealed["cases"]:
        if case["status"] != "sealed" or not case["screen_admissible"]:
            estimates.append({"case": case["id"], "status": case["status"]})
            continue
        screen = screen_by_case.get(case["id"])
        if not screen or screen["status"] != "valid" or screen["minimum_wh"] is None:
            estimates.append({"case": case["id"], "status": screen["status"] if screen else "missing"})
            continue
        required = screen["charge_wh"] + RESERVE_WH - screen["minimum_wh"]
        estimates.append({
            "case": case["id"],
            "status": "estimated",
            "required_entry_wh": required,
            "model_threshold_wh": case["threshold_wh"],
            "signed_error_wh": required - case["threshold_wh"],
            "screen_charge_wh": screen["charge_wh"],
            "screen_minimum_wh": screen["minimum_wh"],
        })
        for label, charge in (("below", required - 1.0), ("above", required + 1.0)):
            if RESERVE_WH <= charge <= CAPACITY_WH:
                bracket_plans.append(_plan(case, f"{case['id']}-{label}", charge))
    write_lf_json(OUT / "sumo_new_estimates.json", {"rows": estimates})
    bracket_raw = RAW / "bracket"
    bracket_raw.mkdir(parents=True, exist_ok=True)
    if bracket_plans:
        bracket_outcomes = run_probes(bracket_raw, replay, bracket_plans, jobs, controls,
                                      {"followup_s": FOLLOW_UP, "worker_count": 2})
        bracket_rows = [_outcome_row(row) | {"wave": "bracket"} for row in bracket_outcomes]
    else:
        bracket_rows = []
    write_lf_json(OUT / "sumo_new_bracket.json", {"n": len(bracket_rows), "rows": bracket_rows})
    print("sumo screen", len(screen_rows), "bracket", len(bracket_rows))
    return screen_rows, bracket_rows


def _rank_wh(record, rank):
    if len(record.get("ranks") or []) < rank:
        return None
    return record["ranks"][rank - 1]["threshold_wh"]


def run_grids():
    protocol, origins = _load_protocol()
    OUT.mkdir(parents=True, exist_ok=True)
    a_rows = [row for row in _read_jsonl(FSV / "experiment_a" / "rows.jsonl") if row.get("panel") == "block_positions"]
    a_index = {(row["origin"], row["condition"]): row for row in a_rows}
    rows = []
    reproduction = []
    panels = [("primary", list(VALIDATION_ORIGINS), PRIMARY_DEADLINE_S)]
    new_ids = [row["origin"] for row in origins["origins"]]
    panels.append(("new_stratified", new_ids, PRIMARY_DEADLINE_S))
    for panel, panel_origins, horizon in panels:
        for origin in panel_origins:
            for condition in ("normal", "rush_hour"):
                for step in (1, 2, 5):
                    try:
                        holder, field, footprint, record = _build_origin(origin, condition, horizon, step)
                    except IndexLimit as err:
                        rows.append({
                            "panel": panel, "origin": origin, "condition": condition,
                            "horizon_s": horizon, "step_s": step, "status": "resource_limit",
                            "states": err.states, "arcs": err.arcs,
                        })
                        continue
                    record.update({"panel": panel, "status": "ok"})
                    padding = []
                    for rank in record["ranks"]:
                        padding.append(_path_padding(field, rank["edges"], rank["arrival_pos_m"], step))
                    record["path_padding"] = padding
                    record["peak_rss_mib"] = round(record["peak_rss_bytes"] / (1024 * 1024), 3)
                    rows.append(record)
                    print(panel, origin, condition, step, record["n_time_only"], flush=True)
                    if panel == "primary" and step == 5:
                        archived = a_index[(origin, condition)]
                        fresh = [rank["threshold_ticks"] for rank in record["ranks"]]
                        deposited = [rank["threshold_ticks"] for rank in archived["ranks"]]
                        reproduction.append({
                            "origin": origin, "condition": condition,
                            "fresh_ticks": fresh, "deposited_ticks": deposited,
                            "match": fresh == deposited,
                        })
    long_rows = []
    for origin in new_ids:
        for condition in ("normal", "rush_hour"):
            try:
                _h, _f, _p, record = _build_origin(origin, condition, COMMON_DEADLINE_S, 5)
                record.update({"panel": "new_stratified", "status": "ok"})
            except IndexLimit as err:
                record = {"panel": "new_stratified", "origin": origin, "condition": condition,
                          "horizon_s": COMMON_DEADLINE_S, "step_s": 5, "status": "resource_limit",
                          "states": err.states, "arcs": err.arcs}
            long_rows.append(record)
    _write_jsonl(OUT / "grids" / "rows.jsonl", rows)
    _write_jsonl(OUT / "grids" / "new_origins_600s.jsonl", long_rows)
    write_lf_json(OUT / "grids" / "reproduction_5s.json", {
        "n": len(reproduction),
        "matches": sum(1 for row in reproduction if row["match"]),
        "rows": reproduction,
    })
    print("grids", len(rows), "reproduction", sum(1 for row in reproduction if row["match"]), "/", len(reproduction))
    return rows


def _pad(values, k):
    out = list(values)[:k]
    while len(out) < k:
        out.append(None)
    return out


def run_timing_job(job):
    method = job["method"]
    trace = job["trace"]
    queried = list(job["queried_origins"])
    materialized = list(job["materialized_origins"])
    ctx = build_context()
    base, placement = _site_topology(ctx, 3, ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0])
    topo = topology_with_origins(base, materialized)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = dict(ctx["limits"])
    limits["worker_s"] = WORKER_TIMEOUT_S
    # Shared topology, footprint and forecast fields are prepared outside the clock,
    # matching the historical reviewer-extension protocol. The cold clock starts
    # immediately before graph construction and method initialization.
    enclosing0 = perf_counter_ns()
    cold0 = enclosing0
    try:
        if method == "index-topk":
            holder = OnlineIndex(footprint, field0, materialized, 300, STEP, limits, k=K)
            graph_of = lambda: holder.index.graph
            sources = holder.sources
            selective = demand = forward = None
        else:
            holder = OnlineGraphMaintainer(footprint, field0, materialized, 300, STEP, limits, traffic="historical")
            graph_of = lambda: holder.graph
            sources = holder.sources
            selective = SelectiveDemandCache(holder.graph, K) if method == "selective-demand" else None
            demand = DemandDrivenBackward(holder.graph, K) if method == "demand-maintained" else None
            forward = OptimizedForward(holder.graph) if method == "forward-optimized" else None
    except IndexLimit as err:
        return {"status": "resource_limit", "job_id": job["job_id"], "method": method,
                "states": err.states, "arcs": err.arcs}
    init_ms = (perf_counter_ns() - cold0) / 1e6

    query_sources = {origin: sources[origin] for origin in queried}

    def query_live():
        nonlocal demand, forward
        graph = graph_of()
        if method == "index-topk":
            return {origin: _pad([lab.need_wh for lab in holder.index.labels(source)], K)
                    for origin, source in query_sources.items()}
        if method == "selective-demand":
            selective.sync_from_graph()
            return {origin: _pad([lab.need_wh for lab in selective.labels(source)], K)
                    for origin, source in query_sources.items()}
        if method == "forward-optimized":
            if forward is None:
                forward = OptimizedForward(graph)
            else:
                forward.refresh(graph)
            return {origin: forward.ranks(source, K) for origin, source in query_sources.items()}
        if demand is None:
            demand = DemandDrivenBackward(graph, K)
        return {origin: _pad([lab.need_wh for lab in demand.labels(source)], K)
                for origin, source in query_sources.items()}

    query0 = perf_counter_ns()
    last = query_live()
    initial_query_ms = (perf_counter_ns() - query0) / 1e6
    cold_ms = (perf_counter_ns() - cold0) / 1e6
    update_ms = query_ms = 0.0
    digests = [digest_thresholds(last)]
    for field in fields:
        t_upd = perf_counter_ns()
        if method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
        else:
            st = holder.update(field, traffic="historical")
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained" and effective:
                demand = DemandDrivenBackward(holder.graph, K)
            if method == "forward-optimized" and effective:
                forward = None
        update_ms += (perf_counter_ns() - t_upd) / 1e6
        t_q = perf_counter_ns()
        changed = bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
        if method in {"demand-maintained", "forward-optimized"} and not changed:
            out = last
        else:
            out = query_live()
        query_ms += (perf_counter_ns() - t_q) / 1e6
        last = out
        digests.append(digest_thresholds(out))
    life = cold_ms + update_ms + query_ms
    return {
        "status": "ok",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "method": method,
        "block_id": trace["block_id"],
        "timing_repeat": job["timing_repeat"],
        "n_queried": len(queried),
        "n_materialized": len(materialized),
        "init_ms": round(init_ms, 3),
        "initial_query_ms": round(initial_query_ms, 3),
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "enclosing_ms": round((perf_counter_ns() - enclosing0) / 1e6, 3),
        "phase_digests": digests,
        "placement_seed": ctx["protocol"]["hypothetical_sites"]["placement_seeds"][0],
        "timer": "perf_counter_ns",
        "timing_contract": TIMING_CONTRACT,
    }


def _spawn_timing(job):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["OMP_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["NUMEXPR_NUM_THREADS"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "dart_ev.flagship.reviewer_followup", "--worker"],
            input=json.dumps(job).encode("utf-8"),
            capture_output=True, timeout=WORKER_TIMEOUT_S, cwd=str(ROOT), env=env,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "job_id": job["job_id"], "method": job["method"]}
    if proc.returncode != 0:
        return {"status": "worker_failed", "job_id": job["job_id"], "method": job["method"],
                "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:]}
    return json.loads(proc.stdout.decode("utf-8"))


def _timing_row_is_current(row):
    return (
        row.get("status") != "ok"
        or (
            row.get("timing_contract") == TIMING_CONTRACT
            and row.get("init_ms") is not None
            and row.get("initial_query_ms") is not None
        )
    )


def _load_or_run_timing_job(job, path):
    if path.exists():
        row = _read_json(path)
        if _timing_row_is_current(row):
            return row
        raise SystemExit(
            f"{path} uses a superseded timing contract; write corrected jobs to a fresh directory"
        )
    row = _spawn_timing(job)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row), encoding="utf-8")
    return row


def run_demand():
    _manifest, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    out = OUT / "demand"
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for block in COMPLEMENT_BLOCKS:
        trace = traces[block]
        materialized = trace["origins_ordered"][:32]
        for volume in DEMAND_VOLUMES:
            for repeat in range(REPEATS):
                order = list(DEMAND_METHODS)
                random.Random(trace["seed"] + 41 * volume + repeat).shuffle(order)
                for method in order:
                    jobs.append({
                        "job_id": f"demand__{block}__q{volume}__{method}__r{repeat}",
                        "panel": "constant_graph",
                        "method": method,
                        "trace": trace,
                        "queried_origins": materialized[:volume],
                        "materialized_origins": materialized,
                        "timing_repeat": repeat,
                    })
    rows = []
    for i, job in enumerate(jobs, 1):
        path = out / "jobs" / f"{job['job_id']}.json"
        if path.exists() and _timing_row_is_current(_read_json(path)):
            row = _read_json(path)
        else:
            print(f"[{i}/{len(jobs)}] {job['job_id']}", flush=True)
            row = _load_or_run_timing_job(job, path)
        rows.append(row)
        if row.get("status") != "ok":
            print(" FAIL", row.get("status"), flush=True)
    _write_jsonl(out / "rows.jsonl", rows)
    mismatches = []
    groups = defaultdict(list)
    for row in rows:
        if row.get("status") == "ok":
            groups[(row["block_id"], row["n_queried"], row["timing_repeat"])].append(row)
    for key, group in groups.items():
        ref = group[0]["phase_digests"]
        for row in group[1:]:
            if row["phase_digests"] != ref:
                mismatches.append({"cell": list(key), "method": row["method"]})
    write_lf_json(out / "summary.json", {
        "n_jobs": len(jobs),
        "ok": sum(1 for row in rows if row.get("status") == "ok"),
        "mismatches": mismatches,
        "machine": _machine(),
        "timing_contract": TIMING_CONTRACT,
    })
    print("demand", len(rows), "mismatches", len(mismatches))
    return rows


def run_forward():
    _manifest, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    out = OUT / "forward"
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for block in FORWARD_BLOCKS:
        trace = traces[block]
        for volume in (1, 4):
            origins = trace["origins_ordered"][:volume]
            for repeat in range(REPEATS):
                order = list(FORWARD_METHODS)
                random.Random(trace["seed"] + 53 * volume + repeat).shuffle(order)
                for method in order:
                    jobs.append({
                        "job_id": f"forward__{block}__q{volume}__{method}__r{repeat}",
                        "panel": "forward_subset",
                        "method": method,
                        "trace": trace,
                        "queried_origins": origins,
                        "materialized_origins": origins,
                        "timing_repeat": repeat,
                    })
    rows = []
    for i, job in enumerate(jobs, 1):
        path = out / "jobs" / f"{job['job_id']}.json"
        if path.exists() and _timing_row_is_current(_read_json(path)):
            row = _read_json(path)
        else:
            print(f"[{i}/{len(jobs)}] {job['job_id']}", flush=True)
            row = _load_or_run_timing_job(job, path)
        rows.append(row)
    _write_jsonl(out / "rows.jsonl", rows)
    write_lf_json(out / "summary.json", {
        "n_jobs": len(jobs),
        "ok": sum(1 for row in rows if row.get("status") == "ok"),
        "machine": _machine(),
        "timing_contract": TIMING_CONTRACT,
    })
    print("forward", len(rows))
    return rows


def replay_missing_counters():
    """Replay the 16 original local-low/high traces once. Counters are outside original clocks."""
    from dart_ev.flagship.validation_v2 import fields_for_trace as validation_fields

    design = _read_json(ROOT / "configs/flagship/validation_v2/traces.json")
    traces = [t for t in design["traces"] if t["family"] in {"local_low", "local_high"}]
    ctx, base, _ = _context()
    rows = []
    for trace in traces:
        topo = topology_with_origins(base, trace["origins"])
        footprint = OnlineFootprint(topo)
        field0, fields = validation_fields(trace, topo, ctx)
        holder = OnlineGraphMaintainer(footprint, field0, trace["origins"], 300, 5, ctx["limits"], traffic="historical")
        dirty_states = unique_roads = changed_arcs = graph_noops = 0
        roads = set()
        for field in fields:
            stats = holder.update(field, traffic="historical")
            dirty = list(stats.get("dirty") or [])
            dirty_states += int(stats.get("dirty_states") or len(dirty))
            changed = int(stats.get("changed_arcs") or 0)
            changed_arcs += changed
            if not (changed or int(stats.get("changed_terminals") or 0) or int(stats.get("added_states") or 0)):
                graph_noops += 1
            graph = holder.graph
            for state in dirty:
                node = graph.states[int(state)][0]
                edge = node[6:] if str(node).startswith("start:") else node
                if isinstance(edge, str) and not str(edge).startswith("site:"):
                    roads.add(edge)
        unique_roads = len(roads)
        rows.append({
            "label": "counter_replay",
            "trace_id": trace["trace_id"],
            "family": trace["family"],
            "block_id": trace["block_id"],
            "revisions": len(fields),
            "graph_noops": graph_noops,
            "changed_arcs_cumulative": changed_arcs,
            "dirty_states_cumulative": dirty_states,
            "unique_physical_roads_touched": unique_roads,
            "event_edges": sorted({edge for event in trace["events"] if event for edge in event.get("edges") or []}),
        })
        print(trace["trace_id"], "dirty", dirty_states, "roads", unique_roads, flush=True)
    write_lf_json(OUT / "counter_replay.json", {
        "label": "counter_replay",
        "note": "Separate replay of the original 16 local traces. Not part of the archived timing clocks.",
        "rows": rows,
    })
    return rows


def _kinematic_wh(ticks, vehicle):
    """Integrate the unchanged signed-work coefficients on realized 1 s kinematics."""
    mass = vehicle["mass_kg"]
    inertia = mass + vehicle["rotating_mass_kg"]
    aero = 0.5 * 1.225 * vehicle["drag_coefficient"] * vehicle["resistance_area_m2"]
    roll = mass * 9.80665 * vehicle["rolling_coefficient"]
    drive = vehicle["propulsion_efficiency"]
    regen = vehicle["recuperation_efficiency"]
    aux = vehicle["auxiliary_w"]
    total = 0.0
    for prev, tick in zip(ticks, ticks[1:]):
        dt = tick.time - prev.time
        dist = abs(tick.pos - prev.pos) if tick.lane == prev.lane else max(0.0, prev.speed) * dt
        kinetic = 0.5 * inertia * (tick.speed * tick.speed - prev.speed * prev.speed)
        traction = (roll + aero * tick.speed * tick.speed) * dist
        wheel = kinetic + traction
        electric = wheel * regen if wheel < 0 else wheel / drive
        total += (electric + aux * dt) / 3600.0
    return total


def diagnose_original_energy():
    import yaml

    sealed = {case["id"]: case for case in _read_json(FSV / "experiment_d" / "cases_sealed.json")["cases"]}
    pairs = _read_json(OUT / "sumo_original_pairs.json")["pairs"]
    vehicle = yaml.safe_load((ROOT / "configs/experiment.yaml").read_text(encoding="utf-8"))["vehicle"]
    ctx, base, _ = _context()
    rows = []
    for pair in pairs:
        case = sealed[pair["case"]]
        above = _trace_diagnostics(_probe_folder(f"{pair['case']}-above") / "battery.xml.gz", pair["above_charge_wh"])
        ticks = read_trace(_probe_folder(f"{pair['case']}-above") / "battery.xml.gz")
        realized_model = _kinematic_wh(ticks, vehicle)
        topo = topology_with_origins(base, [case["origin"]])
        field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], case["condition"], ISSUE)
        forecast = field.path(case["edges"], case["arrival_pos_m"], 5, "historical", "motion", details=True)
        rows.append({
            "case": pair["case"],
            "rank": pair["rank"],
            "horizon_s": pair["horizon_s"],
            "deadline_extended": pair["deadline_extended"],
            "above_false_feasible": pair["above_false_feasible"],
            "route_edges": len(case["edges"]),
            "sumo_elapsed_s": pair["above_elapsed_s"],
            "forecast_elapsed_s": forecast["elapsed_s"],
            "forecast_unrounded_s": forecast["unrounded_lookup_s"],
            "forecast_padding_s": forecast["padding_s"],
            "sumo_signed_wh": above["signed_sum_wh"],
            "realized_kinematics_model_wh": realized_model,
            "forecast_path_wh": forecast["threshold_wh"] - RESERVE_WH,
            "vehicle_model_gap_wh": above["signed_sum_wh"] - realized_model,
            "forecast_vs_realized_wh": (forecast["threshold_wh"] - RESERVE_WH) - above["signed_sum_wh"],
            "stops": above["stops"],
            "mean_abs_accel": above["mean_abs_accel"],
            "regen_ticks": above["regen_ticks"],
            "minimum_wh": pair["above_minimum_wh"],
            "model_error_wh": pair["model_error_wh"],
        })
    write_lf_json(OUT / "sumo_original_energy_diagnostics.json", {"label": "reanalyzed", "rows": rows})
    _write_csv(OUT / "tables" / "sumo_original_energy_diagnostics.csv", rows, list(rows[0]))
    print("energy diagnostics", len(rows))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("command", nargs="?", default="")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args(argv)
    if args.worker:
        job = json.loads(sys.stdin.read())
        sys.stdout.write(json.dumps(run_timing_job(job)))
        return
    commands = {
        "freeze": freeze,
        "ledger": extract_ledger,
        "sumo-reanalyze": reanalyze_sumo,
        "seal-sumo": seal_new_sumo,
        "run-sumo": run_new_sumo,
        "grids": run_grids,
        "demand": run_demand,
        "forward": run_forward,
        "counters": replay_missing_counters,
        "energy-diagnostics": diagnose_original_energy,
    }
    if args.command not in commands:
        raise SystemExit("freeze|ledger|sumo-reanalyze|seal-sumo|run-sumo|grids|demand|forward")
    commands[args.command]()


if __name__ == "__main__":
    main()
