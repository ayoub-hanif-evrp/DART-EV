# DART-EV results

Authoritative scientific reading guide for the frozen method. Manuscript under `paper/` is researcher-owned and not updated here. Reproduce numbers from `results/source/` and `results/source/validated_claims.json`.

## Headline findings

1. **Exactness.** Package 2 completed 114/114 jobs with 0 threshold mismatches under corrected equal-service accounting.
2. **Distinct-site compression.** At nominal S=100 and k=2, median label reduction 0.788 (78.8%) with median effective reachable sites S_x=6. S=3 shows 0% reduction.
3. **Repeated revisions.** On 100-revision matched workloads with equivalent queries, full-lifecycle maintained-demand / DART-EV median 9.03× (12/12 timing repetitions across 4 workload designs).
4. **Honest limits.** Short maintained-demand design median 0.955× (6/16) → `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`. Prior matched forecast MedAE improved 248.5→30 s and 815→51.6 Wh, but near-reserve stress still yields false-feasible cases. Step 7 1.239×/2.119× remain INVALID as equal-service evidence. Historical 1.5× local goal remains missed.

## Main figures

### F01_method — What DART-EV computes

![Illustrative toy DAG: forward travel accumulates energy cost; backward labels store the minimum starting charge for distinct sites A and B under a 2 Wh terminal reserve. After the B-bound arc rises from +4 to +6 Wh, only dirty ancestors are repaired (O: 7,8→7,10 Wh; J: 5,6→5,8 Wh). Top-k keeps the k lowest distinct-site thresholds.](figures/main/F01_method.png)

Illustrative toy DAG: forward travel accumulates energy cost; backward labels store the minimum starting charge for distinct sites A and B under a 2 Wh terminal reserve. After the B-bound arc rises from +4 to +6 Wh, only dirty ancestors are repaired (O: 7,8→7,10 Wh; J: 5,6→5,8 Wh). Top-k keeps the k lowest distinct-site thresholds.

**Reading note.** Shows exact distinct-site thresholds and causal repair on a toy DAG. It does not claim these Wh values are Casablanca measurements.

### F02_study_area — Where the study was run

![Georeferenced Casablanca study map from Casablanca-SUMO v2.2 (OSM-derived, CC BY 4.0). Locator shows the verified city footprint and study bounding box; detail shows analyzed passenger roads, origins O1–O8, approach proxies S1–S3, and U1/U2 speed-restriction corridors with inset. Stations are street-approach proxies, not operational chargers.](figures/main/F02_study_area.png)

Georeferenced Casablanca study map from Casablanca-SUMO v2.2 (OSM-derived, CC BY 4.0). Locator shows the verified city footprint and study bounding box; detail shows analyzed passenger roads, origins O1–O8, approach proxies S1–S3, and U1/U2 speed-restriction corridors with inset. Stations are street-approach proxies, not operational chargers.

**Reading note.** Identifies Casablanca, the analyzed passenger footprint, origins, approach proxies and U1/U2 speed corridors. It does not imply the full city network was simulated.

### F03_compression — Does top-k reduce stored work?

![Measured top-k label reduction at k=2 versus nominal site count S (panel a), reaching 78.8% at S=100. Panel b compares median all-site versus top-k stored labels; at S=100 these are 1,139,494 versus 241,993. Effective reachable counts S_x are reported under the figure, not on a dual axis. Label reduction is not total RAM.](figures/main/F03_compression.png)

Measured top-k label reduction at k=2 versus nominal site count S (panel a), reaching 78.8% at S=100. Panel b compares median all-site versus top-k stored labels; at S=100 these are 1,139,494 versus 241,993. Effective reachable counts S_x are reported under the figure, not on a dual axis. Label reduction is not total RAM.

**Reading note.** Reports measured label reduction up to 78.8% at S=100 with explicit label counts. It does not claim total RAM savings.

### F04_repeated_revisions — When does the index pay off?

![Matched 100-revision workloads with equivalent threshold queries after every revision. Panel a: median full lifecycle seconds for DART-EV, compressed rebuild, and maintained demand. Panel b: per-repeat maintained-demand/DART-EV ratios (diamonds = medians). Aggregate maintained-demand lifecycle median 9.03×. Update-only ratios stay in the tables.](figures/main/F04_repeated_revisions.png)

Matched 100-revision workloads with equivalent threshold queries after every revision. Panel a: median full lifecycle seconds for DART-EV, compressed rebuild, and maintained demand. Panel b: per-repeat maintained-demand/DART-EV ratios (diamonds = medians). Aggregate maintained-demand lifecycle median 9.03×. Update-only ratios stay in the tables.

**Reading note.** Full-lifecycle advantage under 100 localized revisions with repeated queries (aggregate maintained-demand median 9.03×). Update-only costs are not interchangeable with lifecycle totals.

### F05_short_lifecycle — Is DART-EV always faster?

![Design-level paired lifecycle ratios for all 16 short-panel designs across five comparators. Primary maintained-demand median 0.955× with 6/16 wins. Parity at 1. Three repeats per design are not independent demand draws. Verdict `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`.](figures/main/F05_short_lifecycle.png)

Design-level paired lifecycle ratios for all 16 short-panel designs across five comparators. Primary maintained-demand median 0.955× with 6/16 wins. Parity at 1. Three repeats per design are not independent demand draws. Verdict `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`.

**Reading note.** Honest short-panel result: maintained-demand design median 0.955× (6/16). Negative primary comparison is intentional evidence.

### F06_physical_validation — How accurate are simulated thresholds?

![Package 3 simulated validation. Panel a: arrival MedAE by scope (rank-1/rank-2 same-SOC 23 s / 63 s) with prior matched improvement inset. Panel b: predicted versus experienced reserve margin; shaded false-feasible quadrant. Rank-2 same-SOC is 16/16 TN (not a positive-recommendation result); near-reserve stress retains FP.](figures/main/F06_physical_validation.png)

Package 3 simulated validation. Panel a: arrival MedAE by scope (rank-1/rank-2 same-SOC 23 s / 63 s) with prior matched improvement inset. Panel b: predicted versus experienced reserve margin; shaded false-feasible quadrant. Rank-2 same-SOC is 16/16 TN (not a positive-recommendation result); near-reserve stress retains FP.

**Reading note.** Package 3 arrival errors and reserve margins, plus prior matched improvement. Rank-2 same-SOC 16/16 TN is not a positive safety result; stress FP=2/4.

## Main tables

- [T01 study and exactness](tables/main/T01_study_and_exactness.md)
- [T02 compression](tables/main/T02_compression.md)
- [T03 computational performance](tables/main/T03_computational_performance.md)
- [T04 prediction and feasibility](tables/main/T04_prediction_and_feasibility.md)

## Supplementary figures and tables

- [S01 discretization](figures/supplementary/S01_discretization.png) — Clock padding versus minimum-charge difference on fixed development routes (dots = routes; diamond = median), and eight-origin horizon builds with resource limits marked explicitly rather than as zeros.
- [S02 charging access](figures/supplementary/S02_charging_access.png) — Signed change in minimum starting charge (restricted − recurring) by origin for rank-1 and rank-2 under the same physical grid. Unchanged thresholds sit on zero; the largest absolute change is annotated by rule.
- [S03 validation diagnostics](figures/supplementary/S03_validation_diagnostics.png) — Supplementary decision diagnostics: Package 3 reserve TP/FP/TN/FN stacks, and arrival MedAE across prior/corrected/fresh cohorts. External VED Leaf traces are plausibility only, not local validation.
- [ST01 validation details](tables/supplementary/ST01_validation_details.md)
- [ST02 discretization and ablation](tables/supplementary/ST02_discretization_and_ablation.md)
- [ST03 benchmark details](tables/supplementary/ST03_benchmark_details.md)

[Complete captions](figures/CAPTIONS.md) · [Checked numeric sources](source/) · [Audit receipts](verification/) · [Final inventory](../docs/final_release_inventory.md)

Road geometry is observational. Demand and EV outcomes are simulated. Three street proxies establish modeled approach eligibility. Station operations and local on-road battery behavior remain unmeasured.
