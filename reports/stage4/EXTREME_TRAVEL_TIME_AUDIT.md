# Extreme Travel Time Audit (Stage 4)

## Scope

Sequential entry-time replay with drainage horizon 7200 s. Stage 03 frozen-departure field estimates retained as comparison only — not ground truth. edgeData `traveltime` is SUMO mean-speed estimate, not individual vehicle traversal.

## Drainage simulations

| Scenario | Status | Running@7200 | First-hour max |Δtt| vs Stage1 |
|----------|--------|--------------|-------------------------------|
| normal | ok | 0 | 0.0 |
| rush_hour | ok | 0 | 0.0 |
| night | ok | 0 | 0.0 |
| friday_prayer | ok | (prep) | n/a or 0 |
| ramadan_iftar | ok | (prep) | n/a or 0 |

## Development extremes

- B1 fixed-pair sequential >1800 s: 98/405 rows; max ≈ 4509 s
- B3 fixed-pair sequential >1800 s: 69/405; max ≈ 4334 s
- Primary path `seq_status=censored`: 5/405 (1.2%); fixed-pair finite coverage ≈ 86% of B3 rows
- Paired complete B1&B3 cases: **314/405 (77.5%)** — Gate C pair-coverage fails (<80%)

Top legs (`results/stage4/extreme_top10_legs.csv`): dominated by `censored_partial` on sparse-sampled edges (sampledSeconds ≈ 32) under rush_hour, where remaining horizon is assigned without inventing post-horizon free-flow. Observed/stale legs also reach >2000–4000 s when containing-bin traveltime is extreme.

## Diagnostic SUMO extreme panel (labeled; not Gate M)

Six distinct destinations with largest Stage 03 worst-loss estimates; B1/B3 primary+secondary paths; 24/24 trips completed.

| Estimator | Median (s) |
|-----------|------------|
| Stage 03 worst-loss | ~7003 |
| Stage 04 sequential max | ~798 |
| Actual SUMO tripinfo max alt | **~285** |

## Interpretation

Large Stage 03 worst-loss values (>2 h) arose from freezing severe edge costs at departure and summing without horizon censoring. Sequential replay reduces but does not eliminate heavy tails. **Actual SUMO probes on the same extreme cases are an order of magnitude smaller** — edgeData traveltime extremes are not physical matched-path journey times.
