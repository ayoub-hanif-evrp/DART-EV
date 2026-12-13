"""STEP 14R-F: bounded Casablanca neighborhood implicit smoke (no download)."""

from __future__ import annotations

import pytest

from dart_ev.networks.casablanca_local import (
    bounded_implicit_smoke,
    load_topology,
    resolve_casablanca_network_json,
)
from dart_ev.networks.site_identity import group_connectors, inventory_from_primary_csv, summarize_groups
from pathlib import Path


def test_local_archive_resolver_does_not_download():
    path = resolve_casablanca_network_json()
    if path is None:
        pytest.skip("no local Casablanca network.json; download not performed")
    assert path.is_file()
    assert path.stat().st_size > 0


def test_bounded_implicit_neighborhood_not_full_city():
    path = resolve_casablanca_network_json()
    if path is None:
        pytest.skip("no local Casablanca network.json")
    topology = load_topology(path)
    edge = topology["stations"][0]["edge"]
    report = bounded_implicit_smoke(topology, root=edge)
    assert report["n_roads_neighborhood"] < report["n_roads_city"]
    assert report["discovered_states"] < report["n_roads_city"]
    assert report["status"] == "EXACT"
    assert report["ranks"][0][0] == report["ranks"][0][1]
    assert report["station_sites"] == ["curated/fastvolt_afriquia_panoramique"]


def test_primary_csv_sites_not_connectors():
    root = Path(__file__).resolve().parents[1]
    csv = root / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    exploded = inventory_from_primary_csv(csv, expand_connectors=True)
    summary = summarize_groups(group_connectors(exploded))
    assert summary["n_physical_sites"] == 4
    assert summary["n_connector_members"] > 4
