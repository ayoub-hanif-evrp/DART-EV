"""Post-revision scientific analysis of deposited measurements.

Reads historical and final-revision deposits. Does not rerun simulations,
change the algorithm, or rewrite historical measurements.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
REV = ROOT / "results" / "flagship" / "final_revision"
OUT = REV / "analysis"
FOLLOW = ROOT / "results" / "flagship" / "reviewer_followup"
REVIEW2 = ROOT / "results" / "flagship" / "review2"
SEALED = ROOT / "configs" / "flagship" / "final_revision" / "sumo_cases_sealed.json"
NETWORK = ROOT / "datasets" / "casablanca_sumo"
RAW = ROOT / "tmp" / "final-revision-sumo"
SITE_NAMES = {
    0: "Afriquia Panoramique",
    1: "Marina Shopping",
    2: "Massira Corner",
}
BOOTSTRAP_REPS = 100_000
BOOTSTRAP_SEED = 20270102
FOCUS_ORDER = (2, 0)


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path, rows, header=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows and header is None:
        raise ValueError(f"no rows for {path}")
    header = header or list(rows[0])
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if row.get(key) is None else row.get(key) for key in header})


def _write_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def _quartiles(values):
    values = [float(v) for v in values]
    if not values:
        return {"n": 0, "min": None, "q1": None, "median": None, "q3": None, "max": None, "iqr": None}
    q1, median, q3 = statistics.quantiles(values, n=4, method="inclusive") if len(values) > 1 else (values[0], values[0], values[0])
    return {
        "n": len(values),
        "min": min(values),
        "q1": q1,
        "median": median,
        "q3": q3,
        "max": max(values),
        "iqr": q3 - q1,
        "mean": statistics.mean(values),
    }


def _longest_common_suffix(sequences):
    if not sequences:
        return []
    shortest = min(len(seq) for seq in sequences)
    suffix = []
    for offset in range(1, shortest + 1):
        edge = sequences[0][-offset]
        if all(seq[-offset] == edge for seq in sequences):
            suffix.append(edge)
        else:
            break
    suffix.reverse()
    return suffix


def _site_map():
    from dart_ev.incremental.schema import read
    from dart_ev.realism.release_study import archive_root

    topology = read(archive_root() / "network.json")
    mapping = {}
    for index, station in enumerate(topology["stations"]):
        mapping[index] = {
            "site": station.get("site"),
            "name": SITE_NAMES.get(index, station.get("name")),
            "edge": station["edge"],
        }
    return mapping


def _road_lengths():
    from dart_ev.incremental.schema import read
    from dart_ev.realism.release_study import archive_root

    topology = read(archive_root() / "network.json")
    return {edge: float(row[0]) for edge, row in topology["roads"].items()}


def _parse_tripinfo(path):
    text = gzip.open(path, "rt", encoding="utf-8").read()
    start = text.find("<tripinfos")
    if start < 0:
        return None
    root = ET.fromstring(text[start:])
    trip = root.find("tripinfo")
    if trip is None:
        return None
    battery = trip.find("battery")
    return {
        "duration_s": float(trip.get("duration")),
        "route_length_m": float(trip.get("routeLength")),
        "waiting_time_s": float(trip.get("waitingTime")),
        "time_loss_s": float(trip.get("timeLoss")),
        "depart_delay_s": float(trip.get("departDelay")),
        "waiting_count": int(float(trip.get("waitingCount") or 0)),
        "stop_time_s": float(trip.get("stopTime") or 0),
        "energy_consumed_wh": None if battery is None else float(battery.get("totalEnergyConsumed")),
    }


def _parse_battery(path):
    text = gzip.open(path, "rt", encoding="utf-8").read()
    start = text.find("<battery-export")
    if start < 0:
        return None
    root = ET.fromstring(text[start:])
    speeds = []
    accels = []
    stopped = 0
    max_time_stopped = 0.0
    for vehicle in root.iter("vehicle"):
        speed = float(vehicle.get("speed") or 0)
        accel = float(vehicle.get("acceleration") or 0)
        time_stopped = float(vehicle.get("timeStopped") or 0)
        speeds.append(speed)
        accels.append(accel)
        if speed < 0.1:
            stopped += 1
        max_time_stopped = max(max_time_stopped, time_stopped)
    if not speeds:
        return None
    return {
        "n_samples": len(speeds),
        "n_stopped_samples": stopped,
        "max_time_stopped_s": max_time_stopped,
        "n_accel_samples": sum(1 for value in accels if value > 0.1),
        "n_brake_samples": sum(1 for value in accels if value < -0.1),
        "mean_speed_mps": statistics.mean(speeds),
        "min_acceleration_mps2": min(accels),
        "max_acceleration_mps2": max(accels),
    }


def _find_probe_file(realization, wave, probe_id, name):
    folder = RAW / realization / wave / "probe" / probe_id
    matches = list(folder.glob(f"attempt-*/{name}"))
    return matches[0] if matches else None


def analyze_reversals():
    pairs = _read_csv(REV / "traffic" / "pair_rows.csv")
    routes = _read_csv(REV / "traffic" / "route_rows.csv")
    original = _read_csv(REVIEW2 / "tables" / "pairs_derived.csv")
    sealed = {case["id"]: case for case in _read_json(SEALED)["cases"]}
    sites = _site_map()
    lengths = _road_lengths()

    original_by_key = {(row["origin"], row["condition"]): row for row in original}
    route_index = {(row["realization"], row["origin"], row["condition"], int(row["rank"])): row for row in routes}

    diagnostic_rows = []
    identity_errors = []
    for row in pairs:
        if row["complete_pair"] != "True":
            continue
        q1 = float(row["q1_wh"])
        q2 = float(row["q2_wh"])
        e1 = float(row["e1_wh"])
        e2 = float(row["e2_wh"])
        gap = q2 - q1
        err1 = e1 - q1
        err2 = e2 - q2
        delta = err1 - err2 - gap
        identity = e1 - e2
        if abs(delta - identity) > 1e-9:
            identity_errors.append({"realization": row["realization"], "origin": row["origin"], "condition": row["condition"], "delta": delta, "e1_minus_e2": identity})
        orig = original_by_key[(row["origin"], row["condition"])]
        rank1_site = int(orig["rank1_site"])
        rank2_site = int(orig["rank2_site"])
        diagnostic_rows.append({
            "realization": row["realization"],
            "origin": row["origin"],
            "condition": row["condition"],
            "rank1_site": rank1_site,
            "rank2_site": rank2_site,
            "rank1_name": sites[rank1_site]["name"],
            "rank2_name": sites[rank2_site]["name"],
            "q1_wh": q1,
            "q2_wh": q2,
            "gap_wh": gap,
            "e1_wh": e1,
            "e2_wh": e2,
            "error1_wh": err1,
            "error2_wh": err2,
            "error_diff_wh": err1 - err2,
            "delta_wh": delta,
            "e1_minus_e2_wh": identity,
            "identity_abs_error_wh": abs(delta - identity),
            "reversal": delta > 0,
            "stored_reversal": row["reversal"] == "True",
            "direct50_class": row["direct50_class"],
            "focus_ordering": (rank1_site, rank2_site) == FOCUS_ORDER,
        })

    focus_pairs = []
    focus_keys = sorted({
        (row["origin"], row["condition"])
        for row in diagnostic_rows
        if row["condition"] == "rush_hour" and row["focus_ordering"]
    })
    for origin, condition in focus_keys:
        subset = [row for row in diagnostic_rows if row["origin"] == origin and row["condition"] == condition]
        deltas = [row["delta_wh"] for row in subset]
        err1 = [row["error1_wh"] for row in subset]
        err2 = [row["error2_wh"] for row in subset]
        err_diff = [row["error_diff_wh"] for row in subset]
        n_rev = sum(1 for row in subset if row["reversal"])
        classes = defaultdict(int)
        for row in subset:
            classes[row["direct50_class"]] += 1
        focus_pairs.append({
            "origin": origin,
            "condition": condition,
            "rank1_name": subset[0]["rank1_name"],
            "rank2_name": subset[0]["rank2_name"],
            "gap_wh": subset[0]["gap_wh"],
            "n_realizations": len(subset),
            "n_reversals": n_rev,
            "reversal_proportion": n_rev / len(subset),
            "median_error1_wh": statistics.median(err1),
            "median_error2_wh": statistics.median(err2),
            "median_error_diff_wh": statistics.median(err_diff),
            "min_delta_wh": min(deltas),
            "median_delta_wh": statistics.median(deltas),
            "max_delta_wh": max(deltas),
            "persistent": min(deltas) > 0,
            "n_underestimated_rank1": sum(1 for value in err1 if value > 0),
            "n_underestimated_rank2": sum(1 for value in err2 if value > 0),
            "direct_both": classes["both"],
            "direct_only_first": classes["only_first"],
            "direct_only_second": classes["only_second"],
            "direct_neither": classes["neither"],
        })

    n_reversals = sum(1 for row in diagnostic_rows if row["reversal"])
    n_focus_reversals = sum(1 for row in diagnostic_rows if row["reversal"] and row["focus_ordering"] and row["condition"] == "rush_hour")
    n_complete = len(diagnostic_rows)

    route_rows = []
    route_rows_trajectories = []
    trajectory_available = RAW.is_dir()
    original_screen = {
        (row["origin"], row["condition"], int(row["rank"])): row
        for row in _read_json(FOLLOW / "sumo_new_screen.json")["rows"]
        if row.get("status") == "valid"
    }
    for origin, condition in sorted({(row["origin"], row["condition"]) for row in diagnostic_rows}):
        orig = original_by_key[(origin, condition)]
        first = sealed.get(f"{origin}-{condition}-r1")
        second = sealed.get(f"{origin}-{condition}-r2")
        if not first or not second or first.get("status") != "sealed" or second.get("status") != "sealed":
            continue
        edges1 = list(first["edges"])
        edges2 = list(second["edges"])
        shared = sorted(set(edges1) & set(edges2))
        length1 = sum(lengths.get(edge, 0.0) for edge in edges1)
        length2 = sum(lengths.get(edge, 0.0) for edge in edges2)
        orig_screen1 = original_screen.get((origin, condition, 1), {})
        orig_screen2 = original_screen.get((origin, condition, 2), {})
        new_subset = [row for row in diagnostic_rows if row["origin"] == origin and row["condition"] == condition]
        sim_arr1 = []
        sim_arr2 = []
        sim_len1 = []
        sim_len2 = []
        traj1 = []
        traj2 = []
        trajectory_rows = route_rows_trajectories
        for real in sorted({row["realization"] for row in new_subset}):
            screen = {item["case"]: item for item in _read_json(REV / "traffic" / real / "screen.json")["rows"]}
            s1 = screen.get(f"{origin}-{condition}-r1")
            s2 = screen.get(f"{origin}-{condition}-r2")
            if s1 and s1.get("simulated_arrival_s") is not None:
                sim_arr1.append(float(s1["simulated_arrival_s"]))
                sim_len1.append(float(s1["route_length_m"]))
            if s2 and s2.get("simulated_arrival_s") is not None:
                sim_arr2.append(float(s2["simulated_arrival_s"]))
                sim_len2.append(float(s2["route_length_m"]))
            if trajectory_available:
                for rank, bucket in ((1, traj1), (2, traj2)):
                    probe_id = f"{real}-{origin}-{condition}-r{rank}-screen"
                    trip_path = _find_probe_file(real, "screen", probe_id, "tripinfo.xml.gz")
                    bat_path = _find_probe_file(real, "screen", probe_id, "battery.xml.gz")
                    rec = {}
                    if trip_path:
                        rec.update(_parse_tripinfo(trip_path) or {})
                    if bat_path:
                        rec.update(_parse_battery(bat_path) or {})
                    if rec:
                        rec["realization"] = real
                        rec["origin"] = origin
                        rec["condition"] = condition
                        rec["rank"] = rank
                        rec["campaign"] = "additional_realization"
                        rec["wave"] = "screen"
                        bucket.append(rec)
                        trajectory_rows.append(rec)
        route_rows.append({
            "origin": origin,
            "condition": condition,
            "rank1_site": int(orig["rank1_site"]),
            "rank2_site": int(orig["rank2_site"]),
            "rank1_name": sites[int(orig["rank1_site"])]["name"],
            "rank2_name": sites[int(orig["rank2_site"])]["name"],
            "gap_wh": float(orig["rank2_threshold_wh"]) - float(orig["rank1_threshold_wh"]),
            "n_edges_rank1": len(edges1),
            "n_edges_rank2": len(edges2),
            "route_length_rank1_m": length1,
            "route_length_rank2_m": length2,
            "n_shared_edges": len(shared),
            "shared_length_m": sum(lengths.get(edge, 0.0) for edge in shared),
            "predicted_arrival_rank1_s": first.get("predicted_arrival_s"),
            "predicted_arrival_rank2_s": second.get("predicted_arrival_s"),
            "original_simulated_arrival_rank1_s": orig_screen1.get("simulated_arrival_s"),
            "original_simulated_arrival_rank2_s": orig_screen2.get("simulated_arrival_s"),
            "original_route_length_rank1_m": orig_screen1.get("route_length_m"),
            "original_route_length_rank2_m": orig_screen2.get("route_length_m"),
            "median_new_arrival_rank1_s": None if not sim_arr1 else statistics.median(sim_arr1),
            "median_new_arrival_rank2_s": None if not sim_arr2 else statistics.median(sim_arr2),
            "median_new_route_length_rank1_m": None if not sim_len1 else statistics.median(sim_len1),
            "median_new_route_length_rank2_m": None if not sim_len2 else statistics.median(sim_len2),
            "original_error1_wh": float(orig["rank1_required_wh"]) - float(orig["rank1_threshold_wh"]),
            "original_error2_wh": float(orig["rank2_required_wh"]) - float(orig["rank2_threshold_wh"]),
            "median_new_error1_wh": statistics.median(row["error1_wh"] for row in new_subset),
            "median_new_error2_wh": statistics.median(row["error2_wh"] for row in new_subset),
            "n_new_reversals": sum(1 for row in new_subset if row["reversal"]),
            "focus_ordering": (int(orig["rank1_site"]), int(orig["rank2_site"])) == FOCUS_ORDER and condition == "rush_hour",
            "median_waiting_rank1_s": None if not traj1 else statistics.median(row.get("waiting_time_s", 0) for row in traj1),
            "median_waiting_rank2_s": None if not traj2 else statistics.median(row.get("waiting_time_s", 0) for row in traj2),
            "median_time_loss_rank1_s": None if not traj1 else statistics.median(row.get("time_loss_s", 0) for row in traj1),
            "median_time_loss_rank2_s": None if not traj2 else statistics.median(row.get("time_loss_s", 0) for row in traj2),
            "median_stopped_samples_rank1": None if not traj1 else statistics.median(row.get("n_stopped_samples", 0) for row in traj1),
            "median_stopped_samples_rank2": None if not traj2 else statistics.median(row.get("n_stopped_samples", 0) for row in traj2),
            "median_brake_samples_rank1": None if not traj1 else statistics.median(row.get("n_brake_samples", 0) for row in traj1),
            "median_brake_samples_rank2": None if not traj2 else statistics.median(row.get("n_brake_samples", 0) for row in traj2),
            "n_trajectory_rank1": len(traj1),
            "n_trajectory_rank2": len(traj2),
            "terminal_edges_rank1": " ".join(edges1[-16:]),
            "terminal_edges_rank2": " ".join(edges2[-12:]),
        })

    focus_routes = [row for row in route_rows if row["focus_ordering"]]
    suffix1 = _longest_common_suffix([
        sealed[f"{row['origin']}-rush_hour-r1"]["edges"] for row in focus_routes
    ])
    suffix2 = _longest_common_suffix([
        sealed[f"{row['origin']}-rush_hour-r2"]["edges"] for row in focus_routes
    ])

    payload = {
        "label": "reanalyzed_from_deposited_rows",
        "n_complete_pair_realizations": n_complete,
        "n_reversals": n_reversals,
        "n_focus_rush_pairs": len(focus_pairs),
        "n_focus_reversals": n_focus_reversals,
        "all_reversals_are_focus_rush_ordering": n_reversals == n_focus_reversals,
        "delta_identity_max_abs_error_wh": 0.0 if not diagnostic_rows else max(row["identity_abs_error_wh"] for row in diagnostic_rows),
        "n_identity_mismatches": len(identity_errors),
        "n_stored_reversal_mismatches": sum(1 for row in diagnostic_rows if row["reversal"] != row["stored_reversal"]),
        "focus_pairs": focus_pairs,
        "common_terminal_rank1": {"n_edges": len(suffix1), "edges": suffix1},
        "common_terminal_rank2": {"n_edges": len(suffix2), "edges": suffix2},
        "trajectory_files_available": trajectory_available,
        "original_raw_trajectories_available": (ROOT / "tmp" / "reviewer-followup-sumo").is_dir(),
        "site_index": {str(key): value for key, value in sites.items()},
    }
    _write_csv(OUT / "reversal_diagnostics.csv", diagnostic_rows)
    _write_csv(OUT / "reversal_focus_pairs.csv", focus_pairs)
    original_traj = _original_screen_trajectories()
    payload["n_additional_screen_trajectories"] = len(route_rows_trajectories)
    payload["n_original_screen_trajectories"] = len(original_traj)
    payload["route_comparison"] = _route_comparison(route_rows, diagnostic_rows)
    if route_rows_trajectories:
        _write_csv(OUT / "trajectory_diagnostics.csv", route_rows_trajectories + original_traj)
    _write_csv(OUT / "route_characteristics.csv", route_rows)
    _write_json(OUT / "reversal_summary.json", payload)
    return payload


def _original_screen_trajectories():
    root = ROOT / "tmp" / "reviewer-followup-sumo" / "screen" / "probe"
    rows = []
    if not root.is_dir():
        return rows
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        trip_matches = list(folder.glob("attempt-*/tripinfo.xml.gz"))
        bat_matches = list(folder.glob("attempt-*/battery.xml.gz"))
        rec = {"campaign": "original_held_out", "wave": "screen", "realization": "original", "probe_id": folder.name}
        if trip_matches:
            rec.update(_parse_tripinfo(trip_matches[0]) or {})
        if bat_matches:
            rec.update(_parse_battery(bat_matches[0]) or {})
        parts = folder.name.replace("-screen", "").split("-")
        if len(parts) >= 3:
            rec["origin"] = parts[0]
            rec["condition"] = parts[1]
            rec["rank"] = parts[2].replace("r", "")
        if rec.get("duration_s") is not None or rec.get("n_samples") is not None:
            rows.append(rec)
    return rows


def _route_comparison(route_rows, diagnostic_rows):
    def subset(pred):
        return [row for row in route_rows if pred(row)]

    focus = subset(lambda row: row["focus_ordering"])
    same_order_normal = subset(
        lambda row: row["condition"] == "normal" and row["rank1_site"] == 2 and row["rank2_site"] == 0
    )
    small_gap_other = subset(
        lambda row: (not row["focus_ordering"]) and float(row["gap_wh"]) <= 100
    )
    persistent = [row for row in focus if int(row["n_new_reversals"]) == 10]
    remaining = [row for row in focus if int(row["n_new_reversals"]) < 10]

    def summary(rows):
        if not rows:
            return {"n": 0}
        return {
            "n": len(rows),
            "median_gap_wh": statistics.median(float(row["gap_wh"]) for row in rows),
            "median_shared_edges": statistics.median(int(row["n_shared_edges"]) for row in rows),
            "median_error1_wh": statistics.median(float(row["median_new_error1_wh"]) for row in rows),
            "median_error2_wh": statistics.median(float(row["median_new_error2_wh"]) for row in rows),
            "median_reversals": statistics.median(int(row["n_new_reversals"]) for row in rows),
        }

    return {
        "focus_rush_same_order": summary(focus),
        "persistent_focus": summary(persistent),
        "remaining_focus": summary(remaining),
        "normal_same_destination_order": summary(same_order_normal),
        "small_gap_other_orderings": summary(small_gap_other),
        "n_normal_same_order_reversals": sum(
            1 for row in diagnostic_rows
            if row["condition"] == "normal" and row["rank1_site"] == 2 and row["rank2_site"] == 0 and row["reversal"]
        ),
        "shared_terminal_is_across_origins_not_within_pair": True,
        "causal_claim_supported": False,
    }


def _bootstrap_difference(normal, rush, reps, seed):
    rng = np.random.default_rng(seed)
    normal = np.asarray(normal, dtype=float)
    rush = np.asarray(rush, dtype=float)
    diffs = np.empty(reps, dtype=float)
    for i in range(reps):
        n_draw = rng.choice(normal, size=len(normal), replace=True)
        r_draw = rng.choice(rush, size=len(rush), replace=True)
        diffs[i] = r_draw.mean() - n_draw.mean()
    lo, hi = np.quantile(diffs, [0.025, 0.975], method="linear")
    return {
        "n_normal": len(normal),
        "n_rush": len(rush),
        "mean_normal": float(normal.mean()),
        "mean_rush": float(rush.mean()),
        "difference": float(rush.mean() - normal.mean()),
        "ci95_low": float(lo),
        "ci95_high": float(hi),
        "reps": reps,
        "seed": seed,
        "method": "independent two-sample percentile bootstrap",
    }


def analyze_traffic():
    pairs = [row for row in _read_csv(REV / "traffic" / "pair_rows.csv") if row["complete_pair"] == "True"]
    original = _read_csv(REVIEW2 / "tables" / "pairs_derived.csv")
    realizations = [f"R{i:02d}" for i in range(1, 11)]

    def proportion(rows, condition, origins=None):
        subset = [row for row in rows if row["condition"] == condition]
        if origins is not None:
            subset = [row for row in subset if row["origin"] in origins]
        if not subset:
            return None, 0, 0
        n_both = sum(1 for row in subset if row["direct50_class"] == "both")
        return n_both / len(subset), n_both, len(subset)

    original_rates = {}
    for condition in ("normal", "rush_hour"):
        subset = [row for row in original if row["condition"] == condition]
        n_both = sum(1 for row in subset if row["m50_class"] == "both")
        original_rates[condition] = {
            "n_both": n_both,
            "n_complete": len(subset),
            "proportion": n_both / len(subset),
        }

    realization_rows = []
    normal_props = []
    rush_props = []
    for real in realizations:
        rec = {"realization": real}
        for condition, bucket in (("normal", normal_props), ("rush_hour", rush_props)):
            prop, n_both, n = proportion([row for row in pairs if row["realization"] == real], condition)
            rec[f"{condition}_both"] = n_both
            rec[f"{condition}_complete"] = n
            rec[f"{condition}_proportion"] = prop
            bucket.append(prop)
        realization_rows.append(rec)

    matched_origins = []
    origins = sorted({row["origin"] for row in original})
    for origin in origins:
        conds = {row["condition"] for row in original if row["origin"] == origin}
        if conds == {"normal", "rush_hour"}:
            matched_origins.append(origin)

    matched_rows = []
    matched_normal = []
    matched_rush = []
    for real in realizations:
        rec = {"realization": real, "n_matched_origins": len(matched_origins)}
        for condition, bucket in (("normal", matched_normal), ("rush_hour", matched_rush)):
            prop, n_both, n = proportion(
                [row for row in pairs if row["realization"] == real],
                condition,
                origins=set(matched_origins),
            )
            rec[f"{condition}_both"] = n_both
            rec[f"{condition}_complete"] = n
            rec[f"{condition}_proportion"] = prop
            bucket.append(prop)
        matched_rows.append(rec)

    unmatched = _bootstrap_difference(normal_props, rush_props, BOOTSTRAP_REPS, BOOTSTRAP_SEED)
    matched = _bootstrap_difference(matched_normal, matched_rush, BOOTSTRAP_REPS, BOOTSTRAP_SEED)

    margin_rows = []
    for margin, key in ((0, "est_m0"), (25, "est_m25"), (50, "est_m50"), (100, "est_m100"), (150, "est_m150")):
        for condition in ("normal", "rush_hour"):
            props = []
            for real in realizations:
                subset = [row for row in pairs if row["realization"] == real and row["condition"] == condition]
                props.append(sum(1 for row in subset if row[key] == "both") / len(subset))
            orig_subset = [row for row in original if row["condition"] == condition]
            orig_key = f"m{margin}_class"
            margin_rows.append({
                "margin_wh": margin,
                "condition": condition,
                "outcome": "analytically_estimated",
                "original_both": sum(1 for row in orig_subset if row[orig_key] == "both"),
                "original_complete": len(orig_subset),
                "original_proportion": sum(1 for row in orig_subset if row[orig_key] == "both") / len(orig_subset),
                "mean_realization_proportion": statistics.mean(props),
                "min_realization_proportion": min(props),
                "max_realization_proportion": max(props),
            })
    for condition in ("normal", "rush_hour"):
        props = []
        for real in realizations:
            subset = [row for row in pairs if row["realization"] == real and row["condition"] == condition]
            props.append(sum(1 for row in subset if row["direct50_class"] == "both") / len(subset))
        orig_subset = [row for row in original if row["condition"] == condition]
        margin_rows.append({
            "margin_wh": 50,
            "condition": condition,
            "outcome": "directly_simulated",
            "original_both": sum(1 for row in orig_subset if row["m50_class"] == "both"),
            "original_complete": len(orig_subset),
            "original_proportion": sum(1 for row in orig_subset if row["m50_class"] == "both") / len(orig_subset),
            "mean_realization_proportion": statistics.mean(props),
            "min_realization_proportion": min(props),
            "max_realization_proportion": max(props),
        })

    payload = {
        "label": "reanalyzed_from_deposited_rows",
        "experimental_unit": "traffic realization",
        "original_experiment_kept_separate": True,
        "original_direct50": original_rates,
        "unmatched": unmatched,
        "matched_origins": matched_origins,
        "n_matched_origins": len(matched_origins),
        "matched": matched,
        "interval_excludes_zero_unmatched": unmatched["ci95_low"] > 0 or unmatched["ci95_high"] < 0,
        "interval_excludes_zero_matched": matched["ci95_low"] > 0 or matched["ci95_high"] < 0,
        "supports_consistent_condition_ordering": False,
    }
    # Consistent ordering would require the original draw and the new mean to agree,
    # and the bootstrap interval to exclude zero in the same direction.
    original_order = original_rates["rush_hour"]["proportion"] - original_rates["normal"]["proportion"]
    new_order = unmatched["difference"]
    payload["original_rush_minus_normal"] = original_order
    payload["supports_consistent_condition_ordering"] = (
        original_order * new_order > 0 and payload["interval_excludes_zero_unmatched"]
    )
    _write_csv(OUT / "traffic_realization_proportions.csv", realization_rows)
    _write_csv(OUT / "traffic_matched_proportions.csv", matched_rows)
    _write_csv(OUT / "margin_sensitivity.csv", margin_rows)
    _write_json(OUT / "traffic_summary.json", payload)
    return payload


def analyze_rounding():
    lost = _read_csv(REV / "rounding" / "lost_rank_rounding.csv")
    move = [float(row["movement_penalty_s"]) for row in lost]
    group = [float(row["grouped_penalty_s"]) for row in lost]
    reduction = [m - g for m, g in zip(move, group)]
    pct = [0.0 if m == 0 else 100.0 * (m - g) / m for m, g in zip(move, group)]
    move_q = _quartiles(move)
    group_q = _quartiles(group)
    red_q = _quartiles(reduction)
    pct_q = _quartiles(pct)
    payload = {
        "label": "reanalyzed_fixed_route_diagnostic",
        "n_lost_ranks": len(lost),
        "n_lost_first": sum(1 for row in lost if int(row["rank"]) == 1),
        "n_lost_second": sum(1 for row in lost if int(row["rank"]) == 2),
        "movement_penalty": move_q,
        "grouped_penalty": group_q,
        "paired_reduction_s": red_q,
        "paired_reduction_pct": pct_q,
        "median_reduction_from_unrounded_medians_pct": (
            100.0 * (move_q["median"] - group_q["median"]) / move_q["median"]
        ),
        "n_grouped_deadline_feasible": sum(1 for row in lost if row["grouped_feasible"] == "True"),
        "limitation": (
            "Fixed-route diagnostic. Grouped rounding on frozen routes does not establish "
            "that rebuilding a grouped routing graph would recover every lost destination."
        ),
    }
    rows = []
    for row, red, percent in zip(lost, reduction, pct):
        rows.append({
            "origin": row["origin"],
            "condition": row["condition"],
            "rank": row["rank"],
            "movement_penalty_s": row["movement_penalty_s"],
            "grouped_penalty_s": row["grouped_penalty_s"],
            "paired_reduction_s": red,
            "paired_reduction_pct": percent,
            "grouped_feasible": row["grouped_feasible"],
        })
    _write_csv(OUT / "rounding_paired.csv", rows)
    _write_json(OUT / "rounding_summary.json", payload)
    return payload


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    reversals = analyze_reversals()
    traffic = analyze_traffic()
    rounding = analyze_rounding()
    summary = {
        "reversals": {
            "n_complete_pair_realizations": reversals["n_complete_pair_realizations"],
            "n_reversals": reversals["n_reversals"],
            "n_focus_rush_pairs": reversals["n_focus_rush_pairs"],
            "all_reversals_are_focus_rush_ordering": reversals["all_reversals_are_focus_rush_ordering"],
            "common_terminal_rank1": reversals["common_terminal_rank1"]["n_edges"],
            "common_terminal_rank2": reversals["common_terminal_rank2"]["n_edges"],
        },
        "traffic": {
            "original_normal": traffic["original_direct50"]["normal"],
            "original_rush": traffic["original_direct50"]["rush_hour"],
            "unmatched": traffic["unmatched"],
            "matched": traffic["matched"],
            "n_matched_origins": traffic["n_matched_origins"],
            "supports_consistent_condition_ordering": traffic["supports_consistent_condition_ordering"],
        },
        "rounding": rounding,
    }
    _write_json(OUT / "summary.json", summary)
    print("analysis written", OUT)
    print("reversals", reversals["n_reversals"], "/", reversals["n_complete_pair_realizations"])
    print("focus pairs", reversals["n_focus_rush_pairs"], "terminal", reversals["common_terminal_rank1"]["n_edges"], reversals["common_terminal_rank2"]["n_edges"])
    print("traffic unmatched", traffic["unmatched"])
    print("traffic matched", traffic["matched"], "n", traffic["n_matched_origins"])
    print("rounding", rounding["n_lost_ranks"], rounding["n_lost_first"], rounding["n_lost_second"], rounding["median_reduction_from_unrounded_medians_pct"])
    return summary


def main():
    run()


if __name__ == "__main__":
    main()
