# Time-Accessibility Diagnostic (conditional branch)

Executed because corrected G6 failed while travel-time signals remain strong.

## Definition

For destination `v`, time `t`, energy budget `B` after margin `b`, and compatible sites:

`T_k(v,t;B)` = k-th smallest travel time among continuation paths with energy ≤ B.

Primary: k=2, budget SOC=30%, Dacia Type2-conservative sites (3).

## Results (development destinations)

| Metric | Value |
|--------|-------|
| Destinations evaluated | 45 unique |
| Coverage (finite T_2 causal) | 100% |
| Destinations with ≥10% and ≥60 s regime variation in T_2 | **45/45 (100%)** |
| Frozen criterion (≥20%) | **PASS** |
| Median (T_2 causal − T_2 freeflow) | ≈ **155 s** |

Rows: `results/stage2/time_accessibility_rows.csv`  
JSON: `reports/stage2/TIME_ACCESSIBILITY_DIAGNOSTIC.json`

## Interpretation

Congestion materially changes **time to ensure two charging options** under a fixed energy budget. This is a DTA-relevant accessibility/resilience question. It does **not** by itself authorize a novel online routing algorithm (Stage 03). Closest literature: k-nearest / resilient facility accessibility under time-dependent costs; distinction must be empirical method + evaluation, not k=2 alone.

## Limitations

Shared free-flow continuation geometries re-scored under modes (bounded estimate, not exact TDSP). Documented partial inventory. No holdout policy tuning. No queue/outage probabilities.
