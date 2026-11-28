#!/usr/bin/env python3
"""Write manipulation evidence without launching any SUMO process."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from dart_ev.paths import project_root
from dart_ev.stage5_1.evidence import write_json
from dart_ev.stage5_1.p3_manipulation import analyze_gate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_attempt", type=Path)
    options = parser.parse_args()
    result = analyze_gate(options.raw_attempt)
    directory = project_root() / "results/stage5_1/p3"
    write_json(directory / "manipulation_check.json", result)
    rows = []
    for row in result.get("manipulation_windows", []):
        paired = row["pairing"]["event"]
        r, u = (row["arms"][arm]["event"] for arm in ("R", "U"))
        rows.append({
            "draw": row["draw"], "cutoff_s": row["cutoff_s"], "qualifies": row["qualifies"], **row["criteria"],
            "recurring_full_passages": paired["valid_R"], "disrupted_full_passages": paired["valid_U"],
            "shared_passages": paired["shared_passages"], "median_paired_increase_s": paired["median_paired_increase_s"],
            "recurring_weighted_speed_mps": r["weighted_speed_mps"], "disrupted_weighted_speed_mps": u["weighted_speed_mps"],
            "event_speed_ratio": row["event_speed_ratio"],
        })
    if rows:
        with (directory / "manipulation_windows.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(result["status"], result["checks"], result.get("qualifying_draws_by_cutoff", {}))


if __name__ == "__main__":
    main()
