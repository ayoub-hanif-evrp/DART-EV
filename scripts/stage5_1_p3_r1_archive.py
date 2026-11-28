#!/usr/bin/env python3
"""Build an indexed P3-R1 raw archive and portable probe witness archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from stage5_1_p3_review import require, save, sha_file

PROBE = "stage5_1_probe"


def indexed_tar(dest, payload, *, mode="w:xz", preset=3):
    index = {}
    kwargs = {"preset": preset} if mode == "w:xz" else {"compresslevel": 3}
    with tarfile.open(dest, mode, **kwargs) as bundle:
        for key in sorted(payload, key=lambda name: (Path(name).name, name)):
            value = payload[key]
            if isinstance(value, Path):
                stat = value.stat()
                digest = sha_file(value)
                size = stat.st_size
                stream = value.open("rb")
            else:
                digest = hashlib.sha256(value).hexdigest()
                size = len(value)
                stream = BytesIO(value)
            member = tarfile.TarInfo(key)
            member.size = size
            with stream:
                bundle.addfile(member, stream)
            index[key] = {"sha256": digest, "bytes": size}
        content = json.dumps(index, sort_keys=True, indent=2).encode()
        member = tarfile.TarInfo("index.json")
        member.size = len(content)
        bundle.addfile(member, BytesIO(content))
    verify_tar(dest, index)
    return {"archive_name": dest.name, "archive_bytes": dest.stat().st_size, "archive_sha256": sha_file(dest), "members": index}


def verify_tar(path, expected=None):
    checksums, embedded = {}, None
    with tarfile.open(path, "r|*") as bundle:
        for member in bundle:
            require(member.isfile() and member.name not in checksums, f"invalid member {member.name}")
            with bundle.extractfile(member) as stream:
                if member.name == "index.json":
                    require(embedded is None, "duplicate embedded index")
                    embedded = json.load(stream)
                else:
                    checksums[member.name] = {"sha256": hashlib.file_digest(stream, "sha256").hexdigest(),
                                              "bytes": member.size}
    require(embedded == checksums and (expected is None or expected == checksums), "archive payload checksums differ")
    return len(checksums)


def probe_witness(directory, key):
    samples = json.loads((directory / "samples.json").read_bytes())
    probe = {}
    for name, tag in (("tripinfo.xml", "tripinfo"), ("vehroute.xml", "vehicle")):
        element = ET.parse(directory / name).find(f"{tag}[@id='{PROBE}']")
        probe[name] = ET.tostring(element, encoding="unicode").strip() if element is not None else None
    with (directory / "events.jsonl").open(encoding="utf-8") as stream:
        probe_events = []
        for line in stream:
            record = json.loads(line)
            fields = sorted(field for field in record if field != "t" and PROBE in record[field])
            if fields:
                probe_events.append([record["t"], fields])
    horizon = samples["states"][str(samples["end_s"])]
    payload = {"witness_run": key, "probe_record_xml": probe, "probe_event_steps": probe_events,
               "horizon_pending": PROBE in horizon["pending"], "horizon_present": PROBE in horizon["vehicles"],
               "endpoint_lanes": samples["endpoint_lanes"], "probe_trace": samples["probe_trace"],
               "probe_exposure_steps": samples.get("probe_exposure_steps", [])}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def check_probe_witnesses(path):
    count = Counter()
    with tarfile.open(path, "r|xz") as bundle:
        records = {member.name: json.load(bundle.extractfile(member)) for member in bundle
                   if member.name in ("plan.json", "compact/execution_outcomes.json")
                   or member.name.endswith(("/manifest.json", "/probe_witness.json"))}
        load = records.__getitem__
        plan = load("plan.json")
        rows = load("compact/execution_outcomes.json")["entries"]
        routes = {row["key"]: row for row in plan["routes"]}
        planned = {item["run"] for item in plan["planned_core"]}
        require(len(rows) == len(planned) and planned == {row["key"] for row in rows}, "portable panel differs from plan")
        for row in rows:
            key, outcome = row["key"], row["outcome"]
            if outcome is None:
                count["missing"] += 1
                continue
            witness = load(f"runs/{key}/probe_witness.json")
            trip = ET.fromstring(witness["probe_record_xml"]["tripinfo.xml"])
            manifest = load(f"runs/{key}/manifest.json")
            require(trip.get("id") == PROBE and witness["witness_run"] == key and manifest["execution_id"] == row["execution_id"],
                    f"wrong raw probe identity {key}")
            count[row["outcome_status"]] += 1
            if row["outcome_status"] == "invalid":
                continue
            departed, arrived = [[second for second, fields in witness["probe_event_steps"] if event in fields]
                                 for event in ("departed", "arrived")]
            require(not any(field.startswith("teleport") for _, fields in witness["probe_event_steps"] for field in fields),
                    "teleported witness presented as physical outcome")
            if row["outcome_status"] == "censored":
                require(Decimal(trip.get("arrival")) == -1, "wrong censor clock")
                require(not arrived and (witness["horizon_present"] or witness["horizon_pending"]), "censoring has no witness")
                continue
            observed = ET.fromstring(witness["probe_record_xml"]["vehroute.xml"])
            route = observed.find("route")
            ids = route.get("edges").split()
            values = list(map(Decimal, route.get("exitTimes").split()))
            require(observed.get("id") == PROBE and [edge for edge in ids if not edge.startswith(":")] == routes[row["route"]]["edges"]
                    and len(ids) == len(values) and sorted(values) == values, f"wrong portable route clock for {key}")
            depart, arrival, duration = [Decimal(trip.get(name)) for name in ("depart", "arrival", "duration")]
            times = [sample["t"] for sample in witness["probe_trace"]]
            require(len(departed) == len(arrived) == 1 and times and times[0] == departed[0] and 0 <= arrived[0] - times[-1] <= 1
                    and all(b - a == 1 for a, b in zip(times, times[1:])), "missing portable per-step probe evidence")
            require(1500 <= depart <= arrival <= 3300 and abs(arrival - depart - duration) <= 1 and abs(values[-1] - arrival) <= 1,
                    "portable in-motion and link exit clocks differ")
            require(float(duration) == outcome["duration_s"] and float(arrival - 1500) == outcome["request_to_arrival_s"],
                    "portable experienced loss differs")
            require(abs(Decimal(trip.get("departPos"))) <= Decimal("0.001")
                    and abs(Decimal(trip.get("arrivalPos")) - Decimal(str(witness["endpoint_lanes"][trip.get("arrivalLane")])))
                    <= Decimal("0.001"), "portable endpoint positions differ")
    return dict(count)


def historical_inputs(training, plan):
    payload = {}
    for row in plan["training"]:
        run = row["run"]
        folder = training / run
        demand_name = run.split("_")[0] + ".rou.xml"
        payload[f"historical/inputs/{demand_name}"] = training / "inputs" / demand_name
        manifest = json.loads((folder / "manifest.json").read_bytes())
        require(sha_file(folder / "manifest.json") == row["manifest_sha256"], f"historical manifest mismatch for {run}")
        payload[f"historical/{run}/manifest.json"] = folder / "manifest.json"
        for name in ("edge_data.xml", "events.jsonl", "samples.json", "vehroute.xml", "run.sumocfg"):
            payload[f"historical/{run}/{name}"] = folder / name
            require(sha_file(folder / name) == manifest["outputs"][name], f"historical checksum mismatch for {run}/{name}")
    return payload


def publishable(payload):
    for name, value in payload.items():
        data = value.read_bytes() if isinstance(value, Path) else value
        require(re.search(rb"(?i)([a-z]:[\\/]+users[\\/]|onedrive - emsi)", data) is None,
                f"private workstation path in {name}")


def build(raw, compact, output, training, *, full):
    plan = json.loads((raw / "plan.json").read_bytes())
    declared = plan["planned_runs"] + plan["planned_core"] + plan["planned_diagnostics"]
    payload = {"plan.json": raw / "plan.json", "ATTRIBUTION.txt": raw / "ATTRIBUTION.txt"}
    payload.update({f"compact/{path.name}": path for path in compact.glob("*.json") if not path.name.endswith("_index.json")})
    payload.update({path.name: path for path in raw.glob("*.json")})
    for input_file in (raw / "inputs").glob("*.rou.xml"):
        payload[f"inputs/{input_file.name}"] = input_file
    if full:
        payload.update(historical_inputs(training, plan))
    for item in declared:
        key = item["run"]
        directory = raw / "runs" / key
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path.is_file() and (full or path.name in ("manifest.json", "run.sumocfg", "additional.xml", "stderr.log")):
                payload[f"runs/{key}/{path.name}"] = path
        if not full and item.get("route") and (directory / "samples.json").exists():
            payload[f"runs/{key}/probe_witness.json"] = probe_witness(directory, key)
    if not full:
        payload["PORTABLE_SCOPE.txt"] = (
            "Each physical probe witness carries the exact trip and vehroute XML element attributes, event IDs/clocks, "
            "and lane and exposure samples. Primary run process manifests bind every original simulator output. "
            "Full background traces for all runs reside in the separate complete raw archive. "
            "The fresh gate archive contains exact no-probe raw SUMO records. The historical archive carries the four "
            "frozen 1440 s observation sources for independent forecast reconstruction.\n"
        ).encode()
        publishable(payload)
    index = indexed_tar(output, payload, mode="w:gz" if full else "w:xz")
    save(compact / ("full_raw_evidence_index.json" if full else "portable_witness_index.json"), index)
    print(output.name, index["archive_bytes"], "bytes", len(index["members"]), "individually verified members", flush=True)


def split(path, directory):
    directory.mkdir(parents=True, exist_ok=False)
    index = []
    with path.open("rb") as stream:
        for position, content in enumerate(iter(lambda: stream.read(800_000), b""), 1):
            name = f"part-{position:02d}"
            (directory / name).write_bytes(content)
            index.append({"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
    save(directory / "parts.json", {"archive_name": path.name, "archive_bytes": path.stat().st_size,
                                     "archive_sha256": sha_file(path), "parts": index})
    print(len(index), "transport parts")


def assemble(directory, output):
    transport = json.loads((directory / "parts.json").read_bytes())
    digest = hashlib.sha256()
    with output.open("xb") as stream:
        for number, part in enumerate(transport["parts"], 1):
            expected = f"part-{number:02d}"
            require(part["name"] == expected, "unexpected archive piece order")
            content = (directory / expected).read_bytes()
            require(len(content) == part["bytes"] and hashlib.sha256(content).hexdigest() == part["sha256"], expected)
            digest.update(content)
            stream.write(content)
    require(digest.hexdigest() == transport["archive_sha256"] and output.stat().st_size == transport["archive_bytes"],
            "reconstructed archive differs from the published digest")
    print(verify_tar(output), "archive members verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["full", "portable", "historical", "split", "assemble", "verify", "witnesses"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--parts", type=Path)
    parser.add_argument("--raw", type=Path, default=Path("results/stage5_1/raw/p3-r1-v1"))
    parser.add_argument("--compact", type=Path, default=Path("results/stage5_1/p3_r1"))
    parser.add_argument("--training", type=Path, default=Path("results/stage5_1/raw/p2-design-v1/training"))
    args = parser.parse_args()
    if args.operation == "split" and args.parts:
        split(args.archive, args.parts)
    elif args.operation == "assemble" and args.parts:
        assemble(args.parts, args.archive)
    elif args.operation == "verify":
        print(verify_tar(args.archive), "archive members verified")
    elif args.operation == "witnesses":
        print(verify_tar(args.archive), "archive members verified", check_probe_witnesses(args.archive))
    elif args.operation == "historical":
        plan_path = args.raw / "plan.json"
        payload = {**historical_inputs(args.training, json.loads(plan_path.read_bytes())),
                   "plan.json": plan_path, "ATTRIBUTION.txt": args.raw / "ATTRIBUTION.txt"}
        publishable(payload)
        index = indexed_tar(args.archive, payload, preset=7)
        save(args.compact / "historical_inputs_index.json", index)
        print(args.archive.name, index["archive_bytes"], "bytes", len(index["members"]), "verified members")
    elif args.operation in ("full", "portable"):
        build(args.raw, args.compact, args.archive, args.training, full=args.operation == "full")
    else:
        parser.error("the selected operation requires --parts")
