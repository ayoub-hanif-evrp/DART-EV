#!/usr/bin/env python3
"""Run only the existing synthetic integration fixture from a clean checkout."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml
from stage5_1_p5_archive import require, save, sha_file

from dart_ev.stage5_1.integration import _fixture_gate
from dart_ev.stage5_1.panel import fixture_specs
from dart_ev.stage5_1.simulator import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    scratch = args.scratch.resolve()
    scratch.mkdir(parents=True, exist_ok=False)
    config = Path("configs/stage5_1.yaml")
    selected = yaml.safe_load(config.read_text(encoding="utf-8"))
    options, vehicle = selected["integration"], selected["vehicle"]
    specs, metadata = fixture_specs(scratch, options, vehicle["profile"])
    outcomes = {name: run(spec, options, vehicle, version=selected["version"], protocol_hash=sha_file(config))
                for name,spec in specs.items()}
    result = _fixture_gate(specs, outcomes, options)
    save(args.report, {"phase": "P5_CLEAN_CHECKOUT_SYNTHETIC_FIXTURE", "model_fixture": metadata,
                       "simulator_processes": len(outcomes), "confirmatory_runs": 0, "checks": result["checks"],
                       "probe_statuses": {name: row["status"] for name,row in result["probe_outcomes"].items()},
                       "fixture_manifest_hashes": {name: sha_file(spec.directory/"manifest.json") for name,spec in specs.items()}})
    require(all(result["checks"].values()), "clean-checkout fixture checks failed")
    print("Verified", len(specs), "synthetic fixture runs; no P4 jobs", flush=True)


if __name__ == "__main__":
    main()
