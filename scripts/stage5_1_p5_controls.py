#!/usr/bin/env python3
"""Recheck the descriptive manipulation with the standalone paired-control parser."""

import json
from pathlib import Path

from stage5_1_p3_review import independent
from stage5_1_p5_archive import require, save
from stage5_1_p5_raw import bind_file, keyed, load


if __name__ == "__main__":
    base = Path("results/stage5_1")
    raw, compact = base/"raw/p4-confirmatory-v1", base/"p4"
    index = load(compact/"full_archive_index.json")["members"]
    plan = load(bind_file(raw/"plan.json", "plan.json", index))
    ledger = bind_file(raw/"control_ledger.jsonl", "control_ledger.jsonl", index)
    records = keyed([json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()], "key")
    report = load(bind_file(compact/"manipulation_by_draw.json", "compact/manipulation_by_draw.json", index))
    review_flags = 0
    for row in report["draws"]:
        recurring, disrupted = (row["background_teleports"][arm]["teleport_fraction"] for arm in ("R","U"))
        review_flags += disrupted > 0.02 or disrupted-recurring > 0.01
    historic_gate = report["informational_qualification_count"] >= 2 and review_flags < 2
    compatibility = {"status": "PASS_MANIPULATION" if historic_gate else "STOP_MANIPULATION_FAILED",
                     "verified_control_manifests": records,"manipulation_windows": report["draws"]}

    def read(name):
        if name == "compact/manipulation_check.json":
            return json.dumps(compatibility).encode()
        return bind_file(raw/name, name, index).read_bytes()

    result = independent(read)
    result["pilot_rule_for_historical_comparison_only"] = result.pop("gate_passed")
    require(result["controls_verified"] == len(plan["planned_runs"]) and report["excluded_draws"] == [],
            "evaluation control coverage differs")
    result["evaluation_exclusions"] = []
    save(base/"p5/control_reconstruction.json", result)
    print("Reconstructed", result["controls_verified"], "controls and", len(result["window_rows"]), "descriptive draw windows", flush=True)
