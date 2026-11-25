# Charging inventory audit

**Build UTC:** 2026-11-25T18:32:03Z (`datasets/charging_stations/processed/inventory_build_summary.json`)  
**Snap screen:** 100 m (`configs/stage1.yaml` → `network.snap_screen_meters`)  
**Runtime OCM manifest:** empty in `reports/DATA_AUDIT.json` — this file reflects the **processed build** under `datasets/charging_stations/processed/`.

---

## Build summary (from JSON)

| Metric | Value |
|--------|------:|
| Total records assembled | 19 |
| Primary (in-network, snapped ok) | **4** |
| Sensitivity pool | 15 |
| Within SUMO extent (any inclusion) | 13 |

**Author note in manifest:** *"Directory listings are not proof of current operation; unknown fields remain unknown."*

**Extent note:** Casablanca-SUMO v2.2 covers ~**10.6 × 9.9 km**; many western mall/FastVolt sites fall **outside** the network bounding box.

---

## Network extent exclusions (documented)

These curated sites are explicitly **excluded** from the primary pilot set with reason `outside_sumo_network_extent` (see `datasets/charging_stations/processed/sites_sensitivity.csv`):

| Site ID | Name | Why excluded |
|---------|------|----------------|
| `curated/fastvolt_morocco_mall` | Morocco Mall (FastVolt) | Coordinates west of network extract (`within_sumo_extent_expected`: False) |
| `curated/fastvolt_afriquia_hay_hassani` | Afriquia Hay Hassani (FastVolt) | Same |

They remain in the **sensitivity** inventory for transparency but **do not** enter `sites_primary_snapped.csv` or k-site witnesses in Stage 1.

---

## Primary sites (pilot)

All four have `snap_status: ok` in `sites_primary_snapped.csv`:

| Canonical ID | Short name | Provider / listing | Connectors (as recorded) | max_power_kw | Snap distance (m) | Snapped SUMO edge |
|----------------|--------------|--------------------|---------------------------|--------------|-------------------|-------------------|
| `curated/fastvolt_afriquia_panoramique` | Afriquia Panoramique (Aïn Chock) | FastVolt / Atlas Recharge | Type 2, CCS, CHAdeMO | 50 | **0.048** | `1308568107` |
| `curated/fastvolt_marina_shopping` | Marina Shopping | FastVolt | Type 2, CCS, unknown | _(empty)_ | **89.594** | `422535963` |
| `curated/plugshare_massira_corner` | Massira Corner | PlugShare listing | Type 2 | 7 | **36.551** | `1499517989` |
| `curated/fastvolt_afriquia_tafraouti` | Afriquia Tafraouti | FastVolt | CCS, CHAdeMO (Type 2 not listed) | 50 | **0.004** | `509612166` |

---

## Unknown or weak fields (honest)

| Field | Status |
|-------|--------|
| `operational_status` | Values such as `directory_listed_2026` or `plugshare_listed_open_24_7` — **not verified by site visit** |
| `max_power_kw` Marina | **Empty** in CSV |
| `connector_types` Marina | includes `unknown` token |
| Real-time availability / queues | **Unknown** — not modeled |
| Coordinate accuracy | `coord_uncertainty_m` 40–200 m; Nominatim / listing provenance |
| OCM API bulk fetch | Manifest **empty** in DATA_AUDIT unless `OCM_API_KEY` used |

---

## Operational claims policy

**We do not claim** that any site is open, maintained, or reachable at a given departure time. Stage 1 only checks:

1. Geographic and extent filters
2. Passenger-network snapping within 100 m
3. **Energy feasibility** of continuation paths in SUMO

**Tafraouti connector note (in CSV):** *"CCS/CHAdeMO only; Type2 not listed — primary for CCS-capable profiles; sensitivity for Type2-only trims."* Dacia Spring profile lists **CCS optional** — profile-dependent trimming is a **modeling choice**, not a field audit.

---

## Sensitivity pool

15 additional records (including western exclusions, duplicates under review within 50 m, and OSM/curated alternates) live in `sites_sensitivity.csv`. Not used for primary G2 site count unless protocol amended.

---

## Files

| Path | Role |
|------|------|
| `datasets/charging_stations/processed/inventory_build_summary.json` | Counts + notes |
| `datasets/charging_stations/processed/sites_primary_snapped.csv` | Pilot site set |
| `datasets/charging_stations/processed/sites_sensitivity.csv` | Exclusions + alternates |
| `datasets/charging_stations/raw/sites_all_sources.csv` | Full merge |
| `datasets/manifests/charging_inventory.json` | Provenance stub |

Regenerate: `python scripts/build_charging_inventory.py` (after edits to curated seed list or OSM query).