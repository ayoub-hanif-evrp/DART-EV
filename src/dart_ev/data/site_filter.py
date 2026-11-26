"""Vehicle-profile connector filtering for charging inventory."""
from __future__ import annotations

from typing import Any

import pandas as pd

from dart_ev.data.vehicles import load_profiles
from dart_ev.paths import datasets_dir


CONNECTOR_ALIASES = {
    "type2": "type2_ac",
    "type 2": "type2_ac",
    "type2_ac": "type2_ac",
    "ccs": "ccs_dc",
    "ccs_dc": "ccs_dc",
    "chademo": "chademo",
}


def normalize_connector_token(tok: str) -> str:
    t = tok.strip().lower().replace("-", "_")
    t = t.replace(" ", "")
    if t in {"type2", "type_2"}:
        return "type2_ac"
    if t.startswith("ccs"):
        return "ccs_dc"
    if "chademo" in t:
        return "chademo"
    return CONNECTOR_ALIASES.get(t, t)


def parse_site_connectors(raw: Any) -> set[str]:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return set()
    parts = str(raw).replace(",", "|").split("|")
    return {normalize_connector_token(p) for p in parts if p.strip()}


def profile_connector_set(profile_id: str, *, conservative: bool = True) -> set[str]:
    data = load_profiles()
    prof = data["profiles"][profile_id]
    cons = set()
    for c in prof.get("connectors", []):
        c = str(c)
        if c == "ccs_dc_optional" and conservative:
            continue  # Dacia Type2-only conservative case
        if c == "ccs_dc_optional":
            cons.add("ccs_dc")
        else:
            cons.add(normalize_connector_token(c))
    if not cons:
        cons.add("type2_ac")
    return cons


def site_compatible(site: dict[str, Any], required: set[str]) -> bool:
    site_cons = parse_site_connectors(site.get("connector_types"))
    if not site_cons:
        return False  # unknown connectors excluded from conservative case
    return bool(site_cons & required)


def load_sites_for_profile(
    profile_id: str,
    *,
    conservative: bool = True,
    inventory_version: str = "stage2_partial_v1",
) -> list[dict[str, Any]]:
    p = datasets_dir() / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    if not p.is_file():
        p = datasets_dir() / "charging_stations" / "processed" / "sites_primary.csv"
    if not p.is_file():
        return []
    df = pd.read_csv(p)
    if "snap_status" in df.columns:
        df = df[df["snap_status"] == "ok"]
    for col in ("snapped_edge", "edge_id"):
        if col in df.columns:
            df[col] = df[col].apply(
                lambda x: (
                    str(int(x))
                    if isinstance(x, float) and x == int(x)
                    else str(int(x))
                    if isinstance(x, int)
                    else (str(x) if pd.notna(x) else None)
                )
            )
    required = profile_connector_set(profile_id, conservative=conservative)
    rows = []
    for rec in df.to_dict(orient="records"):
        if site_compatible(rec, required):
            rec = dict(rec)
            rec["inventory_version"] = inventory_version
            rec["profile_filter"] = sorted(required)
            rows.append(rec)
    return rows
