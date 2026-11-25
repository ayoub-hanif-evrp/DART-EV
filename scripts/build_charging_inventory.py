"""Build conservative charging inventory from OSM Overpass + curated public sources."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "datasets" / "charging_stations" / "raw"
PROC = ROOT / "datasets" / "charging_stations" / "processed"
RAW.mkdir(parents=True, exist_ok=True)
PROC.mkdir(parents=True, exist_ok=True)

RETRIEVED = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# Network extent (WGS84 corners of Casablanca-SUMO v2.2):
# SW ≈ (-7.65765, 33.53154), NE ≈ (-7.54181, 33.61963)
# Sites outside this extent are retained for documentation but cannot be primary-mapped.

CURATED = [
    {
        "source": "curated_public_directory",
        "source_id": "curated/fastvolt_afriquia_panoramique",
        "name": "Afriquia Panoramique Ain Chock (FastVolt)",
        "address": "Boulevard Panoramique, Aïn Chock, Casablanca",
        "provider": "FastVolt",
        "latitude": 33.5496324,
        "longitude": -7.6223219,
        "access_type": "public",
        "operational_status": "directory_listed_2026",
        "connector_types": "Type 2|CCS|CHAdeMO",
        "max_power_kw": 50,
        "coord_provenance": "nominatim Boulevard Panoramique (street-level; pad may differ)",
        "source_urls": "https://atlasrecharge.com/bornes/casablanca/station-service-afriquia-panoramique-327",
        "cross_check_confidence": "medium",
        "coord_uncertainty_m": 150,
        "within_sumo_extent_expected": True,
    },
    {
        "source": "curated_public_directory",
        "source_id": "curated/fastvolt_marina_shopping",
        "name": "Marina Shopping (FastVolt)",
        "address": "Marina Shopping Center, Casablanca",
        "provider": "FastVolt",
        "latitude": 33.6068698,
        "longitude": -7.6206498,
        "access_type": "public",
        "operational_status": "directory_listed_2026",
        "connector_types": "Type 2|CCS|unknown",
        "max_power_kw": None,
        "coord_provenance": "nominatim Marina Shopping Center POI",
        "source_urls": "https://map.chargma.com/recharge/casablanca/;atlasrecharge casablanca listings",
        "cross_check_confidence": "medium_low",
        "coord_uncertainty_m": 120,
        "within_sumo_extent_expected": True,
    },
    {
        "source": "curated_public_directory",
        "source_id": "curated/plugshare_massira_corner",
        "name": "Massira Corner (PlugShare listing)",
        "address": "25 Boulevard Al Massira Al Khadra, Casablanca 20250",
        "provider": "unknown_local",
        "latitude": 33.58645456210393,
        "longitude": -7.638276480138303,
        "access_type": "public",
        "operational_status": "plugshare_listed_open_24_7",
        "connector_types": "Type 2",
        "max_power_kw": 7,
        "coord_provenance": "plugshare.com/location/304220 listed coordinates",
        "source_urls": "https://www.plugshare.com/location/304220",
        "cross_check_confidence": "medium",
        "coord_uncertainty_m": 40,
        "within_sumo_extent_expected": True,
    },
    {
        "source": "curated_public_directory",
        "source_id": "curated/fastvolt_afriquia_tafraouti",
        "name": "Afriquia Tafraouti (FastVolt)",
        "address": "rue Ghiriane, Casablanca 20250",
        "provider": "FastVolt",
        "latitude": 33.6050458,
        "longitude": -7.552053,
        "access_type": "public",
        "operational_status": "directory_listed_2026",
        "connector_types": "CCS|CHAdeMO",
        "max_power_kw": 50,
        "coord_provenance": "nominatim rue Ghiriane (street-level; pad may differ)",
        "source_urls": "https://atlasrecharge.com/bornes/casablanca/afriquia-tafraouti-250",
        "cross_check_confidence": "medium_low",
        "coord_uncertainty_m": 200,
        "within_sumo_extent_expected": True,
        "notes": "CCS/CHAdeMO only; Type2 not listed — primary for CCS-capable profiles; sensitivity for Type2-only trims.",
    },
    # Outside network — documented exclusions
    {
        "source": "curated_public_directory",
        "source_id": "curated/fastvolt_afriquia_hay_hassani",
        "name": "Afriquia Hay Hassani (FastVolt)",
        "address": "Station Afriquia, Hay Hassani, Casablanca",
        "provider": "FastVolt",
        "latitude": 33.57714,
        "longitude": -7.67452,
        "access_type": "public",
        "operational_status": "reported_operational_2025-04-06",
        "connector_types": "CCS|CHAdeMO|Type 2",
        "max_power_kw": 50,
        "coord_provenance": "chargevu listed coords",
        "source_urls": "https://chargevu.com/station/afriquia-hay-hassani-190924",
        "cross_check_confidence": "medium_high",
        "coord_uncertainty_m": 30,
        "within_sumo_extent_expected": False,
    },
    {
        "source": "curated_public_directory",
        "source_id": "curated/fastvolt_morocco_mall",
        "name": "Morocco Mall (FastVolt)",
        "address": "1 Bd de l'Océan / Morocco Mall, Casablanca",
        "provider": "FastVolt",
        "latitude": 33.5756993,
        "longitude": -7.7070327,
        "access_type": "public",
        "operational_status": "directory_listed_2026",
        "connector_types": "Type 2|CCS|CHAdeMO",
        "max_power_kw": 50,
        "coord_provenance": "nominatim Morocco Mall POI",
        "source_urls": "https://atlasrecharge.com/bornes/casablanca/morocco-mall-244",
        "cross_check_confidence": "medium",
        "coord_uncertainty_m": 120,
        "within_sumo_extent_expected": False,
    },
    {
        "source": "curated_public_directory",
        "source_id": "curated/kenzi_tower_hotel",
        "name": "Kenzi Tower Hotel (destination charging)",
        "address": "Bd Al Massira Al Khadra, Casablanca 20250",
        "provider": "hotel_destination",
        "latitude": 33.58661404366318,
        "longitude": -7.632015533745289,
        "access_type": "customers",
        "operational_status": "plugshare_listed",
        "connector_types": "Type 2",
        "max_power_kw": 22,
        "coord_provenance": "plugshare.com/location/543331",
        "source_urls": "https://www.plugshare.com/location/543331",
        "cross_check_confidence": "medium",
        "coord_uncertainty_m": 40,
        "within_sumo_extent_expected": True,
    },
]


def parse_osm(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    out = []
    for el in data.get("elements", []):
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue
        tags = el.get("tags") or {}
        sockets = []
        for k, v in tags.items():
            if k.startswith("socket:") and v not in ("no", "0"):
                sockets.append(k.replace("socket:", ""))
        access = tags.get("access", "unknown")
        out.append(
            {
                "source": "osm",
                "source_id": f"osm/{el.get('type')}/{el.get('id')}",
                "name": tags.get("name"),
                "address": tags.get("addr:street"),
                "provider": tags.get("operator") or tags.get("network"),
                "latitude": float(lat),
                "longitude": float(lon),
                "access_type": access,
                "operational_status": tags.get("opening_hours", "unknown"),
                "connector_types": "|".join(sockets) if sockets else "unknown",
                "max_power_kw": _parse_power(tags),
                "coord_provenance": "osm_overpass_geometry",
                "source_urls": "https://www.openstreetmap.org (ODbL)",
                "cross_check_confidence": "osm_only",
                "coord_uncertainty_m": 15,
                "raw_tags_json": json.dumps(tags, ensure_ascii=False),
            }
        )
    return out


def _parse_power(tags: dict):
    for key in ("maxpower", "socket:type2_combo:output", "socket:type2:output"):
        if key in tags:
            try:
                return float(str(tags[key]).lower().replace("kw", "").strip())
            except ValueError:
                pass
    return None


def mark_extent(df: pd.DataFrame) -> pd.DataFrame:
    """Annotate SUMO extent using sumolib if available."""
    df = df.copy()
    df["within_sumo_extent"] = False
    try:
        import sumolib

        net_path = (
            ROOT
            / "datasets"
            / "casablanca_sumo"
            / "extracted"
            / "Casablanca-SUMO-v2.2"
            / "network"
            / "casablanca_real.net.xml.gz"
        )
        net = sumolib.net.readNet(str(net_path))
        xmin, ymin, xmax, ymax = net.getBoundary()
        flags = []
        for _, row in df.iterrows():
            x, y = net.convertLonLat2XY(float(row["longitude"]), float(row["latitude"]))
            flags.append(bool(xmin <= x <= xmax and ymin <= y <= ymax))
        df["within_sumo_extent"] = flags
    except Exception as exc:  # noqa: BLE001
        df["within_sumo_extent"] = df.get("within_sumo_extent_expected", False)
        df["extent_check_error"] = str(exc)
    return df


def eligibility(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["inclusion_primary"] = False
    df["inclusion_sensitivity"] = False
    df["exclusion_reason"] = ""
    for i, row in df.iterrows():
        reasons = []
        access = str(row.get("access_type") or "unknown").lower()
        conn = str(row.get("connector_types") or "unknown").lower()
        unc = float(row.get("coord_uncertainty_m") or 999)
        in_ext = bool(row.get("within_sumo_extent"))

        public = access in ("public", "yes", "permissive")
        compatible = any(x in conn for x in ("type2", "type 2", "ccs", "combo"))
        if not in_ext:
            reasons.append("outside_sumo_network_extent")
        if not public:
            reasons.append("access_not_verified_public")
        if not compatible:
            reasons.append("connector_unverified_or_incompatible")
        if unc > 200:
            reasons.append("coord_uncertainty_high")

        # Primary: in extent, public, compatible connector, bounded uncertainty
        if in_ext and public and compatible and unc <= 200 and row.get("source") == "curated_public_directory":
            # CCS-only sites still primary for CCS profiles; flag for Type2-only trims
            df.at[i, "inclusion_primary"] = True
            df.at[i, "exclusion_reason"] = ""
            if "type2" not in conn and "type 2" not in conn:
                df.at[i, "notes"] = (str(row.get("notes") or "") + "; type2_not_listed").strip(";")
        else:
            df.at[i, "inclusion_sensitivity"] = True
            df.at[i, "exclusion_reason"] = ";".join(reasons) if reasons else "sensitivity_default"
    return df


def dedupe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["canonical_id"] = df["source_id"].astype(str)
    df["dedupe_flag"] = ""
    curated = df[df["source"] == "curated_public_directory"]
    for _, crow in curated.iterrows():
        for j, row in df.iterrows():
            if row["source"] == "curated_public_directory":
                continue
            dlat = (float(row["latitude"]) - float(crow["latitude"])) * 111_000
            dlon = (float(row["longitude"]) - float(crow["longitude"])) * 111_000 * 0.84
            dist = (dlat**2 + dlon**2) ** 0.5
            if dist <= 50:
                df.at[j, "dedupe_flag"] = f"near_curated_{crow['source_id']}_{dist:.0f}m"
                df.at[j, "canonical_id"] = crow["source_id"]
                df.at[j, "inclusion_primary"] = False
                df.at[j, "inclusion_sensitivity"] = True
                df.at[j, "exclusion_reason"] = "merged_near_curated_site"
    return df


def main() -> None:
    records = list(CURATED)
    for r in records:
        r["retrieved_utc"] = RETRIEVED
        r["license"] = "directory_attribution_only"

    for fname in ("osm_overpass_casablanca.json", "osm_overpass_network_extent.json"):
        osm = parse_osm(RAW / fname)
        for r in osm:
            r["retrieved_utc"] = RETRIEVED
            r["license"] = "ODbL"
        records.extend(osm)

    # Deduplicate identical source_ids
    seen = set()
    uniq = []
    for r in records:
        if r["source_id"] in seen:
            continue
        seen.add(r["source_id"])
        uniq.append(r)

    df = pd.DataFrame(uniq)
    df = mark_extent(df)
    df = eligibility(df)
    df = dedupe(df)

    all_path = RAW / "sites_all_sources.csv"
    df.to_csv(all_path, index=False)
    primary = df[df["inclusion_primary"]].drop_duplicates(subset=["canonical_id"])
    primary.to_csv(PROC / "sites_primary.csv", index=False)
    df[~df["inclusion_primary"]].to_csv(PROC / "sites_sensitivity.csv", index=False)

    summary = {
        "retrieved_utc": RETRIEVED,
        "total_records": int(len(df)),
        "primary_count": int(len(primary)),
        "sensitivity_count": int((~df["inclusion_primary"]).sum()),
        "within_extent_count": int(df["within_sumo_extent"].sum()),
        "primary_ids": primary["source_id"].tolist(),
        "network_extent_note": "Casablanca-SUMO v2.2 covers ~10.6x9.9 km; many western mall/FastVolt sites fall outside.",
        "note": "Directory listings are not proof of current operation; unknown fields remain unknown.",
    }
    (PROC / "inventory_build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
