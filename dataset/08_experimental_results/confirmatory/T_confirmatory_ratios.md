# Confirmatory paired ratios (baseline / index-topk)

Median over timing reps; principal unit = independent trace (n=6/stratum).

| Stratum | n | index ms | rebuild | demand | selective | snapshot | fastest/index |
|---|---:|---:|---:|---:|---:|---:|---:|
| mixed_local_broad | 6 | 24756.6 | 0.960 | 1.268 | 1.605 | 0.768 | 0.768 |
| nonrepeating_local | 6 | 572.2 | 2.293 | 19.474 | 1.831 | 19.284 | 1.595 |
| origin_sensitivity | 6 | 436.5 | 1.080 | 10.658 | 1.460 | 1.303 | 1.080 |
| repeating_local | 6 | 434.7 | 0.998 | 20.273 | 1.378 | 1.433 | 0.998 |
| short_reopen_noop | 6 | 487.7 | 1.008 | 5.100 | 1.425 | 1.570 | 1.008 |

Ratio > 1 ⇒ baseline slower than index. Fastest baseline is min(rebuild, demand, selective, snapshot).

See `ANALYSIS.json` for prefix break-even curves and memory rows.
