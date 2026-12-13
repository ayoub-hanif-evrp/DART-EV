#!/usr/bin/env python
"""STEP 13: write multi-network oracle smoke under results/v2/network_integration/."""

from __future__ import annotations

import json
from pathlib import Path

from dart_ev.networks import (
    group_connectors,
    inventory_from_primary_csv,
    run_network_oracle_smoke,
    summarize_groups,
)
from dart_ev.networks.synthetic_external import NETWORK_ID, load_synthetic_external_descriptor


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2" / "network_integration"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    smoke = run_network_oracle_smoke()
    csv_path = ROOT / "datasets" / "charging_stations" / "processed" / "sites_primary_snapped.csv"
    connectors = inventory_from_primary_csv(csv_path, expand_connectors=True)
    groups = group_connectors(connectors)
    site_summary = summarize_groups(groups)
    descriptor = load_synthetic_external_descriptor()
    payload = {
        "step": 13,
        "status": smoke["status"],
        "oracle_smoke": smoke,
        "casablanca_site_grouping": site_summary,
        "second_network": {
            "network_id": NETWORK_ID,
            "class": descriptor["class"],
            "n_physical_sites": descriptor["n_physical_sites"],
            "permission": descriptor["permission"],
        },
        "intas": {"status": "PENDING_USER_DOWNLOAD_AUTH", "license_recheck": "GPL-3.0"},
        "third_network": smoke["third_network"],
        "geo_claim_scope": smoke["geo_claim"],
    }
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    report = f"""# STEP 13 network integration smoke

**Status:** `{payload['status']}`

## Networks checked

| Network | Role | Result |
|---|---|---|
| demo_fixture | Regression | see summary.json |
| `{NETWORK_ID}` | Second network (`SYNTHETIC_STRESS`) | integrated + oracle smoke |
| Casablanca | City (inventory grouping only here) | {site_summary['n_physical_sites']} physical sites from {site_summary['n_connector_members']} connector members |
| InTAS | Preferred real external | PENDING_USER_DOWNLOAD_AUTH (GPL-3.0) |
| MoST | Selected third | PENDING_USER_DOWNLOAD_AUTH |

## Geographic claims

{smoke['geo_claim']}

## Site identity

Connector explosion of the Casablanca primary CSV regroups to the same physical
`canonical_id` set. Registry location does not establish live operation.

See `docs/research_v2/NETWORK_DATASET_MANIFEST.md` and `SITE_IDENTITY.md`.
"""
    (OUT / "REPORT.md").write_text(report, encoding="utf-8")
    print(json.dumps({"status": payload["status"], "out": str(OUT)}, indent=2))
    if payload["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
