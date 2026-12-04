# Causal update performance

| Change | Boundary | Pairs | Draws | DART-EV median / p90 (ms) | Full rebuild median / p90 (ms) | Paired speed ratio [95% interval] | Rebuild faster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Broad | After discovery | 25 | 5 | 26.4 / 163.6 | 110.0 / 388.1 | 2.40 [0.82–6.98] | 7/25 |
| Broad | Full pipeline | 25 | 5 | 297.8 / 1,010.3 | 390.5 / 1,493.7 | 1.31 [0.95–1.59] | 7/25 |
| Local | After discovery | 50 | 5 | 1.8 / 12.8 | 13.8 / 358.7 | 0.92 [0.79–166.13] | 25/50 |
| Local | Full pipeline | 50 | 5 | 3.3 / 18.8 | 20.8 / 361.4 | 1.02 [0.85–94.80] | 21/50 |

Missed the 1.5-fold local end-to-end goal with lower endpoint above one. The historical 1.13-fold result used a separate offline workload. Online rows include each repeat’s field work. Upstream observation acquisition and input loading are excluded. Sealed fair campaign (108 jobs, 105 ok, 3 resource_limit, 0 mismatches; scenario clusters on a shared historical-motion model): lifecycle median ratios vs maintained index — on-demand 1.239 (p90 1.360, wins 24/24), forward 2.119, rebuild 1.000 (13 wins / 11 losses). Verdict EXACT_METHOD_CONDITIONAL_BENEFIT. Ratio direction baseline/DART-EV. Historical 1.5× goal remains missed. Unequal-service headlines (0.32 vs 1371 ms) are labeled historical and not confirmatory.
