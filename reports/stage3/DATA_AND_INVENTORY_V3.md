# Data and Inventory V3

## Inventory

**Label:** documented partial compatible inventory (`stage3_partial_v1`).

Primary Type2-conservative cohort (3 sites): FastVolt Panoramique, Marina Shopping, Massira Corner. Tafraouti CCS-only excluded for Dacia. Not a census of Casablanca chargers. Coordinate uncertainty 40–150 m (Nominatim/POI). OCM key absent. Map: `results/stage3/plots/inventory_map.png`.

## Network

Casablanca-SUMO v2.2 hash unchanged. Passenger legality via `lane.allows("passenger")`. Study extent = SUMO bbox; western malls outside.

## Workbook

SHA-256 `4778abff…`. Day sheets (`Table 5`–`11`) expose **Travel real-time (min)** (cols 12–35) and published **TTI** (cols 36–59), 441 trajectory rows × 7 days × 24 hours.

| Metric | Value |
|--------|-------|
| Expected published TTI cells | 73,920 (440 × 7 × 24) |
| Reconstructed numeric TTI | **74,081** (441 rows/sheet; 7 non-positive/invalid) |
| Missing TTI cells | 0 |
| Travel-time cells | 74,088 |

Artifacts: `results/stage3/workbook_tti_audit.json`, regenerate tidy CSV via `python -m dart_ev.cli stage3 workbook-tti` (large `tti_hourly_long.csv` kept local / gitignored). Descriptive hourly medians only — **not** used to calibrate SUMO edge times or Stage 3 policy figures. Stage 1 OD sample remains synthetic Table-0 pairs.
