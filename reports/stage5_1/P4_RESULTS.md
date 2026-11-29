# P4 confirmatory results

Across the locked 20 independent evaluation draws, current information reduced two-site decision regret **11.15 s more under disrupted traffic than under recurring traffic**, averaged equally across the two measurement primitives and five origins. The 95% paired-draw t interval was **[7.75, 14.55] s** (19 degrees of freedom), and the paired bootstrap interval was **[8.14, 14.34] s**. All 20 draw interactions were positive, ranging from 1.7 to 25.9 s. The interval supports a positive interaction in this conditional simulation. It lies below the prespecified 30 and 60 s interpretation scales. The result does not establish equivalence, broad historical-baseline superiority, or an effect in a field population.

## Frozen design and evidence integrity

The independent review accepted P3-R1. P4 used the committed 20-draw lock, 28 routes, the five frozen origins and three charging-site proxies, 1500 s decisions and 1440 s information cutoffs, the original physical event and both environments. All five origins and all 20 draws remained in the primary analysis. A single draw exceeded the old descriptive speed-ratio threshold and stayed in the panel. The evaluation demand and realized outcomes are disjoint from P3-R1. Historical fields use only the four pinned recurring training records. [Protocol](P4_PROTOCOL.md) · [Preflight](P4_PREFLIGHT.md) · [Physical control and causal forecast audit](P4_CONTROL_AUDIT.md)

| Run class | Planned | Executed and checked | Valid | Censored | Invalid | Missing |
|---|---:|---:|---:|---:|---:|---:|
| Matched no-probe controls | 80 | 80 | 80 | 0 | 0 | 0 |
| Unique core probes | 1,120 | 1,120 | 1,120 | 0 | 0 | 0 |

All 1,200 exact execution identities were unique, used their planned effective seeds and bound the lock. Each probe matched its own no-probe decision state, predecision event prefix and causal observations. The separately reconstructed 5,600 forecasts were checksummed before every probe launch. The preliminary independent numerical checker reproduced all 1,000 selections and 5,000 deadline adjudications in each of the primary, lexicographic and one-site panels. The raw audit sample verified the physical records for all 14 selected core runs. Repository tests returned 113 passed and one opt-in historical test skipped. [Execution accounting](../../results/stage5_1/p4/execution_accounting.json) · [Preliminary numerical and raw audit](../../results/stage5_1/p4/independent_numerical_verification.json)

The simulation phase used **4.24 hours and 54.60 GB raw**, within the eight-hour and 60 GB limits. Median and p90 process wall times were 43.2 and 72.0 s for controls and 47.7 and 56.1 s for core probes. Core mean raw size was 46.07 MB per process, with a p90 of 46.52 MB. The archive retains the separate control and core ledgers, wall times, original filenames, manifests and hashes. The local archive is **11.87 GB** and has **12,151** checksum-verified members. It includes all 1,200 actual process manifests. The public archive contains 1,301 indexed members, including the forecast and decision ledgers and registered raw audit witnesses. [Evidence access and reproduction](P4_REPRODUCIBILITY.md)

## Primary regret, primitive contrasts and sensitivity

The primary clock includes insertion delay and is restricted to 1800 s. The choice is the minimax two-site set selected on physical in-motion forecasts, with deterministic site and path ties. The oracle uses the same feasible route menu. There were 100/100 feasible paired cases with complete oracle losses and 100/100 with known selected losses. Both arms had 100/100 oracle coverage. The separate selected-loss calculation and oracle regret agreed on each case and draw. The all-feasible unknown-outcome bounds collapsed to [11.15, 11.15] s. The t interval describes draw uncertainty separately. Draw means in ascending seed order are:

| Draws | Primary interaction (s) |
|---|---|
| test01–05 | 25.0, 20.5, 2.3, 6.6, 1.7 |
| test06–10 | 11.4, 10.6, 11.9, 4.9, 7.2 |
| test11–15 | 10.6, 12.8, 25.9, 10.5, 2.5 |
| test16–20 | 4.2, 17.0, 12.9, 19.1, 5.4 |

The aggregate-speed interaction was +17.49 s [12.27, 22.71], and completed traversals gave +4.81 s [1.60, 8.02]. Traversal minus aggregate was −12.68 s [−18.06, −7.30]. Leave-one-origin means ranged from +5.10 to +13.94 s. Removing origin 1499539057 in the diagnostic gave +13.41 s, compared with +11.15 s in the primary analysis. The 40 paired exposed-origin cases gave +21.05 s [13.95, 28.15]; the 60 comparison-origin cases gave +4.55 s [1.25, 7.85]. These origin strata are secondary observations. [Draw-level export](../../results/stage5_1/p4/draw_effects.csv) · [Inference, bounds and sensitivity](../../results/stage5_1/p4/statistical_analysis.json)

The lexicographic sensitivity gave +10.90 s [7.60, 14.19]. Of 1,000 primary decisions, 626 had multiple exact minimax-optimal pairs and 432 had a hash-selected pair with a higher minimum predicted route cost. The secondary rule changed 432 route pairs, zero site pairs and zero known request-deadline classifications at the registered thresholds. The one-site interaction was −0.18 s [−3.78, 3.42]. Using common H-T fallback gave +10.11 s, and the fixed single historical draw gave +11.15 s. The two-site primary result therefore describes a different decision than the one-site sensitivity. [Secondary tables and decision diagnostics](../../results/stage5_1/p4/secondary_summary.json)

## Historical baselines, accuracy and origin concentration

| Method | R mean regret (s) | U mean regret (s) | R route MAE / signed bias (s) | U route MAE / signed bias (s) |
|---|---:|---:|---:|---:|
| H-A | 50.82 | 60.97 | 95.17 / −56.23 | 105.78 / −68.68 |
| H-T | 20.25 | 28.50 | 108.85 / −100.24 | 119.81 / −112.69 |
| C-A | 35.52 | 28.18 | 111.53 / −96.59 | 112.25 / −98.76 |
| C-T | 20.25 | 23.69 | 125.52 / −121.03 | 127.27 / −122.91 |
| F0 | 54.63 | 67.11 | 247.73 / −247.73 | 260.19 / −260.19 |

Every row uses the same eligible case and route denominators. Regret averages equal origins within draw, then equal draws. Route-error summaries first weight routes equally within origin and then use the same origin and draw weighting. Both current primitives had higher whole-route MAE than their historical counterpart in each arm. Pooled 95th-percentile absolute error ranged from 212.8 to 254.1 s across factorial cells. All-core common support covered 47.5% of route length in R and 47.3% in U. Free-flow fallback covered 38.0% for H-A, 35.6% for H-T, 46.4–46.7% for C-A and 40.6% for C-T. The archived tables retain tails, support, rank counts and signed errors. Thus the realized decision improvement under disruption can coexist with higher overall point error.

| Paired advantage, positive favors C-A | Recurring seconds [95% t interval] | R draw win / tie / loss | Disrupted seconds [95% t interval] | U draw win / tie / loss |
|---|---:|---:|---:|---:|
| C-A vs H-A | +15.30 [5.43, 25.17] | 14 / 4 / 2 | +32.79 [22.86, 42.72] | 20 / 0 / 0 |
| C-A vs H-T | −15.27 [−25.51, −5.03] | 4 / 4 / 12 | +0.32 [−10.81, 11.45] | 11 / 0 / 9 |
| C-A vs F0 | +19.11 [7.37, 30.85] | 15 / 0 / 5 | +38.93 [25.31, 52.55] | 18 / 0 / 2 |

All baseline comparisons used 20 draws and 100 complete cases per arm. C-T tied H-T in R and improved by 4.81 s in U. The complete secondary tables provide pairwise effects, case win/tie/loss counts and all five origins for both current methods and all baselines. Secondary intervals are exploratory. H-T remains competitive and was better than C-A in recurring traffic on average. [Paired effects and origin tables](../../results/stage5_1/p4/secondary_summary.json)

Origin 1499539057 supplied **92.4% of the net recurring** C-A vs H-A benefit and **45.7% of the disrupted** benefit. Its means were +70.7 and +74.9 s. The exclusion diagnostic gave +1.45 s in R and +22.26 s in U. C-A vs H-T had −82.15 s and −87.45 s advantages at that same origin, meaning it incurred higher regret. H-A consistently selected q19 (Afriquia) with q22 (Marina), while H-T selected q23 (Massira) with q22. H-A predicted q19 70.3 s sooner than q23; q19 was actually slower by mean in-motion differences of 152.9 s in R and 162.4 s in U. H-T predicted q23 218.9 s sooner than q19. C-A switched to q23 in 10 of 20 draws in each arm.

H-A's fallback measured 2.91 km on q19 and 4.04 km on q23, with a q23 speed floor on every draw in each arm. H-T's corresponding fallbacks were 1.59 km and 2.27 km. The planned q19-minus-q23 connector allowance was +39.2 s and the realized internal-dwell differences were +48.9 s and +49.0 s. Thus the ranking reversal cannot be explained by the connector allowance difference alone. These support, primitive and junction diagnostics accompany the experienced ranking comparisons without isolating a causal link-level mechanism. [Exact per-route estimates, ranks, support and choices](../../results/stage5_1/p4/origin_rank_diagnostics.csv)

## Experienced exposure, deadlines and energy

| Directly exposed approach | Paired routes, clustered in 20 draws | Age at entry across R/U (s) | Mean U−R corridor delay (s), draw-level 95% t interval | Draws with positive mean delay |
|---|---:|---:|---:|---:|
| Short, q09 and q11 | 40 | 143–159 | 41.75 [33.81, 49.69] | 20/20 |
| Long, q03 and q05 | 40 | 450–783 | 41.75 [12.93, 70.57] | 14/20 |

C-A predicted a positive delay in all 80 paired route records. The observed U−R delay was negative in six long-approach draws. In U, its corridor-only MAE was 11.2 s versus H-A's 44.3 s on the short approach and 69.4 versus 109.9 s on the long approach. C-T gave corresponding U corridor MAEs of 8.6 and 61.7 s versus H-T's 32.5 and 102.0 s. Approaches differ in geometry and traffic state as well as entry age. The result supports a timing-sensitive diagnostic and does not isolate age or speed harmonization as causes. The archived measurements retain entry, exit, dwell, contemporaneous queues and whole-route errors.

After injection, background arrivals through 3300 s varied from −171 to +154 relative to each matched no-probe control (−5.89% to +5.49%). The median change was +1 arrival, and changes in the number of distinct vehicles with a teleport start ranged from −49 to +42. The first changed background event occurred a median of 16 s after insertion across the core panel. The P4 campaign did not vary stochastic settings or teleport policy. These diagnostics confirm that branches started from the same observed state and then experienced different traffic trajectories. [Paired background event diagnostics](../../results/stage5_1/p4/paired_background_diagnostics.json)

At the 15-minute request deadline, H-A/H-T/C-A/C-T/F0 respectively had 99/99/98/99/84 successes out of 100 in R and 96/99/97/99/80 in U. Each success requires the two distinct selected route alternatives to reach their sites by that deadline on their own simulation branches. The one-site and lexicographic curves, 5/10/15/20/30-minute request counts, and separate comparable in-motion classifications are retained.

The planned mean internal allowance was 96.4 s. Experienced mean internal dwell was 151.0 s in R and 152.2 s in U. Observed distance exceeded the connector-inclusive plan by means of 12.7 m and 13.5 m. At 8% and 10% SOC the connector-inclusive model had 20 and 80 feasible paired two-site cases out of 100. The external-only model had 60 and 100. At 15% and 30%, all 100 paired cases were feasible with either geometry. The 8% connector-inclusive interaction was structurally zero in the feasible subset. SOC uses a distance-based surrogate, and these records contain no battery or charger telemetry. [Exposure, geometry and deadline tables](../../results/stage5_1/p4/secondary_summary.json)

The interim scientific interpretation for DTA 2027 is a small conditional freshness-by-congestion interaction for two-site decisions, meaningful differences between measurement primitives and baselines, and temporal mismatch between an observed early disruption and the later route experience. The panel represents a fixed synthetic demand generator, one decision time, five origins, three site proxies, and a bounded candidate menu. The preliminary P4 evidence is ready for independent review. P5 and P6 remain unauthorized.
