# Figure captions

## Figure 1. Study area

Study area in Casablanca, Morocco, drawn in WGS 84 / UTM zone 29N metres with latitude and longitude ticks. Dark blue-grey lines are the 6,268 analysed road links; light grey lines are surrounding roads by OpenStreetMap class. Circles mark the 8 trip origins, green squares the 3 charging approach proxies (street approaches to listed charging locations; charger operation is not observed), and the red and purple lines the speed-restriction corridors U1 (296 m) and U2 (164 m). Roads: Casablanca-SUMO v2.2 (CC BY 4.0); coastline © OpenStreetMap contributors (ODbL).

## Figure 2. Charging accessibility

Minimum starting charge needed to reach the first and second distinct charging options from each origin within a 600 s deadline while keeping the 1.34 kWh arrival reserve (baseline network; one simulated traffic draw per origin, normal traffic for O1, O3, O5, O7 and rush hour otherwise). Thresholds use a 2 s time step for O1, O2, O7, O8; for O3, O4, O5, O6 the 2 s build exceeded the 600,000-state cap and a 5 s step was used. Restricting U1 or U2 changed only the first option of O1 (+31.9 Wh) and the second option of O4 (+26.5 Wh); all values are listed in Supplementary Table 1.

## Figure 3. Compression

Share of stored labels removed when each graph state keeps only its two best distinct charging sites (k = 2) instead of all reachable sites: 0% at S = 3 rising to 78.8% at S = 100. Medians over 6–9 profiles per site count on a shared graph (8 origins, 300 s horizon, 5 s time step). S = 3 uses only the three real charging approach proxies; larger S adds hypothetical geometry-only sites. This is a label count, not computer memory.

## Figure 4. Computational performance

Total time for a cold start plus 100 network revisions in four workloads (median of 3 repeats). After the cold start and after every revision, each method answers the same threshold query batch for 4 origins (101 batches; 300 s horizon, 5 s time step, 3 real sites). The right-hand column gives the DART-EV speedup over maintained-graph search as the median of the 3 paired per-repeat ratios. Update-only timings are excluded. No threshold mismatches occurred.

## Figure 5. Feasibility validation

Feasibility decisions in 56 simulated SUMO trips that were not used to fit the forecast. A trip is feasible if it reaches the charging approach before its deadline with at least the 1.34 kWh reserve. In the first two cohorts the starting charge is set 80 Wh above or below the first alternative's threshold and the second alternative is tested at the same charge. Ordinary charge and near-reserve stress start 500 Wh and 80 Wh above the larger of the two thresholds. Deadline stress sets the deadline 12 s before or after the predicted arrival. The 16 all-negative second-alternative cases are correct but do not establish reliable positive second-site recommendations.
