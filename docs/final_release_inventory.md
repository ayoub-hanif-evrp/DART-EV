# Final research release inventory

## Release identity

- Immutable scientific tag: `research-final-v1` @ `96ba88572e4dc7bb9212a466484685a9a03d0001`
- Presentation tag: `presentation-final-v1` (tip SHA is the annotated tag target)
- Evidence parent for matched long-revision panel: `7c74b1f23147c6741358d8abf80874c1f58b38b3`
- Manuscript under `paper/`: untouched

## Active results set

### Reports
- `results/RESULTS.md` — scientific reading guide
- `FINAL_REPORT.md`
- `results/source/validated_claims.json`
- `results/source/package2_campaign/scientific_conclusion.md`
- `docs/package2_figure_visual_review.md`

### Main figures (6)
- `results/figures/main/F01_method.png`
- `results/figures/main/F02_study_area.png`
- `results/figures/main/F03_compression.png`
- `results/figures/main/F04_repeated_revisions.png`
- `results/figures/main/F05_short_lifecycle.png`
- `results/figures/main/F06_physical_validation.png`

### Supplementary figures (3)
- `results/figures/supplementary/S01_discretization.png`
- `results/figures/supplementary/S02_charging_access.png`
- `results/figures/supplementary/S03_validation_diagnostics.png`

### Main tables (4)
- `results/tables/main/T01_study_and_exactness.md`
- `results/tables/main/T02_compression.md`
- `results/tables/main/T03_computational_performance.md`
- `results/tables/main/T04_prediction_and_feasibility.md`

### Supplementary tables (3)
- `results/tables/supplementary/ST01_validation_details.md`
- `results/tables/supplementary/ST02_discretization_and_ablation.md`
- `results/tables/supplementary/ST03_benchmark_details.md`

### Key compact evidence
- `results/source/package2_campaign/{rows,summary,scientific_conclusion}.json|.md`
- `results/source/package3_physical/`
- `results/source/prior/network_display.json`
- `results/source/prior/study_map_lonlat.json`
- `configs/long_revision_demand_maintained_amendment_01.json`
- `results/verification/release_manifest.json`

## Headline numbers (from deposited rows)

| Finding | Value |
| --- | --- |
| Exactness (Package 2) | 114/114 jobs, 0 mismatches |
| Label reduction S=100 k=2 | 0.7876315 → 78.8% |
| S=100 labels all-site / top-k | 1,139,494 / 241,993 |
| Short maintained-demand design median | 0.9554 (6/16) |
| Long full lifecycle maintained-demand/repair | 9.03235 (12/12) |
| Long per-workload lifecycle ratios | 9.70, 10.40, 8.16, 1.49 |
| Package 3 R1/R2 same-SOC arrival MedAE | 23 s / 63 s |
| Package 3 R2 same-SOC reserve | 16/16 TN; stress FP 2/4 |
| Short-panel verdict | `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE` |
