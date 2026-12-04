# Package 2 — label compression (k=2)

Geometry-selected hypothetical sites are **not** field-validated chargers. Label reduction is `1 - L_topk / L_allsite`. Effective reachable site count S_x is from all-site nonempty rows.

| Nominal S | n | Median label reduction | Median S_x | Median L_topk | Median L_allsite | Cold top-k ms | Cold all-site ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 9 | 0.000 | 1 | 23,384 | 23,384 | 140 | 107 |
| 10 | 6 | 0.148 | 1 | 85,582 | 100,544 | 336 | 370 |
| 25 | 9 | 0.380 | 2 | 157,856 | 254,535 | 736 | 827 |
| 50 | 6 | 0.636 | 4 | 205,470 | 563,926 | 948 | 1,559 |
| 100 | 6 | 0.788 | 6 | 241,993 | 1,139,494 | 993 | 2,483 |

Source: `results/verification/package2_campaign_receipt.json`. O(Nk) bounds labels, not total process memory.
