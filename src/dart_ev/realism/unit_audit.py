"""Independent reconciliation of the decisive tick-to-Wh migration.

Parses the ORIGINAL deposited decisive datasets directly and checks the
corrected ``*_wh`` datasets field by field, recomputing every headline
statistic from the original rows.  Deliberately shares no code with the
publication summarizer or the migration script, so a systematic error in
either is caught here.  See docs/unit_correction.md.
"""

import hashlib
import json
from pathlib import Path
from statistics import median

SCALE = 10  # geographic ticks per Wh (configs/corrected_protocol.yaml)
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


def _div(value):
    if value is None:
        return None
    result = value / SCALE
    return int(result) if result == int(result) else result


def _expected(node, key=None):
    if key in DICT_KEYS and isinstance(node, dict):
        return {k: _div(v) for k, v in node.items()}
    if key in LIST_KEYS and isinstance(node, list):
        return [_div(v) for v in node]
    if isinstance(node, dict):
        if key in ("gap_first_wh", "gap_second_wh") and "median" in node:
            return {k: (_div(v) if k in ("median", "max") else v) for k, v in node.items()}
        return {k: _expected(v, k) for k, v in node.items()}
    if isinstance(node, list):
        return [_expected(v) for v in node]
    if key in SCALAR_KEYS:
        return _div(node)
    return node


def expected_corrected(original):
    return {k: _expected(v, k) for k, v in original.items()}


def _diff(expected, actual, path, errors):
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"{path}: expected object")
            return
        for key in expected:
            if key not in actual:
                errors.append(f"{path}.{key}: missing")
            else:
                _diff(expected[key], actual[key], f"{path}.{key}", errors)
        for key in actual:
            if key not in expected:
                errors.append(f"{path}.{key}: unexpected")
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            errors.append(f"{path}: list length mismatch")
            return
        for i, (a, b) in enumerate(zip(expected, actual)):
            _diff(a, b, f"{path}[{i}]", errors)
    elif expected != actual:
        errors.append(f"{path}: expected {expected!r}, found {actual!r}")


def compare_pair(original, corrected):
    """Errors for one (original, corrected) pair; corrected must carry units."""
    errors = []
    if not isinstance(corrected, dict) or "units" not in corrected:
        return ["missing units schema block"]
    units = corrected["units"]
    if units.get("energy_unit") != "Wh" or units.get("ticks_per_wh") != SCALE:
        errors.append(f"units schema declares {units.get('energy_unit')!r} at "
                      f"{units.get('ticks_per_wh')!r} ticks/Wh")
    payload = {k: v for k, v in corrected.items() if k != "units"}
    _diff(expected_corrected(original), payload, "$", errors)
    return errors


def recompute_statistics(rows):
    """Headline statistics recomputed from the original part-3 rows."""
    part3 = rows["part3"]
    gaps = [r["gap_first_wh"] for r in part3 if r["gap_first_wh"] is not None]
    gaps2 = [r["gap_second_wh"] for r in part3 if r["gap_second_wh"] is not None]
    coverage = [c for r in part3 for c in r["coverage"]]
    misses = [(r["origin"], r["phase"], r["menu"]) for r in part3 for c in r["coverage"]
              if c["menu_sites"] < c["exact_sites"]]
    spot = next(r for r in part3 if r["origin"] == "1499531393"
                and r["phase"] == "restriction" and r["menu"] == "static")
    return {
        "first_gap_cells": len(gaps), "first_gap_positive": sum(1 for g in gaps if g > 0),
        "first_gap_zero": sum(1 for g in gaps if g == 0),
        "first_gap_median_ticks": median(gaps), "first_gap_max_ticks": max(gaps),
        "second_gap_cells": len(gaps2),
        "second_gap_median_ticks": median(gaps2) if gaps2 else None,
        "coverage_cells": len(coverage), "miss_cells": len(misses),
        "miss_groups": sorted({f"{o}|{p}|{m}" for o, p, m in misses}),
        "refreshed_miss_cells": sum(1 for _, _, m in misses if m == "refreshed"),
        "diagnostic_exact_threshold_ticks": spot["exact_thresholds"]["0"],
    }


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_repository(source_dir):
    """Full reconciliation over a results/source directory."""
    source = Path(source_dir)
    errors, pairs = [], {}
    for original_name, corrected_name in PAIRS:
        original, corrected = _load(source / original_name), _load(source / corrected_name)
        pair_errors = compare_pair(original, corrected)
        errors += [f"{corrected_name}: {e}" for e in pair_errors]
        pairs[corrected_name] = {"source_sha256": _sha256(source / original_name),
                                 "corrected_sha256": _sha256(source / corrected_name),
                                 "errors": pair_errors}
    stats = recompute_statistics(_load(source / "decisive_rows.json"))
    summary = _load(source / "decisive_summary_wh.json")
    targets = {"first_gap_median_wh": 4.6, "first_gap_max_wh": 26.8, "second_gap_median_wh": 45.6}
    got = {"first_gap_median_wh": summary["part3"]["gap_first_wh"]["median"],
           "first_gap_max_wh": summary["part3"]["gap_first_wh"]["max"],
           "second_gap_median_wh": summary["part3"]["gap_second_wh"]["median"]}
    if got != targets:
        errors.append(f"headline targets mismatch: {got} != {targets}")
    if stats["diagnostic_exact_threshold_ticks"] != 14984:
        errors.append(f"diagnostic threshold {stats['diagnostic_exact_threshold_ticks']} != 14984 ticks")
    diagnostic = _load(source / "menu_diagnostic_wh.json")
    diag_targets = (diagnostic["initial_charge_wh"], diagnostic["routes"]["exact_threshold_wh"],
                    diagnostic["routes"]["menu_threshold_wh"])
    if diag_targets != (1608, 1498.4, 1517.4):
        errors.append(f"diagnostic targets mismatch: {diag_targets}")
    return {"statistics_from_originals": stats, "headline_wh": got,
            "pairs": pairs, "errors": errors}
