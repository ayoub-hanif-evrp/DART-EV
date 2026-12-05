# Figure captions

## F01 method

Illustrative toy DAG: forward travel accumulates energy cost; backward labels store the minimum starting charge for distinct sites A and B under a 2 Wh terminal reserve. After the B-bound arc rises from +4 to +6 Wh, only dirty ancestors are repaired (O: 7,8→7,10 Wh; J: 5,6→5,8 Wh). Top-k keeps the k lowest distinct-site thresholds.

## F02 study area

Georeferenced Casablanca study map from Casablanca-SUMO v2.2 (OSM-derived, CC BY 4.0). Locator shows the verified city footprint and study bounding box; detail shows analyzed passenger roads, origins O1–O8, approach proxies S1–S3, and U1/U2 speed-restriction corridors with inset. Stations are street-approach proxies, not operational chargers.

## F03 compression

Measured top-k label reduction at k=2 versus nominal site count S (panel a), reaching 78.8% at S=100. Panel b compares median all-site versus top-k stored labels; at S=100 these are 1,139,494 versus 241,993. Effective reachable counts S_x are reported under the figure, not on a dual axis. Label reduction is not total RAM.

## F04 repeated revisions

Matched 100-revision workloads with equivalent threshold queries after every revision. Panel a: median full lifecycle seconds for DART-EV, compressed rebuild, and maintained demand. Panel b: per-repeat maintained-demand/DART-EV ratios (diamonds = medians). Aggregate maintained-demand lifecycle median 9.03×. Update-only ratios stay in the tables.

## F05 short lifecycle

Design-level paired lifecycle ratios for all 16 short-panel designs across five comparators. Primary maintained-demand median 0.955× with 6/16 wins. Parity at 1. Three repeats per design are not independent demand draws. Verdict `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`.

## F06 physical validation

Package 3 simulated validation. Panel a: arrival MedAE by scope (rank-1/rank-2 same-SOC 23 s / 63 s) with prior matched improvement inset. Panel b: predicted versus experienced reserve margin; shaded false-feasible quadrant. Rank-2 same-SOC is 16/16 TN (not a positive-recommendation result); near-reserve stress retains FP.

## S01 discretization

Clock padding versus minimum-charge difference on fixed development routes (dots = routes; diamond = median), and eight-origin horizon builds with resource limits marked explicitly rather than as zeros.

## S02 charging access

Signed change in minimum starting charge (restricted − recurring) by origin for rank-1 and rank-2 under the same physical grid. Unchanged thresholds sit on zero; the largest absolute change is annotated by rule.

## S03 validation diagnostics

Supplementary decision diagnostics: Package 3 reserve TP/FP/TN/FN stacks, and arrival MedAE across prior/corrected/fresh cohorts. External VED Leaf traces are plausibility only, not local validation.
