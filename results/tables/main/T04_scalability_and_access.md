# Practically available horizons

| Horizon (min) | Clock step (s) | One origin | Eight origins |
| --- | --- | --- | --- |
| 5 | 1 | 176,497 / 359,612 / 407 | 501,324 / 1,158,205 / 1,035 |
| 5 | 2 | 74,011 / 148,139 / 191 | 207,963 / 472,659 / 477 |
| 5 | 5 | 17,356 / 33,598 / 90 | 44,711 / 97,681 / 153 |
| 10 | 1 | Resource limit (600,002 states) | Resource limit (600,002 states) |
| 10 | 2 | Resource limit (600,001 states) | Resource limit (600,002 states) |
| 10 | 5 | 169,971 / 382,380 / 408 | 368,584 / 916,888 / 845 |
| 20 | 1 | Resource limit (600,002 states) | Resource limit (600,002 states) |
| 20 | 2 | Resource limit (600,002 states) | Resource limit (600,002 states) |
| 20 | 5 | Resource limit (600,001 states) | Resource limit (591,003 states) |
| 30 | 1 | Resource limit (600,002 states) | Resource limit (600,002 states) |
| 30 | 2 | Resource limit (600,002 states) | Resource limit (600,002 states) |
| 30 | 5 | Resource limit (600,001 states) | Resource limit (591,003 states) |

Each complete cell shows states / arcs / peak MiB. Indexed validation attempts at the 600 s horizon yielded 16/16 first-site and 16/16 second-site witnesses. State/arc caps were 600,000 and 1,500,000. The same-grid menu comparison at assigned alternative battery levels gave 16/16 modeled feasible requests for the fixed menu and 16/16 for the index. Resource limits do not identify inaccessible destinations. Package 2 compression (k=2; hypothetical sites beyond three real approaches): see second table. Label reduction is not a total-memory claim; median S_x stays far below nominal S.

# Package 2 label compression at k=2

| Nominal S | n | Median label reduction | Median S_x | Median L_topk | Median L_allsite | Cold top-k (ms) | Cold all-site (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 9 | 0.000 | 1 | 23,384 | 23,384 | 140 | 107 |
| 10 | 6 | 0.148 | 1 | 85,582 | 100,544 | 336 | 370 |
| 25 | 9 | 0.380 | 2 | 157,856 | 254,535 | 736 | 827 |
| 50 | 6 | 0.636 | 4 | 205,470 | 563,926 | 948 | 1,559 |
| 100 | 6 | 0.788 | 6 | 241,993 | 1,139,494 | 993 | 2,483 |

Geometry-selected hypothetical sites are not field-validated chargers. Source: package2_campaign_receipt.json.
