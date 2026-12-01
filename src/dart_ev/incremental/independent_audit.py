"""Read raw simulator evidence without the replay or production energy modules."""

from collections import defaultdict
from datetime import datetime
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path, PureWindowsPath
from xml.etree import ElementTree as ET

from .schema import checksum, digest, read, write

_PROBE = "dart-ev-validation-probe"


def _require(value, message):
    if not value:
        raise ValueError(message)


def _json_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def _xml_gz(path):
    with gzip.open(path, "rb") as stream:
        return ET.parse(stream).getroot()


def _file(directory, manifest, suffix):
    matches = [name for name in manifest["files"] if name.split("/")[-1] == suffix]
    _require(len(matches) == 1, f"ambiguous artifact {suffix}")
    path = directory / matches[0]
    _require(checksum(path) == manifest["files"][matches[0]], f"raw evidence changed: {path.name}")
    return path


def _fingerprint_xml(tree):
    """Compare physical state while ignoring type and writer-device declarations."""
    for parent in tree.iter():
        for node in list(parent):
            if node.tag == "vType" or (node.tag == "device" and node.get("id", "").startswith(("tripinfo_", "vehroute_"))):
                parent.remove(node)
    text = ET.canonicalize(ET.tostring(tree, encoding="unicode"), strip_text=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _prefix(directory, manifest, issue):
    events = _json_gz(_file(directory, manifest, "events.json.gz"))
    frame = {key: sorted((time, ident) for time, ident in rows if time <= issue) for key, rows in events.items()}
    snapshot = _xml_gz(_file(directory, manifest, f"state-{issue}.xml.gz"))
    return {
        "snapshot_sha256": _fingerprint_xml(snapshot), "events_sha256": digest(frame),
        "event_counts": {key: len(values) for key, values in frame.items()},
    }, events


def _trip_singles(directory, manifest, planned):
    def unique(root, tag):
        rows = [row for row in root.findall(tag) if row.get("id") == _PROBE]
        _require(len(rows) == 1, f"ambiguous {tag} identity")
        return rows[0]

    trip = unique(_xml_gz(_file(directory, manifest, "tripinfo.xml.gz")), "tripinfo")
    driven = unique(_xml_gz(_file(directory, manifest, "vehroute.xml.gz")), "vehicle")
    route = driven.find("route").get("edges").split()
    _require([edge for edge in route if not edge.startswith(":")] == planned["path_edges"], "wrong realized route")
    _require(trip.get("vaporized", "") == "", "unexpected vaporization")
    _require(abs(float(trip.get("arrivalPos")) - planned["destination_pos_m"]) <= .02, "arrival position discrepancy")
    _require(abs(float(trip.get("departPos"))) <= .02, "departure position discrepancy")
    _require(trip.get("departLane").rsplit("_", 1)[0] == planned["path_edges"][0], "wrong departure lane")
    _require(trip.get("arrivalLane").rsplit("_", 1)[0] == planned["path_edges"][-1], "wrong arrival lane")
    trace = []
    for time_step in _xml_gz(_file(directory, manifest, "battery.xml.gz")):
        for row in time_step.findall("vehicle"):
            _require(row.get("id") == _PROBE and float(row.get("energyCharged")) == 0, "probe identity or charging")
            trace.append([float(time_step.get("time")), float(row.get("energyConsumed")),
                          float(row.get("actualBatteryCapacity")), float(row.get("totalEnergyConsumed")),
                          float(row.get("totalEnergyRegenerated")), row.get("lane")])
    _require(trace and all(b[0] == a[0] + 1 for a, b in zip(trace, trace[1:])), "battery samples missing")
    terminal = trip.find("battery")
    final = [float(trip.get("arrival")), float(terminal.get("actualBatteryCapacity")),
             float(terminal.get("totalEnergyConsumed")), float(terminal.get("totalEnergyRegenerated"))]
    return trace, final, route, float(trip.get("depart"))


def verify_trace(trace, final, capacity, initial):
    """Recompute charge accounting from cumulative counters and independently check ticks."""
    close = lambda a, b, tolerance: abs(a - b) <= tolerance
    battery, gross, regen = initial, 0, 0
    minima = [initial]
    for _, signed, charge, now_gross, now_regen, _ in trace:
        _require(now_gross >= gross - .002 and now_regen >= regen - .002, "decreasing counters")
        consumption = (now_gross - gross) - (now_regen - regen)
        _require(close(consumption, signed, .002), "signed increment disagrees with separate counters")
        battery = max(0, min(capacity, battery - consumption))
        _require(close(battery, charge, .002), "replayed tick does not match measured battery")
        minima.append(charge)
        gross, regen = now_gross, now_regen
    arrival, actual, total_gross, total_regen = final
    _require(arrival - trace[-1][0] in (0, 1), "terminal time is separate and must be one tick or less")
    _require(total_gross >= gross - .002 and total_regen >= regen - .002, "terminal counters decrease")
    end = max(0, min(capacity, trace[-1][2] - (total_gross - gross) + (total_regen - regen)))
    _require(close(actual, end, max(2, .005 * gross)), "tripinfo and battery terminal energy disagree")
    return min(*minima, actual)


def _forward_route_threshold(arcs, reserve, capacity):
    def feasible(battery):
        for row in arcs:
            for demand in row[3]:
                battery -= demand
                if battery < reserve:
                    return False
                battery = min(battery, capacity)
        return True

    lo, hi = reserve, capacity
    _require(feasible(hi), "forecast witness requires over capacity")
    while lo < hi:
        middle = (lo + hi) // 2
        if feasible(middle):
            hi = middle
        else:
            lo = middle + 1
    return lo


def audit_raw(root, config):
    root = Path(root).resolve()
    output = root / "results/final"
    raw = output / "raw/application"
    envelope = read(output / "application_plan.json")
    plan = envelope["plan"]
    outcomes = read(output / "application_outcomes.json")
    evidence = output / "verification"
    previous_audit = evidence / "application_raw_audit.json"
    old = read(previous_audit) if previous_audit.exists() else {}
    seal_clock = old.get("sealed_timestamp_unix", (output / "application_plan.json").stat().st_mtime)
    _require(envelope["sha256"] == digest(plan) == outcomes["plan_sha256"], "application seal mismatch")
    with (root / config["inventory"]).open(encoding="utf-8", newline="") as source:
        eligible = {row["canonical_id"] for row in csv.DictReader(source)
                    if row["inclusion_primary"] == "True" and row["snap_status"] == "ok"
                    and "Type 2" in row["connector_types"].split("|") and float(row["snap_distance_m"]) <= 100}
    _require(eligible == {row["site"] for row in plan["sites"]}, "wrong distinct compatible station inventory")
    _require(len({row["case_id"] for row in outcomes["outcomes"]}) == len(plan["plans"]), "missing or duplicate cases")
    indexed = {row["case_id"]: row for row in outcomes["outcomes"]}
    probes = defaultdict(list)
    for row in plan["plans"]:
        probes[row["forecast"]].append(row)
    forecast_checks, trace_records, commands = [], [], []
    for row in plan["forecasts"]:
        path = root / row["raw_relative_path"]
        _require(checksum(path) == row["raw_sha256"], "raw cost file changed after issuance")
        data = _json_gz(path)
        _require(digest(data["arcs"]) == row["field_sha256"], "raw cost field digest discrepancy")
        _require(row["cutoff_s"] == row["issue_s"] - config["application"]["information_lag_s"], "causal cutoff mismatch")
        _require(row["draw"] not in row["fitting_draws"], "training and holdout overlap")
        arcs = {x[0]: x for x in data["arcs"]}
        seconds_by_arc = {x[0]: x[1] for x in data["validated_fields"]}
        witnesses = 0
        for planned in probes[row["id"]]:
            observed = indexed[planned["case_id"]]
            if planned["status"] != "planned":
                _require(observed["status"] == "no_route", "unexpected execution or status for an unavailable witness")
                continue
            witnesses += 1
            selected = [arcs[a] for a in planned["witness_arc_ids"]]
            _require(all(a[2] == b[1] for a, b in zip(selected, selected[1:])), "forecast witness discontinuity")
            threshold = _forward_route_threshold(selected, planned["reserve_wh"], planned["capacity_wh"])
            _require(threshold == planned["forecast_threshold_wh"], "forecast threshold fails independent forward search")
            locations = plan["n_roads"] + len(plan["sites"]) + len({m["origin"] for m in plan["maps"]})
            start = config["application"]["issues_s"][0]
            step = config["application"]["grid_s"]
            _require(selected[0][1] // locations * step + start == planned["issue_s"], "forecast start state mismatch")
            _require(selected[-1][2] // locations * step + start == planned["predicted_arrival_s"], "forecast arrival mismatch")
            directory = raw / "probe" / planned["case_id"]
            if not (directory / "manifest.json").is_file():
                _require(observed["status"] == "technical_failure", "probe evidence missing")
                continue
            manifest = read(directory / "manifest.json")
            invocation = read(_file(directory, manifest, "invocation.json"))
            manifest_clock = datetime.fromisoformat(invocation["started_utc"])
            _require(manifest_clock.timestamp() >= seal_clock - 2,
                     "probe started before application forecasts were sealed")
            _require(manifest["spec"]["rows_sha256"] == envelope["sha256"], "execution did not bind the forecast plan")
            argv = invocation["argv"]
            # Input hashes, flags, seeds and ports are retained. Host-specific path prefixes are omitted.
            masked = [PureWindowsPath(arg).name if PureWindowsPath(arg).is_absolute()
                      else Path(arg).name if Path(arg).is_absolute() else arg for arg in argv]
            commands.append({"case_id": planned["case_id"], "argv": masked, "argv_sha256": digest(argv),
                             "seed": manifest["spec"]["seed"], "demand_sha256": manifest["spec"]["demand_sha256"],
                             "network_sha256": manifest["spec"]["network_sha256"], "started_utc": invocation["started_utc"]})
            control = raw / "control" / f"{planned['draw']}-{planned['arm']}"
            background = read(control / "manifest.json")
            for name in ("demand_sha256", "network_sha256", "seed", "event"):
                _require(manifest["spec"][name] == background["spec"][name], f"unmatched replay input {name}")
            base_prefix, _ = _prefix(control, background, planned["issue_s"])
            test_prefix, events = _prefix(directory, manifest, planned["issue_s"])
            matched = base_prefix == test_prefix
            _require(matched == observed["matched_prefix"], "prefix cross-check discrepancy")
            if observed["status"] != "valid":
                continue
            _require(matched and all(ident != _PROBE for key in ("teleport_start", "teleport_end")
                                     for _, ident in events[key]), "valid outcome contains a teleport")
            trace, final, route, depart = _trip_singles(directory, manifest, planned)
            minima = verify_trace(trace, final, planned["capacity_wh"], planned["battery_wh"])
            independent_margin = minima - planned["reserve_wh"]
            _require(math.isclose(independent_margin, observed["actual_margin_wh"], abs_tol=.002), "physical margin mismatch")
            _require(final[0] == observed["actual_arrival_s"], "physical time mismatch")
            _require(abs(trace[0][0] - depart) <= 1 and 0 <= final[0] - trace[-1][0] <= 1, "battery clock mismatch")
            label = independent_margin >= 0 and final[0] <= planned["deadline_s"]
            _require(label == observed["experienced_feasible"], "actual classification mismatch")
            trace_records.append({"case_id": planned["case_id"], "ticks": trace, "terminal": final,
                                  "realized_route_with_internal": route, "depart_s": depart,
                                  "matched_prefix": test_prefix, "margin_wh": independent_margin,
                                  "observed_feasible": label,
                                  "unrounded_model_motion_s": sum(seconds_by_arc[a] for a in planned["witness_arc_ids"]),
                                  "forecast_signed_steps": [row[3] for row in selected]})
        forecast_checks.append({"id": row["id"], "arc_count": len(arcs), "witnesses": witnesses})
    evidence.mkdir(parents=True, exist_ok=True)
    package = {"plan_sha256": envelope["sha256"], "forecasts": forecast_checks, "commands": commands,
               "traces": trace_records}
    compressed = gzip.compress(json.dumps(package, separators=(",", ":"), sort_keys=True).encode(), mtime=0)
    audit = {"plan_sha256": envelope["sha256"], "raw_cost_fields": len(forecast_checks),
             "witnesses": sum(row["witnesses"] for row in forecast_checks), "valid_traces": len(trace_records),
             "commands": len(commands), "trace_package_sha256": hashlib.sha256(compressed).hexdigest(),
             "sealed_timestamp_unix": seal_clock, "compatible_distinct_sites": len(eligible)}
    trace_path = evidence / "application_trace_samples.json.gz"
    if (output / "output_manifest.json").exists():
        audit["trace_package_sha256"] = checksum(trace_path)
        _require(audit == old and json.loads(gzip.decompress(trace_path.read_bytes())) == package,
                 "reconstructed evidence differs from the sealed raw audit")
    else:
        trace_path.write_bytes(compressed)
        write(previous_audit, audit)
    return audit
