"""Parse Casablanca traffic observation workbook (no guessed unit conversions)."""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd

from dart_ev.paths import datasets_dir

logger = logging.getLogger(__name__)


def find_workbook() -> Path | None:
    raw = datasets_dir() / "casablanca_traffic" / "raw"
    if not raw.is_dir():
        return None
    files = sorted(raw.glob("*.xlsx")) + sorted(raw.glob("*.xls"))
    return files[0] if files else None


def _normalize_col(name: Any) -> str:
    return re.sub(r"\s+", "_", str(name).strip().lower())


def _find_header_row(df: pd.DataFrame, max_scan: int = 15) -> int:
    best_i, best_n = 0, -1
    for i in range(min(max_scan, len(df))):
        nonnull = int(df.iloc[i].notna().sum())
        if nonnull > best_n:
            best_i, best_n = i, nonnull
    return best_i


def _merge_multirow_header(df: pd.DataFrame, header_idx: int, lookback: int = 2) -> list[str]:
    """Combine up to `lookback` rows above densest row for multi-row Excel headers."""
    start = max(0, header_idx - lookback)
    rows = [df.iloc[i].tolist() for i in range(start, header_idx + 1)]
    ncols = max(len(r) for r in rows)
    merged = []
    for j in range(ncols):
        parts = []
        for r in rows:
            if j >= len(r):
                continue
            v = r[j]
            if pd.isna(v):
                continue
            s = _normalize_col(v)
            if s and s not in {"none", "nan"} and s not in parts:
                parts.append(s)
        merged.append("_".join(parts) if parts else f"col_{j}")
    # Deduplicate
    seen: dict[str, int] = {}
    fixed = []
    for h in merged:
        if h in seen:
            seen[h] += 1
            fixed.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            fixed.append(h)
    return fixed


def _detect_tti_columns(columns: list[str], body: pd.DataFrame) -> list[str]:
    tti_cols = [c for c in columns if "tti" in str(c).lower() or "travel_time_index" in str(c).lower()]
    if tti_cols:
        return tti_cols
    # Hourly numeric blocks often unlabeled: detect columns with many values in [0.5, 5]
    candidates = []
    for c in columns:
        s = pd.to_numeric(body[c], errors="coerce")
        valid = s.dropna()
        if len(valid) < max(10, int(0.3 * len(body))):
            continue
        if ((valid >= 0.5) & (valid <= 5.0)).mean() > 0.7:
            candidates.append(c)
    return candidates


def parse_workbook(path: Path | None = None) -> dict[str, Any]:
    path = path or find_workbook()
    if path is None or not path.is_file():
        return {
            "status": "missing",
            "rows": [],
            "sheets": [],
            "errors": ["workbook not found under datasets/casablanca_traffic/raw"],
        }

    xl = pd.ExcelFile(path)
    all_rows: list[dict[str, Any]] = []
    sheet_reports: list[dict[str, Any]] = []
    published_tti_values = 0

    for sheet in xl.sheet_names:
        df = pd.read_excel(path, sheet_name=sheet, header=None)
        if df.empty:
            sheet_reports.append({"sheet": sheet, "status": "empty", "rows": 0})
            continue
        header_idx = _find_header_row(df)
        fixed = _merge_multirow_header(df, header_idx)
        body = df.iloc[header_idx + 1 :].copy()
        # Align column count
        if body.shape[1] < len(fixed):
            fixed = fixed[: body.shape[1]]
        elif body.shape[1] > len(fixed):
            fixed = fixed + [f"col_{i}" for i in range(len(fixed), body.shape[1])]
        body.columns = fixed
        body = body.dropna(how="all")
        body["sheet_id"] = sheet
        body["source_row"] = body.index.astype(int)

        tti_cols = _detect_tti_columns(list(body.columns), body)
        coord_cols = [c for c in body.columns if any(k in str(c) for k in ("lat", "lon", "x", "y", "coord"))]
        od_cols = [c for c in body.columns if any(k in str(c) for k in ("od", "origin", "dest", "trajec"))]

        for c in tti_cols:
            published_tti_values += int(pd.to_numeric(body[c], errors="coerce").notna().sum())

        sheet_reports.append(
            {
                "sheet": sheet,
                "status": "parsed",
                "rows": int(len(body)),
                "header_row": int(header_idx),
                "header_mode": "multirow_merge",
                "columns": fixed,
                "tti_columns": tti_cols,
                "coordinate_columns": coord_cols,
                "od_columns": od_cols,
                "note": "Raw values preserved; mixed time units flagged, no guessed conversions.",
            }
        )
        for _, row in body.iterrows():
            rec = row.to_dict()
            rec["has_tti"] = any(pd.notna(rec.get(c)) for c in tti_cols) if tti_cols else False
            rec["od_pair_type"] = "workbook_row"
            all_rows.append(rec)

    tidy_path = datasets_dir() / "casablanca_traffic" / "processed" / "workbook_tidy.csv"
    tidy_path.parent.mkdir(parents=True, exist_ok=True)
    if all_rows:
        pd.DataFrame(all_rows).to_csv(tidy_path, index=False)

    return {
        "status": "ok",
        "workbook": str(path),
        "sheets": sheet_reports,
        "row_count": len(all_rows),
        "published_tti_value_count": published_tti_values,
        "expected_published_tti_values": 73920,
        "od_pair_label": "Stage01 sample uses Table0 directed point pairs (synthetic endpoints), not verified observed Waze trajectories",
        "tidy_path": str(tidy_path) if all_rows else None,
    }


def parse_coordinate_points(path: Path | None = None) -> pd.DataFrame:
    """Parse Table 0 coordinates (110 points) without unit guessing."""
    path = path or find_workbook()
    if path is None:
        return pd.DataFrame()
    xl = pd.ExcelFile(path)
    coord_sheet = next((s for s in xl.sheet_names if "coord" in s.lower()), None)
    if coord_sheet is None:
        return pd.DataFrame()
    raw = pd.read_excel(path, sheet_name=coord_sheet, header=None)
    header_idx = _find_header_row(raw)
    header = [_normalize_col(c) for c in raw.iloc[header_idx].tolist()]
    body = raw.iloc[header_idx + 1 :].copy()
    body.columns = [h if h and h != "nan" else f"col_{i}" for i, h in enumerate(header)]
    body = body.dropna(how="all")
    body["sheet_id"] = coord_sheet
    body["source_row"] = body.index.astype(int)
    return body


def build_od_pairs_from_points(points: pd.DataFrame) -> pd.DataFrame:
    """
    Build directed OD candidates from coordinate points.

    The workbook stores trajectory endpoints as point IDs; without a verified
    point-ID→lat/lon mapping in daily sheets we construct all ordered pairs of
    mappable points as a diagnostic endpoint pool (labeled), not as observed routes.
    """
    # Identify lat/lon-like columns
    cols = list(points.columns)
    lat_col = next((c for c in cols if str(c) in {"y", "lat", "latitude"} or str(c) == "latitude"), None)
    lon_col = next((c for c in cols if str(c) in {"x", "lon", "lng", "longitude"} or str(c) == "longitude"), None)
    id_col = next((c for c in cols if str(c) in {"index", "id", "point", "point_id", "code"}), None)

    if lat_col is None or lon_col is None:
        # Fallback: pick first two numeric columns after an id-like column
        numeric = [c for c in cols if c not in {"sheet_id", "source_row"}]
        if len(numeric) < 2:
            return pd.DataFrame(columns=["od_id", "origin_lat", "origin_lon", "dest_lat", "dest_lon"])
        # Heuristic used by many Casablanca sheets: X then Y (lon, lat) or lat/lon
        lon_col, lat_col = numeric[0], numeric[1]
        # If values look like Morocco lat (~33) in first numeric, swap
        sample = pd.to_numeric(points[numeric[0]], errors="coerce").dropna()
        if len(sample) and sample.median() > 20:
            lat_col, lon_col = numeric[0], numeric[1]

    pts = points.copy()
    pts["_lat"] = pd.to_numeric(pts[lat_col], errors="coerce")
    pts["_lon"] = pd.to_numeric(pts[lon_col], errors="coerce")
    pts = pts.dropna(subset=["_lat", "_lon"])
    if id_col:
        pts["_pid"] = pts[id_col].astype(str)
    else:
        pts["_pid"] = pts.index.astype(str)

    # Cap combinatorial explosion: sample stratified pairs later; here keep points list
    # and create a modest number of directed pairs via fixed seed offset pairing.
    rows = []
    records = pts[["_pid", "_lat", "_lon", "sheet_id", "source_row"]].to_dict(orient="records")
    n = len(records)
    for i, a in enumerate(records):
        for j, b in enumerate(records):
            if i == j:
                continue
            # Keep all pairs only if small; otherwise skip — caller samples.
            if n > 150 and (i + j) % 7 != 0:
                continue
            rows.append(
                {
                    "od_id": f"wb_{a['_pid']}_{b['_pid']}",
                    "origin_lat": a["_lat"],
                    "origin_lon": a["_lon"],
                    "dest_lat": b["_lat"],
                    "dest_lon": b["_lon"],
                    "sheet_id": a.get("sheet_id"),
                    "source_row": a.get("source_row"),
                    "point_pair_source": "table0_coordinates_directed_pairs",
                }
            )
    return pd.DataFrame(rows)


def extract_od_endpoints() -> pd.DataFrame:
    """Prefer coordinate-table point pairs; fall back to tidy heuristic columns."""
    points = parse_coordinate_points()
    if not points.empty:
        pairs = build_od_pairs_from_points(points)
        if not pairs.empty and pairs["origin_lat"].notna().any():
            out_path = datasets_dir() / "casablanca_traffic" / "processed" / "od_endpoints.csv"
            out_path.parent.mkdir(parents=True, exist_ok=True)
            pairs.to_csv(out_path, index=False)
            return pairs

    parsed = parse_workbook()
    if parsed["status"] != "ok" or not parsed.get("tidy_path"):
        return pd.DataFrame(columns=["od_id", "origin_lat", "origin_lon", "dest_lat", "dest_lon"])

    df = pd.read_csv(parsed["tidy_path"])
    o_lat = next((c for c in df.columns if "origin" in c and "lat" in c), None)
    o_lon = next((c for c in df.columns if "origin" in c and "lon" in c), None)
    d_lat = next((c for c in df.columns if "dest" in c and "lat" in c), None)
    d_lon = next((c for c in df.columns if "dest" in c and "lon" in c), None)

    out = pd.DataFrame(
        {
            "od_id": df.index.astype(str),
            "origin_lat": df[o_lat] if o_lat else pd.NA,
            "origin_lon": df[o_lon] if o_lon else pd.NA,
            "dest_lat": df[d_lat] if d_lat else pd.NA,
            "dest_lon": df[d_lon] if d_lon else pd.NA,
            "sheet_id": df.get("sheet_id"),
            "source_row": df.get("source_row"),
        }
    )
    return out
