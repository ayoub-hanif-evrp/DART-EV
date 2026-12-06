# Final research release inventory

## Release identity

- Immutable scientific tag: `research-final-v1` @ `96ba88572e4dc7bb9212a466484685a9a03d0001` (unchanged)
- Earlier presentation tag: `presentation-final-v1` (unchanged)
- Final results package: `results-final-v1` (annotated tag on the commit that introduced this inventory)
- Manuscript under `paper/`: not modified

## Report

- `results/RESULTS.md`: six sections (study setting and correctness, charging accessibility, compression efficiency, computational performance, simulated physical validation, limitations)
- `results/figures/CAPTIONS.md`: five figure captions
- `FINAL_REPORT.md`, `docs/claim_evidence_matrix.md`, `docs/figure_visual_review.md`, `docs/cleanup_receipt.md`

## Main figures (5)

| File | Shows |
| --- | --- |
| `results/figures/main/F01_study_area.png` | Casablanca study area in UTM 29N metres with road context, coastline, origins, charging approach proxies and U1/U2 |
| `results/figures/main/F02_charging_accessibility.png` | Minimum starting charge (kWh) for the first and second distinct options at 8 origins |
| `results/figures/main/F03_compression.png` | Stored labels removed at k = 2 for S = 3, 10, 25, 50, 100 |
| `results/figures/main/F04_computational_performance.png` | Total seconds for a cold start plus 100 revisions, with paired speedups |
| `results/figures/main/F05_feasibility_validation.png` | Correct and incorrect feasibility decisions in 56 simulated trips |

No supplementary figures.

## Main tables (4)

- `results/tables/main/T01_compression.md`
- `results/tables/main/T02_repeated_revision_performance.md`
- `results/tables/main/T03_short_workload_comparison.md`
- `results/tables/main/T04_physical_validation.md`

## Supplementary tables (3)

- `results/tables/supplementary/ST01_charging_thresholds.md`: baseline and restricted thresholds, time step per origin
- `results/tables/supplementary/ST02_discretization_and_resource_caps.md`: time-step rounding, coarser-step changes, state-cap outcomes
- `results/tables/supplementary/ST03_validation_details.md`: additional error measures and earlier route panels

## Generators and checks

- `src/dart_ev/release_figures.py`: five figures and the shared record-level statistics
- `src/dart_ev/release_publication.py`: tables, captions, `RESULTS.md`, manuscript values, reproduction
- `scripts/build_study_area_map.py`: offline builder for `results/source/prior/study_area_map.json` (needs pyproj and the local Casablanca-SUMO network)
- `scripts/build_release_manifest.py`, `scripts/verify_final_release.py`, `scripts/archive_obsolete.py`

## Key compact evidence

- `results/source/package2_campaign/rows.json` (compression, short and long-revision timings)
- `results/source/package3_physical/{forecasts,outcomes}.json` (simulated validation)
- `results/source/release_summary.json` (thresholds, discretization, resource caps)
- `results/source/prior/network_display.json`, `study_area_map.json`, `osm_coastline_casablanca.json`
- `results/source/validated_claims.json`, `results/verification/release_manifest.json` (112 checksummed files)

## Headline numbers (recomputed from deposited records)

| Finding | Value |
| --- | --- |
| Exactness | 114/114 jobs, 0 threshold mismatches |
| Starting charge, first / second option | 1.49–1.75 kWh / 1.76–2.05 kWh; restrictions change 2 of 16 thresholds (+31.9 and +26.5 Wh) |
| Labels removed at k = 2, S = 3 → 100 | 0.0, 14.8, 38.0, 63.6, 78.8% |
| 100-revision paired speedup over maintained-graph search | 9.70×, 10.40×, 8.16×, 1.49× |
| Short workloads, design median (DART-EV faster) | maintained-graph search 0.955× (6/16); fresh-graph search 1.784× (16/16); forward search 3.263× (16/16); full rebuild 0.913× (4/16); all-site index 0.878× (3/16) |
| Simulated feasibility, 56 trips | 2 incorrectly feasible, 4 incorrectly infeasible; arrival error 23 s (first) / 63 s (second) |
