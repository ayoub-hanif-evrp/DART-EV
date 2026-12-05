# DART-EV results

The mathematical index remains exact under the finite prediction model. Causal state discovery and repair are supported by full row and witness checks. Independent SUMO replays establish the following application scope.

The manuscript under `paper/` is **not updated** by this revision campaign and may contain stale unequal-service or pre–fair-campaign numbers; use this RESULTS file and `results/source/validated_claims.json` as the authoritative evidence package.

Matched earlier forecast errors fell from 248.5 to 30 s and 815 to 51.6 Wh. On 16 new selected drives, median absolute errors were 26.0 s and 51.0 Wh. Joint counts were 8 true feasible, 0 false feasible, 8 true infeasible and 0 false infeasible. The fresh paths use their actual search resolution.

The new local end-to-end ratio was 1.02× [0.85–94.80] and missed the 1.5× target.

Historical sealed fair campaign (108 jobs, 105 ok, 3 resource_limit, 0 mismatches): lifecycle medians on-demand 1.239, forward 2.119, rebuild 1.000. **Package 1 amendment:** the 1.239× / 2.119× lifecycle ratios are **INVALID as equal-service evidence** (timing defects A–D; `docs/timing_contract_correction.md`). Historical 1.5× goal remains missed. Unequal-service headlines are not confirmatory.

**Active confirmatory campaign (Package 2; timing contract package1-corrected-v1):** 114/114 ok, 0 mismatches; 16 short scenario designs × 3 repeats on a shared historical-motion model. Short-panel maintained-demand design median 0.955 (wins 6/16); run median 0.978. Fresh-graph demand 1.672; forward 3.459; rebuild 0.909; all-site 0.839. Compression at S=100 k=2: label reduction 0.788 (median S_x=6; S=3 reduction 0). Amendment long-revision-demand-maintained-v1: sparse update-only rebuild/repair 5.70; 100-revision full lifecycle maintained-demand/repair median 9.03 (wins 12/12). Short-panel verdict EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE. Long localized revisions with repeated queries favor the index; short panels do not. Ratio direction baseline/DART-EV.

Step 8 sealed both-rank / near-deadline panel (36/36 valid; paired seeds 290001–290011): rank-1 arrival/margin MedAE 29.5 s / 31.1 Wh (joint 8/0/4/0); rank-2 MedAE 63.0 s / 53.4 Wh (joint 4/4/4/0; false feasible among predicted feasible 0.5). Deadline stress: 8 predicted late, 6 actual late. Reserve-buffer comparator deferred. Manuscript not updated.

Package 3 fresh same-SOC physical panel (56/56 valid; seeds 291001–291015; lock 2026-12-04T21:21:30Z; predictor historical_motion retained): rank-1 same-SOC arrival/margin MedAE 23.0 s / 45.5 Wh (joint 8/0/8/0); rank-2 same-SOC MedAE 63.0 s / 84.3 Wh (joint 0/0/16/0; reserve FP=0). Near-reserve stress rank-2 reserve FP=2/4. Simulator scope only; no field/safety claim. Step 8 deposits unchanged.
An eight-origin 600-second index fit at 5 s in the development probe. The 600-second selected-route panel yielded 16 first-site and 16 second-site witnesses. Longer horizon caps bound the application.

## Figures

![A hypothetical road update changes the energy cost to site B. The terminal thresholds for sites A and B stay at the 2 Wh reserve. The two ancestor states recompute their distinct-site labels.](figures/main/F01_method.png)

A hypothetical road update changes the energy cost to site B. The terminal thresholds for sites A and B stay at the 2 Wh reserve. The two ancestor states recompute their distinct-site labels.

![Casablanca study footprint in the pinned metric SUMO grid. The dashed boundary contains the legal passenger graph used for expansion. Markers show eight origins and three compatible street-access proxies. Orange marks the two speed-restriction corridors. Geometry source is Casablanca-SUMO v2.2 based on OpenStreetMap.](figures/main/F02_study_area.png)

Casablanca study footprint in the pinned metric SUMO grid. The dashed boundary contains the legal passenger graph used for expansion. Markers show eight origins and three compatible street-access proxies. Orange marks the two speed-restriction corridors. Geometry source is Casablanca-SUMO v2.2 based on OpenStreetMap.

![Empirical error distributions for the earlier and corrected forecasts on the same 144 legal paths across 12 independent draws. The dashed line shows a separate sample of 16 new index-selected drives forecast at their actual search grid. The horizontal scale is linear up to 10 and logarithmic beyond.](figures/main/F03_prediction_accuracy.png)

Empirical error distributions for the earlier and corrected forecasts on the same 144 legal paths across 12 independent draws. The dashed line shows a separate sample of 16 new index-selected drives forecast at their actual search grid. The horizontal scale is linear up to 10 and logarithmic beyond.

![Starting battery needed to reach the first and second distinct sites within 600 s. Compare recurring and restricted arms for the eight assigned origin–draw combinations. Lines join matched grids. Origins whose 2 s expansion exceeded its cap use the documented 5 s fallback.](figures/main/F04_charging_access.png)

Starting battery needed to reach the first and second distinct sites within 600 s. Compare recurring and restricted arms for the eight assigned origin–draw combinations. Lines join matched grids. Origins whose 2 s expansion exceeded its cap use the documented 5 s fallback.

![Package 2 corrected equal-service campaign (ratio = baseline / DART-EV). Left: design-level short-lifecycle medians across 16 scenario designs with maintained demand as the primary short-panel comparator. Right: 100-revision matched panel under amendment long-revision-demand-maintained-v1 — teal triangles are update-only rebuild/repair ratios; blue circles are full lifecycle maintained-demand/repair ratios with equivalent queries after every revision.](figures/main/F05_update_performance.png)

Package 2 corrected equal-service campaign (ratio = baseline / DART-EV). Left: design-level short-lifecycle medians across 16 scenario designs with maintained demand as the primary short-panel comparator. Right: 100-revision matched panel under amendment long-revision-demand-maintained-v1 — teal triangles are update-only rebuild/repair ratios; blue circles are full lifecycle maintained-demand/repair ratios with equivalent queries after every revision.

![Package 2 compression and origin scaling. Left: label reduction 1−L_topk/L_allsite at k=2 versus nominal site count S, with median effective reachable sites S_x (hypothetical geometry-only sites beyond Casablanca’s three approaches). Right: demand/index cold lifecycle ratios versus origin count at 300 s and 600 s / 5 s. Label reduction is not total-memory savings.](figures/main/F06_scalability.png)

Package 2 compression and origin scaling. Left: label reduction 1−L_topk/L_allsite at k=2 versus nominal site count S, with median effective reachable sites S_x (hypothetical geometry-only sites beyond Casablanca’s three approaches). Right: demand/index cold lifecycle ratios versus origin count at 300 s and 600 s / 5 s. Label reduction is not total-memory savings.

## Tables

- [T01 study and exactness](tables/main/T01_study_and_exactness.md)
- [T02 prediction and feasibility](tables/main/T02_prediction_and_feasibility.md)
- [T03 computational performance](tables/main/T03_computational_performance.md)
- [T04 scalability and access](tables/main/T04_scalability_and_access.md)

## Supplementary evidence

- [S01 discretization](figures/supplementary/S01_discretization.png)
- [S02 energy and trace](figures/supplementary/S02_energy_and_trace.png)
- [S03 reserve decisions](figures/supplementary/S03_reserve_decisions.png)
- [ST01 validation details](tables/supplementary/ST01_validation_details.md)
- [ST02 discretization and ablation](tables/supplementary/ST02_discretization_and_ablation.md)
- [ST03 benchmark details](tables/supplementary/ST03_benchmark_details.md)

[Complete captions](figures/CAPTIONS.md) · [Checked numeric sources](source/) · [Audit receipts](verification/)

Road geometry is observational. Demand and EV outcomes are simulated. External OD estimates and measured Leaf trips provide aggregate plausibility. Three street proxies establish modeled approach eligibility. Station operations and local on-road battery behavior remain unmeasured.
