# P3-R1 single-window pilot results

The early disruption replicated in three fresh traffic draws. The complete 168-route pilot estimated a **+1.17 s** freshness-by-environment interaction in restricted two-site regret, with a three-draw 95% Student t interval from **−38.42 to +40.75 s**. Current speed-derived information substantially reduced observed regret in both environments. Completed-traversal choices rarely changed with freshness. These method differences are useful to the research question. The pilot provides weak evidence about the direction or size of an environment-specific freshness advantage.

The amendment conditions the question on a 1500 s decision using observations through 1440 s. The scientific target remains the equal-primitive historical-minus-current contrast across environments. Each origin gets equal weight within a draw. The pilot holds the route menu, geometry, charging site proxies and physical intervention fixed. The unit of independent replication is a demand and behavior draw. Each probe branches from a common observed state within an environment and can induce a different later traffic trajectory. The 2040 s two-window failure remains developmental evidence. [Protocol](P3_R1_PROTOCOL.md) · [Fresh control validation](P3_R1_MANIPULATION_CHECK.md)

## Primary result and decision diversity

| Draw | Complete paired cases / planned | Known selected pairs / planned | Regret interaction (s) | Independent selected-loss interaction (s) |
|---|---:|---:|---:|---:|
| r1pilot01 | 5 / 5 | 5 / 5 | +19.4 | +19.4 |
| r1pilot02 | 5 / 5 | 5 / 5 | −10.1 | −10.1 |
| r1pilot03 | 5 / 5 | 5 / 5 | −5.8 | −5.8 |
| Equal draw mean | 15 / 15 | 15 / 15 | +1.17 | +1.17 |

Point-oracle coverage was 100% in both environments and 15/15 in the paired analysis. Every feasible primary case had two distinct selected sites, and every selected loss was known. The supplementary denominator was also 15/15. All-feasible missing-outcome bounds collapsed to the same +1.17 s observed estimate. These are loss-identification bounds. Draw-level sampling uncertainty is shown in the t interval. A separate per-site oracle calculation verified all 150 selections and reproduced every case and draw contrast with zero selected-loss discrepancy. Leave-one-draw means span −7.95 to +6.80 s. Leave-one-origin means span −3.17 to +5.38 s. The two exposed origins have a descriptive interaction of +9.25 s across six cases. The three comparison origins have −4.22 s across nine. All five remain in the primary contrast. [Independent decision audit](../../results/stage5_1/p3_r1/independent_decision_audit.json)

| Method | Recurring same-route MAE (s) | Disrupted same-route MAE (s) | Recurring mean regret (s) | Disrupted mean regret (s) |
|---|---:|---:|---:|---:|
| H-A | 103.2 | 110.7 | 54.2 | 48.7 |
| H-T | 116.1 | 123.3 | 15.2 | 16.0 |
| C-A | 131.7 | 127.0 | 13.7 | 7.6 |
| C-T | 135.8 | 131.7 | 15.2 | 14.3 |
| F0 | 259.0 | 266.9 | 51.3 | 45.5 |

The MAE uses physical in-motion time and identical routes for all methods. Regret uses the restricted request-to-arrival time and the common bounded oracle. C-A improved mean regret over H-A by 40.47 s in R and 41.13 s in U. C-A had higher route-time MAE than H-A in both arms. H-T and C-T chose identical executed pairs in 15/15 R and 14/15 U cases. The corresponding A agreements were 9/15 and 7/15. This illustrates the separation of route-time accuracy from selected charging-access decisions and why H-T is a strong baseline. Site-choice counts, selected bypasses, relative ranks and 5/10/15/20/30-minute deadline counts are available for the whole design. [Numerical tables](../../results/stage5_1/p3_r1/scientific_review_tables.json) · [Decision, oracle and assignment evidence](../../results/stage5_1/p3_r1/paired_decisions.json)

All methods selected three different site pairs somewhere in each environment. Each factorial cell selected a planned corridor bypass in 3/15 cases per arm. The free-flow baseline selected none. All methods achieved 0/15 five-minute successes and 15/15 twenty-minute successes per arm. At ten minutes, H-A/H-T/C-A/C-T/F0 had 4/4/5/4/5 successes in R and 2/2/5/3/4 in U. At fifteen minutes, the corresponding counts were 13/14/14/14/13 and 14/14/14/14/12. Each deadline success requires both distinct selected route alternatives to arrive within the deadline after the decision. All probe completions were verified. Predictions used in-motion clocks, so deadline diagnostics also report comparable in-motion classifications alongside the request-time outcomes. [Deadline classifications](../../results/stage5_1/p3_r1/deadline_curves.json)

## Causal inputs and EV geometry

The four independent historical sources were the unchanged 1440 s P2 training runs. C used six same-draw/environment stopped controls. Independent calculations reconstructed 840 predictions for 168 physical route keys and five methods using complete 60 s bins in `[1140,1440]` and verified full traversal exits in `(1140,1440]`. The maximum numerical difference was 2.27×10⁻¹³ s. All core executions matched the corresponding continuing no-probe control at 1500 s and matched all predecision arrival, departure and teleport event frames and causal aggregate records. Probe outcomes and future simulator information were excluded when forecasts were issued.

Free-flow fallback covered 38.0% of route external length for H-A and 35.6% for H-T. The C-A shares were 45.8% in R and 45.9% in U. For C-T they were 41.4% and 41.1%. Speed-floor replacement occurred on 75 repeated route-edge instances per environment for H-A and 45/48 for C-A. Counts weight repeated edges within the exported route panel. Missing traffic observations, connector travel times and the changing state after the snapshot limit what any field can recover. A common H-T fallback sensitivity yielded −1.03 s for the primary interaction. The fixed `train01` sensitivity yielded +1.17 s.

At 30% and 15% modeled SOC all 168 executions were eligible under each geometry and all 15 paired origin-draw cases had two feasible sites. At 10%, connector-inclusive and realized distances each left 144 eligible executions and the planned model supported 12/15 paired cases. The external-only sensitivity had 168 eligible and 15/15 paired cases. At 8%, the connector-inclusive and realized distance models each left 18 executions and the planned model supported 3/15 paired cases. External-only geometry yielded 66 executions and 9/15 paired cases. The low-SOC estimands describe different structurally feasible populations. Energy is a distance-based surrogate at the three inventory-backed site proxies. The exercise includes no real battery-consumption or charger-availability measurements. [Per-route outcome and geometry](../../results/stage5_1/p3_r1/execution_outcomes.json) · [Sensitivity and route-rank evidence](../../results/stage5_1/p3_r1/choice_diversity_and_geometry.json)

The common static connector allowance averaged 96.4 s per route. Actual internal dwell averaged 154.2 s in R and 151.0 s in U. Actual route lengths exceeded planned connector-inclusive lengths by a mean of 12.5 m in R and 12.9 m in U, with at most 30.33 m observed difference. Removing the connector allowance from predictions reversed 8–9 of 195 within-case pair orders for each factorial cell per environment and 21 for F0. This clock sensitivity changes the ranking of some routes even with all site information held fixed. It does not change the primary measured or modeled clocks.

## When probes reached the disruption

Four paths in the frozen panel overlap at least 400 m of the affected corridor. Their 12 matched executions per arm represent three draws with correlated paths. The two longer-approach paths share a corridor prefix, as do the two shorter-approach paths. The aggregate category of any overlap also includes 36 completed routes with incidental overlap below 400 m. Some cross a 0.2 m link in one simulator step and have zero observed section duration. Keep those routes in the overall outcome panel. The timing comparison below uses the predeclared direct-exposure threshold.

| Approach | Seconds after decision to enter, across all runs | C-A predicted U−R corridor duration (s), by draw | Experienced U−R corridor duration (s), by draw |
|---|---:|---|---|
| Shorter, routes q09 and q11 | 84–94 | +33.6, +34.6, +31.5 | +42, +36, +38 |
| Longer, routes q03 and q05 | 390–451 | +40.5, +47.8, +40.7 | +82, −51, −48 |

The youngest direct-path information was 144 s old at actual entry. The oldest was 511 s old. Both current primitives predicted increased corridor duration in every pair. The longer approach had a reduction in two draws by the time those paths reached the corridor. Across the 12 affected probes in U, C-A and C-T underestimated corridor duration by means of 48.8 and 40.6 s. H-A and H-T underestimated by 85.4 and 75.6 s. Current data improved the mean local errors in U, with substantial remaining bias and two incorrect signs for the longer approach. The route records carry queue, co-traffic and speed measurements during the actual traversal, including internal-edge dwell separately. Average same-edge halting counts on those witnessed traversals were 2.80 in R and 1.26 in U. Route entry timing and queue state change together in these observations. They do not establish a causal mechanism for the sign changes. [Exposed route and queue records](../../results/stage5_1/p3_r1/scientific_review_tables.json)

## Post-insertion divergence and diagnostic limits

In the 168 standard probes, background arrival changes relative to the matched no-probe run through 3300 s ranged from −173 to +52 (−5.82% to +1.75%), with a median of −6. The number of background vehicles with a post-decision teleport start ranged from 23 fewer to 54 more. The paired state and event chronology at decision time therefore coexist with meaningful later traffic differences. The experienced outcomes are route-specific simulated counterfactuals.

All 12 additional diagnostic pairs shared the observed predecision state and matching causal aggregates. All four standard probe repeats reproduced the core probe and whole event timeline exactly. With default settings, the first difference in a background arrival, departure or teleport event occurred 15–27 s after decision. It occurred 277–436 s after decision under reduced stochasticity. Background arrival changes across the four pairs were +20, +16, +3 and 0 under standard settings, and 0, 0, +1 and 0 under reduced stochasticity. The two disrupted-arm pairs with disabled gridlock teleport reported +138 and +115 arrivals relative to their own controls. The corresponding recurring changes were 0 and +17. The sensitivity alters how traffic can clear or remain stuck. The reduced setting changes vehicle behavior and RNG use jointly. Neither comparison isolates a single physical, stochastic or teleport mechanism. In the 300 s local traces, first occupancy changes and first changed network event clocks can occur in either order. [Raw diagnostic summaries](../../results/stage5_1/p3_r1/mechanism_diagnostics.json) · [Independent setting and outcome check](../../results/stage5_1/p3_r1/independent_diagnostic_settings_audit.json)

## Precision and proposed lock

Observed draw SD was 15.94 s. The Gaussian one-sided 90% upper SD was 49.10 s. The small pilot cannot validate the Gaussian reference. The paired draw-bootstrap percentile interval, [−10.10, +19.40] s, reflects only the three observed values and is a sensitivity. The t interval above remains the primary uncertainty description for this pilot.

| Independent draws | Core executions | No-probe controls | Expected 95% half-width at observed SD (s) | At upper SD (s) | Estimated wall time with four workers (h) | Estimated raw storage (GB) |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 560 | 40 | 11.40 | 35.12 | 2.59 | 27.35 |
| 12 | 672 | 48 | 10.13 | 31.19 | 3.11 | 32.81 |
| 16 | 896 | 64 | 8.49 | 26.16 | 4.14 | 43.75 |
| 20 | 1,120 | 80 | 7.46 | 22.98 | 5.18 | 54.69 |

Recommend 20 independent draws under the original 1,152-route ceiling, conditional on reviewer acceptance and a documented storage buffer. The mean projection leaves only 0.31 GB below the old provisional 55 GB envelope. Applying the observed per-process p90 rates to every run gives a conservative planning comparison of about 56.8 GB and 6.4 hours. Provision 60 GB for raw runs, with separate space for packaging. If the prior storage envelope remains fixed, use 16 draws with the full five-origin panel. Fix the allocation before generating any confirmatory demand. Both designs preserve the primary estimand, route and site menu, early decision window, clocks, thresholds, simulator, and from-zero injection. The proposed lock remains pending independent review. P4 remains unauthorized. [Precision calculations and assumptions](../../results/stage5_1/p3_r1/pilot_summary.json)

## Execution, evidence and DTA 2027

| Run group | Planned | Executed | Verified | Censored | Invalid | Missing |
|---|---:|---:|---:|---:|---:|---:|
| Fresh no-probe controls | 12 | 12 | 12 | 0 | 0 | 0 |
| Core route probes | 168 | 168 | 168 | 0 | 0 | 0 |
| Diagnostic controls and probes | 24 | 24 | 24 | 0 | 0 | 0 |

The revised attempt used 58.81 minutes through the last diagnostic and 9.349 GB of raw inputs and simulator outputs. The core per-process median and p90 wall times were 60.9 s and 78.5 s. The core storage median and p90 were 46.28 MB and 46.90 MB. The earlier failed P3 attempt separately used 176.6 seconds and 451.84 MB. The two attempts together accounted for 61.76 minutes and 9.801 GB under the measured scopes. Each attempt preserves its own resource ledger. The repository tests returned 104 passed with one opt-in integration test skipped. Actual SUMO controls and route verification were executed separately.

The record supports a DTA 2027 study of dynamic traffic information, when vehicles encounter a temporary disruption, and how measurement choices affect experienced charging-access decisions. The primary comparison remains conditional on one early cutoff, three synthetic pilot draws on fixed ODs, five origins and three inventory-backed site proxies. The route menu and both decision criteria shape the findings. A paper can report the observed distinction between prediction error and decision regret, the timing-sensitive exposure result and the lack of a resolved freshness-by-environment interaction. Any broader claims require the independently reviewed confirmatory experiment. [Execution ledger](../../results/stage5_1/p3_r1/executions_index.json) · [Proposed lock](../../results/stage5_1/p3_r1/proposed_confirmatory_lock.json) · [Reviewer reproduction and raw archive instructions](P3_R1_REPRODUCIBILITY.md)
