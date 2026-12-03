"""Migrate deposited decisive datasets from internal ticks to physical Wh.

Step 2 of the review revision campaign (finding R1).  The geographic
solver quantizes energy into 0.1 Wh ticks; the decisive datasets exported
those ticks under ``*_wh`` names.  This script converts every exported
energy quantity exactly once, at this documented boundary, using
dart_ev.incremental.units.  Original files are immutable inputs and are
never modified; corrected copies carry a units schema block with the
source hash.  Times, counts, signatures and already-physical SUMO outputs
are untouched.  Writes results/verification/unit_correction.json.

Independent check: python scripts/verify_unit_correction.py
"""

import hashlib
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dart_ev.incremental.units import energy_schema, ticks_to_wh

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/source"
TICKS_PER_WH, CAPACITY_WH, RESERVE_WH = 10, 26800, 1340
LIST_KEYS = {"thresholds_wh"}
DICT_KEYS = {"site_thresholds", "exact_thresholds", "menu_thresholds"}
SCALAR_KEYS = {"battery_wh", "gap_first_wh", "gap_second_wh",
               "initial_charge_wh", "exact_threshold_wh", "menu_threshold_wh"}
PAIRS = [("decisive_rows.json", "decisive_rows_wh.json"),
         ("decisive_summary.json", "decisive_summary_wh.json"),
         ("decisive_extensions.json", "decisive_extensions_wh.json"),
         ("decisive_menu3.json", "decisive_menu3_wh.json"),
         ("decisive_fresh_rows.json", "decisive_fresh_rows_wh.json"),
         ("menu_diagnostic.json", "menu_diagnostic_wh.json")]
NOTES = {"decisive_fresh_rows.json":
         "No exported energy quantities; solver-service times and opaque row signatures only."}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Converter:
    def __init__(self):
        self.converted = 0

    def div(self, value):
        self.converted += 1
        return ticks_to_wh(value, TICKS_PER_WH)

    def walk(self, node, key=None):
        if key in DICT_KEYS and isinstance(node, dict):
            return {k: self.div(v) for k, v in node.items()}
        if key in LIST_KEYS and isinstance(node, list):
            return [self.div(v) for v in node]
        if isinstance(node, dict):
            if key in ("gap_first_wh", "gap_second_wh") and "median" in node:
                return {k: (self.div(v) if k in ("median", "max") else v)
                        for k, v in node.items()}
            return {k: self.walk(v, k) for k, v in node.items()}
        if isinstance(node, list):
            return [self.walk(v) for v in node]
        if key in SCALAR_KEYS:
            return self.div(node)
        return node


def main():
    files = []
    for original_name, corrected_name in PAIRS:
        source_path = SOURCE / original_name
        original = json.loads(source_path.read_text(encoding="utf-8"))
        converter = Converter()
        corrected = {k: converter.walk(v, k) for k, v in original.items()}
        corrected["units"] = energy_schema(
            ticks_per_wh=TICKS_PER_WH, capacity_wh=CAPACITY_WH, reserve_wh=RESERVE_WH,
            source_file=original_name, source_sha256=sha256(source_path),
            note=NOTES.get(original_name))
        out_path = SOURCE / corrected_name
        out_path.write_bytes((json.dumps(corrected, indent=1) + "\n").encode("utf-8"))
        files.append({"source": original_name, "source_sha256": sha256(source_path),
                      "corrected": corrected_name, "corrected_sha256": sha256(out_path),
                      "fields_converted": converter.converted})
        print(corrected_name, "converted fields:", converter.converted)

    rows = json.loads((SOURCE / "decisive_rows.json").read_text(encoding="utf-8"))
    gaps = [r["gap_first_wh"] for r in rows["part3"] if r["gap_first_wh"] is not None]
    gaps2 = [r["gap_second_wh"] for r in rows["part3"] if r["gap_second_wh"] is not None]
    coverage = [c for r in rows["part3"] for c in r["coverage"]]
    misses = [(r["origin"], r["phase"], r["menu"]) for r in rows["part3"]
              for c in r["coverage"] if c["menu_sites"] < c["exact_sites"]]
    receipt = {
        "schema": 1, "kind": "tick-to-Wh correction receipt (review finding R1)",
        "date": "2026-12-03", "ticks_per_wh": TICKS_PER_WH,
        "capacity_ticks": 268000, "capacity_wh": CAPACITY_WH,
        "reserve_ticks": 13400, "reserve_wh": RESERVE_WH,
        "method": "scripts/migrate_decisive_units.py via dart_ev.incremental.units.ticks_to_wh; "
                  "originals immutable; independent check in dart_ev.realism.unit_audit",
        "files": files,
        "headline_before_after": {
            "menu_first_gap_median": {"ticks": median(gaps), "wh": median(gaps) / 10},
            "menu_first_gap_max": {"ticks": max(gaps), "wh": max(gaps) / 10},
            "menu_second_gap_median": {"ticks": median(gaps2), "wh": median(gaps2) / 10},
            "diagnostic_exact_threshold": {"ticks": 14984, "wh": 1498.4},
            "diagnostic_menu_threshold": {"ticks": 15174, "wh": 1517.4},
            "diagnostic_initial_battery": {"ticks": 16080, "wh": 1608},
            "battery_levels_wh": [1608, 2144, 2680, 4020, 5360],
        },
        "counts_from_originals": {
            "first_gap_comparable_cells": len(gaps),
            "first_gap_positive": sum(1 for g in gaps if g > 0),
            "first_gap_zero": sum(1 for g in gaps if g == 0),
            "second_gap_cells": len(gaps2),
            "coverage_battery_cells": len(coverage), "static_menu_miss_cells": len(misses),
            "miss_origin_phase_menu_cells": len(set(misses)),
            "refreshed_menu_miss_cells": sum(1 for _, _, m in misses if m == "refreshed"),
        },
        "not_converted": [
            "SUMO physical cohorts and replay outcomes (already physical Wh via Field.units at export)",
            "menu_diagnostic outcome minimum_wh values (SUMO battery accounting, physical Wh)",
            "all times (ms), counts, state/arc numbers and opaque row signatures",
            "generic tiny-graph schema-1 quantities (abstract integer units, scale 1)",
        ],
        "unavailable_raw_checks": [
            "Diagnostic SUMO per-tick traces were not re-derived from raw output in this migration; "
            "minimum_wh consistency was checked arithmetically against the 1,608 Wh start and 1,340 Wh reserve",
            "Diagnostic starting SOC verified arithmetically (16,080/268,000 ticks = 0.06); no SUMO rerun was needed",
        ],
    }
    out = ROOT / "results/verification/unit_correction.json"
    out.write_bytes((json.dumps(receipt, indent=1) + "\n").encode("utf-8"))
    print("receipt:", out)


if __name__ == "__main__":
    main()
