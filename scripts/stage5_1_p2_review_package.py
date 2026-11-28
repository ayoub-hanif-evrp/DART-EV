#!/usr/bin/env python3
"""Package byte-identical raw P1 witnesses and P2 training measurements."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

P1_RUNS = (
    "draw1_rush_control", "draw1_rush_cutoff", "draw1_rush_site1", "draw1_rush_repeat",
    "draw1_rush_restored_control", "draw1_rush_restored_probe",
    "draw2_rush_restricted_control", "draw2_rush_restricted_cutoff", "draw2_rush_restricted_site1",
    "fixture_probe", "fixture_teleport", "fixture_censored",
)
PROBE = "stage5_1_probe"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def add_file(archive, name, source):
    info = ZipInfo(name, date_time=(2026, 11, 28, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    with archive.open(info, "w") as target, source.open("rb") as stream:
        shutil.copyfileobj(stream, target)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def build(root):
    base = root / "results/stage5_1"
    p2 = base / "p2"
    p2.mkdir(parents=True, exist_ok=True)
    raw = base / "raw"
    original_plan = raw / "p1-02/plan.json"
    p1 = read_json(original_plan)
    training = raw / "p2-design-v1/training"
    design = read_json(p2 / "candidate_design.json")
    compact = base / "integration_p1-02"
    declared = read_json(compact / "integration_audit.json")["run_manifest_sha256"]
    payload = {}
    cases = {}
    for name in P1_RUNS:
        spec = p1["runs"][name]
        directory = Path(spec["directory"])
        witness = directory / "manifest.json"
        manifest = read_json(witness)
        if file_hash(witness) != declared[name]:
            raise ValueError(f"P1 raw manifest changed for {name}")
        payload[f"p1/runs/{name}/manifest.json"] = witness
        for key, expected in manifest["outputs"].items():
            path = directory / key
            if file_hash(path) != expected:
                raise ValueError(f"P1 raw output changed for {name}/{key}")
            payload[f"p1/runs/{name}/{key}"] = path
        net, demand = Path(spec["net"]), Path(spec["demand"])
        payload[f"inputs/network/{net.name}"] = net
        payload[f"p1/demand/{demand.name}"] = demand
        cases[name] = {
            "run": f"p1/runs/{name}", "network": f"inputs/network/{net.name}", "demand": f"p1/demand/{demand.name}",
            "decision_s": spec["decision_s"], "horizon_s": spec["horizon_s"],
            "effective_seed": manifest["effective_seed"], "probe": manifest["identity"]["route"],
            "restored_from": f"p1/runs/{Path(spec['restore']).parent.name}/state.xml.gz" if spec["restore"] else None,
        }
    for source in design["training_sources"]:
        run_id = source["run"]
        directory = training / run_id
        for file, sha_key in (("edge_data.xml", "edge_data_sha256"), ("manifest.json", "manifest_sha256")):
            path = directory / file
            if file_hash(path) != source[sha_key]:
                raise ValueError(f"P2 source witness changed: {run_id}/{file}")
            payload[f"p2/training/{run_id}/{file}"] = path
        for file in ("run.sumocfg", "additional.xml", "events.jsonl", "vehroute.xml", "stdout.log", "stderr.log"):
            manifest = read_json(directory / "manifest.json")
            path = directory / file
            if file_hash(path) != manifest["outputs"][file]:
                raise ValueError(f"P2 raw output changed: {run_id}/{file}")
            payload[f"p2/training/{run_id}/{file}"] = path
    for draw in design["training_design_inputs"]["demand"]:
        payload[f"p2/demand/{draw}.rou.xml"] = training / "inputs" / f"{draw}.rou.xml"
    payload["p2/candidate_design.json"] = p2 / "candidate_design.json"
    payload["p2/execution_geometry.json"] = p2 / "execution_geometry.json"
    payload["p2/training_corridor_support.csv"] = p2 / "training_corridor_support.csv"
    payload["provenance.json"] = base / "provenance.json"

    index = {
        "schema": "stage5.1-p2-review-evidence-v1",
        "p1_source_plan_sha256": file_hash(original_plan),
        "p1_selected_runs": cases,
        "p2_training_runs": [row["run"] for row in design["training_sources"]],
        "members": {name: {"sha256": file_hash(path), "bytes": path.stat().st_size}
                    for name, path in sorted(payload.items())},
        "path_note": "The recorded SUMO commands and configs are original bytes. Rebind their file locations using this index before local replay.",
    }
    for name, path in payload.items():
        if not name.endswith((".xml.gz", ".net.xml")) and (
            b"C:\\Users\\" in path.read_bytes() or b"OneDrive - EMSI" in path.read_bytes()
        ):
            raise ValueError(f"portable package would include a workstation profile path in {name}")
    local = raw / "p2-design-v1/stage5_1_p2_review_evidence.zip"
    with ZipFile(local, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for name, path in sorted(payload.items()):
            add_file(archive, name, path)
        archive.writestr(ZipInfo("index.json", date_time=(2026, 11, 28, 0, 0, 0)),
                         json.dumps(index, indent=2, sort_keys=True) + "\n")
    result = verify(local)
    wrapper = {"archive_name": local.name, "local_relative_path": local.relative_to(root).as_posix(),
               "archive_bytes": local.stat().st_size, "archive_sha256": file_hash(local), "index": index}
    write_json(p2 / "review_evidence_index.json", wrapper)
    write_json(p2 / "review_witnesses.json", result)
    print(f"{local.name}: {local.stat().st_size:,} bytes ({len(index['members'])} checked entries)")


def verify(path):
    with ZipFile(path) as archive:
        index = json.loads(archive.read("index.json"))
        if sorted(archive.namelist()) != sorted(["index.json", *index["members"]]):
            raise ValueError("missing, duplicate, or unexpected archive entries")
        for member, metadata in index["members"].items():
            with archive.open(member) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != metadata["sha256"]:
                    raise ValueError(f"wrong archive checksum for {member}")
            if archive.getinfo(member).file_size != metadata["bytes"]:
                raise ValueError(f"wrong archive size for {member}")

        def raw(name, file):
            return archive.read(f"p1/runs/{name}/{file}")

        def events(name):
            return [json.loads(line) for line in raw(name, "events.jsonl").splitlines()]

        def probe(name):
            rows = ET.parse(io.BytesIO(raw(name, "tripinfo.xml"))).getroot().findall(f"tripinfo[@id='{PROBE}']")
            if len(rows) != 1:
                raise ValueError(f"expected one exact probe row in {name}")
            fields = ("id", "depart", "departLane", "departPos", "departDelay", "arrival", "arrivalLane", "arrivalPos", "duration", "vaporized")
            result = {key: rows[0].get(key) for key in fields}
            result["simulation_run"] = name
            return result

        def compare_cases(control, cutoff, route, t0):
            samples = [json.loads(raw(name, "samples.json"))["states"][str(t0)] for name in (control, cutoff, route)]
            prior = [[frame for frame in events(name) if frame["t"] <= t0] for name in (control, cutoff, route)]
            if samples[0] != samples[1] or samples[0] != samples[2] or prior[0] != prior[1] or prior[0] != prior[2]:
                raise ValueError(f"common pre-decision witness mismatch for {route}")
            attr = probe(route)
            actual = [float(attr[key]) for key in ("depart", "arrival", "duration", "departDelay")]
            if actual[1] - t0 != actual[2] + actual[3] or actual[1] - actual[0] != actual[2]:
                raise ValueError(f"trip clocks do not reconcile for {route}")
            return {"control": control, "cutoff": cutoff, "probe_tripinfo_attributes": attr,
                    "witnessed_predecision_frames": len(prior[0]), "predecision_state_match": True}

        matches = [
            compare_cases("draw1_rush_control", "draw1_rush_cutoff", "draw1_rush_site1", 900),
            compare_cases("draw2_rush_restricted_control", "draw2_rush_restricted_cutoff", "draw2_rush_restricted_site1", 900),
        ]
        continued = [row for row in events("draw1_rush_control") if 900 < row["t"] <= 1200]
        restored = events("draw1_rush_restored_control")
        divergence = [left["t"] for left, right in zip(continued, restored, strict=True) if left != right]
        if len(divergence) != 249 or divergence[0] != 912:
            raise ValueError("failed restore example disagrees with the raw event ledger")
        if not any(PROBE in event["teleport_start"] for event in events("fixture_teleport")):
            raise ValueError("fixture teleport was not observed")
        if probe("fixture_censored")["arrival"] != "-1.000":
            raise ValueError("censoring witness lacks the arrival sentinel")
        design = json.loads(archive.read("p2/candidate_design.json"))
        selected_edges = design["corridor"]["edges"]
        geometry = {}
        with archive.open("inputs/network/casablanca_real.net.xml") as stream:
            for _, node in ET.iterparse(stream, events=("end",)):
                if node.tag == "edge":
                    if node.get("id") in selected_edges:
                        lane = node.find("lane")
                        geometry[node.get("id")] = float(lane.get("length")), float(lane.get("speed"))
                    node.clear()
        if set(geometry) != set(selected_edges):
            raise ValueError("disruption geometry is missing from the packaged network")
        independently_measured = []
        for support in design["corridor"]["support"]:
            draw, cutoff = support["draw"], support["cutoff_s"]
            totals = {edge: [0, 0.0, 0.0, 0.0] for edge in selected_edges}
            with archive.open(f"p2/training/{draw}_{cutoff}/edge_data.xml") as stream:
                xml = ET.parse(stream).getroot()
            for interval in xml.findall("interval"):
                if cutoff - 300 <= float(interval.get("begin")) < float(interval.get("end")) <= cutoff:
                    for raw_edge in interval.findall("edge"):
                        if raw_edge.get("id") not in totals:
                            continue
                        value = totals[raw_edge.get("id")]
                        seconds = float(raw_edge.get("sampledSeconds", 0))
                        value[0] += int(raw_edge.get("entered", 0))
                        value[1] += seconds
                        value[2] += seconds * float(raw_edge.get("speed", 0))
                        value[3] += float(raw_edge.get("waitingTime", 0))
            seconds = sum(value[1] for value in totals.values())
            headroom = 0.0
            for edge, (_, sampled_s, weighted_speed, _) in totals.items():
                length, speed = geometry[edge]
                headroom += max(0.0, length / (0.35 * speed) - length / max(0.5, weighted_speed / sampled_s))
            stats = {
                "draw": draw, "cutoff_s": cutoff, "minimum_link_entries": min(val[0] for val in totals.values()),
                "vehicle_seconds": seconds, "weighted_speed_mps": sum(val[2] for val in totals.values()) / seconds,
                "halting_seconds_share": sum(val[3] for val in totals.values()) / seconds,
                "posted_cap_headroom_s": headroom,
            }
            for key in ("minimum_link_entries", "vehicle_seconds", "weighted_speed_mps", "halting_seconds_share",
                        "posted_cap_headroom_s"):
                if not math.isclose(stats[key], support[key], abs_tol=1e-8):
                    raise ValueError(f"P2 raw training support mismatch for {draw}/{cutoff}/{key}")
            independently_measured.append(stats)
        return {
            "status": "VERIFIED_PACKAGE", "verified_members": len(index["members"]),
            "matched_controls": matches, "repeated_probe_tripinfo_attributes": probe("draw1_rush_repeat"),
            "restored_probe_tripinfo_attributes": probe("draw1_rush_restored_probe"),
            "failed_restore_different_event_steps": len(divergence), "first_restore_difference_s": divergence[0],
            "fixture_teleport_tripinfo": probe("fixture_teleport"), "fixture_censoring_tripinfo": probe("fixture_censored"),
            "raw_p2_corridor_windows": independently_measured,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, metavar="ZIP")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.verify), indent=2, allow_nan=False))
    else:
        build(Path(__file__).resolve().parents[1])


if __name__ == "__main__":
    main()
