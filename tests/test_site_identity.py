"""STEP 13: connectors collapse to physical sites."""

from pathlib import Path

from dart_ev.networks.site_identity import (
    ConnectorRecord,
    group_connectors,
    inventory_from_primary_csv,
    summarize_groups,
)


ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"


def test_casablanca_csv_connectors_collapse_to_canonical_sites():
    raw_rows = inventory_from_primary_csv(PRIMARY, expand_connectors=False)
    exploded = inventory_from_primary_csv(PRIMARY, expand_connectors=True)
    assert len(exploded) >= len(raw_rows)
    groups = group_connectors(exploded)
    summary = summarize_groups(groups)
    assert summary["n_physical_sites"] == 4
    assert set(summary["site_ids"]) == {
        "curated/fastvolt_afriquia_panoramique",
        "curated/fastvolt_marina_shopping",
        "curated/plugshare_massira_corner",
        "curated/fastvolt_afriquia_tafraouti",
    }
    # Multi-connector sites must not inflate distinct-site count.
    assert summary["n_connector_members"] > summary["n_physical_sites"]


def test_nearby_connectors_merge_within_snap_radius():
    records = [
        ConnectorRecord("a#1", 33.55000, -7.62200, connector_type="CCS", location_key=None),
        ConnectorRecord("a#2", 33.55001, -7.62201, connector_type="Type2", location_key=None),
        ConnectorRecord("b#1", 33.60000, -7.70000, connector_type="CCS", location_key=None),
    ]
    groups = group_connectors(records, snap_radius_m=75.0)
    assert len(groups) == 2
    sizes = sorted(len(g.member_ids) for g in groups)
    assert sizes == [1, 2]


def test_explicit_location_key_dominates():
    records = [
        ConnectorRecord("x1", 0.0, 0.0, location_key="loc/A", connector_type="CCS"),
        ConnectorRecord("x2", 10.0, 10.0, location_key="loc/A", connector_type="Type2"),
    ]
    groups = group_connectors(records)
    assert len(groups) == 1
    assert groups[0].site_id == "loc/A"
    assert set(groups[0].connector_types) == {"CCS", "Type2"}
