#!/usr/bin/env python3
"""Package sealed P4 simulator evidence for workspace and GitHub review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from stage5_1_p3_r1_archive import historical_inputs, indexed_tar, probe_witness, publishable, split
from stage5_1_p3_review import save

RAW = Path("results/stage5_1/raw/p4-confirmatory-v1")
COMPACT = Path("results/stage5_1/p4")


def package(raw, compact, full):
    plan = json.loads((raw / "plan.json").read_bytes())
    declared = plan["planned_runs"] + plan["planned_core"]
    attribution = ("Casablanca-SUMO v2.2 by Mehdi Attioui, DOI https://doi.org/10.5281/zenodo.21794792, CC BY 4.0. "
                   "The network incorporates OpenStreetMap data. The study retained OD routes and changed departure "
                   "times using seeded bounded jitter. Obtain the same network via its pinned checksum.\n").encode()
    payload = {"ATTRIBUTION.txt": attribution}
    payload.update({f"compact/{p.name}": p for p in compact.glob("*.json") if not p.name.endswith("archive_index.json")})
    payload.update({p.name: p for p in raw.glob("*.json")})
    payload.update({p.name: p for p in raw.glob("*.jsonl")})
    raw_samples = set()
    if full:
        payload.update(historical_inputs(Path("results/stage5_1/raw/p2-design-v1/training"), plan))
        input_paths = (raw / "inputs").glob("*.rou.xml")
    else:
        audit = json.loads((compact / "independent_numerical_verification.json").read_bytes())
        raw_samples = set(audit["sample_job_ids"])
        first = plan["staged_draws"][0]["id"]
        input_paths = [raw / "inputs" / f"{first}.rou.xml"]
        raw_samples.update(job["run"] for job in plan["planned_runs"] if job["draw"] == first and job["horizon_s"] == plan["cutoffs_s"][0])
        payload["REVIEW_SCOPE.txt"] = (
            "Exact stopped control outputs for the first draw, exact all recorded process manifests, "+
            "probe-only XML/samples/clock witnesses for the registered raw audit sample, and complete numeric inputs and outputs.\n"+
            "The full workspace archive holds all continuing controls, whole-network records, and every branch's originals.\n"
        ).encode()
    payload.update({f"inputs/{p.name}": p for p in input_paths})
    for item in declared:
        key = item["run"]
        folder = raw / "runs" / key
        if not folder.is_dir():
            continue
        for file in folder.iterdir():
            if file.is_file() and (full or file.name == "manifest.json" or (key in raw_samples and not item.get("route"))
                                   or (key in raw_samples and file.name in ("run.sumocfg", "additional.xml", "stderr.log"))):
                payload[f"runs/{key}/{file.name}"] = file
        if not full and key in raw_samples and item.get("route") and (folder / "samples.json").is_file():
            payload[f"runs/{key}/probe_witness.json"] = probe_witness(folder, key)
    if not full:
        publishable(payload)
    dest = raw / ("p4_full_raw_evidence.tar.gz" if full else "p4_review_witnesses.tar.xz")
    result = indexed_tar(dest, payload, mode="w:gz" if full else "w:xz")
    save(compact / ("full_archive_index.json" if full else "review_archive_index.json"), result)
    if not full:
        split(dest, compact / "archive_parts")
    print(dest.name, result["archive_bytes"], len(result["members"]), result["archive_sha256"], flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true")
    args = cli.parse_args()
    package(RAW, COMPACT, args.full)
