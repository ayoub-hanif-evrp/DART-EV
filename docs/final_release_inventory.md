# Final research release inventory

## Release identity

- Tag: `research-final-v1` (authoritative tip SHA is the annotated tag target)
- Evidence commit: `7c74b1f23147c6741358d8abf80874c1f58b38b3` (matched long-revision maintained-demand panel and publication refresh)
- Manuscript under `paper/`: untouched

## Active results set

### Reports
- `results/RESULTS.md`
- `FINAL_REPORT.md`
- `results/source/validated_claims.json`
- `results/source/package2_campaign/scientific_conclusion.md`

### Main figures (6)
- `results/figures/main/F01_method.png`
- `results/figures/main/F02_study_area.png`
- `results/figures/main/F03_prediction_accuracy.png`
- `results/figures/main/F04_charging_access.png`
- `results/figures/main/F05_update_performance.png`
- `results/figures/main/F06_scalability.png`

### Supplementary figures (3)
- `results/figures/supplementary/S01_discretization.png`
- `results/figures/supplementary/S02_energy_and_trace.png`
- `results/figures/supplementary/S03_reserve_decisions.png`

### Main tables (4)
- `results/tables/main/T01_study_and_exactness.md`
- `results/tables/main/T02_prediction_and_feasibility.md`
- `results/tables/main/T03_computational_performance.md`
- `results/tables/main/T04_scalability_and_access.md`

### Supplementary tables (3)
- `results/tables/supplementary/ST01_validation_details.md`
- `results/tables/supplementary/ST02_discretization_and_ablation.md`
- `results/tables/supplementary/ST03_benchmark_details.md`

### Key compact evidence
- `results/source/package2_campaign/{rows,summary,scientific_conclusion}.json|.md`
- `results/verification/package2_campaign_receipt.json`
- `configs/long_revision_demand_maintained_amendment_01.json`
- `results/verification/release_manifest.json`

## Headline numbers

| Finding | Value |
| --- | --- |
| Exactness (Package 2) | 114/114 jobs, 0 mismatches |
| Label reduction S=100 k=2 | 0.788 |
| Short maintained-demand design median | 0.955 (6/16) |
| Short maintained-demand run median | 0.978 (23/48) |
| Long sparse update-only rebuild/repair | 5.70 |
| Long full lifecycle maintained-demand/repair | 9.03 (12/12) |
| Short-panel verdict | `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE` |
