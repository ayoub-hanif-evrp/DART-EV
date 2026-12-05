# Simulated prediction and feasibility

| Cohort | Valid / planned | Arrival MedAE (s) | Margin MedAE (Wh) | Joint TP/FP/TN/FN | Feasibility note |
| --- | --- | --- | --- | --- | --- |
| Earlier forecast | 144/144 | 248.5 | 815.0 | 40 / 0 / 64 / 40 | 0/40 |
| Corrected forecast | 144/144 | 30.0 | 51.6 | 80 / 2 / 62 / 0 | 2/82 |
| New index witness | 16/16 | 26.0 | 51.0 | 8 / 0 / 8 / 0 | 0/8 |
| New fixed alternative | 16/16 | 44.5 | 80.1 | 6 / 0 / 8 / 2 | 0/6 |
| Package 3 rank-1 same-SOC | 16/16 | 23.0 | 45.5 | 8 / 0 / 8 / 0 | 0/16 reserve FP |
| Package 3 rank-2 same-SOC | 16/16 | 63.0 | 84.3 | 0 / 0 / 16 / 0 | 0/16 reserve FP |
| Package 3 ordinary R1 | 4/4 | 25.5 | 30.5 | 4 / 0 / 0 / 0 | 0/4 reserve FP |
| Package 3 ordinary R2 | 4/4 | 49.0 | 100.6 | 4 / 0 / 0 / 0 | 0/4 reserve FP |
| Package 3 near-reserve R1 | 4/4 | 16.5 | 15.5 | 4 / 0 / 0 / 0 | 0/4 reserve FP |
| Package 3 near-reserve R2 | 4/4 | 61.0 | 96.3 | 2 / 2 / 0 / 0 | 2/4 reserve FP |

MedAE = median absolute error. Joint counts are true feasible / false feasible / true infeasible / false infeasible. Package 3 rank-2 same-SOC reserve FP=0 among 16/16 true negatives means zero predicted-feasible cases — this is not a safety result and does not demonstrate reliable positive recommendations. Near-reserve stress retains false-feasible outcomes. Simulator scope only; not on-road validation.
