"""Sheet-specific parser for Rouky & Bousouf daily travel-time / TTI tables.

Day sheets store:
- Distance (km)
- Travel real-time (min) for hours 0–23
- Travel Time Index (TTI) for hours 0–23 (published values; no unit guessing)

Expected: ~440 trajectories × 7 days × 24 TTI cells = 73,920 when complete.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from dart_ev.data.traffic_workbook import find_workbook
from dart_ev.paths import datasets_dir
from dart_ev.util.atomic_io import atomic_write_json
from dart_ev.util.hashing import sha256_file

logger = logging.getLogger(__name__)

DAY_SHEETS = [
    "Table 5. Monday",
    "Table 6. Tuesday",
    "Table 7. Wednesday",
    "Table. 8 Thursday",
    "Table. 9 Friday",
    "Table. 10 Saturday",
    "Table. 11 Sunday",
]

DAY_NAME = {
    "Table 5. Monday": "Monday",
    "Table 6. Tuesday": "Tuesday",
    "Table 7. Wednesday": "Wednesday",
    "Table. 8 Thursday": "Thursday",
    "Table. 9 Friday": "Friday",
    "Table. 10 Saturday": "Saturday",
    "Table. 11 Sunday": "Sunday",
}


def parse_day_sheet_tti(path: Path | None = None) -> dict[str, Any]:
    path = path or find_workbook()
    if path is None or not path.is_file():
        return {"status": "missing", "tti_value_count": 0}

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows_out: list[dict[str, Any]] = []
    sheet_stats: list[dict[str, Any]] = []
    tti_count = 0
    travel_count = 0
    missing_tti = 0
    invalid_tti = 0

    for sheet_name in DAY_SHEETS:
        if sheet_name not in book.sheetnames:
            sheet_stats.append({"sheet": sheet_name, "status": "missing"})
            continue
        ws = book[sheet_name]
        day = DAY_NAME[sheet_name]
        header_row_idx = None
        hour_row = None
        n_traj = 0
        n_tti = 0
        # Stream rows
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = list(row)
            if header_row_idx is None:
                if any(isinstance(v, str) and "Travel Time Index" in v for v in vals if v):
                    header_row_idx = i
                continue
            if hour_row is None:
                # next non-empty row after header should have hour indices
                hour_row = vals
                continue
            # Data rows: need origin index at col 3 and dest index at col 7, distance at 11
            o_idx = vals[3] if len(vals) > 3 else None
            d_idx = vals[7] if len(vals) > 7 else None
            dist = vals[11] if len(vals) > 11 else None
            if o_idx is None or d_idx is None:
                continue
            # Skip purely blank continuations without hours
            travel_hours = vals[12:36] if len(vals) > 12 else []
            tti_hours = vals[36:60] if len(vals) > 36 else []
            if not any(isinstance(v, (int, float)) for v in tti_hours + travel_hours):
                continue
            n_traj += 1
            o_lat = vals[5] if len(vals) > 5 else None
            o_lon = vals[6] if len(vals) > 6 else None
            d_lat = vals[9] if len(vals) > 9 else None
            d_lon = vals[10] if len(vals) > 10 else None
            commune = vals[1] if len(vals) > 1 else None
            for h in range(24):
                tt = travel_hours[h] if h < len(travel_hours) else None
                tti = tti_hours[h] if h < len(tti_hours) else None
                if isinstance(tt, (int, float)):
                    travel_count += 1
                if tti is None or tti == "":
                    missing_tti += 1
                    continue
                try:
                    tti_f = float(tti)
                except (TypeError, ValueError):
                    invalid_tti += 1
                    continue
                if not (tti_f == tti_f):  # NaN
                    missing_tti += 1
                    continue
                if tti_f <= 0:
                    invalid_tti += 1
                    continue
                tti_count += 1
                n_tti += 1
                rows_out.append(
                    {
                        "sheet": sheet_name,
                        "day": day,
                        "source_row": i,
                        "origin_index": o_idx,
                        "dest_index": d_idx,
                        "commune": commune,
                        "origin_lat": o_lat,
                        "origin_lon": o_lon,
                        "dest_lat": d_lat,
                        "dest_lon": d_lon,
                        "distance_km": dist,
                        "hour": h,
                        "travel_time_min": float(tt) if isinstance(tt, (int, float)) else None,
                        "tti": tti_f,
                        "cell_address_hint": f"{sheet_name}!row{i+1}_hour{h}",
                        "units_tti": "published_TTI_dimensionless",
                        "units_travel_time": "minutes",
                    }
                )
        sheet_stats.append(
            {
                "sheet": sheet_name,
                "day": day,
                "status": "ok",
                "trajectory_rows": n_traj,
                "tti_cells": n_tti,
                "header_row": header_row_idx,
            }
        )
    book.close()

    out_dir = datasets_dir() / "casablanca_traffic" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    tidy = out_dir / "tti_hourly_long.csv"
    if rows_out:
        pd.DataFrame(rows_out).to_csv(tidy, index=False)

    # Descriptive hourly medians (not SUMO calibration)
    descriptive = {}
    if rows_out:
        df = pd.DataFrame(rows_out)
        descriptive = {
            "tti_median_by_hour": df.groupby("hour")["tti"].median().round(4).to_dict(),
            "tti_median_by_day": df.groupby("day")["tti"].median().round(4).to_dict(),
            "n_unique_od_index_pairs": int(df.groupby(["origin_index", "dest_index"]).ngroups),
        }

    report = {
        "status": "ok" if tti_count >= 70000 else ("partial" if tti_count > 0 else "failed"),
        "workbook": str(path),
        "sha256": sha256_file(path),
        "expected_tti_values": 73920,
        "tti_value_count": tti_count,
        "travel_time_value_count": travel_count,
        "missing_tti_cells": missing_tti,
        "invalid_tti_cells": invalid_tti,
        "sheets": sheet_stats,
        "tidy_path": str(tidy) if rows_out else None,
        "descriptive": descriptive,
        "notes": [
            "TTI values are published sheet columns — no free-flow conversion guessed.",
            "Travel real-time units are minutes as labeled.",
            "Not used to calibrate SUMO edge times.",
            "Stage 1 OD sample remains Table-0 synthetic pairs, not these trajectories.",
        ],
    }
    return report


def run_workbook_tti_audit(force: bool = False) -> dict[str, Any]:
    out = Path("results/stage3/workbook_tti_audit.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.is_file() and not force:
        return json.loads(out.read_text(encoding="utf-8"))
    report = parse_day_sheet_tti()
    atomic_write_json(out, report)
    # merge into workbook_audit.json
    legacy = Path("results/stage3/workbook_audit.json")
    if legacy.is_file():
        old = json.loads(legacy.read_text(encoding="utf-8"))
        old["tti_reconstruction"] = {
            "tti_value_count": report.get("tti_value_count"),
            "status": report.get("status"),
            "tidy_path": report.get("tidy_path"),
        }
        atomic_write_json(legacy, old)
    return report
