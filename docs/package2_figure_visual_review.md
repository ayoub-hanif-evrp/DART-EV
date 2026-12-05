# Presentation figure visual review

Review date: 2026-12-05  
Release tag kept immutable: `research-final-v1`  
Presentation commit: recorded at push  

All PNGs inspected at full resolution (~3105 px wide, 450 dpi).

| Path | Pixels (W×H) | DPI | Visual verdict |
| --- | --- | ---: | --- |
| `results/figures/main/F01_method.png` | 3105×1147 | 450 | PASS — before/after DAG with named sites, Wh labels, forward travel / backward thresholds, repair highlighted |
| `results/figures/main/F02_study_area.png` | 3105×2407 | 450 | PASS — lon/lat locator + detailed network, O1–O8, S1–S3, U1/U2 inset, scale, north, attribution |
| `results/figures/main/F03_compression.png` | 3105×1282 | 450 | PASS — 0/14.8/38.0/63.6/78.8% bars; S=100 label counts 1,139,494 vs 241,993; S_x in footer |
| `results/figures/main/F04_repeated_revisions.png` | 3105×1417 | 450 | PASS — absolute lifecycle seconds + per-repeat ratios; 9.70/10.40/8.16/1.49× labels |
| `results/figures/main/F05_short_lifecycle.png` | 3105×1372 | 450 | PASS — all 16 design ratios × 5 comparators; primary 0.955× (6/16); parity marked |
| `results/figures/main/F06_physical_validation.png` | 3105×1372 | 450 | PASS — Package 3 MedAE; reserve scatter with false-feasible quadrant; 16/16 TN and 2/4 stress FP |
| `results/figures/supplementary/S01_discretization.png` | 3105×1237 | 450 | PASS — grid padding and resource-limit markers |
| `results/figures/supplementary/S02_charging_access.png` | 3105×1327 | 450 | PASS — signed ΔWh by origin/rank; zeros visible |
| `results/figures/supplementary/S03_validation_diagnostics.png` | 3105×1282 | 450 | PASS — reserve stacks + cohort MedAE |

## Old → new mapping

| Former | Current |
| --- | --- |
| F03_prediction_accuracy.png | F03_compression.png |
| F04_charging_access.png | F04_repeated_revisions.png (access → S02) |
| F05_update_performance.png | F05_short_lifecycle.png (long panel → F04) |
| F06_scalability.png | F06_physical_validation.png (compression → F03) |
| S02_energy_and_trace.png | S02_charging_access.png |
| S03_reserve_decisions.png | S03_validation_diagnostics.png |
| T02_prediction_and_feasibility.md | T02_compression.md |
| T04_scalability_and_access.md | T04_prediction_and_feasibility.md |

## Geographic checks (F02)

- Transform: SUMO xy − netOffset → UTM zone 29 → WGS84 lon/lat (pinned in `results/source/prior/study_map_lonlat.json`)
- 1 km north projection ≈ 1000.9 m
- North = increasing latitude
- S1/S3 snap vs listing within tens of metres; S2 uses approach-proxy snap (listing offset expected)
- No live tiles; no invented coastline
