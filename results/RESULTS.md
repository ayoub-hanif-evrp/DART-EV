# DART-EV results

The mathematical index remains exact under the finite prediction model. Causal state discovery and repair are supported by full row and witness checks. Independent SUMO replays establish the following application scope.

Matched earlier forecast errors fell from 248.5 to 30 s and 815 to 51.6 Wh. On 16 new selected drives, median absolute errors were 26.0 s and 51.0 Wh. Joint counts were 8 true feasible, 0 false feasible, 8 true infeasible and 0 false infeasible. The fresh paths use their actual search resolution.

The new local end-to-end ratio was 1.02× [0.85–94.80] and missed the 1.5× target.

A frozen decisive panel (configs/decisive_manifest.json; 8 sequences, pre-registered) asked when maintaining the exact index pays. Repair's median paired ratio to the fastest other exact method was 0.96 [0.85, 1.17]; the work-budgeted variant was worse (1.17 [1.04, 1.39]) and was not retained. After one restriction repair, eight origins were answered in 0.32 ms of queries versus 1371 ms for repeated on-demand search. A two-path route menu overstated the first-site starting charge by a median of 4.6 Wh and missed an exactly reachable site in 5 of 160 battery cells. A fresh-process replication (120 workers, five repeats, serial) confirmed the update-service picture (repair ratio 1.04 [0.99, 1.16] against the fastest alternative), and a four-draw SUMO diagnostic found both the exact and menu routes physically feasible, so the menu gap is a completeness risk under the model, not a measured physical failure on those draws.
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

![Frozen decisive panel (design in configs/decisive_manifest.json). Left: total time to answer one, four or eight distinct origins after a speed restriction (solid) and before it (dotted). The maintained index pays one build and one repair; the alternatives search again for every origin. Right: median update time per sequence for repairing the index against rebuilding it; points below the dashed line favor repair (five of eight sequences).](figures/main/F05_update_performance.png)

Frozen decisive panel (design in configs/decisive_manifest.json). Left: total time to answer one, four or eight distinct origins after a speed restriction (solid) and before it (dotted). The maintained index pays one build and one repair; the alternatives search again for every origin. Right: median update time per sequence for repairing the index against rebuilding it; points below the dashed line favor repair (five of eight sequences).

![Cold build time and peak process memory for 8 completed geographic horizon–grid requests. Marker shape distinguishes one origin from eight. The scalability table records the attempted requests that hit resource limits.](figures/main/F06_scalability.png)

Cold build time and peak process memory for 8 completed geographic horizon–grid requests. Marker shape distinguishes one origin from eight. The scalability table records the attempted requests that hit resource limits.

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
