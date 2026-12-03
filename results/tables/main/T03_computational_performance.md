# Causal update performance

| Change | Boundary | Pairs | Draws | DART-EV median / p90 (ms) | Full rebuild median / p90 (ms) | Paired speed ratio [95% interval] | Rebuild faster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Broad | After discovery | 25 | 5 | 26.4 / 163.6 | 110.0 / 388.1 | 2.40 [0.82–6.98] | 7/25 |
| Broad | Full pipeline | 25 | 5 | 297.8 / 1,010.3 | 390.5 / 1,493.7 | 1.31 [0.95–1.59] | 7/25 |
| Local | After discovery | 50 | 5 | 1.8 / 12.8 | 13.8 / 358.7 | 0.92 [0.79–166.13] | 25/50 |
| Local | Full pipeline | 50 | 5 | 3.3 / 18.8 | 20.8 / 361.4 | 1.02 [0.85–94.80] | 21/50 |

Missed the 1.5-fold local end-to-end goal with lower endpoint above one. The historical 1.13-fold result used a separate offline workload. Online rows include each repeat’s field work. Upstream observation acquisition and input loading are excluded. A frozen decisive panel (8 sequences; configs/decisive_manifest.json) measured solver service only: repair's median paired ratio to the fastest other exact method was 0.96 [0.85, 1.17], and budget-limited repair 1.17 [1.04, 1.39], so the budget rule was not retained. After one restriction repair, answering eight origins took 0.32 ms of index queries against 1371 ms for repeated on-demand search. A two-path menu overstated the first-site starting charge by a median of 46 Wh (largest 268 Wh, 21 positive cells) and missed an exactly reachable site in 5 of 160 battery cells.
