"""Charging site inventory acquisition and conservative eligibility."""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import yaml

from dart_ev.data.manifest import file_record, save_manifest
from dart_ev.paths import config_path, datasets_dir
from dart_ev.util.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

OCM_POI_URL = "https://api.openchargemap.io/v3/poi/"


def _charging_dirs() -> tuple[Path, Path]:
    base = datasets_dir() / "charging_stations"
    return base / "raw", base / "processed"


def _fetch_ocm_morocco() -> list[dict[str, Any]]:
    key = os.environ.get("OCM_API_KEY")
    if not key:
        return []
    params: dict[str, Any] = {
        "countrycode": "MA",
        "maxresults": 5000,
        "compact": "false",
        "key": key,
    }
    r = requests.get(OCM_POI_URL, params=params, timeout=120)
    r.raise_for_status()
    return r.json()


def _fetch_osm_charging_overpass(bbox: tuple[float, float, float, float]) -> list[dict[str, Any]]:
    """Overpass API query for charging_station amenities in bbox (min_lon, min_lat, max_lon, max_lat)."""
    min_lon, min_lat, max_lon, max_lat = bbox
    query = f"""
    [out:json][timeout:60];
    (
      node["amenity"="charging_station"]({min_lat},{min_lon},{max_lat},{max_lon});
      way["amenity"="charging_station"]({min_lat},{min_lon},{max_lat},{max_lon});
    );
    out center tags;
    """
    url = "https://overpass-api.de/api/interpreter"
    r = requests.post(url, data={"data": query}, timeout=120)
    r.raise_for_status()
    data = r.json()
    out = []
    for el in data.get("elements", []):
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue
        tags = el.get("tags", {})
        out.append(
            {
                "source": "osm",
                "source_id": f"osm/{el.get('type')}/{el.get('id')}",
                "latitude": lat,
                "longitude": lon,
                "name": tags.get("name"),
                "access": tags.get("access", "unknown"),
                "operator": tags.get("operator"),
            }
        )
    return out


def _normalize_ocm_row(row: dict[str, Any]) -> dict[str, Any]:
    addr = row.get("AddressInfo") or {}
    conns = row.get("Connections") or []
    types = sorted({c.get("ConnectionType", {}).get("Title") for c in conns if c})
    power = max((c.get("PowerKW") or 0) for c in conns) if conns else None
    usage = row.get("UsageType", {}) or {}
    status = row.get("StatusType", {}) or {}
    return {
        "source": "ocm",
        "source_id": f"ocm/{row.get('ID')}",
        "latitude": addr.get("Latitude"),
        "longitude": addr.get("Longitude"),
        "name": addr.get("Title"),
        "address": addr.get("AddressLine1"),
        "provider": row.get("OperatorInfo", {}).get("Title"),
        "access_type": usage.get("Title"),
        "operational_status": status.get("Title"),
        "connector_types": "|".join(t for t in types if t),
        "max_power_kw": power,
        "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def dedupe_physical_sites(df: pd.DataFrame, review_m: float = 50.0) -> pd.DataFrame:
    """Conservative dedupe: same source_id wins; flag pairs within review_m for manual review."""
    if df.empty:
        return df
    df = df.copy()
    df["canonical_id"] = df["source_id"].astype(str)
    df["dedupe_flag"] = ""
    # Simple greedy merge on rounded coordinates (not sufficient alone per protocol — flags near matches)
    df["_lat_r"] = df["latitude"].round(5)
    df["_lon_r"] = df["longitude"].round(5)
    dup_groups = df.groupby(["_lat_r", "_lon_r"], sort=False)
    for (_lat, _lon), grp in dup_groups:
        if len(grp) > 1:
            ids = grp["source_id"].tolist()
            for sid in ids[1:]:
                df.loc[df["source_id"] == sid, "dedupe_flag"] = f"co_located_review_{review_m}m"
            for sid in ids[1:]:
                df.loc[df["source_id"] == sid, "canonical_id"] = ids[0]
    df.drop(columns=["_lat_r", "_lon_r"], inplace=True)
    return df


def apply_conservative_eligibility(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["inclusion_primary"] = False
    df["exclusion_reason"] = ""

    def is_public_access(val: Any) -> bool:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return False
        s = str(val).lower()
        if any(x in s for x in ("private", "restricted", "members")):
            return False
        if any(x in s for x in ("public", "open", "free")):
            return True
        return False

    for i, row in df.iterrows():
        reasons = []
        if pd.isna(row.get("latitude")) or pd.isna(row.get("longitude")):
            reasons.append("missing_coordinates")
        access = row.get("access_type") or row.get("access")
        if not is_public_access(access):
            reasons.append("access_not_verified_public")
        conn = str(row.get("connector_types") or "")
        if conn and "ccs" not in conn.lower() and "type 2" not in conn.lower() and "type2" not in conn.lower():
            if row.get("source") == "ocm":
                reasons.append("connector_unverified")
        if reasons and "missing_coordinates" not in reasons:
            df.at[i, "inclusion_sensitivity"] = True
        if not reasons:
            df.at[i, "inclusion_primary"] = True
            df.at[i, "exclusion_reason"] = ""
        else:
            df.at[i, "exclusion_reason"] = ";".join(reasons)

    if "inclusion_sensitivity" not in df.columns:
        df["inclusion_sensitivity"] = ~df["inclusion_primary"]
    return df


def acquire_charging_inventory(force: bool = False) -> dict[str, Any]:
    cfg = yaml.safe_load(config_path().read_text(encoding="utf-8"))
    raw_dir, proc_dir = _charging_dirs()
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)
    marker = proc_dir / "charging_inventory.complete.json"
    primary_existing = proc_dir / "sites_primary.csv"

    if marker.is_file() and primary_existing.is_file() and not force:
        return {"status": "ok", "cached": True, "path": str(primary_existing)}

    # Prefer the curated+OSM builder script output when already present (Stage 1 path).
    if primary_existing.is_file() and not force:
        from dart_ev.data.charging_snap import snap_primary_sites

        snap_summary = snap_primary_sites(force=False)
        summary = {
            "status": "ok",
            "source": "existing_primary_csv",
            "primary_count": int(len(pd.read_csv(primary_existing))),
            "snap": snap_summary,
        }
        atomic_write_json(marker, summary)
        return summary

    records: list[dict[str, Any]] = []
    ocm = _fetch_ocm_morocco()
    if ocm:
        atomic_write_json(raw_dir / "ocm_morocco.json", ocm)
        records.extend(_normalize_ocm_row(r) for r in ocm)
        logger.info("OCM records: %d", len(ocm))
    else:
        logger.warning("OCM_API_KEY unset or empty response; using OSM/curated fallback")

    # Casablanca metro approximate bbox for acquisition (diagnostic buffer per protocol)
    bbox = (-7.85, 33.45, -7.45, 33.70)
    try:
        osm = _fetch_osm_charging_overpass(bbox)
        atomic_write_json(raw_dir / "osm_casablanca_bbox.json", osm)
        records.extend(osm)
        logger.info("OSM records in bbox: %d", len(osm))
    except requests.RequestException as exc:
        logger.warning("OSM Overpass fetch failed: %s", exc)

    # Merge any previously curated CSV rows (do not discard curated public inventory).
    curated_csv = raw_dir / "sites_all_sources.csv"
    if curated_csv.is_file():
        try:
            curated_df = pd.read_csv(curated_csv)
            records.extend(curated_df.to_dict(orient="records"))
            logger.info("Merged existing curated/all-sources rows: %d", len(curated_df))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not merge curated CSV: %s", exc)

    if not records:
        # Last resort: run scripts/build_charging_inventory.py if present
        builder = Path(__file__).resolve().parents[3] / "scripts" / "build_charging_inventory.py"
        if builder.is_file():
            import subprocess
            import sys

            subprocess.run([sys.executable, str(builder)], check=False)
            if primary_existing.is_file():
                from dart_ev.data.charging_snap import snap_primary_sites

                snap_summary = snap_primary_sites(force=True)
                return {"status": "ok", "source": "builder_script", "snap": snap_summary}
        save_manifest(
            "charging_inventory",
            url=OCM_POI_URL,
            license_info="OCM terms / ODbL OSM",
            files=[],
            extra={"status": "empty", "hint": "Set OCM_API_KEY or allow Overpass / curated builder"},
        )
        return {"status": "empty", "records": 0}

    df = pd.DataFrame(records)
    review_m = float(cfg.get("network", {}).get("dedupe_proximity_review_meters", 50))
    df = dedupe_physical_sites(df, review_m=review_m)
    df = apply_conservative_eligibility(df)

    raw_csv = raw_dir / "sites_all_sources.csv"
    df.to_csv(raw_csv, index=False)
    primary = df[df["inclusion_primary"]].copy()
    primary_path = proc_dir / "sites_primary.csv"
    primary.to_csv(primary_path, index=False)
    sens_path = proc_dir / "sites_sensitivity.csv"
    df[~df["inclusion_primary"]].to_csv(sens_path, index=False)

    save_manifest(
        "charging_inventory",
        url=OCM_POI_URL,
        license_info="OCM terms / ODbL OSM — do not redistribute restricted fields in Git",
        files=[
            file_record(raw_csv, role="raw"),
            file_record(primary_path, role="processed"),
        ],
        extra={
            "primary_count": int(len(primary)),
            "total_count": int(len(df)),
            "ocm_used": bool(ocm),
        },
    )
    from dart_ev.data.charging_snap import snap_primary_sites

    snap_summary = snap_primary_sites(force=force)

    summary = {
        "status": "ok",
        "primary_count": int(len(primary)),
        "total_count": int(len(df)),
        "primary_path": str(primary_path),
        "snap": snap_summary,
    }
    atomic_write_json(marker, summary)
    return summary