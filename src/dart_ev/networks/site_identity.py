"""Physical site-identity grouping: connectors ≠ independent sites (STEP 13)."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_SNAP_RADIUS_M = 75.0
DEFAULT_COORD_CELL_M = 50.0


@dataclass(frozen=True)
class ConnectorRecord:
    """One EVSE / connector observation before physical-site collapse."""

    record_id: str
    latitude: float | None
    longitude: float | None
    connector_type: str | None = None
    max_power_kw: float | None = None
    location_key: str | None = None
    snapped_edge: str | None = None
    arrival_pos_m: float | None = None
    access_direction: str | None = None
    operational_status: str | None = None
    inclusion_primary: bool | None = None
    snap_status: str | None = None
    snap_distance_m: float | None = None
    notes: str | None = None
    raw: dict = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True)
class SiteGroup:
    """One distinct physical destination used as a DART-EV site ID."""

    site_id: str
    member_ids: tuple[str, ...]
    latitude: float | None
    longitude: float | None
    snapped_edge: str | None
    arrival_pos_m: float | None
    connector_types: tuple[str, ...]
    access_directions: tuple[str, ...]
    ambiguous: bool
    unmatched: bool
    exclusion_reason: str | None
    operational_claimed: bool


def _parse_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_bool(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _haversine_m(lat1, lon1, lat2, lon2):
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _coord_cell(lat, lon, cell_m=DEFAULT_COORD_CELL_M):
    # Equirectangular cells sized ~cell_m at mid-latitudes; deterministic only.
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * math.cos(math.radians(lat))
    if abs(meters_per_deg_lon) < 1e-9:
        meters_per_deg_lon = 1e-9
    return (
        int(math.floor(lat * meters_per_deg_lat / cell_m)),
        int(math.floor(lon * meters_per_deg_lon / cell_m)),
    )


def grouping_key(rec: ConnectorRecord, *, cell_m=DEFAULT_COORD_CELL_M):
    """Stable physical-destination key.

    Priority:
    1. Explicit ``location_key`` / canonical location id
    2. Same snapped edge + arrival position bucket (25 m)
    3. Coordinate cell (~``cell_m``)
    4. Fallback: unique unmatched key from ``record_id``
    """
    if rec.location_key:
        return ("location", rec.location_key)
    if rec.snapped_edge and rec.arrival_pos_m is not None:
        bucket = int(math.floor(rec.arrival_pos_m / 25.0))
        return ("edge", rec.snapped_edge, bucket)
    if rec.latitude is not None and rec.longitude is not None:
        return ("coord", *_coord_cell(rec.latitude, rec.longitude, cell_m=cell_m))
    return ("unmatched", rec.record_id)


def inventory_from_primary_csv(path, *, expand_connectors=True):
    """Load Casablanca-style primary inventory; optionally explode connector types."""
    path = Path(path)
    records = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            canonical = row.get("canonical_id") or row.get("source_id") or row.get("name")
            types = [t for t in (row.get("connector_types") or "").split("|") if t]
            if not types:
                types = [None]
            if not expand_connectors:
                types = ["|".join(t for t in types if t) or None]
            for i, ctype in enumerate(types):
                rid = canonical if len(types) == 1 else f"{canonical}#evse{i}:{ctype}"
                records.append(ConnectorRecord(
                    record_id=rid,
                    latitude=_parse_float(row.get("latitude")),
                    longitude=_parse_float(row.get("longitude")),
                    connector_type=ctype,
                    max_power_kw=_parse_float(row.get("max_power_kw")),
                    location_key=canonical,
                    snapped_edge=(row.get("snapped_edge") or None) or None,
                    arrival_pos_m=None,
                    access_direction=None,
                    operational_status=row.get("operational_status") or None,
                    inclusion_primary=_parse_bool(row.get("inclusion_primary")),
                    snap_status=row.get("snap_status") or None,
                    snap_distance_m=_parse_float(row.get("snap_distance_m")),
                    notes=row.get("notes") or None,
                    raw=dict(row),
                ))
    return records


def group_connectors(
    records,
    *,
    snap_radius_m=DEFAULT_SNAP_RADIUS_M,
    cell_m=DEFAULT_COORD_CELL_M,
    require_primary=False,
):
    """Collapse connector/EVSE rows into distinct physical sites."""
    buckets: dict[tuple, list[ConnectorRecord]] = {}
    for rec in records:
        buckets.setdefault(grouping_key(rec, cell_m=cell_m), []).append(rec)

    # Merge nearby unmatched coord cells that fall within snap_radius.
    coord_keys = [k for k in buckets if k[0] == "coord"]
    parent = {k: k for k in buckets}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i, ka in enumerate(coord_keys):
        ra = buckets[ka][0]
        if ra.latitude is None or ra.longitude is None:
            continue
        for kb in coord_keys[i + 1:]:
            rb = buckets[kb][0]
            if rb.latitude is None or rb.longitude is None:
                continue
            if _haversine_m(ra.latitude, ra.longitude, rb.latitude, rb.longitude) <= snap_radius_m:
                union(ka, kb)

    merged: dict[tuple, list[ConnectorRecord]] = {}
    for key, members in buckets.items():
        root = find(key) if key in parent else key
        merged.setdefault(root, []).extend(members)

    groups = []
    for key, members in sorted(merged.items(), key=lambda item: item[1][0].record_id):
        members = sorted(members, key=lambda r: r.record_id)
        location_keys = {m.location_key for m in members if m.location_key}
        site_id = sorted(location_keys)[0] if location_keys else members[0].record_id.split("#")[0]
        lats = [m.latitude for m in members if m.latitude is not None]
        lons = [m.longitude for m in members if m.longitude is not None]
        edges = {m.snapped_edge for m in members if m.snapped_edge}
        dirs_ = tuple(sorted({m.access_direction for m in members if m.access_direction}))
        ctypes = tuple(sorted({m.connector_type for m in members if m.connector_type}))
        ambiguous = len(location_keys) > 1 or len(edges) > 1
        unmatched = key[0] == "unmatched" or (not lats and not edges and not location_keys)
        exclusion = None
        if require_primary and any(m.inclusion_primary is False for m in members):
            exclusion = "inclusion_primary_false"
        if any(m.snap_status and m.snap_status != "ok" for m in members):
            exclusion = exclusion or "snap_status_not_ok"
        if any(
            m.snap_distance_m is not None and m.snap_distance_m > snap_radius_m
            for m in members
        ):
            # Soft flag: still grouped, but may be excluded by callers.
            pass
        operational_claimed = any(
            (m.operational_status or "").lower() in {"operational", "available", "open"}
            for m in members
        )
        groups.append(SiteGroup(
            site_id=site_id,
            member_ids=tuple(m.record_id for m in members),
            latitude=(sum(lats) / len(lats)) if lats else None,
            longitude=(sum(lons) / len(lons)) if lons else None,
            snapped_edge=sorted(edges)[0] if len(edges) == 1 else None,
            arrival_pos_m=None,
            connector_types=ctypes,
            access_directions=dirs_,
            ambiguous=ambiguous,
            unmatched=unmatched,
            exclusion_reason=exclusion,
            operational_claimed=operational_claimed,
        ))
    return groups


def summarize_groups(groups):
    included = [g for g in groups if g.exclusion_reason is None]
    return {
        "n_connector_members": sum(len(g.member_ids) for g in groups),
        "n_physical_sites": len(groups),
        "n_included": len(included),
        "n_excluded": len(groups) - len(included),
        "n_ambiguous": sum(1 for g in groups if g.ambiguous),
        "n_unmatched": sum(1 for g in groups if g.unmatched),
        "n_operational_claimed": sum(1 for g in groups if g.operational_claimed),
        "site_ids": [g.site_id for g in included],
        "disclosure": (
            "Registry / directory location does not establish live operation, "
            "availability, queueing, or power capacity."
        ),
    }
