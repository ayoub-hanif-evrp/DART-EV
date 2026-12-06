# DART-EV results

DART-EV maintains, for every state of a time-expanded road graph, the minimum starting charge needed to reach the k best distinct charging sites, and repairs these thresholds after network revisions. All numbers below are recomputed from the deposited records in `results/source/`. The manuscript under `paper/` is not changed here.

## 1. Study setting and correctness

![Figure 1](figures/main/F01_study_area.png)

*Figure 1.* Study area in Casablanca, Morocco, drawn in WGS 84 / UTM zone 29N metres with latitude and longitude ticks. Dark blue-grey lines are the 6,268 analysed road links; light grey lines are surrounding roads by OpenStreetMap class. Circles mark the 8 trip origins, green squares the 3 charging approach proxies (street approaches to listed charging locations; charger operation is not observed), and the red and purple lines the speed-restriction corridors U1 (296 m) and U2 (164 m). Roads: Casablanca-SUMO v2.2 (CC BY 4.0); coastline © OpenStreetMap contributors (ODbL).

The study covers 6,268 road links and 16,203 legal turns in central Casablanca, with 8 trip origins, 3 charging approach proxies and two speed-restriction corridors. The vehicle has a 26.8 kWh battery and must keep a 5% reserve (1.34 kWh). Demand and vehicle outcomes are simulated. All compared methods returned identical thresholds: the confirmatory campaign completed 114/114 jobs with 0 threshold mismatches, and the correctness receipt (`results/verification/correctness_receipt.json`) reports 0 mismatches across 60 randomized graphs and 40 online revisions.

## 2. Charging accessibility

![Figure 2](figures/main/F02_charging_accessibility.png)

*Figure 2.* Minimum starting charge needed to reach the first and second distinct charging options from each origin within a 600 s deadline while keeping the 1.34 kWh arrival reserve (baseline network; one simulated traffic draw per origin, normal traffic for O1, O3, O5, O7 and rush hour otherwise). Thresholds use a 2 s time step for O1, O2, O7, O8; for O3, O4, O5, O6 the 2 s build exceeded the 600,000-state cap and a 5 s step was used. Restricting U1 or U2 changed only the first option of O1 (+31.9 Wh) and the second option of O4 (+26.5 Wh); all values are listed in Supplementary Table 1.

Within the 600 s deadline every origin can reach two distinct charging options. The first option needs 1.49–1.75 kWh at departure and the second 1.76–2.05 kWh; the gap between them ranges from 0.10 to 0.52 kWh. Speed restrictions changed only 2 of 16 thresholds, by at most 31.9 Wh ([Supplementary Table 1](tables/supplementary/ST01_charging_thresholds.md)).

## 3. Compression efficiency

![Figure 3](figures/main/F03_compression.png)

*Figure 3.* Share of stored labels removed when each graph state keeps only its two best distinct charging sites (k = 2) instead of all reachable sites: 0% at S = 3 rising to 78.8% at S = 100. Medians over 6–9 profiles per site count on a shared graph (8 origins, 300 s horizon, 5 s time step). S = 3 uses only the three real charging approach proxies; larger S adds hypothetical geometry-only sites. This is a label count, not computer memory.

With only the three real proxies (S = 3) the median number of reachable sites is 1 and keeping the two best sites removes no labels. As hypothetical sites are added, the share removed rises to 78.8% at S = 100 (1.14 million versus 242 thousand labels; [Table 1](tables/main/T01_compression.md)). These are label counts, not memory measurements.

## 4. Computational performance

![Figure 4](figures/main/F04_computational_performance.png)

*Figure 4.* Total time for a cold start plus 100 network revisions in four workloads (median of 3 repeats). After the cold start and after every revision, each method answers the same threshold query batch for 4 origins (101 batches; 300 s horizon, 5 s time step, 3 real sites). The right-hand column gives the DART-EV speedup over maintained-graph search as the median of the 3 paired per-repeat ratios. Update-only timings are excluded. No threshold mismatches occurred.

Over 100 localized revisions with a query batch after each, DART-EV was 8.16–10.40× faster than maintained-graph search and 3.26–4.14× faster than a full rebuild. When network-wide changes are mixed in, the advantage shrinks to 1.49× and 1.29× ([Table 2](tables/main/T02_repeated_revision_performance.md)).

In 16 short workloads DART-EV shows no clear advantage over maintained-graph search (median ratio 0.955×, faster in 6/16 designs), full rebuild (0.913×) or an all-site index (0.878×). It is faster than fresh-graph search (1.784×) and forward search (3.263×) in all 16 designs ([Table 3](tables/main/T03_short_workload_comparison.md)). The index pays off when many revisions and queries share one maintained structure.

## 5. Simulated physical validation

![Figure 5](figures/main/F05_feasibility_validation.png)

*Figure 5.* Feasibility decisions in 56 simulated SUMO trips that were not used to fit the forecast. A trip is feasible if it reaches the charging approach before its deadline with at least the 1.34 kWh reserve. In the first two cohorts the starting charge is set 80 Wh above or below the first alternative's threshold and the second alternative is tested at the same charge. Ordinary charge and near-reserve stress start 500 Wh and 80 Wh above the larger of the two thresholds. Deadline stress sets the deadline 12 s before or after the predicted arrival. The 16 all-negative second-alternative cases are correct but do not establish reliable positive second-site recommendations.

Across 56 simulated trips the forecast gave 2 incorrectly feasible and 4 incorrectly infeasible decisions. Median arrival-time error was 23 s for the first alternative and 63 s for the second. The incorrectly feasible decisions were second-alternative trips under near-reserve stress (2 of 4); the incorrectly infeasible decisions came from the deadline-stress cohort (4 of 8), where trips predicted to be late arrived in time. The 16 second-alternative trips at the first alternative's charge were all correctly predicted infeasible, which does not demonstrate reliable positive second-site recommendations ([Table 4](tables/main/T04_physical_validation.md)).

## 6. Limitations

- All demand, traffic and battery outcomes are simulated in SUMO; no on-road or charger-operation data were collected.
- The three charging sites are street approach proxies for listed locations. Sites beyond S = 3 are hypothetical.
- Thresholds at 600 s for O3–O6 use a 5 s time step because the 2 s build exceeded the 600,000-state cap; longer horizons hit the cap at every tested step ([Supplementary Table 2](tables/supplementary/ST02_discretization_and_resource_caps.md)).
- Near-reserve stress still produced incorrectly feasible second-alternative decisions, and an earlier 36-trip panel recorded 4 more; a reserve buffer was not calibrated ([Supplementary Table 3](tables/supplementary/ST03_validation_details.md)).
- DART-EV is not faster on short workloads (Section 4). The earlier 1.239× and 2.119× lifecycle ratios are INVALID as equal-service evidence, and the historical 1.5× local end-to-end goal was missed (`docs/timing_contract_correction.md`, `results/source/validated_claims.json`).

---

Figure captions: [CAPTIONS.md](figures/CAPTIONS.md). Numeric sources: [results/source](source/). Audit receipts: [results/verification](verification/). Inventory: [docs/final_release_inventory.md](../docs/final_release_inventory.md).
