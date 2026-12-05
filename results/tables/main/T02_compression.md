# Distinct-site label compression (k=2)

| Nominal S | n | Stored labels removed | Median effective S_x | Median L_topk | Median L_allsite | Cold top-k construction (ms) | Cold all-site construction (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 9 | 0.0% | 1 | 23,384 | 23,384 | 140 | 107 |
| 10 | 6 | 14.8% | 1 | 85,582 | 100,544 | 336 | 370 |
| 25 | 9 | 38.0% | 2 | 157,856 | 254,535 | 736 | 827 |
| 50 | 6 | 63.6% | 4 | 205,470 | 563,926 | 948 | 1,559 |
| 100 | 6 | 78.8% | 6 | 241,993 | 1,139,494 | 993 | 2,483 |

Label reduction is 1 − L_topk/L_allsite. Effective S_x is the median reachable distinct-site count, not nominal S and not total RAM. Cold construction times are separate medians — do not read them as a paired speedup. Hypothetical geometry-only sites beyond the three Casablanca approaches are not field chargers.
