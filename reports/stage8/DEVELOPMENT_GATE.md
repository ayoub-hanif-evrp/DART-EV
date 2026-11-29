# Stage 8 development gate

This record was generated before fresh controls or probes.

**GO**. The frozen selective policy is `entry-point` and the strongest fixed distance reference is `CT-distance`. The primary development cohort has 192 menus. The conservative paired safe-access difference is -3.125 pp and the breach reduction is 3.125 pp over eight draws.

| Method | Safe | Breaches | Abstentions | Conservative ΔS (pp) | Conservative ΔV (pp) | Admissible |
|---|---:|---:|---:|---:|---:|---|
| CT-distance | 134 | 10 | 48 | 0.000 | 0.000 | False |
| entry-point | 128 | 4 | 60 | -3.125 | 3.125 | True |
| crm-global-0 | 124 | 4 | 64 | -5.208 | 3.125 | False |
| crm-k12-0 | 124 | 4 | 64 | -5.208 | 3.125 | False |
| crm-k4-0 | 124 | 4 | 64 | -5.208 | 3.125 | False |
| distance-global-0 | 124 | 4 | 64 | -5.208 | 3.125 | False |
| distance-margin-0 | 134 | 10 | 48 | 0.000 | 0.000 | False |
| historical-point | 124 | 4 | 64 | -5.208 | 3.125 | False |

None of the calibrated historical or calibrated distance margin variants qualified. The original entry-point fallback keeps its Stage 7 time and energy predictions with zero added margin. A GO for this fallback permits an empirical point-energy comparison. The calibrated-margin variants remain ablations.

| Draws | Proxy | ΔS SD (pp) | ΔV SD (pp) | 95% half-width S (pp) | 95% half-width V (pp) | One-sided S lower (pp) | One-sided V lower (pp) | Probe p90 hours |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 12 | U1 | 2.946 | 4.313 | 1.872 | 2.740 | -2.569 | 0.889 | 0.720 |
| 12 | pooled | 2.946 | 4.313 | 1.872 | 2.740 | -4.652 | 0.889 | 0.720 |
| 16 | U1 | 2.946 | 4.313 | 1.570 | 2.298 | -2.333 | 1.235 | 0.961 |
| 16 | pooled | 2.946 | 4.313 | 1.570 | 2.298 | -4.416 | 1.235 | 0.961 |

The registered smallest adequate cohort is 12 draws. Planning used the Stage 7 measured p90 of 54.03 s per probe and 549,780 bytes per probe at 6 workers. The U1 and pooled precision estimates are planning proxies under a different disturbance and are sensitive to eight-draw variation.

The pre-exposure implementation first omitted the existing entry-point fallback from the simple candidate selector. The correction applies the specified fallback and keeps the margins, thresholds, validation cases and forecasts unchanged. No fresh or exposed outcome rows entered the selector.

[Full gate and operating points](../../results/stage8/development_gate.json) · [Precision data](../../results/stage8/development_precision.csv)
