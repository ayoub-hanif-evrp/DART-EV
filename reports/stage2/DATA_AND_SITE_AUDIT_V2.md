# Data and Site Audit V2

## Sources (unchanged provenance)

| Source | License | Stage 01 hash | Notes |
|--------|---------|---------------|-------|
| Casablanca-SUMO v2.2 | CC BY 4.0 | MD5 `282af17…` | Preserved |
| Rouky & Bousouf workbook | CC BY 4.0 | SHA-256 `4778abff…` | Re-parsed |
| Charging directories + OSM | attribution / ODbL | curated | Partial inventory |

## Workbook mapping (Stage 2)

- Multi-row header merge + numeric TTI detection.
- Detected published-like TTI cell count: **3073** (expected ~73920 if complete) — parser still incomplete vs published scope; raw values preserved without unit guessing.
- Stage 01 OD sample remains **Table 0 directed point pairs** (synthetic endpoint combinations), **not** verified observed Waze trajectories. Holdout 16 ODs locked.

## Charging inventory

Label: **documented partial inventory** (`inventory_version=stage2_partial_v1`).

| Site | Connectors | Coord provenance | Uncertainty | Dacia Type2-conservative |
|------|------------|------------------|-------------|---------------------------|
| FastVolt Panoramique | Type2\|CCS\|CHAdeMO | Nominatim street | ~150 m | included |
| Marina Shopping | Type2\|CCS\|unknown | Nominatim POI | ~120 m | included |
| Massira Corner | Type2 | PlugShare listed | ~40 m | included |
| Tafraouti | CCS\|CHAdeMO only | Nominatim street | ~200 m | **excluded** |
| Morocco Mall / Hay Hassani | — | — | — | outside SUMO extent |

OCM API key absent in environment; Overpass + public directories used. No claim that four (or three) are all Casablanca stations.

## Vehicle filters

- Primary case: Dacia Type2-conservative → **3** compatible snapped sites (≥ G2 minimum of 3).
- Megane CCS-capable → 4 sites (diagnostic; Stage 2 gates use primary).
