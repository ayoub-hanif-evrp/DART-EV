# Package 3.1 — Diagnosis of sealed Step 8 rank-2 reserve failures

**Sources (unchanged):** `results/source/step8_physical/{cases,outcomes,ablations,summary}.json`  
**Reserve:** 1340 Wh · **Capacity:** 26800 Wh  
**Predictor under test:** `historical_motion` (sealed Step 8)

## False-feasible rank-2 cases (4 of 8 predicted-feasible)

| id | arm | init Wh | pred margin | actual margin | deficit below reserve | stopped_s | err arrival_s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| test-02-R-rank2 | R | 2131.7 | +80 | −14.82 | **14.818** | 40 | +105 |
| test-02-U1-rank2 | U1 | 2131.7 | +80 | −37.05 | **37.050** | 125 | +15 |
| test-05-R-rank2 | R | 2078.3 | +80 | −71.07 | **71.069** | 77 | +63 |
| test-05-U1-rank2 | U1 | 2078.3 | +80 | −71.07 | **71.069** | 77 | +63 |

Deficits match the review figures (~14.8, 37.1, 71.1 Wh; 71.1 on both paired arms of test-05). All 12 rank-2 arrivals met the 600 s deadline (time TP=12); failures are **reserve-only**.

## All 12 rank-2 cases (context)

- Joint confusion: TP 4 / FP 4 / TN 4 / FN 0; FP/(TP+FP)=0.5 among predicted-feasible.
- Arrival MedAE 63.0 s (bias +67.6 s: arrivals later than predicted).
- Margin MedAE 53.4 Wh (bias +31.2 Wh: predicted remaining margin too optimistic).
- Gross bias −58.0 Wh and regen bias −19.3 Wh (signed pred−actual): net consumption under-forecast on average.
- Stopped time: rank-2 median 72.5 s vs rank-1 median 28.5 s (observable; not a proven causal mechanism by itself).

## Initial-charge interpretation (corrected)

Step 8 code sets `charge_r = max(reserve, threshold[r] + signed_80Wh)`. Rank-1 and rank-2 therefore share origin/time and margin **sign**, but **not necessarily the same battery**. The sealed question label `second_site_alternative_same_initial_state` is misleading for SOC. A rank-2 false feasible is **not** evidence of charger outage or a same-SOC backup trip unless that experiment is run.

## Ablations on sealed routes (predictor-only)

Methods compared: `old`, `free_distance`, `historical_distance`, `historical_motion`, `recent_motion`, `recent_reset`.  
On rank-2, distance vs motion threshold deltas are mixed (median ≈ −5.6 Wh). No ablation shows a uniformly better reserve decision rule on these sealed routes without retuning. Switching the production predictor is **not** supported by this evidence alone.

## Observable vs hypothesis

| Claim | Status |
| --- | --- |
| Four predicted-feasible rank-2 routes violate reserve | Observed |
| Deficits 14.8 / 37.1 / 71.1 Wh | Observed |
| Optimistic margin and late arrivals on rank-2 | Observed aggregate bias |
| Longer stopped time on rank-2 routes | Observed |
| Failures caused by acceleration/traffic micro-dynamics | **Hypothesis only** — not asserted |
| Distance energy model would fix FP | **Not supported** by sealed ablations |

## Model-selection decision (Package 3.2)

**Retain `historical_motion`.** No simple motion/dwell/connector/regen change is justified by independent development evidence sealed for this purpose.  
**Reserve-buffer comparator:** remain **deferred** (no separate development-only residual calibration; must not tune on Step 8 or the fresh holdout).
