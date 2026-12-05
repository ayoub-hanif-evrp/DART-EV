# DART-EV results

Authoritative scientific reading guide for the frozen method. Manuscript under `paper/` is researcher-owned and not updated here. Reproduce numbers from `results/source/` and `results/source/validated_claims.json`.

## Headline findings

1. **Exactness.** Package 2 completed 114/114 jobs with 0 threshold mismatches under corrected equal-service accounting.
2. **Distinct-site compression.** At nominal S=100 and k=2, median label reduction 0.788 (78.8%) with median effective reachable sites S_x=6. S=3 shows 0% reduction.
3. **Repeated revisions.** On 100-revision matched workloads with equivalent queries, full-lifecycle maintained-demand / DART-EV median 9.03× (12/12 timing repetitions across 4 workload designs).
4. **Honest limits.** Short maintained-demand design median 0.955× (6/16) → `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`. Prior matched forecast MedAE improved 248.5→30 s and 815→51.6 Wh, but near-reserve stress still yields false-feasible cases. Step 7 1.239×/2.119× remain INVALID as equal-service evidence. Historical 1.5× local goal remains missed.

## Main figures

### F01_method — What DART-EV computes

![Toy example of exact repair. Travel costs add forward; each node stores the minimum starting charge to reach charging sites A and B (2 Wh reserve). After the arc to B rises from +4 to +6 Wh, only the affected ancestors are updated (Start 7&8→7&10 Wh).](figures/main/F01_method.png)

Toy example of exact repair. Travel costs add forward; each node stores the minimum starting charge to reach charging sites A and B (2 Wh reserve). After the arc to B rises from +4 to +6 Wh, only the affected ancestors are updated (Start 7&8→7&10 Wh).

**Reading note.** Shows exact distinct-site thresholds and causal repair on a toy DAG. It does not claim these Wh values are Casablanca measurements.

### F02_study_area — Where the study was run

![Casablanca study area from Casablanca-SUMO v2.2 (OpenStreetMap-derived). Blue markers are trip starts; triangles are street approaches to three listed charging locations (not operating chargers). Orange/gold lines are temporary speed limits U1 and U2.](figures/main/F02_study_area.png)

Casablanca study area from Casablanca-SUMO v2.2 (OpenStreetMap-derived). Blue markers are trip starts; triangles are street approaches to three listed charging locations (not operating chargers). Orange/gold lines are temporary speed limits U1 and U2.

**Reading note.** Identifies Casablanca, the analyzed passenger footprint, origins, approach proxies and U1/U2 speed corridors. It does not imply the full city network was simulated.

### F03_compression — Does top-k reduce stored work?

![Keeping only the two cheapest distinct charging sites removes up to 78.8% of stored labels at 100 sites (panel a). Panel b compares all-site storage with top-2 storage; at 100 sites the medians are 1,139,494 versus 241,993 labels. This is label storage, not total computer memory.](figures/main/F03_compression.png)

Keeping only the two cheapest distinct charging sites removes up to 78.8% of stored labels at 100 sites (panel a). Panel b compares all-site storage with top-2 storage; at 100 sites the medians are 1,139,494 versus 241,993 labels. This is label storage, not total computer memory.

**Reading note.** Reports measured label reduction up to 78.8% at S=100 with explicit label counts. It does not claim total RAM savings.

### F04_repeated_revisions — When does the index pay off?

![One hundred matched traffic updates with the same queries after every update. Panel a shows total seconds for search without an index, full rebuild, and DART-EV. Numbers mark how many times slower search is than DART-EV. Panel b shows the three repeats (diamonds = medians). Overall search/DART-EV median 9.03×.](figures/main/F04_repeated_revisions.png)

One hundred matched traffic updates with the same queries after every update. Panel a shows total seconds for search without an index, full rebuild, and DART-EV. Numbers mark how many times slower search is than DART-EV. Panel b shows the three repeats (diamonds = medians). Overall search/DART-EV median 9.03×.

**Reading note.** Full-lifecycle advantage under 100 localized revisions with repeated queries (aggregate maintained-demand median 9.03×). Update-only costs are not interchangeable with lifecycle totals.

### F05_short_lifecycle — Is DART-EV always faster?

![Sixteen short scenarios. Points are scenario designs; large markers are medians. Values above 1 mean the other method is slower than DART-EV. Against search on an already-updated graph the median is 0.955 (6/16 favour DART-EV) — no clear short-panel win.](figures/main/F05_short_lifecycle.png)

Sixteen short scenarios. Points are scenario designs; large markers are medians. Values above 1 mean the other method is slower than DART-EV. Against search on an already-updated graph the median is 0.955 (6/16 favour DART-EV) — no clear short-panel win.

**Reading note.** Honest short-panel result: maintained-demand design median 0.955× (6/16). Negative primary comparison is intentional evidence.

### F06_physical_validation — How accurate are simulated thresholds?

![Simulator checks only. Panel a: median arrival-time error for first/second site options (23 s / 63 s on the matched same-charge panel). Panel b: predicted versus actual spare battery; the shaded corner is wrongly predicted as feasible. Near-empty cases still produce wrong yes decisions.](figures/main/F06_physical_validation.png)

Simulator checks only. Panel a: median arrival-time error for first/second site options (23 s / 63 s on the matched same-charge panel). Panel b: predicted versus actual spare battery; the shaded corner is wrongly predicted as feasible. Near-empty cases still produce wrong yes decisions.

**Reading note.** Package 3 arrival errors and reserve margins, plus prior matched improvement. Rank-2 same-SOC 16/16 TN is not a positive safety result; stress FP=2/4.

## Main tables

- [T01 study and exactness](tables/main/T01_study_and_exactness.md)
- [T02 compression](tables/main/T02_compression.md)
- [T03 computational performance](tables/main/T03_computational_performance.md)
- [T04 prediction and feasibility](tables/main/T04_prediction_and_feasibility.md)

## Supplementary figures and tables

- [S01 discretization](figures/supplementary/S01_discretization.png) — Effect of time-step rounding on charge thresholds, and peak memory for eight trip starts. Crosses mark builds that hit the memory limit.
- [S02 charging access](figures/supplementary/S02_charging_access.png) — Change in required starting charge after a speed restriction (restricted minus baseline). Points on zero are unchanged.
- [S03 validation diagnostics](figures/supplementary/S03_validation_diagnostics.png) — Reserve yes/no decisions for first site, second site and near-empty stress, plus arrival-time error for old, corrected and new forecast cohorts.
- [ST01 validation details](tables/supplementary/ST01_validation_details.md)
- [ST02 discretization and ablation](tables/supplementary/ST02_discretization_and_ablation.md)
- [ST03 benchmark details](tables/supplementary/ST03_benchmark_details.md)

[Complete captions](figures/CAPTIONS.md) · [Checked numeric sources](source/) · [Audit receipts](verification/) · [Final inventory](../docs/final_release_inventory.md)

Road geometry is observational. Demand and EV outcomes are simulated. Three street proxies establish modeled approach eligibility. Station operations and local on-road battery behavior remain unmeasured.
