#!/usr/bin/env python3
"""Independently reparse and package the P3 no-probe manipulation evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from statistics import median
from tarfile import TarInfo, open as open_tar
from tempfile import TemporaryFile
from xml.etree import ElementTree as ET


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def recorded_vehicles(blob):
    result = {}
    for element in ET.fromstring(blob).findall("vehicle"):
        key = element.get("id")
        require(key and key not in result, "missing or repeated vehicle identity")
        result[key] = element
    return result


def raw_corridor_episodes(blob, demand, observation, span, passage, horizon):
    completed = {}
    for vid, vehicle in recorded_vehicles(blob).items():
        if vid not in observation["departed"] or vehicle.find("routeDistribution") is not None:
            continue
        children = vehicle.findall("route")
        if len(children) != 1:
            continue
        route = children[0]
        sequence = route.get("edges", "").split()
        external_at = [i for i, edge in enumerate(sequence) if not edge.startswith(":")]
        external = [sequence[i] for i in external_at]
        if external != demand[vid]:
            continue
        starts = [i for i in range(len(external) - len(passage) + 1) if external[i:i + len(passage)] == passage]
        if len(starts) != 1 or starts[0] == 0 or starts[0] + len(passage) == len(external):
            continue
        first = external_at[starts[0]] - 1
        last = external_at[starts[0] + len(passage) - 1]
        stamps = [Decimal(value) for value in route.get("exitTimes", "").split()]
        departure = Decimal(vehicle.get("depart", "-1"))
        if not departure.is_finite() or not 0 <= departure <= horizon or any(not stamp.is_finite() for stamp in stamps):
            continue
        if abs(observation["departed"][vid] - departure) > 1 or len(stamps) > len(sequence):
            continue
        valid = [stamp for stamp in stamps if stamp != -1]
        if stamps != [*sorted(valid), *([-1] * (len(stamps) - len(valid)))] or any(
            not departure <= stamp <= horizon for stamp in valid
        ):
            continue
        if last >= len(valid) or not departure <= stamps[first] < stamps[last] or not horizon - span < stamps[last] <= horizon:
            continue
        if vid in observation["teleport"] and observation["teleport"][vid] <= stamps[last] + 1:
            continue
        completed[vid] = stamps[last] - stamps[first]
    return completed


def raw_weighted_speed(blob, corridor, cutoff, window):
    touched = {}
    metric = []
    for interval in ET.fromstring(blob).findall("interval"):
        start, end = map(Decimal, (interval.attrib["begin"], interval.attrib["end"]))
        if cutoff - window <= start < end <= cutoff:
            require(start not in touched and end - start == 60, "duplicate or incomplete observation window")
            touched[start] = end
            for edge in interval.findall("edge"):
                if edge.get("id") in corridor:
                    support = Decimal(edge.attrib["sampledSeconds"])
                    if support > 0:
                        metric.append((support, Decimal(edge.attrib["speed"])))
    require(sorted(touched) == list(range(cutoff-window, cutoff, 60)), "missing complete raw edge bins")
    return sum(n * v for n, v in metric) / sum(n for n, _ in metric)


def independent(read):
    plan = json.loads(read("plan.json"))
    summary = json.loads(read("compact/manipulation_check.json"))
    gate = plan["thresholds"]
    limits = plan["event_lanes"]
    start, end = plan["event_timing_s"]
    horizon_end = plan["continuing_end_s"]
    declared = {row["run"]: row for row in plan["planned_runs"]}
    observed = {}
    roles = {}
    demand = {}
    for key, item in declared.items():
        prefix = f"runs/{key}"
        data = lambda file, prefix=prefix: read(f"{prefix}/{file}")
        doc = json.loads(data("manifest.json"))
        dem = item["demand"]
        if dem not in demand:
            generated = read(dem)
            demand[dem] = (
                hashlib.sha256(generated).hexdigest(),
                {vid: item.find("route").attrib["edges"].split() for vid, item in recorded_vehicles(generated).items()},
            )
        config = ET.fromstring(data("run.sumocfg"))
        clock = config.find("time/end").get("value")
        seed = item["behavior_seed"]
        header = data("tripinfo.xml").split(b"-->", 1)[0]
        require(doc["returncode"] == 0 and doc["error"] is None and doc["effective_seed"] == seed
                and doc["traci_protocol"] == 22 and doc["sumo_version"] == "1.28.0"
                and doc["argv"][doc["argv"].index("--seed") + 1] == str(seed)
                and f'<seed value="{seed}"/>'.encode() in header and b"sumo 1.28.0" in header
                and config.find("random_number/seed").get("value") == str(seed)
                and config.find("input/load-state") is None and len(demand[dem][1]) == 6000,
                f"unverified actual execution for {key}")
        require(doc["identity"]["route"] is None and doc["identity"]["state_sha256"] is None
                and doc["identity"]["network_sha256"] == plan["network_sha256"]
                and doc["identity"]["protocol_hash"] == plan["protocol_sha256"]
                and int(clock) == item["horizon_s"] and doc["identity"]["demand_sha256"] == demand[dem][0]
                and doc["identity"]["demand_seed"] == item["demand_seed"], f"unexpected control identity for {key}")
        require(hashlib.sha256(data("manifest.json")).hexdigest() == summary["verified_control_manifests"][key]["manifest_sha256"],
                f"manifest does not match compact result for {key}")
        require(set(doc["outputs"]) == {"run.sumocfg", "additional.xml", "tripinfo.xml", "vehroute.xml", "edge_data.xml",
                                        "lane_data.xml", "events.jsonl", "samples.json", "stdout.log", "stderr.log"},
                "wrong archived output set")
        for file, expected in doc["outputs"].items():
            require(hashlib.sha256(data(file)).hexdigest() == expected, f"SUMO witness changed for {key}/{file}")
        ledger = [json.loads(line) for line in data("events.jsonl").splitlines()]
        require(len(ledger) == item["horizon_s"], f"incomplete event ledger for {key}")
        event = {"departed": {}, "arrived": {}, "teleport": {}}
        for time, frame in enumerate(ledger, 1):
            require(time == frame["t"], "missing or repeated clock")
            for col in ("departed", "arrived", "teleport_start", "teleport_end"):
                group = frame[col]
                require(len(set(group)) == len(group) and set(group) <= demand[dem][1].keys(), "unplanned or duplicate vehicle")
                for vid in group:
                    if col.startswith("teleport"):
                        event["teleport"].setdefault(vid, time)
                    else:
                        require(vid not in event[col], f"repeated {col} record")
                        event[col][vid] = time
        snapshots = json.loads(data("samples.json"))
        require(snapshots["monitored_lane_ids"] == [lane["lane"] for lane in limits]
                and len(snapshots["lane_speed_trace"]) == item["horizon_s"], "incomplete intervention lane evidence")
        for time, sampled in enumerate(snapshots["lane_speed_trace"], 1):
            field = "restricted_mps" if item["arm"] == "U" and start < time <= end else "posted_mps"
            require(time == sampled["t"] and all(
                math.isclose(value, lane[field], rel_tol=0, abs_tol=1e-6)
                for value, lane in zip(sampled["speed_mps"], limits, strict=True)
            ), "lane limit changed unexpectedly")
        permissions = snapshots["lane_permission_snapshots"]
        require(all(row == permissions["0"] for row in permissions.values()), "lane permissions changed")
        observed[key] = event, ledger, snapshots["states"]
        roles[key] = demand[dem][1]

    published = {(row["draw"], row["cutoff_s"]): row for row in summary["manipulation_windows"]}
    verified = []
    flagged = 0
    for draw in plan["draws"]:
        r_name, u_name = [f"{draw}_{arm}_{horizon_end}" for arm in ("R", "U")]
        ref = observed[r_name][1][:start], observed[r_name][2][str(start - 1)]
        for arm in ("R", "U"):
            full = observed[f"{draw}_{arm}_{horizon_end}"]
            for cutoff in (*plan["cutoffs_s"], horizon_end):
                actual = observed[f"{draw}_{arm}_{cutoff}"]
                require((actual[1][:start], actual[2][str(start - 1)]) == ref, "pre-intervention state mismatch")
                require(actual[1] == full[1][:cutoff] and actual[2][str(cutoff)] == full[2][str(cutoff)],
                        "same-arm cutoff replay mismatch")
        rates = []
        for name in (r_name, u_name):
            data = observed[name][0]
            departed = sum(clock <= end for clock in data["departed"].values())
            rates.append(Decimal(sum(clock <= end for clock in data["teleport"].values())) / departed)
        flagged += rates[1] > Decimal("0.02") or rates[1] - rates[0] > Decimal("0.01")
        for cutoff in plan["cutoffs_s"]:
            windows = [f"{draw}_{arm}_{cutoff}" for arm in ("R", "U")]
            episodes = [
                raw_corridor_episodes(read(f"runs/{name}/vehroute.xml"), roles[name], observed[name][0],
                                      gate["observation_window_s"], plan["event_edges"], cutoff)
                for name in windows
            ]
            speeds = [raw_weighted_speed(read(f"runs/{name}/edge_data.xml"), plan["event_edges"],
                                         cutoff, gate["observation_window_s"]) for name in windows]
            common = episodes[0].keys() & episodes[1].keys()
            delta = median(episodes[1][vid] - episodes[0][vid] for vid in common) if common else None
            ratio = speeds[1] / speeds[0]
            match = published[draw, cutoff]
            match_ids = {row["id"]: (Decimal(str(row["R_s"])), Decimal(str(row["U_s"])))
                         for row in match["pairing"]["event"]["matched_passages"]}
            require(match_ids == {vid: (episodes[0][vid], episodes[1][vid]) for vid in common}
                    and (float(delta) if delta is not None else None) == match["pairing"]["event"]["median_paired_increase_s"]
                    and math.isclose(float(ratio), match["event_speed_ratio"], abs_tol=1e-10),
                    f"raw numerical mismatch for {draw}/{cutoff}")
            passes = len(common) >= 5 and delta is not None and delta >= 25 and ratio <= Decimal("0.80")
            require(passes == match["qualifies"], "independent gate classification differs")
            verified.append({"draw": draw, "cutoff_s": cutoff, "pairs": len(common),
                             "median_duration_increase_s": float(delta) if delta is not None else None,
                             "speed_ratio_U_to_R": float(ratio), "qualifies": passes})
    qualifying = Counter(row["cutoff_s"] for row in verified if row["qualifies"])
    verifier_gate = all(qualifying[key] >= 2 for key in plan["cutoffs_s"]) and flagged < 2
    require(verifier_gate == (summary["status"] == "PASS_MANIPULATION"), "independent gate verdict differs")
    return {"status": "VERIFIED_RAW_CONTROL_EVIDENCE", "controls_verified": len(declared),
            "window_rows": verified, "teleport_review_flagged_draws": flagged,
            "qualifying_by_cutoff": {str(cutoff): qualifying[cutoff] for cutoff in plan["cutoffs_s"]},
            "gate_passed": verifier_gate}


def verify_archive(path):
    with open_tar(path, "r|xz") as archive, TemporaryFile() as spool:
        offsets = {}
        checksums = {}
        for member in archive:
            require(member.isfile() and member.name not in offsets, f"invalid archive member: {member.name}")
            offset = spool.tell()
            digest = hashlib.sha256()
            with archive.extractfile(member) as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    spool.write(chunk)
                    digest.update(chunk)
            size = spool.tell() - offset
            require(size == member.size, f"member size mismatch: {member.name}")
            offsets[member.name] = (offset, size)
            if member.name != "index.json":
                checksums[member.name] = {"bytes": size, "sha256": digest.hexdigest()}

        def read(name):
            offset, size = offsets[name]
            spool.seek(offset)
            return spool.read(size)

        index = json.loads(read("index.json"))
        require(index == checksums, "archive member list, sizes or checksums do not match the index")
        result = independent(read)
        return {**result, "verified_archive_members": len(index), "archive_bytes": path.stat().st_size}


def assemble_archive(directory, archive):
    manifest = json.loads((directory / "parts.json").read_bytes())
    payload = []
    for position, part in enumerate(manifest["parts"], 1):
        name = f"part-{position:02d}"
        require(name == part["name"], "archive parts are out of order")
        content = (directory / name).read_bytes()
        require(len(content) == part["bytes"] and hashlib.sha256(content).hexdigest() == part["sha256"],
                f"incorrect size or checksum for {name}")
        payload.append(content)
    content = b"".join(payload)
    require(len(content) == manifest["archive_bytes"]
            and hashlib.sha256(content).hexdigest() == manifest["archive_sha256"], "assembled archive does not match")
    with archive.open("xb") as destination:
        destination.write(content)
    return verify_archive(archive)


def package(raw, output, archive):
    plan = json.loads((raw / "plan.json").read_bytes())
    attribution = raw / "ATTRIBUTION.txt"
    attribution.write_text(
        "P3 synthetic traffic controls\n"
        "The generated demand is derived from Casablanca-SUMO v2.2 by Mehdi Attioui.\n"
        "Source DOI: https://doi.org/10.5281/zenodo.21794792\n"
        "Source license: https://creativecommons.org/licenses/by/4.0/\n"
        "The study retained all source OD routes and changed departure times by seeded jitter.\n"
        "The pinned network derives from OpenStreetMap data, https://www.openstreetmap.org/copyright.\n"
        "For new simulations recover the network using the DOI and verify plan.json's network_sha256.\n"
        "The original SUMO commands contain process-local ports and relative file paths.\n"
        "The raw checker opens the archived inputs and outputs directly. It does not need the network file.\n",
        encoding="utf-8",
    )
    payload = {"plan.json": raw / "plan.json",
               "ATTRIBUTION.txt": attribution,
               "compact/manipulation_check.json": output / "manipulation_check.json",
               "compact/manipulation_windows.csv": output / "manipulation_windows.csv",
               "control_resource_use.json": raw / "control_resource_use.json",
               "control_execution_status.json": raw / "control_execution_status.json"}
    for row in plan["planned_runs"]:
        name = row["run"]
        directory = raw / "runs" / name
        manifest = json.loads((directory / "manifest.json").read_bytes())
        payload[row["demand"]] = raw / row["demand"]
        for key in ("manifest.json", *manifest["outputs"]):
            payload[f"runs/{name}/{key}"] = directory / key
    index = {key: {"bytes": path.stat().st_size, "sha256": sha_file(path)} for key, path in sorted(payload.items())}
    for path in payload.values():
        require(re.search(rb"(?i)([a-z]:[\\/]+users[\\/]|onedrive - emsi)", path.read_bytes()) is None,
                f"review evidence contains a private workstation path in {path.name}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    records = json.dumps(index, indent=2, sort_keys=True).encode("utf-8")
    with open_tar(archive, "w:xz", preset=7) as bundle:
        for name in sorted([*payload, "index.json"], key=lambda name: (Path(name).name, name)):
            member = TarInfo(name)
            member.size = len(records) if name == "index.json" else index[name]["bytes"]
            with BytesIO(records) if name == "index.json" else payload[name].open("rb") as stream:
                bundle.addfile(member, stream)
    report = verify_archive(archive)
    save(output / "review_evidence_index.json", {"archive_sha256": sha_file(archive), "archive_name": archive.name,
                                                  "archive_bytes": archive.stat().st_size, "members": index})
    save(output / "independent_raw_control_audit.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--assemble", type=Path)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/stage5_1/p3"))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify_archive(args.verify), indent=2, allow_nan=False))
    elif args.assemble and args.archive:
        print(json.dumps(assemble_archive(args.assemble, args.archive), indent=2, allow_nan=False))
    elif args.raw and args.archive:
        print(json.dumps(package(args.raw, args.output, args.archive), indent=2, allow_nan=False))
    else:
        parser.error("provide --verify or pair --archive with --assemble or --raw")
