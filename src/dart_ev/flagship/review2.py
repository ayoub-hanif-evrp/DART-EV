"""Focused review-2 experiments. Historical deposits are read, never rewritten."""

from __future__ import annotations

import argparse
import csv
import json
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

from dart_ev.comparators.selective_demand import SelectiveDemandCache
from dart_ev.flagship.final_scientific_experiments import (
    LIMITS,
    LIMITS_FINE,
    LIMITS_LONG,
    complete_site_labels,
    origin_record,
    witness_edges,
)
from dart_ev.flagship.final_scientific_sumo import FOLLOW_UP, _replay_config
from dart_ev.flagship.final_scientific_validation import (
    CAPACITY_WH,
    ISSUE,
    PLACEMENT_SEED,
    RESERVE_WH,
    TICKS,
)
from dart_ev.flagship.independent_certificate import ProbeCache, certify_ranks
from dart_ev.flagship.io_lf import sha256_file, write_lf_json
from dart_ev.flagship.optimized_forward import OptimizedForward
from dart_ev.flagship.reviewer_extension import COMPLEMENT_BLOCKS, K, _load_frozen, fields_for_trace
from dart_ev.flagship.reviewer_followup import (
    NEW_SEEDS,
    _plan as followup_plan,
    _sumo_jobs,
)
from dart_ev.flagship.v2_audit import digest_thresholds
from dart_ev.incremental.benchmark import _memory
from dart_ev.incremental.casablanca import _demand
from dart_ev.incremental.forward_search import DemandDrivenBackward
from dart_ev.incremental.schema import checksum, read
from dart_ev.incremental.sumo_trace import read_trace, xml
from dart_ev.realism.expansion import IndexLimit
from dart_ev.realism.fair_campaign import make_field, topology_with_origins
from dart_ev.realism.models import snap
from dart_ev.realism.online import OnlineFootprint, OnlineGraphMaintainer, OnlineIndex
from dart_ev.realism.package2_campaign import _site_topology, build_context
from dart_ev.realism.release_study import archive_root
from dart_ev.realism.replay import run_controls, run_probes

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / "configs" / "flagship" / "review2"
OUT = ROOT / "results" / "flagship" / "review2"
RAW = ROOT / "tmp" / "review2-sumo"
FOLLOW = ROOT / "results" / "flagship" / "reviewer_followup"
FOLLOW_CFG = ROOT / "configs" / "flagship" / "reviewer_followup"
FOLLOW_RAW = ROOT / "tmp" / "reviewer-followup-sumo"

MARGINS = (0, 25, 50, 100, 150)
STEPS = (1, 2, 5)
METHODS = ("index-topk", "index-rebuild", "demand-maintained", "selective-demand")
QUERIES = (4, 8)
MATERIALIZED = 8
REPEATS = 3
WORKER_TIMEOUT_S = 3600
TIMING_CONTRACT = (
    "cold_ms includes graph construction, index or baseline initialization, "
    "and the initial query; lifecycle_ms = cold_ms + update_ms + query_ms"
)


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
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def _machine():
    cpu = platform.processor() or "unknown"
    extra = {}
    try:
        import subprocess as sp
        out = sp.check_output(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json)"],
            text=True, timeout=20,
        )
        extra = json.loads(out)
    except Exception:
        extra = {"note": "Win32_Processor query unavailable"}
    return {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_platform": cpu,
        "cpu_observed": extra,
        "logical_processors": os.cpu_count(),
        "timer": "perf_counter_ns",
        "worker_threads": {
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        },
        "memory_peak": "isolated process peak working set",
        "observed_at": _now(),
    }


def _pad(values, k=K):
    out = list(values)[:k]
    while len(out) < k:
        out.append(None)
    return out


def freeze():
    CFG.mkdir(parents=True, exist_ok=True)
    protocol = _read_json(CFG / "protocol.json")
    _, design = _load_frozen()
    traces = [trace for trace in design["traces"] if trace["block_id"] in COMPLEMENT_BLOCKS]
    if [trace["block_id"] for trace in traces] != list(COMPLEMENT_BLOCKS):
        traces = sorted(traces, key=lambda row: row["block_id"])
    payload = {
        "frozen_at": _now(),
        "protocol_sha256": sha256_file(CFG / "protocol.json"),
        "traces_sha256": sha256_file(ROOT / "configs/flagship/reviewer_extension/traces.json"),
        "sealed_sha256": sha256_file(FOLLOW_CFG / "sumo_cases_sealed.json"),
        "blocks": [
            {
                "block_id": trace["block_id"],
                "seed": trace["seed"],
                "origins_materialized": trace["origins_ordered"][:MATERIALIZED],
                "n_events": len(trace["events"]),
            }
            for trace in traces
        ],
        "protocol": protocol,
    }
    write_lf_json(CFG / "manifest.json", payload)
    print("frozen", payload["frozen_at"])
    return payload


def _limits_for_step(step):
    if step == 1:
        return dict(LIMITS_FINE)
    if step == 2:
        return dict(LIMITS_FINE)
    return dict(LIMITS)


def _classify_pair(pass1, pass2):
    if pass1 and pass2:
        return "both"
    if pass1 and not pass2:
        return "only_first"
    if (not pass1) and pass2:
        return "only_second"
    return "neither"


def analyze_pairs():
    sealed = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    estimates = {row["case"]: row for row in _read_json(FOLLOW / "sumo_new_estimates.json")["rows"]}
    screens = {row["case"]: row for row in _read_json(FOLLOW / "sumo_new_screen.json")["rows"]}
    brackets = defaultdict(dict)
    for row in _read_json(FOLLOW / "sumo_new_bracket.json")["rows"]:
        side = "below" if str(row["id"]).endswith("-below") else "above"
        brackets[row["case"]][side] = row

    cases = sealed["cases"]
    ids = [case["id"] for case in cases]
    integrity = {
        "n_cases": len(cases),
        "unique_ids": len(set(ids)) == len(ids),
        "n_sealed": sum(1 for case in cases if case["status"] == "sealed"),
        "n_no_witness": sum(1 for case in cases if case["status"] == "no_witness"),
        "issues": [],
    }
    no_second = []
    pairs = []
    for origin in sorted({case["origin"] for case in cases}):
        for condition in ("normal", "rush_hour"):
            first = next(case for case in cases if case["origin"] == origin and case["condition"] == condition and case["rank"] == 1)
            second = next(case for case in cases if case["origin"] == origin and case["condition"] == condition and case["rank"] == 2)
            if first["status"] != "sealed":
                integrity["issues"].append({"kind": "rank1_unsealed", "origin": origin, "condition": condition})
                continue
            if second["status"] != "sealed":
                no_second.append({
                    "origin": origin, "condition": condition, "status": second["status"],
                    "rank1_threshold_wh": first.get("threshold_wh"), "rank1_site": first.get("site"),
                })
                continue
            if first.get("site") == second.get("site"):
                integrity["issues"].append({"kind": "same_site", "origin": origin, "condition": condition})
            if first["threshold_wh"] > second["threshold_wh"]:
                integrity["issues"].append({"kind": "threshold_order", "origin": origin, "condition": condition})
            if first.get("edges") == second.get("edges") and first.get("arrival_pos_m") == second.get("arrival_pos_m"):
                integrity["issues"].append({"kind": "identical_route", "origin": origin, "condition": condition})
            e1, e2 = estimates[first["id"]], estimates[second["id"]]
            req1, req2 = e1["required_entry_wh"], e2["required_entry_wh"]
            pair = {
                "origin": origin,
                "condition": condition,
                "stratum": first.get("stratum"),
                "rank1_case": first["id"],
                "rank2_case": second["id"],
                "rank1_site": first["site"],
                "rank2_site": second["site"],
                "rank1_threshold_wh": first["threshold_wh"],
                "rank2_threshold_wh": second["threshold_wh"],
                "rank1_required_wh": req1,
                "rank2_required_wh": req2,
                "rank1_screen_charge_wh": first["screen_charge_wh"],
                "rank2_screen_charge_wh": second["screen_charge_wh"],
                "rank2_screen_is_r2_plus_50": abs(second["screen_charge_wh"] - (second["threshold_wh"] + 50.0)) < 1e-12,
                "simulated_order_reversal": req1 > req2,
                "margins": [],
            }
            for margin in MARGINS:
                charge = second["threshold_wh"] + margin
                admissible = RESERVE_WH <= charge <= CAPACITY_WH
                klass = None if not admissible else _classify_pair(req1 <= charge, req2 <= charge)
                joint = max(req1, req2)
                b1, b2 = brackets[first["id"]], brackets[second["id"]]

                def route_interval(side):
                    below = side.get("below") or {}
                    above = side.get("above") or {}
                    return {
                        "below_charge_wh": below.get("charge_wh"),
                        "below_feasible": below.get("observed_feasible"),
                        "above_charge_wh": above.get("charge_wh"),
                        "above_feasible": above.get("observed_feasible"),
                    }

                def certain(req, interval):
                    below_c, above_c = interval["below_charge_wh"], interval["above_charge_wh"]
                    if above_c is not None and charge >= above_c and interval["above_feasible"] is True:
                        return "pass"
                    if below_c is not None and charge <= below_c and interval["below_feasible"] is False:
                        return "fail"
                    return "uncertain"

                i1, i2 = route_interval(b1), route_interval(b2)
                c1, c2 = certain(req1, i1), certain(req2, i2)
                pair["margins"].append({
                    "margin_wh": margin,
                    "departure_charge_wh": charge,
                    "admissible": admissible,
                    "derived_class": klass,
                    "rank1_pass": None if not admissible else req1 <= charge,
                    "rank2_pass": None if not admissible else req2 <= charge,
                    "joint_required_wh": joint,
                    "within_1wh_of_joint": abs(charge - joint) <= 1.0,
                    "bracket_rank1": c1,
                    "bracket_rank2": c2,
                    "bracket_class": None if "uncertain" in {c1, c2} else _classify_pair(c1 == "pass", c2 == "pass"),
                    "rank1_interval": i1,
                    "rank2_interval": i2,
                })
            pairs.append(pair)

    summary = []
    for margin in MARGINS:
        row = {"margin_wh": margin}
        for condition in ("normal", "rush_hour", "all"):
            subset = [pair for pair in pairs if condition == "all" or pair["condition"] == condition]
            counts = defaultdict(int)
            uncertain = 0
            straddle = 0
            bracket_agree = 0
            for pair in subset:
                item = next(entry for entry in pair["margins"] if entry["margin_wh"] == margin)
                counts[item["derived_class"]] += 1
                if item["within_1wh_of_joint"]:
                    straddle += 1
                if item["bracket_class"] is None:
                    uncertain += 1
                elif item["bracket_class"] == item["derived_class"]:
                    bracket_agree += 1
            n = len(subset)
            row[condition] = {
                "n": n,
                "both": counts["both"],
                "only_first": counts["only_first"],
                "only_second": counts["only_second"],
                "neither": counts["neither"],
                "straddle_1wh": straddle,
                "bracket_uncertain": uncertain,
                "bracket_agree": bracket_agree,
            }
        summary.append(row)

    payload = {
        "label": "reanalyzed",
        "integrity": integrity,
        "n_origin_condition": 48,
        "n_complete_pairs": len(pairs),
        "n_no_second": len(no_second),
        "no_second": no_second,
        "simulated_order_reversals": [
            {"origin": pair["origin"], "condition": pair["condition"],
             "rank1_required_wh": pair["rank1_required_wh"], "rank2_required_wh": pair["rank2_required_wh"]}
            for pair in pairs if pair["simulated_order_reversal"]
        ],
        "summary": summary,
        "pairs": pairs,
    }
    write_lf_json(OUT / "pairs_derived.json", payload)
    table = []
    for pair in pairs:
        rec = {key: pair[key] for key in pair if key != "margins"}
        for item in pair["margins"]:
            rec[f"m{item['margin_wh']}_class"] = item["derived_class"]
            rec[f"m{item['margin_wh']}_B"] = item["departure_charge_wh"]
            rec[f"m{item['margin_wh']}_bracket"] = item["bracket_class"]
        table.append(rec)
    _write_csv(OUT / "tables" / "pairs_derived.csv", table, list(table[0]))
    print("pairs", len(pairs), "no_second", len(no_second), "issues", len(integrity["issues"]))
    return payload


def _probe_folder(root: Path, trip_id: str) -> Path:
    folders = sorted((root / "probe" / trip_id).glob("attempt-*"))
    if not folders:
        raise FileNotFoundError(trip_id)
    return folders[-1]


def classify_lookup_bins(bins, last_lookup_s, last_end_s, period):
    """Count routes whose movement lookups occupy more than one forecast bin.

    A final movement that starts in the next bin is a new lookup and counts.
    Crossing a bin boundary during the last movement, with no later lookup,
    does not count.
    """
    lookup_bins = list(bins)
    unique = sorted(set(lookup_bins))
    lookup_multi = len(unique) > 1
    final_lookup_starts_new_bin = (
        len(lookup_bins) >= 2
        and lookup_multi
        and len(set(lookup_bins[:-1])) == 1
    )
    last_crossing_without_lookup = (
        (not lookup_multi)
        and last_lookup_s is not None
        and last_end_s is not None
        and int(last_lookup_s // period) != int(max(last_end_s - 1e-12, last_lookup_s) // period)
    )
    return {
        "bins": unique,
        "n_bins": len(unique),
        "lookup_multi_bin": lookup_multi,
        "final_lookup_starts_new_bin": final_lookup_starts_new_bin,
        "last_movement_crossing_without_lookup": last_crossing_without_lookup,
        "counted_multi_bin": lookup_multi,
    }


def _event_class(spec, previous):
    if spec is None:
        if previous and previous.get("kind") == "rush":
            return "restoration_broad"
        return "restoration_local"
    if spec.get("kind") == "rush":
        return "broad"
    return "local"


def inspect_archived_traces():
    rows = []
    for wave, source in (
        ("screen", FOLLOW / "sumo_new_screen.json"),
        ("bracket", FOLLOW / "sumo_new_bracket.json"),
    ):
        raw = FOLLOW_RAW / wave
        for rec in _read_json(source)["rows"]:
            folder = _probe_folder(raw, rec["id"])
            ticks = read_trace(folder / "battery.xml.gz")
            trip = xml(folder / "tripinfo.xml.gz")
            matches = [item for item in trip.findall("tripinfo") if item.get("id") == "dart-ev-validation-probe"]
            terminal = float(matches[0].find("battery").attrib["actualBatteryCapacity"])
            tick_caps = [tick.capacity_wh for tick in ticks]
            start = rec["charge_wh"]
            minimum = min([start, terminal, *tick_caps])
            maximum = max([start, terminal, *tick_caps])
            rows.append({
                "wave": wave,
                "id": rec["id"],
                "case": rec["case"],
                "charge_wh": start,
                "start_tick_wh": ticks[0].capacity_wh,
                "start_matches_charge": abs(ticks[0].capacity_wh - start) <= 0.05,
                "tick_min_wh": min(tick_caps),
                "tick_max_wh": max(tick_caps),
                "terminal_wh": terminal,
                "minimum_wh": minimum,
                "maximum_wh": maximum,
                "stored_minimum_wh": rec.get("minimum_wh"),
                "stored_matches_reconciled": rec.get("minimum_wh") is not None and abs(rec["minimum_wh"] - minimum) <= 1e-6,
                "hit_zero": minimum <= 0.05,
                "hit_capacity": maximum >= CAPACITY_WH - 0.05,
                "above_capacity": maximum > CAPACITY_WH + 0.05,
                "below_zero": minimum < -0.05,
                "maxima_recorded": True,
                "clipping": (
                    "verified_absent"
                    if maximum < CAPACITY_WH - 0.05 and minimum > 0.05
                    else "observed_or_possible"
                ),
                "n_ticks": len(ticks),
                "status": rec.get("status"),
                "elapsed_s": rec.get("simulated_arrival_s"),
                "deadline_ok": rec.get("deadline_ok"),
            })
    payload = {
        "label": "reanalyzed",
        "n": len(rows),
        "n_screen": sum(1 for row in rows if row["wave"] == "screen"),
        "n_bracket": sum(1 for row in rows if row["wave"] == "bracket"),
        "hit_zero": sum(1 for row in rows if row["hit_zero"]),
        "hit_capacity": sum(1 for row in rows if row["hit_capacity"]),
        "start_mismatches": sum(1 for row in rows if not row["start_matches_charge"]),
        "stored_minimum_mismatches": sum(1 for row in rows if not row["stored_matches_reconciled"]),
        "max_observed_wh": max(row["maximum_wh"] for row in rows),
        "min_observed_wh": min(row["minimum_wh"] for row in rows),
        "clipping_verified_absent": sum(1 for row in rows if row["clipping"] == "verified_absent"),
        "rows": rows,
    }
    write_lf_json(OUT / "archived_trace_audit.json", payload)
    print("traces", payload["n"], "hit_cap", payload["hit_capacity"], "hit_zero", payload["hit_zero"])
    return payload


def crosscheck_k2():
    sealed = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    ctx = build_context()
    base, _ = _site_topology(ctx, 3, PLACEMENT_SEED)
    rows = []
    origins = sorted({case["origin"] for case in sealed["cases"]})
    for origin in origins:
        for condition in ("normal", "rush_hour"):
            topo = topology_with_origins(base, [origin])
            footprint = OnlineFootprint(topo)
            field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
            limits = dict(LIMITS_LONG)
            complete = OnlineIndex(footprint, field, [origin], 600, 5, limits, k=2, all_sites=True)
            bounded = OnlineIndex(footprint, field, [origin], 600, 5, limits, k=2, all_sites=False)
            complete_rec = origin_record(complete, footprint, field, origin, 600, 5, TICKS)
            source_b = bounded.sources[origin]
            labels = bounded.index.labels(source_b)
            bounded_ranks = []
            layers = 600 // 5
            for rank, lab in enumerate(labels, start=1):
                witness = bounded.index.witness(source_b, lab.site)
                bounded_ranks.append({
                    "rank": rank,
                    "site": lab.site,
                    "threshold_ticks": int(lab.need_wh),
                    "threshold_wh": int(lab.need_wh) / TICKS,
                    "edges": witness_edges(footprint, witness, layers),
                    "arrival_s": witness["arrival_s"] - field.issue,
                })
            sealed_ranks = [case for case in sealed["cases"] if case["origin"] == origin and case["condition"] == condition]
            comparisons = []
            for rank in (1, 2):
                sealed_case = next(case for case in sealed_ranks if case["rank"] == rank)
                complete_rank = complete_rec["ranks"][rank - 1] if len(complete_rec["ranks"]) >= rank else None
                bounded_rank = bounded_ranks[rank - 1] if len(bounded_ranks) >= rank else None
                comparisons.append({
                    "rank": rank,
                    "sealed_status": sealed_case["status"],
                    "complete_site": None if complete_rank is None else complete_rank["site"],
                    "bounded_site": None if bounded_rank is None else bounded_rank["site"],
                    "complete_ticks": None if complete_rank is None else complete_rank["threshold_ticks"],
                    "bounded_ticks": None if bounded_rank is None else bounded_rank["threshold_ticks"],
                    "site_match": (complete_rank is None and bounded_rank is None) or (
                        complete_rank is not None and bounded_rank is not None and complete_rank["site"] == bounded_rank["site"]
                    ),
                    "threshold_match": (complete_rank is None and bounded_rank is None) or (
                        complete_rank is not None and bounded_rank is not None
                        and complete_rank["threshold_ticks"] == bounded_rank["threshold_ticks"]
                    ),
                    "route_match": (complete_rank is None and bounded_rank is None) or (
                        complete_rank is not None and bounded_rank is not None and complete_rank["edges"] == bounded_rank["edges"]
                    ),
                    "sealed_site_match": sealed_case["status"] != "sealed" or (
                        complete_rank is not None and sealed_case["site"] == complete_rank["site"]
                    ),
                    "sealed_threshold_match": sealed_case["status"] != "sealed" or (
                        complete_rank is not None and sealed_case["threshold_ticks"] == complete_rank["threshold_ticks"]
                    ),
                    "sealed_route_match": sealed_case["status"] != "sealed" or (
                        complete_rank is not None and sealed_case["edges"] == complete_rank["edges"]
                    ),
                    "simulated_path": "complete_site_witness",
                })
            rows.append({
                "origin": origin,
                "condition": condition,
                "n_complete": len(complete_rec["ranks"]),
                "n_bounded": len(bounded_ranks),
                "comparisons": comparisons,
            })
            print(origin, condition, "complete", len(complete_rec["ranks"]), "bounded", len(bounded_ranks), flush=True)
    mismatches = [
        {"origin": row["origin"], "condition": row["condition"], **item}
        for row in rows for item in row["comparisons"]
        if not (item["site_match"] and item["threshold_match"] and item["route_match"]
                and item["sealed_site_match"] and item["sealed_threshold_match"] and item["sealed_route_match"])
    ]
    payload = {"label": "newly_measured", "n": len(rows), "mismatches": mismatches, "rows": rows}
    write_lf_json(OUT / "k2_crosscheck.json", payload)
    print("k2 mismatches", len(mismatches))
    return payload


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
    maximum = None
    start = None
    clipped = None
    if status == "valid" and outcome.get("ticks"):
        caps = [tick[6] for tick in outcome["ticks"]]
        start = caps[0]
        maximum = max(caps)
        clipped = bool(maximum >= CAPACITY_WH - 0.05 or min([minimum if minimum is not None else 0, *caps]) <= 0.05)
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
        "maximum_wh": maximum,
        "start_tick_wh": start,
        "reserve_ok": None if minimum is None else minimum >= RESERVE_WH,
        "deadline_ok": None if elapsed is None else elapsed <= outcome.get("horizon_s"),
        "observed_feasible": observed,
        "prefix_matched": outcome.get("prefix_matched"),
        "clipped_or_empty": clipped,
        "reason": outcome.get("reason") or physical.get("reason"),
        "route_length_m": physical.get("route_length_m"),
        "wait_s": physical.get("wait_s"),
    }


def _control_identity(root: Path):
    rows = {}
    for condition in ("normal", "rush_hour"):
        manifest = _read_json(root / "control" / f"rf-{condition}-R" / "manifest.json")
        physical = manifest["physical"]
        rows[condition] = {
            "state_hash_900": physical["state_hashes"]["900"],
            "prefix_hash_900": physical["prefix_hashes"]["900"],
            "seed": manifest["spec"]["seed"],
            "demand_sha256": manifest["spec"]["demand_sha256"],
            "network_sha256": manifest["spec"]["network_sha256"],
            "version": physical.get("version"),
        }
    return rows


def run_direct_sumo():
    sealed = _read_json(FOLLOW_CFG / "sumo_cases_sealed.json")
    pairs = _read_json(OUT / "pairs_derived.json")["pairs"]
    screens = {row["case"]: row for row in _read_json(FOLLOW / "sumo_new_screen.json")["rows"]}
    cases = {case["id"]: case for case in sealed["cases"]}
    RAW.mkdir(parents=True, exist_ok=True)
    replay = _replay_config()
    monitored = sorted({edge for case in sealed["cases"] if case.get("edges") for edge in case["edges"]})
    jobs = _sumo_jobs(RAW, NEW_SEEDS, monitored)
    topology = read(archive_root() / "network.json")
    controls = run_controls(RAW, replay, topology, jobs, 2)
    archived = _control_identity(FOLLOW_RAW)
    current = _control_identity(RAW)
    control_match = archived == current
    write_lf_json(OUT / "sumo_control_identity.json", {
        "archived": archived,
        "current": current,
        "match": control_match,
        "vehicle_capacity_wh": replay["vehicle"]["capacity_wh"],
        "binary_version": replay["binary_version"],
        "sumo_observed": "1.28.0",
    })
    reuse = []
    plans = []
    for pair in pairs:
        first = cases[pair["rank1_case"]]
        second = cases[pair["rank2_case"]]
        charge = second["threshold_wh"] + 50.0
        screen = screens[second["id"]]
        reusable = (
            control_match
            and second["status"] == "sealed"
            and abs(second["screen_charge_wh"] - charge) < 1e-12
            and abs(screen["charge_wh"] - charge) < 1e-12
            and screen.get("status") == "valid"
            and screen.get("prefix_matched") is True
            and screen.get("origin") == second["origin"]
            and screen.get("condition") == second["condition"]
            and second.get("edges") is not None
            and second.get("seed", NEW_SEEDS[second["condition"]]) == NEW_SEEDS[second["condition"]]
            and replay["vehicle"]["capacity_wh"] == CAPACITY_WH
        )
        reuse.append({
            "case": second["id"],
            "reusable": reusable,
            "control_match": control_match,
            "screen_charge_wh": screen.get("charge_wh"),
            "required_charge_wh": charge,
            "status": screen.get("status"),
            "prefix_matched": screen.get("prefix_matched"),
            "route_edges": len(second.get("edges") or []),
            "seed": NEW_SEEDS[second["condition"]],
        })
        plans.append(followup_plan(first, f"{first['id']}-common50", charge) | {
            "charge_wh": charge, "common_charge_wh": charge, "pair_rank2": second["id"],
        })
        if not reusable:
            plans.append(followup_plan(second, f"{second['id']}-common50", charge) | {
                "charge_wh": charge, "common_charge_wh": charge,
            })
    write_lf_json(OUT / "sumo_rank2_reuse.json", {
        "n": len(reuse),
        "reusable": sum(1 for row in reuse if row["reusable"]),
        "control_match": control_match,
        "n_plans": len(plans),
        "rows": reuse,
    })
    raw = RAW / "direct50"
    raw.mkdir(parents=True, exist_ok=True)
    outcomes = run_probes(raw, replay, plans, jobs, controls, {"followup_s": FOLLOW_UP, "worker_count": 2})
    rows = [_outcome_row(row) | {"wave": "direct50"} for row in outcomes]
    write_lf_json(OUT / "sumo_direct50.json", {"n": len(rows), "rows": rows})
    print("direct50", len(rows), "reused_rank2", sum(1 for row in reuse if row["reusable"]), "control_match", control_match)
    return rows


def analyze_direct():
    derived = _read_json(OUT / "pairs_derived.json")
    screens = {row["case"]: row for row in _read_json(FOLLOW / "sumo_new_screen.json")["rows"]}
    direct_rows = {row["case"]: row for row in _read_json(OUT / "sumo_direct50.json")["rows"]}
    reuse = {row["case"]: row for row in _read_json(OUT / "sumo_rank2_reuse.json")["rows"]}
    comparisons = []
    counts = {condition: defaultdict(int) for condition in ("normal", "rush_hour", "all")}
    disagreements = []
    for pair in derived["pairs"]:
        charge = pair["rank2_threshold_wh"] + 50.0
        first = direct_rows[pair["rank1_case"]]
        if reuse[pair["rank2_case"]]["reusable"]:
            second_src = screens[pair["rank2_case"]]
            second = {
                "status": second_src["status"],
                "observed_feasible": second_src["observed_feasible"],
                "minimum_wh": second_src["minimum_wh"],
                "simulated_arrival_s": second_src["simulated_arrival_s"],
                "charge_wh": second_src["charge_wh"],
                "prefix_matched": second_src["prefix_matched"],
                "source": "reused_rank2_screen",
            }
        else:
            second_src = direct_rows[pair["rank2_case"]]
            second = dict(second_src) | {"source": "new_rank2_probe"}
        derived_item = next(item for item in pair["margins"] if item["margin_wh"] == 50)
        direct_class = None
        if first.get("status") == "valid" and second.get("status") == "valid":
            direct_class = _classify_pair(bool(first["observed_feasible"]), bool(second["observed_feasible"]))
        rec = {
            "origin": pair["origin"],
            "condition": pair["condition"],
            "departure_charge_wh": charge,
            "derived_class": derived_item["derived_class"],
            "direct_class": direct_class,
            "agree": direct_class == derived_item["derived_class"],
            "rank1_status": first.get("status"),
            "rank2_status": second.get("status"),
            "rank1_observed_feasible": first.get("observed_feasible"),
            "rank2_observed_feasible": second.get("observed_feasible"),
            "rank1_minimum_wh": first.get("minimum_wh"),
            "rank2_minimum_wh": second.get("minimum_wh"),
            "rank1_arrival_s": first.get("simulated_arrival_s"),
            "rank2_arrival_s": second.get("simulated_arrival_s"),
            "rank1_charge_wh": first.get("charge_wh"),
            "rank2_charge_wh": second.get("charge_wh"),
            "rank1_required_wh": pair["rank1_required_wh"],
            "rank2_required_wh": pair["rank2_required_wh"],
            "rank2_source": second.get("source"),
            "rank1_prefix": first.get("prefix_matched"),
            "rank2_prefix": second.get("prefix_matched"),
        }
        comparisons.append(rec)
        if direct_class:
            counts[pair["condition"]][direct_class] += 1
            counts["all"][direct_class] += 1
        if not rec["agree"]:
            disagreements.append(rec)
    payload = {
        "label": "newly_measured",
        "n_pairs": len(comparisons),
        "direct_counts": {key: dict(val) | {"n": sum(val.values())} for key, val in counts.items()},
        "disagreements": disagreements,
        "n_disagree": len(disagreements),
        "rows": comparisons,
    }
    write_lf_json(OUT / "pairs_direct50.json", payload)
    _write_csv(OUT / "tables" / "pairs_direct50.csv", comparisons, list(comparisons[0]))
    print("direct agree", len(comparisons) - len(disagreements), "/", len(comparisons))
    return payload


def run_timing_job(job):
    method = job["method"]
    trace = job["trace"]
    queried = list(job["queried_origins"])
    materialized = list(job["materialized_origins"])
    step = int(job["step_s"])
    sites = int(job["sites"])
    ctx = build_context()
    base, placement = _site_topology(ctx, sites, PLACEMENT_SEED)
    n_sites = len(base["stations"])
    if n_sites != sites:
        return {"status": "site_count_mismatch", "job_id": job["job_id"], "n_sites": n_sites, "expected": sites}
    topo = topology_with_origins(base, materialized)
    footprint = OnlineFootprint(topo)
    field0, fields = fields_for_trace(trace, topo, ctx)
    limits = _limits_for_step(step)
    limits["worker_s"] = WORKER_TIMEOUT_S
    enclosing0 = perf_counter_ns()
    cold0 = enclosing0
    try:
        if method in {"index-topk", "index-rebuild"}:
            holder = OnlineIndex(footprint, field0, materialized, 300, step, limits, k=K)
            graph_of = lambda: holder.index.graph
            sources = holder.sources
            selective = demand = None
        else:
            holder = OnlineGraphMaintainer(footprint, field0, materialized, 300, step, limits, traffic="historical")
            graph_of = lambda: holder.graph
            sources = holder.sources
            selective = SelectiveDemandCache(holder.graph, K) if method == "selective-demand" else None
            demand = DemandDrivenBackward(holder.graph, K) if method == "demand-maintained" else None
    except IndexLimit as err:
        return {"status": "resource_limit", "job_id": job["job_id"], "method": method,
                "states": err.states, "arcs": err.arcs, "step_s": step, "sites": sites}
    init_ms = (perf_counter_ns() - cold0) / 1e6
    query_sources = {origin: sources[origin] for origin in queried}

    def query_live():
        nonlocal demand
        graph = graph_of()
        if method in {"index-topk", "index-rebuild"}:
            labels = {origin: holder.index.labels(source) for origin, source in query_sources.items()}
            return (
                {origin: _pad([lab.need_wh for lab in labs]) for origin, labs in labels.items()},
                {origin: _pad([lab.site for lab in labs]) for origin, labs in labels.items()},
            )
        if method == "selective-demand":
            selective.sync_from_graph()
            labels = {origin: selective.labels(source) for origin, source in query_sources.items()}
            return (
                {origin: _pad([lab.need_wh for lab in labs]) for origin, labs in labels.items()},
                {origin: _pad([lab.site for lab in labs]) for origin, labs in labels.items()},
            )
        if demand is None:
            demand = DemandDrivenBackward(graph, K)
        labels = {origin: demand.labels(source) for origin, source in query_sources.items()}
        return (
            {origin: _pad([lab.need_wh for lab in labs]) for origin, labs in labels.items()},
            {origin: _pad([lab.site for lab in labs]) for origin, labs in labels.items()},
        )

    query0 = perf_counter_ns()
    last, last_sites = query_live()
    initial_query_ms = (perf_counter_ns() - query0) / 1e6
    cold_ms = (perf_counter_ns() - cold0) / 1e6
    update_ms = query_ms = 0.0
    digests = [digest_thresholds(last)]
    phase_thresholds = [last]
    revisions = []
    graph = graph_of()
    cold_states, cold_arcs = len(graph.states), len(graph.arcs)
    finite_first_cold = sum(1 for origin in queried if last[origin][0] is not None)
    finite_second_cold = sum(1 for origin in queried if last[origin][1] is not None)
    previous_spec = None
    events = list(trace.get("events") or [])
    for i, field in enumerate(fields):
        t_upd = perf_counter_ns()
        if method == "index-topk":
            st = holder.update(field, traffic="historical", rebuild=False)
        elif method == "index-rebuild":
            st = holder.update(field, traffic="historical", rebuild=True)
        else:
            st = holder.update(field, traffic="historical")
            dirty = set(st.get("dirty") or [])
            effective = bool(dirty) or bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
            if method == "selective-demand":
                selective.observe_apply(dirty, None)
            if method == "demand-maintained" and effective:
                demand = DemandDrivenBackward(holder.graph, K)
        upd = (perf_counter_ns() - t_upd) / 1e6
        update_ms += upd
        t_q = perf_counter_ns()
        changed = bool(st.get("changed_arcs") or 0) or bool(st.get("changed_terminals") or 0) or bool(st.get("added_states") or 0)
        if method == "demand-maintained" and not changed:
            out, sites_out = last, last_sites
        else:
            out, sites_out = query_live()
        qms = (perf_counter_ns() - t_q) / 1e6
        query_ms += qms
        digest = digest_thresholds(out)
        graph = graph_of()
        spec = events[i] if i < len(events) else None
        revisions.append({
            "revision": i + 1,
            "event_class": _event_class(spec, previous_spec),
            "update_ms": round(upd, 3),
            "query_ms": round(qms, 3),
            "changed_arcs": int(st.get("changed_arcs") or 0),
            "changed_terminals": int(st.get("changed_terminals") or 0),
            "added_states": int(st.get("added_states") or 0),
            "states": int(st.get("states") or len(graph.states)),
            "arcs": int(st.get("arcs") or len(graph.arcs)),
            "recomputed": None if method not in {"index-topk", "index-rebuild"} else int(st.get("recomputed") or 0),
            "graph_noop": not changed,
            "answer_changed": digest != digests[-1],
            "digest": digest,
        })
        previous_spec = spec
        last, last_sites = out, sites_out
        digests.append(digest)
        phase_thresholds.append(out)
    life = cold_ms + update_ms + query_ms
    peak = _memory()
    recomputed = [row["recomputed"] for row in revisions if row["recomputed"] is not None]
    denom = sum(row["states"] for row in revisions)
    return {
        "status": "ok",
        "job_id": job["job_id"],
        "panel": job["panel"],
        "method": method,
        "block_id": trace["block_id"],
        "timing_repeat": job["timing_repeat"],
        "step_s": step,
        "sites": sites,
        "n_sites_built": n_sites,
        "n_queried": len(queried),
        "n_materialized": len(materialized),
        "init_ms": round(init_ms, 3),
        "initial_query_ms": round(initial_query_ms, 3),
        "cold_ms": round(cold_ms, 3),
        "update_ms": round(update_ms, 3),
        "query_ms": round(query_ms, 3),
        "lifecycle_ms": round(life, 3),
        "enclosing_ms": round((perf_counter_ns() - enclosing0) / 1e6, 3),
        "peak_rss_bytes": peak,
        "peak_rss_mib": round(peak / (1024 * 1024), 3),
        "cold_states": cold_states,
        "cold_arcs": cold_arcs,
        "final_states": len(graph_of().states),
        "final_arcs": len(graph_of().arcs),
        "finite_first_cold": finite_first_cold,
        "finite_second_cold": finite_second_cold,
        "finite_first_final": sum(1 for origin in queried if last[origin][0] is not None),
        "finite_second_final": sum(1 for origin in queried if last[origin][1] is not None),
        "graph_noops": sum(1 for row in revisions if row["graph_noop"]),
        "effective_revisions": sum(1 for row in revisions if not row["graph_noop"]),
        "recomputed_total": None if not recomputed else sum(recomputed),
        "recomputed_denominator": denom,
        "recomputed_fraction": None if not recomputed or not denom else sum(recomputed) / denom,
        "phase_digests": digests,
        "phase_thresholds": phase_thresholds,
        "thresholds_final": last,
        "sites_final": last_sites,
        "revisions": revisions,
        "step_s_verified": step,
        "placement_seed": PLACEMENT_SEED,
        "timer": "perf_counter_ns",
        "timing_contract": TIMING_CONTRACT,
        "limits": limits,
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
            [sys.executable, "-m", "dart_ev.flagship.review2", "--worker"],
            input=json.dumps(job).encode("utf-8"),
            capture_output=True, timeout=WORKER_TIMEOUT_S, cwd=str(ROOT), env=env,
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "job_id": job["job_id"], "method": job["method"]}
    if proc.returncode != 0:
        return {"status": "worker_failed", "job_id": job["job_id"], "method": job["method"],
                "stderr": proc.stderr.decode("utf-8", errors="replace")[-2000:]}
    return json.loads(proc.stdout.decode("utf-8"))


def _timing_jobs(sites, panel, blocks=None, repeats=REPEATS):
    _, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    jobs = []
    for block in (blocks or COMPLEMENT_BLOCKS):
        trace = traces[block]
        materialized = trace["origins_ordered"][:MATERIALIZED]
        for step in STEPS:
            for volume in QUERIES:
                for repeat in range(repeats):
                    order = list(METHODS)
                    random.Random(trace["seed"] + 17 * step + 41 * volume + repeat + 1000 * sites).shuffle(order)
                    for method in order:
                        jobs.append({
                            "job_id": f"{panel}__{block}__s{step}__q{volume}__{method}__r{repeat}",
                            "panel": panel,
                            "method": method,
                            "trace": trace,
                            "queried_origins": materialized[:volume],
                            "materialized_origins": materialized,
                            "timing_repeat": repeat,
                            "step_s": step,
                            "sites": sites,
                        })
    return jobs


def run_timing(panel="timing3", sites=3, blocks=None, repeats=REPEATS):
    out = OUT / panel
    out.mkdir(parents=True, exist_ok=True)
    jobs = _timing_jobs(sites, panel, blocks=blocks, repeats=repeats)
    rows = []
    for i, job in enumerate(jobs, 1):
        path = out / "jobs" / f"{job['job_id']}.json"
        if path.exists():
            row = _read_json(path)
        else:
            print(f"[{i}/{len(jobs)}] {job['job_id']}", flush=True)
            row = _spawn_timing(job)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(row), encoding="utf-8")
        rows.append(row)
        if row.get("status") != "ok":
            print(" FAIL", row.get("status"), row.get("states"), flush=True)
    _write_jsonl(out / "rows.jsonl", rows)
    write_lf_json(out / "summary.json", {
        "n_jobs": len(jobs),
        "ok": sum(1 for row in rows if row.get("status") == "ok"),
        "resource_limit": sum(1 for row in rows if row.get("status") == "resource_limit"),
        "timeout": sum(1 for row in rows if row.get("status") == "timeout"),
        "failed": sum(1 for row in rows if row.get("status") not in {"ok", "resource_limit", "timeout"}),
        "machine": _machine(),
        "timing_contract": TIMING_CONTRACT,
        "sites": sites,
    })
    print(panel, "ok", sum(1 for row in rows if row.get("status") == "ok"), "/", len(jobs))
    return rows


def analyze_timing(panel="timing3"):
    rows = [row for row in _read_jsonl(OUT / panel / "rows.jsonl") if row.get("status") == "ok"]
    methods = METHODS
    summary = []
    block_rows = []
    mismatches = []
    subset_mismatches = []
    groups = defaultdict(list)
    for row in rows:
        groups[(row["block_id"], row["step_s"], row["n_queried"], row["timing_repeat"])].append(row)
    for key, group in groups.items():
        ref = group[0]["phase_digests"]
        for row in group[1:]:
            if row["phase_digests"] != ref:
                mismatches.append({"cell": list(key), "method": row["method"]})
    by_q = {(row["block_id"], row["step_s"], row["method"], row["timing_repeat"], row["n_queried"]): row for row in rows}
    for row in rows:
        if row["n_queried"] != 4:
            continue
        other = by_q.get((row["block_id"], row["step_s"], row["method"], row["timing_repeat"], 8))
        if other is None:
            continue
        phases4 = row.get("phase_thresholds") or [row["thresholds_final"]]
        phases8 = other.get("phase_thresholds") or [other["thresholds_final"]]
        if len(phases4) != len(phases8):
            subset_mismatches.append({
                "block": row["block_id"], "step_s": row["step_s"], "method": row["method"],
                "repeat": row["timing_repeat"], "kind": "phase_count",
            })
            continue
        for phase, (left, right) in enumerate(zip(phases4, phases8)):
            subset = {origin: right[origin] for origin in left}
            if subset != left:
                subset_mismatches.append({
                    "block": row["block_id"], "step_s": row["step_s"], "method": row["method"],
                    "repeat": row["timing_repeat"], "phase": phase,
                })
                break
    for step in STEPS:
        for volume in QUERIES:
            for rival in ("index-rebuild", "demand-maintained", "selective-demand"):
                values = []
                wins = 0
                blocks_used = []
                for block in COMPLEMENT_BLOCKS:
                    med = {}
                    for method in methods:
                        vals = [row["lifecycle_ms"] / 1000.0 for row in rows
                                if row["block_id"] == block and row["step_s"] == step
                                and row["n_queried"] == volume and row["method"] == method]
                        med[method] = None if not vals else statistics.median(vals)
                    if med.get("index-topk") and med.get(rival):
                        ratio = med[rival] / med["index-topk"]
                        values.append(ratio)
                        wins += int(med["index-topk"] < med[rival])
                        blocks_used.append(block)
                        block_rows.append({
                            "step_s": step, "n_queried": volume, "rival": rival, "block": block,
                            "repair_s": med["index-topk"], "rival_s": med[rival], "ratio": ratio,
                            "repair_faster": med["index-topk"] < med[rival],
                        })
                summary.append({
                    "step_s": step,
                    "n_queried": volume,
                    "rival": rival,
                    "n_blocks": len(values),
                    "median_ratio": None if not values else statistics.median(values),
                    "min_ratio": None if not values else min(values),
                    "max_ratio": None if not values else max(values),
                    "repair_wins": wins,
                    "blocks": blocks_used,
                })
    payload = {
        "label": "newly_measured",
        "panel": panel,
        "n_ok": len(rows),
        "cross_method_mismatches": mismatches,
        "prefix_subset_final_mismatches": subset_mismatches,
        "summary": summary,
    }
    write_lf_json(OUT / panel / "analysis.json", payload)
    if block_rows:
        _write_csv(OUT / "tables" / f"{panel}_ratios.csv", block_rows, list(block_rows[0]))
    print(panel, "mismatches", len(mismatches), "subset", len(subset_mismatches))
    return payload


def verify_timing(panel="timing3", sites=None):
    """Untimed certificate checks. Historical deposits are not rewritten here."""
    if sites is None:
        sites = 25 if panel == "timing25" else 3
    _, design = _load_frozen()
    traces = {trace["block_id"]: trace for trace in design["traces"]}
    ctx = build_context()
    checks = []
    for step in STEPS:
        trace = traces["rx-b00"]
        materialized = trace["origins_ordered"][:MATERIALIZED]
        base, _ = _site_topology(ctx, sites, PLACEMENT_SEED)
        if len(base["stations"]) != sites:
            raise SystemExit(f"inventory size {len(base['stations'])} != {sites}")
        topo = topology_with_origins(base, materialized)
        footprint = OnlineFootprint(topo)
        field0, fields = fields_for_trace(trace, topo, ctx)
        limits = _limits_for_step(step)
        for volume in QUERIES:
            queried = materialized[:volume]
            for phase in (0, 10, 20, 30):
                live = OnlineIndex(footprint, field0, materialized, 300, step, limits, k=K)
                for field in fields[:phase]:
                    live.update(field, traffic="historical", rebuild=False)
                cache = ProbeCache(live.index.graph)
                opt = OptimizedForward(live.index.graph)
                errors = []
                for origin in queried:
                    source = live.sources[origin]
                    labels = live.index.labels(source)
                    ranks = _pad([lab.need_wh for lab in labels])
                    site_ids = _pad([lab.site for lab in labels])
                    cert = certify_ranks(live.index.graph, source, ranks, site_ids, K, cache)
                    if cert:
                        errors.append({"origin": origin, "certificate": cert})
                    if opt.ranks(source, K) != ranks:
                        errors.append({"origin": origin, "optimized": opt.ranks(source, K), "index": ranks})
                checks.append({
                    "block": "rx-b00", "sites": sites, "step_s": step, "n_queried": volume,
                    "phase": phase, "errors": errors,
                })
                print(panel, sites, "rx-b00", step, volume, phase, "errors", len(errors), flush=True)
    ok = all(not check["errors"] for check in checks)
    payload = {"status": "ok" if ok else "mismatch", "n": len(checks), "sites": sites, "checks": checks}
    write_lf_json(OUT / panel / "correctness.json", payload)
    return payload


def _route_lookups(field, edges, arrival_pos_m, step):
    clock = field.issue
    rows = []
    bins = []
    for i, edge in enumerate(edges):
        child = edges[i + 1] if i + 1 < len(edges) else None
        terminal = arrival_pos_m if child is None else None
        first = i == 0
        insertion = field.motion["insertion_s"].get(field.condition, 0.) if first else 0.
        lookup = clock + insertion
        period = field.config["bin_s"]
        entry_bin = int(lookup // period)
        active = bool(field.event and edge in field.event["edges"] and field.event["on"] <= lookup < field.event["off"])
        road, internal, wait, samples, tier = field.movement(
            edge, child, clock, "historical", "motion", terminal, first
        )
        duration = road + internal + wait
        rounded = snap(duration, step)
        rows.append({
            "i": i,
            "edge": edge,
            "child": child,
            "clock_s": clock,
            "lookup_s": lookup,
            "bin": entry_bin,
            "event_active": active,
            "tier": tier,
            "duration_s": duration,
            "rounded_s": rounded,
            "energy_ticks": list(samples),
            "first": first,
            "last": child is None,
        })
        bins.append(entry_bin)
        clock += rounded
    last = rows[-1] if rows else None
    classified = classify_lookup_bins(
        bins,
        None if last is None else last["lookup_s"],
        clock,
        field.config["bin_s"],
    )
    lookup_multi = classified["lookup_multi_bin"]
    cost_change = None
    example = None
    if lookup_multi:
        for prev, cur in zip(rows, rows[1:]):
            if prev["bin"] == cur["bin"]:
                continue
            if cur["first"]:
                continue
            road2, internal2, wait2, samples2, tier2 = field.movement(
                cur["edge"], cur["child"], prev["clock_s"], "historical", "motion",
                arrival_pos_m if cur["last"] else None, False,
            )
            previous_duration = road2 + internal2 + wait2
            changed = (
                abs(previous_duration - cur["duration_s"]) > 1e-9
                or list(samples2) != cur["energy_ticks"]
                or tier2 != cur["tier"]
            )
            if cost_change is None:
                cost_change = False
            if changed:
                cost_change = True
                example = {
                    "edge": cur["edge"],
                    "child": cur["child"],
                    "observed_bin": cur["bin"],
                    "previous_clock_bin": prev["bin"],
                    "observed_lookup_s": cur["lookup_s"],
                    "previous_clock_s": prev["clock_s"],
                    "duration_observed_s": cur["duration_s"],
                    "duration_previous_clock_s": previous_duration,
                    "tier_observed": cur["tier"],
                    "tier_previous_clock": tier2,
                    "energy_changed": list(samples2) != cur["energy_ticks"],
                }
                break
    return {
        "n_movements": len(rows),
        "bins": classified["bins"],
        "n_bins": classified["n_bins"],
        "lookup_multi_bin": lookup_multi,
        "final_lookup_starts_new_bin": classified["final_lookup_starts_new_bin"],
        "last_movement_crossing_without_lookup": classified["last_movement_crossing_without_lookup"],
        "counted_multi_bin": classified["counted_multi_bin"],
        "bin_switch_changes_cost": cost_change,
        "example": example,
        "elapsed_s": clock - field.issue,
        "movements": rows,
    }


def audit_forecast():
    ctx = build_context()
    base, _ = _site_topology(ctx, 3, PLACEMENT_SEED)
    grid_rows = [row for row in _read_jsonl(FOLLOW / "grids" / "rows.jsonl") if row.get("step_s") == 5 and row.get("status") == "ok"]
    long_rows = [row for row in _read_jsonl(FOLLOW / "grids" / "new_origins_600s.jsonl") if row.get("status") == "ok"]
    audits = []

    def add_panel(panel, records, horizon):
        for record in records:
            origin, condition = record["origin"], record["condition"]
            topo = topology_with_origins(base, [origin])
            field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], condition, ISSUE)
            for rank in record.get("ranks") or []:
                detail = _route_lookups(field, rank["edges"], rank["arrival_pos_m"], 5)
                audits.append({
                    "panel": panel,
                    "horizon_s": horizon,
                    "origin": origin,
                    "condition": condition,
                    "rank": rank["rank"],
                    "site": rank["site"],
                    "n_movements": detail["n_movements"],
                    "n_bins": detail["n_bins"],
                    "bins": detail["bins"],
                    "lookup_multi_bin": detail["lookup_multi_bin"],
                    "final_lookup_starts_new_bin": detail["final_lookup_starts_new_bin"],
                    "last_movement_crossing_without_lookup": detail["last_movement_crossing_without_lookup"],
                    "counted_multi_bin": detail["counted_multi_bin"],
                    "bin_switch_changes_cost": detail["bin_switch_changes_cost"],
                    "example": detail["example"],
                    "elapsed_s": detail["elapsed_s"],
                })

    add_panel("primary_300s", [row for row in grid_rows if row.get("panel") == "primary"], 300)
    add_panel("new_300s", [row for row in grid_rows if row.get("panel") == "new_stratified"], 300)
    add_panel("new_600s", long_rows, 600)

    counts = []
    for panel in ("primary_300s", "new_300s", "new_600s"):
        for condition in ("normal", "rush_hour"):
            for rank in (1, 2):
                subset = [row for row in audits if row["panel"] == panel and row["condition"] == condition and row["rank"] == rank]
                counts.append({
                    "panel": panel,
                    "condition": condition,
                    "rank": rank,
                    "n": len(subset),
                    "multi_bin": sum(1 for row in subset if row["counted_multi_bin"]),
                    "final_lookup_starts_new_bin": sum(1 for row in subset if row["final_lookup_starts_new_bin"]),
                    "last_crossing_without_lookup": sum(1 for row in subset if row["last_movement_crossing_without_lookup"]),
                    "cost_changing_switch": sum(1 for row in subset if row["bin_switch_changes_cost"]),
                })
    examples = [row for row in audits if row["example"]]
    local_effect = None
    revision_effect = None
    sample = next((row for row in audits if row["horizon_s"] == 600 and row["n_movements"] >= 3), None)
    if sample is not None:
        rec = next(row for row in long_rows if row["origin"] == sample["origin"] and row["condition"] == sample["condition"])
        rank = next(item for item in rec["ranks"] if item["rank"] == sample["rank"])
        topo = topology_with_origins(base, [sample["origin"]])
        field = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], sample["condition"], ISSUE)
        detail = _route_lookups(field, rank["edges"], rank["arrival_pos_m"], 5)
        move = detail["movements"][1]
        event = {"edges": [move["edge"]], "on": ISSUE, "off": ISSUE + int(ctx["config"]["bin_s"]), "speed": 5.0}
        disrupted = make_field(topo, ctx["fit"], ctx["config"], ctx["vehicle"], sample["condition"], ISSUE, (), event)
        road0, internal0, wait0, samples0, tier0 = field.movement(
            move["edge"], move["child"], move["clock_s"], "historical", "motion", None, False
        )
        road1, internal1, wait1, samples1, tier1 = disrupted.movement(
            move["edge"], move["child"], move["clock_s"], "historical", "motion", None, False
        )
        local_effect = {
            "label": "separately_labeled_within_bin_local_event",
            "origin": sample["origin"],
            "condition": sample["condition"],
            "rank": sample["rank"],
            "edge": move["edge"],
            "clock_s": move["clock_s"],
            "bin": move["bin"],
            "event_bin": int((ISSUE + 1) // ctx["config"]["bin_s"]),
            "same_bin": move["bin"] == int(move["lookup_s"] // ctx["config"]["bin_s"]),
            "duration_plain_s": road0 + internal0 + wait0,
            "duration_event_s": road1 + internal1 + wait1,
            "tier_plain": tier0,
            "tier_event": tier1,
            "changed": abs((road1 + internal1 + wait1) - (road0 + internal0 + wait0)) > 1e-9 or list(samples1) != list(samples0),
        }
        rush_found = None
        for rec in long_rows:
            origin = rec["origin"]
            topo_r = topology_with_origins(base, [origin])
            field_n = make_field(topo_r, ctx["fit"], ctx["config"], ctx["vehicle"], "normal", ISSUE)
            field_r = make_field(topo_r, ctx["fit"], ctx["config"], ctx["vehicle"], "rush_hour", ISSUE)
            for rank in rec.get("ranks") or []:
                detail_r = _route_lookups(field_n, rank["edges"], rank["arrival_pos_m"], 5)
                for move_r in detail_r["movements"][1:]:
                    ncost = field_n.movement(
                        move_r["edge"], move_r["child"], move_r["clock_s"], "historical", "motion",
                        rank["arrival_pos_m"] if move_r["last"] else None, False,
                    )
                    rcost = field_r.movement(
                        move_r["edge"], move_r["child"], move_r["clock_s"], "historical", "motion",
                        rank["arrival_pos_m"] if move_r["last"] else None, False,
                    )
                    dn = ncost[0] + ncost[1] + ncost[2]
                    dr = rcost[0] + rcost[1] + rcost[2]
                    if abs(dn - dr) > 1e-9 or list(ncost[3]) != list(rcost[3]) or ncost[4] != rcost[4]:
                        rush_found = {
                            "label": "same_movement_between_normal_and_rush_revisions",
                            "origin": origin,
                            "rank": rank["rank"],
                            "edge": move_r["edge"],
                            "child": move_r["child"],
                            "clock_s": move_r["clock_s"],
                            "bin": move_r["bin"],
                            "duration_normal_s": dn,
                            "duration_rush_s": dr,
                            "tier_normal": ncost[4],
                            "tier_rush": rcost[4],
                            "energy_changed": list(ncost[3]) != list(rcost[3]),
                            "changed": True,
                        }
                        break
                if rush_found:
                    break
            if rush_found:
                break
        revision_effect = rush_found or {
            "label": "same_movement_between_normal_and_rush_revisions",
            "changed": False,
            "note": "No observed 600 s witness movement changed cost between the normal and rush-hour forecasts.",
        }
    payload = {
        "label": "newly_measured",
        "bin_s": ctx["config"]["bin_s"],
        "n_routes": len(audits),
        "counts": counts,
        "n_examples": len(examples),
        "example": None if not examples else examples[0],
        "within_bin_local_event": local_effect,
        "between_revision": revision_effect,
        "rows": audits,
    }
    write_lf_json(OUT / "forecast_audit.json", payload)
    _write_csv(OUT / "tables" / "forecast_counts.csv", counts, list(counts[0]))
    print("forecast routes", len(audits), "examples", len(examples))
    return payload


def analyze_rank_losses():
    rows = [row for row in _read_jsonl(FOLLOW / "grids" / "rows.jsonl") if row.get("status") == "ok"]
    padding = _read_json(FOLLOW / "grids" / "lost_rank_padding.json")
    index = {(row["panel"], row["origin"], row["condition"], row["step_s"]): row for row in rows}
    losses = []
    summary = []
    for rank in (1, 2):
        for panel in ("primary", "new_stratified"):
            finite = lost = 0
            origins = sorted({row["origin"] for row in rows if row["panel"] == panel})
            for origin in origins:
                for condition in ("normal", "rush_hour"):
                    fine = index[(panel, origin, condition, 1)]
                    coarse = index[(panel, origin, condition, 5)]
                    if len(fine.get("ranks") or []) >= rank:
                        finite += 1
                        if len(coarse.get("ranks") or []) < rank:
                            lost += 1
                            witness = fine["ranks"][rank - 1]
                            pad = next((
                                item for item in padding["rows"]
                                if item["panel"] == panel and item["origin"] == origin
                                and item["condition"] == condition and item["rank"] == rank
                            ), None)
                            slack = 300 - witness["arrival_s"]
                            losses.append({
                                "panel": panel, "origin": origin, "condition": condition, "rank": rank,
                                "fine_arrival_s": witness["arrival_s"],
                                "deadline_slack_s": slack,
                                "movements": max(0, len(witness["edges"]) - 1),
                                "coarse_elapsed_s": None if pad is None else pad["coarse_elapsed_s"],
                                "coarse_padding_s": None if pad is None else pad["coarse_padding_s"],
                                "exceeds_300s_after_padding": None if pad is None else pad["exceeds_300s_after_padding"],
                            })
            summary.append({"panel": panel, "rank": rank, "finite_1s": finite, "lost_to_5s": lost})
    payload = {
        "label": "reanalyzed",
        "summary": summary,
        "combined_first": {
            "finite_1s": sum(row["finite_1s"] for row in summary if row["rank"] == 1),
            "lost": sum(row["lost_to_5s"] for row in summary if row["rank"] == 1),
        },
        "combined_second": {
            "finite_1s": sum(row["finite_1s"] for row in summary if row["rank"] == 2),
            "lost": sum(row["lost_to_5s"] for row in summary if row["rank"] == 2),
        },
        "losses": losses,
        "all_padding_exceed_300": all(row["exceeds_300s_after_padding"] for row in losses),
    }
    write_lf_json(OUT / "rank_losses.json", payload)
    print("rank losses", payload["combined_first"], payload["combined_second"])
    return payload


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
        "pairs": analyze_pairs,
        "traces": inspect_archived_traces,
        "k2": crosscheck_k2,
        "sumo": run_direct_sumo,
        "direct": analyze_direct,
        "timing-pilot": lambda: run_timing("timing3_pilot", 3, blocks=("rx-b00",), repeats=1),
        "timing": lambda: run_timing("timing3", 3),
        "timing25": lambda: run_timing("timing25", 25),
        "analyze-timing": lambda: analyze_timing("timing3"),
        "analyze-timing25": lambda: analyze_timing("timing25"),
        "verify-timing": lambda: verify_timing("timing3"),
        "forecast": audit_forecast,
        "losses": analyze_rank_losses,
    }
    if args.command not in commands:
        raise SystemExit("freeze|pairs|traces|k2|sumo|direct|timing-pilot|timing|timing25|analyze-timing|verify-timing|forecast|losses")
    commands[args.command]()


if __name__ == "__main__":
    main()
