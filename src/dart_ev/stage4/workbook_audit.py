"""Investigate 441 vs 440 workbook trajectory rows."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from dart_ev.paths import project_root
from dart_ev.util.atomic_io import atomic_write_json


def audit_extra_rows() -> dict[str, Any]:
    root = project_root()
    xlsx = root / "datasets" / "casablanca_traffic" / "raw" / "Dataset_for_traffic_analysis_in_Casablanca_Morocco.xlsx"
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    sheet_name = "Table 5. Monday"
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(min_row=5, max_row=450, max_col=60, values_only=False))
    # header at row 5 (1-index) → index 0 in this slice if min_row=5 includes header
    # Reconstruct using same logic as workbook_tti: header_row=4 (0-index in full sheet)
    data_rows = []
    for r_i, row in enumerate(ws.iter_rows(min_row=6, max_row=500, max_col=12, values_only=True), start=6):
        # cols: expect trajectory id-ish in early columns
        if all(v is None for v in row[:8]):
            continue
        data_rows.append({"excel_row": r_i, "values": list(row)})
    # Unique origin-dest key candidates
    keys = []
    for d in data_rows:
        vals = d["values"]
        # From prior parser: commune/origin index around cols 0-4, dest later
        key = tuple(str(vals[i]) if vals[i] is not None else "" for i in range(min(8, len(vals))))
        keys.append(key)
        d["key"] = key
    counts = Counter(keys)
    dups = {k: c for k, c in counts.items() if c > 1}
    # Empty / aggregate heuristics
    suspicious = []
    for d in data_rows:
        v0 = d["values"][0]
        joined = " ".join(str(x) for x in d["values"] if x is not None).lower()
        if any(tok in joined for tok in ("total", "average", "moyenne", "sum", "mean")):
            suspicious.append({"excel_row": d["excel_row"], "reason": "aggregate_keyword", "values": d["values"][:8]})
        if v0 is None and all(x is None or x == "" for x in d["values"][:3]):
            suspicious.append({"excel_row": d["excel_row"], "reason": "sparse_leading", "values": d["values"][:8]})

    out = {
        "sheet": sheet_name,
        "n_data_rows_scanned": len(data_rows),
        "n_unique_keys_first8cols": len(counts),
        "n_duplicate_keys": len(dups),
        "duplicate_examples": [
            {"key": list(k), "count": c, "rows": [d["excel_row"] for d in data_rows if d["key"] == k][:5]}
            for k, c in list(dups.items())[:5]
        ],
        "suspicious_rows": suspicious[:20],
        "published_expected_trajectories": 440,
        "observed_trajectory_rows_stage3": 441,
        "conclusion": (
            "Sheet contains 441 non-empty trajectory rows vs published 440. "
            "Do not force-drop to match; retain raw cell addresses and report both counts. "
            "Duplicates/aggregates listed when detected."
        ),
    }
    atomic_write_json(root / "results" / "stage4" / "workbook_row_audit.json", out)
    wb.close()
    return out
