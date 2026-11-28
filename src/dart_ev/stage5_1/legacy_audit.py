"""Read-only forensic audit of archived Stage 5 results."""

from __future__ import annotations

import csv
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from dart_ev.stage5.analyze import destination_balanced_mae, destination_cluster_bootstrap
from dart_ev.network.graph import load_net_path

from .evidence import file_hash, number, unique_xml, write_json
from .measurement import soc_thresholds


def _csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _index(rows: list[dict], keys: tuple[str, ...]) -> dict[tuple, dict]:
    result = {}
    for row in rows:
        key = tuple(row[field] for field in keys)
        if not all(key) or key in result:
            raise ValueError(f"invalid or duplicate historical key {key}")
        result[key] = row
    return result


def seed_audit(base: Path) -> dict:
    keys = ("scenario", "requested_dep_s", "origin_edge", "path_hash")
    measures = ("duration_s", "insertion_delay_s", "depart_actual", "arrival_actual", "probe_energy_kwh")
    panels = {}
    for name in ("calibration", "primary_test", "spatial_test"):
        rows = _csv(base / name / "probe_results.csv")
        _index(rows, ("probe_id",))
        seeds = sorted({row["seed"] for row in rows})
        groups = [_index([row for row in rows if row["seed"] == seed], keys) for seed in seeds]
        summary = {
            "rows": len(rows),
            "rows_per_seed": dict(zip(seeds, map(len, groups), strict=True)),
            "completed_with_blank_teleport": sum(row["completed"] == "True" and not row["teleported"] for row in rows),
        }
        if len(groups) == 2:
            first, second = groups
            common = sorted(first.keys() & second.keys())
            summary["cross_seed_matches"] = len(common)
            summary["equals_all_measures"] = sum(
                all(number(first[key][col]) == number(second[key][col]) for col in measures) for key in common
            )
            summary["equal_by_measure"] = {
                col: sum(number(first[key][col]) == number(second[key][col]) for key in common)
                for col in measures
            }
        panels[name] = summary
    return {"status": "PROVISIONAL_INVALID_FOR_CLAIMED_MATCHED_REPLICATION", "panels": panels}


def interference_audit(directory: Path) -> tuple[list[dict], dict]:
    sample = _csv(directory / "interference_sample.csv")
    old = _index(_csv(directory / "interference_paired.csv"), ("probe_id",))
    rows = []
    used_xml = {}
    for scenario in sorted({row["scenario"] for row in sample}):
        bat_file = directory / "batched" / scenario / f"probe_{scenario}_tripinfo.xml"
        bat = unique_xml(bat_file, "tripinfos", "tripinfo")
        used_xml[bat_file.relative_to(directory).as_posix()] = file_hash(bat_file)
        for index, row in enumerate(row for row in sample if row["scenario"] == scenario):
            probe_id = f"intf_{row['execution_id'].removeprefix('exec_')}_{row['path_hash'][:8]}"
            historical = old.pop((probe_id,))
            isolated_file = directory / "isolated" / scenario / f"t{index}" / f"probe_{scenario}_tripinfo.xml"
            isolated_rows = unique_xml(isolated_file, "tripinfos", "tripinfo")
            exact = isolated_rows[probe_id]
            first = next(iter(isolated_rows.values()))
            bat_duration, iso_duration = number(bat[probe_id].attrib["duration"]), number(exact.attrib["duration"])
            used_xml[isolated_file.relative_to(directory).as_posix()] = file_hash(isolated_file)
            if (
                number(historical["batched_duration_s"]) != bat_duration
                or number(historical["isolated_duration_s"]) != number(first.attrib["duration"])
            ):
                raise ValueError(f"historical published values differ from first-row reproduction for {probe_id}")
            rows.append({
                "scenario": scenario, "probe_id": probe_id, "path_hash": row["path_hash"],
                "batched_s": bat_duration, "archived_isolated_s": number(first.attrib["duration"]),
                "archived_first_id": first.attrib["id"], "exact_id_isolated_s": iso_duration,
                "archived_abs_diff_s": number(historical["abs_diff_s"]), "corrected_abs_diff_s": abs(bat_duration - iso_duration),
            })
    if old:
        raise ValueError("unaccounted historical interference assignments")
    deltas = [row["corrected_abs_diff_s"] for row in rows]
    return rows, {
        "pair_count": len(rows), "xml_count": len(used_xml), "xml_sha256": used_xml,
        "archived_median_abs_s": median(row["archived_abs_diff_s"] for row in rows),
        "corrected_median_abs_s": median(deltas),
        "corrected_p90_abs_s": float(np.percentile(deltas, 90)),
        "corrected_max_abs_s": max(deltas), "corrected_over_30_s": sum(delta > 30 for delta in deltas),
        "corrected_abs_by_scenario": {
            scenario: [r["corrected_abs_diff_s"] for r in rows if r["scenario"] == scenario]
            for scenario in sorted({row["scenario"] for row in rows})
        },
    }


def soc_audit(path: Path, net: Path, vehicle: dict) -> dict:
    rows = [r for r in _csv(path) if r["site_edge"] and r["status"] == "ok"
            and r["E_fast_kwh"] and r["E_min_kwh"] and r["soc_fast"] and r["soc_min"]]
    corrected = [
        soc_thresholds(
            number(row["E_min_kwh"]), number(row["E_fast_kwh"]),
            capacity_kwh=vehicle["usable_capacity_kwh"], reserve_soc=vehicle["reserve_soc"],
            departure_soc=vehicle["departure_soc"], tolerance=vehicle["soc_tolerance"],
        )
        for row in rows
    ]
    for row, corr in zip(rows, corrected, strict=True):
        for col in ("soc_min", "soc_fast"):
            if not math.isclose(number(row[col]) - corr[col], vehicle["departure_soc"], abs_tol=1e-12):
                raise ValueError(f"legacy reserve offset cannot be reproduced for {row['site_id']}")
    origins = {row["dest_edge"] for row in rows}
    lengths = {}
    for _, edge in ET.iterparse(net, events=("end",)):
        if edge.tag == "edge":
            if edge.get("id") in origins:
                lengths[edge.get("id")] = number(edge.find("lane").attrib["length"])
            edge.clear()
    if origins != lengths.keys():
        raise ValueError("missing origin edge in verified network")
    origin_inclusive = [
        soc_thresholds(
            number(row["E_min_kwh"]) + vehicle["alpha_kwh_per_km"] * lengths[row["dest_edge"]] / 1000,
            number(row["E_fast_kwh"]) + vehicle["alpha_kwh_per_km"] * lengths[row["dest_edge"]] / 1000,
            capacity_kwh=vehicle["usable_capacity_kwh"], reserve_soc=vehicle["reserve_soc"],
            departure_soc=vehicle["departure_soc"], tolerance=vehicle["soc_tolerance"],
        )
        for row in rows
    ]
    return {
        "status": "ARITHMETIC_ONLY_LEGACY_GEOMETRY", "n": len(rows),
        "capacity_kwh": vehicle["usable_capacity_kwh"], "reserve_soc": vehicle["reserve_soc"],
        "departure_soc": vehicle["departure_soc"],
        "available_kwh": vehicle["usable_capacity_kwh"] * (vehicle["departure_soc"] - vehicle["reserve_soc"]),
        "classes": dict(Counter(r["classification"] for r in corrected)),
        **{col: {metric: fn(r[col] for r in corrected) for metric, fn in (("median", median), ("max", max))}
           for col in ("soc_min", "soc_fast")},
        "origin_inclusive_regeneration": {
            "network_sha256": file_hash(net), "origin_count": len(origins), "full_origin_and_terminal_edges": True,
            "classes": dict(Counter(row["classification"] for row in origin_inclusive)),
            **{col: {metric: fn(row[col] for row in origin_inclusive) for metric, fn in (("median", median), ("max", max))}
               for col in ("soc_min", "soc_fast")},
        },
    }


def statistics_audit(base: Path) -> dict:
    keys = ("seed", "scenario", "departure_s", "dest_edge")
    planned = _index(_csv(base / "planned_cases_br_subset.csv"), keys)
    contrast = _index(_csv(base / "primary_test" / "policy_contrasts.csv"), keys)
    matched = [key for key, row in contrast.items() if row["BR_T2_request_arrival_s"]]
    if set(matched) - planned.keys():
        raise ValueError("unexpected BR outcome outside its frozen planned subset")
    archived = json.loads((base / "gates_v5.json").read_text(encoding="utf-8"))
    errors = pd.read_csv(base / "analysis" / "route_errors_primary_test.csv")
    f1 = errors.loc[errors["estimator"].eq("F1")]
    _index(f1.to_dict("records"), ("execution_key",))
    corrected = destination_cluster_bootstrap(f1, destination_balanced_mae, seed=20261201)
    expected = archived["diagnosis_screen"]["bootstrap_f1_dest_mae"]
    return {
        "status": "DESCRIPTIVE_AUDIT_ON_PROVISIONAL_HISTORICAL_LABELS",
        "archived_verdict": archived["measurement_verdict"],
        "legacy_gates_reopened": False, "all_planned_cases": len(contrast), "br_planned_cases": len(planned),
        "br_observed_paired_cases": len(matched),
        "archived_f1_bootstrap": expected, "multiplicity_corrected_f1_bootstrap": corrected,
    }


def audit_baseline(root: Path, output: Path, config: dict) -> dict:
    base = root / "results" / "stage5"
    rows, interference = interference_audit(base / "diagnostic" / "interference")
    source_files = [
        base / name / "probe_results.csv" for name in ("calibration", "primary_test", "spatial_test")
    ] + [base / name for name in (
        "critical_soc.csv", "gates_v5.json", "planned_cases_br_subset.csv", "primary_test/policy_contrasts.csv",
        "analysis/route_errors_primary_test.csv", "diagnostic/interference/interference_sample.csv",
        "diagnostic/interference/interference_paired.csv",
    )]
    summary = {
        "baseline_commit": config["baseline_commit"],
        "historical_inputs": {p.relative_to(root).as_posix(): file_hash(p) for p in source_files},
        "seed_and_teleport": seed_audit(base), "interference": interference,
        "soc": soc_audit(base / "critical_soc.csv", load_net_path(), config["vehicle"]),
        "statistics": statistics_audit(base),
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / "interference_exact_ids.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(output / "historical_audit.json", summary)
    return summary
