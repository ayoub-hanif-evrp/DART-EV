# Final scientific revision report

This report records the experimental extensions requested after independent review. The core algorithm, inverse energy profiles, truncation, tie handling, update logic and forecasting model were not changed. Historical timing campaigns were not rerun. Mixed-workload repair remains 18.462 s, reconstruction remains 20.154 s, and the paired median ratio remains 1.065. The manuscript was not rewritten. The published dataset and DOI were not changed.

Labels: **reanalyzed** means recomputed from archived rows. **Newly measured** means produced in this revision.

## Machine, simulator and freeze

Observed on this machine: Windows 11 (`Windows-11-10.0.26300-SP0`), CPython 3.12.10, `13th Gen Intel(R) Core(TM) i7-13700`, 16 cores and 24 logical processors, 16,853,458,944 bytes RAM, SUMO 1.28.0. Validation used one process and the same thread limits as the timing campaigns.

The revision protocol was frozen at `2027-01-01T19:52:43Z`, before any new held-out SUMO outcome. Protocol SHA-256 (LF-normalized): `7aa744b53b2bef183819cd282523c15bc357c5fa1bd49a2c21ffb7ff51309f12`. Forecast fitting seeds 691001/691003/691005/691007 and earlier validation seeds 691101/691105/691201/691205 were excluded from the new seed list. New demand seeds are 692001–692020 and 692101–692120. Each simulation seed is the corresponding demand seed plus one.

Held-out demand and simulation seeds did not rebuild the fitted forecast. Prescribed routes are the original sealed forecast witnesses.

## 1. Independent correctness validation

Newly measured. The previous timing certificate hardcoded a three-site inventory, one block and four phases. That procedure was extended. Historical `correctness.json` files were not rewritten.

Design: inventories of 3 and 25 sites; steps 1, 2 and 5 s; 4 and 8 queried origins; blocks `rx-b00`–`rx-b03`; phases 0, 10, 12, 13, 14, 15, 20, 29 and 30. That is 432 configurations. The graph was maintained with the eight materialized origins of the matched timing benchmark. Validation was outside the performance clock.

For every configuration the current graph was reconstructed independently and compared with the incrementally maintained graph. Thresholds were certified by raw-sample forward propagation: feasibility at each finite threshold, infeasibility one tick below it where applicable, unavailable ranks at full capacity, retained-site witness replay, and distinct retained sites. Equal thresholds were not required to keep identical site identities.

A later review found that the site-identity comparison accepted every substitution whenever the thresholds matched, including substitutions at unique thresholds. That comparison now accepts a site-identity difference only when the same threshold is tied and the multiset of retained sites at that threshold is unchanged. Unique-threshold substitutions are rejected. Regression tests cover genuine ties and invalid substitutions. The independent forward-propagation certificate was unchanged.

After that correction the 432 configurations were revalidated. Result: 432 of 432 configurations passed. Graph mismatches: 0. Certificate mismatches: 0. Resource limits: 0.

The 25-site inventory keeps the three curated stations and adds 22 hypothetical sites.

## 2. Independent traffic realizations

Newly measured. Highest-priority additional simulation. The original held-out experiment, seeds 691201/691205, remains a separate deposit.

Five realizations per condition were completed first. One realization took about 15–18 minutes and produced no technical failure, so the frozen target of ten realizations per condition was completed. Workload per realization: two control simulations, 91 screen probes at the model threshold plus 50 Wh, and 43 common-charge probes of the first-ranked route at the second-site threshold plus 50 Wh. Vehicle capacity 26,800 Wh, reserve 1,340 Wh, deadline 600 s, three curated sites, 24 additional origins.

The experimental unit is the traffic realization. Routes that share a realization are not independent replications. Realization-level means and percentile bootstrap intervals (2,000 resamples, seed 20270101) are the inferential summaries.

Directly simulated outcomes and analytically estimated requirements are stored separately. The estimate is `screen_charge + 1340 − remaining_minimum`. It does not encode a deadline failure.

### Realization-level error

Original held-out MAE, reanalyzed: normal rank 1, 28.9 Wh; normal rank 2, 67.0 Wh; rush-hour rank 1, 45.5 Wh; rush-hour rank 2, 54.2 Wh. Original median signed errors were negative in normal traffic.

New realizations, mean of realization-level MAE, with 95% bootstrap intervals:

| Condition | Rank | Mean MAE (Wh) | Interval (Wh) | Mean of realization median signed errors (Wh) |
| --- | ---: | ---: | --- | ---: |
| Normal | 1 | 41.6 | 33.7 to 48.3 | 27.3 |
| Normal | 2 | 68.1 | 59.2 to 76.7 | 47.6 |
| Rush hour | 1 | 49.3 | 38.1 to 64.2 | 13.7 |
| Rush hour | 2 | 63.7 | 47.5 to 82.4 | 23.9 |

The original realization is not inside the new normal-traffic signed-error pattern. New normal median signed errors are often positive. That is a measured change of sign across realizations, not a model revision.

### Reserve, deadline and common charge

Original direct +50 Wh reserve failures: 14 of 91, all in rush hour; normal 0 of 46.

New realizations, reserve violations at +50 Wh, mean per realization:

- Normal: 18.0 of 46 sealed routes, interval 11.5 to 23.1. Range across realizations: 0 to 26.
- Rush hour: 12.4 of 45 sealed routes, interval 6.8 to 19.1. Range: 0 to 31.

The original normal-traffic result of zero reserve failures is not stable across independent demand draws.

Deadline failures on the screen probes: 1 of 910. That route is `1499529904-rush_hour-r2` in R08. The battery remained above the reserve; the deadline failed. The analytical estimate still treated the route as energy-feasible, so the estimated +50 Wh class was both-pass and the direct class was only-first. That is the only direct/estimate disagreement among 430 complete pair-realizations. Deadline failures are reported separately from reserve failures.

Direct both-pass at +50 Wh, mean per realization:

- Normal: 11.6 of 22 complete pairs, interval 8.5 to 15.3. Original normal both-pass was 22 of 22.
- Rush hour: 13.6 of 21 complete pairs, interval 9.3 to 17.8. Original rush-hour both-pass was 10 of 21.

Missing second alternatives remain 2 normal and 3 rush-hour origin-condition cases in every realization, because the routes were sealed from the unchanged forecast.

All 910 screen probes and 430 common-charge probes returned valid simulator status. Prefix hashes matched.

## 3. Additional energy for a second charging alternative

Reanalyzed from deposited model thresholds. `P(x) = Q2(x) − Q1(x)`.

Original 600 s panel, independently verified:

| Condition | Observations | Complete pairs | Missing second | Median additional energy |
| --- | ---: | ---: | ---: | ---: |
| Normal | 24 | 22 | 2 | 229.3 Wh |
| Rush hour | 24 | 21 | 3 | 237.2 Wh |
| Combined | 48 | 43 | 5 | 237.2 Wh |

Combined complete-pair distribution: minimum 16.3 Wh, first quartile 117.9 Wh, median 237.2 Wh, third quartile 406.4 Wh, maximum 868.2 Wh, mean 266.8 Wh, interquartile range 288.5 Wh. Gaps of at most 25, 50 and 100 Wh occur in 2, 5 and 9 of 43 pairs. Quartiles use the inclusive method.

The four previously observed ranking reversals correspond to gaps 20.4, 47.3, 64.7 and 67.2 Wh. The reversal identity `e1 − e2 > P` matched the stored reversal flags on all 43 original pairs.

Matched traffic differences: 21 origins have complete pairs in both conditions. Rush-hour minus normal gap: median 19.6 Wh, mean 4.3 Wh, range −81.9 to 99.5 Wh. The rush-hour gap is larger in 13 origins and smaller in 8.

Planning-resolution sensitivity at 300 s uses available-case distributions in Table T11. Only 5 origin-condition cases have a finite second rank at 1, 2 and 5 s. On that matched set the median 5 s minus 1 s gap is 2.5 Wh, range 0 to 53.3 Wh. Available-case medians at coarser steps are not comparable without that restriction, because many second ranks disappear.

The original reversal observation is exploratory. The small-gap bins 25, 50 and 100 Wh were frozen before the new outcomes.

Across the ten new realizations, 41 of 430 complete pair-realizations reverse. Forty of those 41 are the same four rush-hour pairs, each reversing in all ten realizations, with gaps 20.4, 47.3, 64.7 and 67.2 Wh. One additional reversal occurs in R03 for origin `-511813252` in rush hour, where the model gap is 237.2 Wh. Ranking reversals remain concentrated among the originally identified small-gap pairs, and they are not confined to those pairs.

## 4. Common-charge margins and ranking reversals

Reanalyzed on the original 43 pairs. For each pair, `e1 = E1 − Q1`, `e2 = E2 − Q2`, and `m_min = max(0, e2, e1 − P)`.

All 43 stored classifications at 0, 25, 50, 100 and 150 Wh match the predicted classes from the estimated requirements. Direct +50 Wh classes match those predictions on 43 of 43 pairs. No tested charge leaves `[1340, 26800]` Wh. Direct +50 Wh deadline failures: 0.

Predicted both-pass counts: 23, 25, 32, 41 and 43.

`m_min`: 23 pairs at 0 Wh, 32 at most 50 Wh, 41 at most 100 Wh, 43 at most 150 Wh. Median 0 Wh, third quartile 48.0 Wh, maximum 105.2 Wh, mean 25.6 Wh.

On the new realizations, estimated and direct +50 Wh classes agree on 429 of 430 complete pair-realizations. The disagreement is the R08 deadline failure above.

## 5. Temporal accessibility and energy accessibility

Reanalyzed from the 192 deposited 300 s grid rows: 32 origins, two conditions, three planning steps.

The time-only destination set equals the full-battery energy-feasible set on 192 of 192 observations. The ordered lists differ on 25 observations because energy ranks sort by threshold. Count identity holds on 192 of 192. No time-reachable site is excluded by full-battery energy.

Combined origin-condition counts, denominator 64:

| Departure energy | At least one site, 1/2/5 s | At least two sites, 1/2/5 s |
| --- | --- | --- |
| 1,742 Wh | 49 / 49 / 43 | 0 / 0 / 0 |
| 1,800 Wh | 58 / 57 / 47 | 4 / 4 / 2 |
| 1,900 Wh | 61 / 60 / 48 | 12 / 9 / 4 |
| 2,000 Wh | 63 / 61 / 48 | 19 / 13 / 5 |
| 26,800 Wh | 63 / 61 / 48 | 21 / 13 / 5 |

The requested second-site counts match.

Deadline-excluded curated sites, summed over the 64 cases: 108, 118 and 139 at 1, 2 and 5 s. At full battery, energy-excluded sites are 0 at every step. At 1,742 Wh, energy-excluded sites among time-reachable sites are 35, 25 and 10. Alternatives lost through temporal discretization are the drop from the 1 s counts to the 2 s or 5 s counts.

## 6. Movement-segmentation sensitivity

Newly measured fixed-route diagnostic. Graph-level aggregation was not applied. Merging movements would change time-expanded clocks and successor feasibility.

The diagnostic freezes each witness, its ordered energy samples and its destination. It compares physical duration, existing movement-by-movement rounding, grouped rounding of consecutive interior movements that share the original forecast bin and event flag, and rounding of the total physical duration. The origin movement and the terminal movement stay unmerged.

Retained witnesses: 302. Stored arrivals match the movement-rounded elapsed time on all 302. All retained witnesses remain deadline-feasible under every rounding rule, because they were selected as feasible routes.

Median movement-level penalties: 15.9 s on primary 1 s witnesses, 73.3 s on primary 5 s witnesses, and 97.5 s on 600 s / 5 s witnesses. Grouped rounding reduces those medians to 1.8 s, 8.9 s and 10.6 s. Total-route rounding is a diagnostic reference only.

On the 31 ranks that are finite at 1 s and lost at 5 s, the frozen 1 s route is physically feasible at 300 s on all 31, movement-infeasible at 5 s on all 31, and restored by grouped rounding or total-route rounding on all 31. That restoration is a fixed-route timing diagnostic. It does not show that a regrouped graph would return the same ranks.

## 7. Figures and tables

Existing F01–F10 and S01–S10 were retained. New assets:

- Main candidates: F11, F13, F14
- Supplementary diagnostics: F12, F15
- Tables: T10–T15 and ST07. T10 reports the original 600 s gap panel only. The later realizations reuse the sealed forecast thresholds, so they do not add an independent gap distribution.

Source CSVs are in `results/source_data/`. Captions are in `results/CAPTIONS.md`.

## 8. What should enter the paper

Recommended additions, if the writing revision uses them:

- Correctness coverage: 432 of 432 configurations, including the 25-site inventory.
- Second-site gap table: 22 / 229.3 Wh, 21 / 237.2 Wh, 43 / 237.2 Wh.
- Realization variability: original common-charge and reserve results are one held-out draw. Across ten new draws, normal reserve failures range from 0 to 26 of 46, and direct both-pass counts vary widely.
- Reversals: the four original small-gap rush-hour pairs reverse in every new realization; one additional reversal occurs at a 237.2 Wh gap.
- Accessibility: time-only and full-battery sets agree on all 192 observations; second-site counts at the requested charges match the table above.
- Rounding: movement-level rounding accumulates tens of seconds on multi-movement witnesses; the fixed-route grouping result is a diagnostic with the limitation stated above.

Do not treat the 430 pair-realizations as 430 independent experiments. Do not replace the original 32/43 or 14/91 figures with a pooled new total. Report the original experiment and the realization distribution separately.

## Limitations

Simulation checks prescribed routes. A failed witness does not prove that no other path is feasible. Hypothetical 25-site inventories are not field-validated chargers. Forecasts were not refitted on the new held-out draws. Analytical required-energy estimates can disagree with direct simulation when the deadline fails. The rounding analysis does not change the routing graph. Ten realizations describe variability; they are not a large-sample traffic census. No second city was introduced.

## Discrepancies

No correctness discrepancy was found after the identity-check correction and the repeated 432-configuration validation. The expected gap, reversal-gap, margin and accessibility reference values were recovered. The earlier verification procedure’s hardcoded three-site inventory is corrected in the new 432-configuration run. The original 192 accessibility observations are set-identical, not order-identical. One new ranking reversal and one deadline-driven direct/estimate disagreement are reported above.
