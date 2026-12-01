"""Audits of measured input provenance and the previous sealed release."""

from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
from zipfile import ZipFile

from dart_ev.incremental.schema import checksum, read, write
from dart_ev.incremental.sumo_support import load_sumo


def archived_workbook(folder):
    root = Path(os.environ["LOCALAPPDATA"]) / "DART-EV-archives/pre-incremental-25cd85d"
    indexed = read(root / "datasets.json")["files"]
    suffix = "Dataset_for_traffic_analysis_in_Casablanca_Morocco.xlsx"
    member = next(path for path in indexed if path.endswith(suffix))
    name = folder / suffix
    folder.mkdir(parents=True, exist_ok=True)
    if not name.exists():
        with ZipFile(root / "datasets.zip") as bundle:
            content = bundle.read(member)
        if hashlib.sha256(content).hexdigest() != indexed[member]["sha256"]:
            raise ValueError("archived workbook checksum differs")
        name.write_bytes(content)
    if checksum(name) != "4778abffbe3d7791afa58069fc8a98b6e89995174d4c64401d9367221c42d17d":
        raise ValueError("workbook bytes differ from previously audited publisher source")
    return name


def great_circle(a, b):
    lat, lon = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    q = math.sin((lat2-lat)/2)**2 + math.cos(lat)*math.cos(lat2)*math.sin((lon2-lon)/2)**2
    return 12_742 * math.asin(min(1., math.sqrt(q)))


def observed_traffic(workbook, network_path=None, bounds=None):
    from openpyxl import load_workbook

    source = load_workbook(workbook, read_only=True, data_only=True)
    validation = defaultdict(Counter)
    observations = defaultdict(list)
    routes, unique_endpoints = {}, {}
    coords = list(source.worksheets[1].values)
    for row in coords:
        if isinstance(row[3], int) and row[4] is not None:
            unique_endpoints[row[3]] = (float(row[4]), float(row[5]))
    for sheet in source.worksheets[6:13]:
        indexing = False
        day = sheet.title.split()[-1]
        for row in sheet.values:
            if not indexing:
                indexing = len(row) > 35 and tuple(row[12:36]) == tuple(range(24))
                continue
            if len(row) <= 35 or not isinstance(row[3], int) or not isinstance(row[7], int):
                continue
            a, b = row[3], row[7]
            distance = row[11]
            if a not in unique_endpoints or b not in unique_endpoints:
                validation[day]["missing_od"] += 1
                continue
            magnitude = great_circle(unique_endpoints[a], unique_endpoints[b])
            if not isinstance(distance, (int, float)) or distance <= 0 or magnitude < .03:
                validation[day]["invalid_distance"] += 1
                continue
            # Numerically distinguish source values hundreds or thousands of km
            # from the stated city extent, then require geometric plausibility.
            kilometres = distance / 1000 if distance >= 100 else distance
            if not .97 <= kilometres/magnitude <= 5:
                validation[day]["distance_geometry_not_plausible"] += 1
                continue
            routes[(a, b)] = magnitude
            validation[day]["eligible_od_rows"] += 1
            validation[day]["distance_meter_coded"] += distance >= 100
            for hour, minutes in enumerate(row[12:36]):
                if not isinstance(minutes, (int, float)) or not .15 <= minutes <= 180:
                    validation[day]["unusable_duration_cells"] += 1
                    continue
                speed = kilometres * 60/minutes
                if not 1 <= speed <= 130:
                    validation[day]["speed_screen_duration_cells"] += 1
                    continue
                observations[(day, hour)].append((a, b, speed))
                validation[day]["used_duration_cells"] += 1
    source.close()
    geographic = {}
    inside = set()
    if network_path and bounds:
        load_sumo()
        import sumolib
        net = sumolib.net.readNet(str(network_path), withConnections=False, withFoes=False)
        for ident, (lat, lon) in unique_endpoints.items():
            x, y = net.convertLonLat2XY(lon, lat)
            if bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]:
                inside.add(ident)
        geographic = {"endpoints_in_box": len(inside), "od_pairs_both_inside": sum(a in inside and b in inside for a, b in routes)}
    return {
        "workbook_sha256": checksum(workbook), "endpoint_count": len(unique_endpoints),
        "directed_eligible_od_pairs": len(routes), "zone_hour_speed_rows": [
            {"dataset": label, "day": day, "hour": hour, "n": len(speed), "median_kmh": median(speed)}
            for (day, hour), values in sorted(observations.items())
            for label, speed in (("Waze OD", [value for _,_,value in values]),
                                 ("Waze endpoints inside", [value for a,b,value in values if a in inside and b in inside]))
            if speed],
        "calendar_date_available": False, "path_geometry_available": False,
        "coverage_by_day": {key: dict(value) for key,value in validation.items()},
        "geometry_overlap": geographic,
    }


def inspect_ved(folder, max_weeks=12):
    from openpyxl import load_workbook

    base = folder / "VED_leaf_static.xlsx"
    archive = folder / "VED_part1.7z"
    static = load_workbook(base, read_only=True, data_only=True).active
    leaf = set()
    for row in static.values:
        # The anonymized spreadsheet labels the engine class EV. The release
        # documentation identifies every BEV in this cohort as a 2013 Leaf.
        if isinstance(row[0], int) and row[1] == "EV":
            leaf.add(row[0])
    if not leaf:
        raise ValueError("there are no identified Leaf vehicles in the VED static table")
    listing = subprocess.check_output(["tar", "-tf", str(archive)]).decode().splitlines()
    names = sorted(name for name in listing if name.lower().endswith(".csv") and
                   not Path(name).is_absolute() and ".." not in Path(name).parts)[:max_weeks]
    extraction = folder / "ved_extract"
    extraction.mkdir(exist_ok=True)
    if not all((extraction / name).is_file() for name in names):
        subprocess.run(["tar", "-xf", str(archive.resolve()), "-C", str(extraction), *names], check=True)
    series = defaultdict(list)
    absent = Counter()
    for name in names:
        with (extraction / name).open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                ident = int(row["VehId"])
                if ident not in leaf:
                    continue
                key = ident, row["Trip"]
                try:
                    line = tuple(float(row[code]) for code in (
                        "Timestamp(ms)", "Vehicle Speed[km/h]", "HV Battery Current[A]",
                        "HV Battery Voltage[V]", "HV Battery SOC[%]",
                    ))
                except (ValueError, TypeError):
                    absent[key] += 1
                    continue
                if all(map(math.isfinite, line)) and line[1] >= 0 and 200 <= line[3] <= 500 and 0 <= line[4] <= 100:
                    series[key].append(line)
                else:
                    absent[key] += 1
    rejects = Counter()
    samples = []
    for key, readings in sorted(series.items()):
        readings.sort()
        if len(readings) < 20:
            rejects["short"] += 1
            continue
        if absent[key] / (len(readings)+absent[key]) > .05:
            rejects["missing"] += 1
            continue
        distance, gross, regen, duration, gaps = 0., 0., 0., 0., 0
        for a, b in zip(readings, readings[1:]):
            dt = (b[0]-a[0])*0.001
            if dt == 0:
                continue
            if not 0 < dt <= 5:
                gaps += 1
                continue
            work = (a[2]*a[3] + b[2]*b[3])*dt/7200
            gross += max(0., work)
            regen -= min(0., work)
            distance += (a[1]+b[1])*dt/7200
            duration += dt
        elapsed = (readings[-1][0]-readings[0][0])/1000
        if duration < .95*elapsed or distance < 1 or duration <= 0:
            rejects["coverage_or_distance"] += 1
            continue
        samples.append({"car_group": sorted(leaf).index(key[0])+1, "seconds": duration, "km": distance,
                        "gross_wh_per_km": gross/distance, "regen_wh_per_km": regen/distance,
                        "net_wh_per_km": (gross-regen)/distance, "soc_drop_pp": readings[0][4]-readings[-1][4],
                        "samples": len(readings), "gaps": gaps, "unusable": absent[key]})
    pilot_seen = Counter()
    sign_probe, holdout = [], []
    for row in samples:
        key = row["car_group"]
        if pilot_seen[key] < 5:
            sign_probe.append(row)
            pilot_seen[key] += 1
        else:
            holdout.append(row)
    sign = 1 if sum(r["net_wh_per_km"]*r["soc_drop_pp"] for r in sign_probe) > 0 else -1
    if sign < 0:
        for row in holdout:
            row["net_wh_per_km"] *= -1
            row["gross_wh_per_km"], row["regen_wh_per_km"] = row["regen_wh_per_km"], row["gross_wh_per_km"]
    return {"vehicles_identified": len(leaf), "vehicles_evaluated": len({r["car_group"] for r in holdout}),
            "archive_sha256": checksum(archive), "static_sha256": checksum(base),
            "files": {name: checksum(extraction / name) for name in names},
            "input_trips_with_a_valid_sample": len(series), "rejections": dict(rejects), "trips": holdout,
            "current_multiplier_for_discharge": sign, "sign_development_trips":len(sign_probe),
            "sign_consistency": dict(Counter("agree" if row["net_wh_per_km"]*row["soc_drop_pp"] > 0
                                             else "zero_soc" if row["soc_drop_pp"] == 0 else "disagree" for row in holdout))}


def baseline_receipt(root):
    old = root / "results/final"
    bench = read(old / "benchmark_timings.json")["jobs"]
    cases = defaultdict(dict)
    for row in bench:
        if row["method"] in {"DART-EV", "FULL-K"}:
            local = next(r for r in row["rows"] if r["phase"] == "localized")
            cases[row["case"], row["repeat"]][row["method"]] = local["diff_ns"]+local["update_ns"]
    from .statistics import paired_ratio
    import yaml
    plan = yaml.safe_load((root / "configs/experiment.yaml").read_text())
    seed = {row["id"]: row["seed"] for row in plan["benchmark"]["cases"]}
    entries = [(seed[case], values["FULL-K"]/values["DART-EV"]) for (case, _), values in cases.items()]
    ratio = paired_ratio(entries, 427013, 5000)
    largest = max(bench, key=lambda row: row["arcs"])["case"]
    peak = {name: median(row["initial_peak_rss_bytes"]/2**20 for row in bench
                         if row["case"] == largest and row["method"] == name)
            for name in ("FULL-S", "DART-EV")}
    rows = list(csv.DictReader((old / "source/application_cases.csv").open(encoding="utf-8", newline="")))
    valid = [row for row in rows if row["status"] == "valid"]
    sample = next(row for row in valid if row["case_id"] == "validation-normal-1-R-1500-0")
    application = read(old / "application_plan.json")["plan"]
    matches = 0
    jobs = defaultdict(list)
    for row in bench:
        jobs[row["case"], row["repeat"]].append(row)
    for repeats in jobs.values():
        reference = {p["phase"]: p["thresholds_sha256"] for p in repeats[0]["rows"]}
        for other in repeats[1:]:
            matches += sum(reference[p["phase"]] == p["thresholds_sha256"] for p in other["rows"])
    simulator = load_sumo()
    return {
        "performance": ratio, "jobs": len(bench), "matched_phases": matches, "initial_working_set_mib": peak,
        "planned": len(rows), "valid": len(valid), "no_route": sum(row["status"] == "no_route" for row in rows),
        "false_infeasible": sum(row["predicted_feasible"] == "False" and row["experienced_feasible"] == "True" for row in valid),
        "arrival_medae_s": median(abs(float(row["arrival_error_s"])) for row in valid),
        "margin_medae_wh": median(abs(float(row["margin_error_wh"])) for row in valid),
        "padding_median_s": median(float(row["forecast_grid_padding_s"]) for row in valid),
        "roads": application["n_roads"], "turns": application["n_turns"],
        "states": application["updates"][0]["states"], "site_count": len(application["sites"]),
        "named_case": {"id": sample["case_id"], "elapsed_s": float(sample["actual_arrival_s"])-float(sample["issue_s"]),
                       "unrounded_s": float(sample["unrounded_model_motion_s"]),
                       "padding_s": float(sample["forecast_grid_padding_s"]),
                       "forecast_s": float(sample["predicted_arrival_s"])-float(sample["issue_s"])},
        "provenance": {"baseline_revision": "4f7779b3505c8fd471e4f6d546d878de08b48e40",
                       "output_manifest_sha256": checksum(old / "output_manifest.json"),
                       "sumo_sha256": checksum(simulator),
                       "sumo_version": subprocess.check_output([str(simulator),"--version"],text=True).splitlines()[0]},
    }
