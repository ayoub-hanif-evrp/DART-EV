# Matched performance ratios and uncertainty

| Workload | Update | Measurement boundary | Pairs | Clusters | Ratio | 95% percentile range | Pairs favoring rebuild |
| --- | --- | --- | --- | --- | --- | --- | --- |
| realistic | broad | pipeline | 15 | 3 | 0.941 | 0.931–0.943 | 14 |
| realistic | broad | update | 15 | 3 | 0.895 | 0.891–0.901 | 14 |
| realistic | localized | pipeline | 15 | 3 | 1.13 | 1.12–1.16 | 0 |
| realistic | localized | update | 15 | 3 | 1.76 | 1.47–1.89 | 0 |
| synthetic | corridor_closure | update | 25 | 4 | 2.35 | 1.42–3.45 | 0 |
| synthetic | global | update | 25 | 4 | 0.96 | 0.904–0.98 | 22 |
| synthetic | localized | update | 25 | 4 | 4.06 | 2.41–6.29 | 0 |
| synthetic | noop | update | 25 | 4 | 0.985 | 0.94–1.06 | 14 |
| synthetic | random_1pct | update | 25 | 4 | 2.37 | 1.13–2.6 | 0 |
| synthetic | random_20pct | update | 25 | 4 | 0.937 | 0.924–0.956 | 21 |
| synthetic | random_5pct | update | 25 | 4 | 1.05 | 0.926–1.08 | 12 |
| synthetic | reopening | update | 25 | 4 | 1.73 | 1.43–2.72 | 0 |
| synthetic | reverse_global | update | 25 | 4 | 0.932 | 0.877–0.968 | 25 |

FULL-K / DART-EV. Unique completed processes by status {'ok': 220}. Comparable four-solver synthetic costs by configuration and the realism pipeline are separately included.

# Synthetic factorial component costs

| Case | Method | Repeats | k | Sites | States | Build (ms) | Localized update (ms) | Global update (ms) | Query (ms) | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| grid-k2 | DART-EV | 5 | 2 | 25 | 6076 | 24 | 6.67 | 102 | 0.153 | 51.9 |
| grid-k2 | FULL-K | 5 | 2 | 25 | 6076 | 23.8 | 30.6 | 90.2 | 0.152 | 51.9 |
| grid-k2 | FULL-S | 5 | 2 | 25 | 6076 | 131 | 122 | 201 | 0.254 | 62.6 |
| grid-k2 | REPAIR-S | 5 | 2 | 25 | 6076 | 130 | 11.1 | 219 | 0.241 | 62.8 |
| grid-k8 | DART-EV | 5 | 8 | 25 | 6076 | 64.4 | 8.36 | 146 | 0.939 | 55.4 |
| grid-k8 | FULL-K | 5 | 8 | 25 | 6076 | 64.2 | 69.3 | 144 | 0.925 | 55.4 |
| grid-k8 | FULL-S | 5 | 8 | 25 | 6076 | 130 | 124 | 210 | 1.02 | 63 |
| grid-k8 | REPAIR-S | 5 | 8 | 25 | 6076 | 136 | 11.1 | 213 | 0.987 | 62.9 |
| grid-small | DART-EV | 5 | 1 | 3 | 1024 | 1.46 | 0.968 | 11.8 | 0.0578 | 26.9 |
| grid-small | FULL-K | 5 | 1 | 3 | 1024 | 1.46 | 2.35 | 11.1 | 0.0568 | 27.1 |
| grid-small | FULL-S | 5 | 1 | 3 | 1024 | 2.15 | 3.07 | 11.9 | 0.0625 | 27.1 |
| grid-small | REPAIR-S | 5 | 1 | 3 | 1024 | 2.22 | 1.03 | 12.6 | 0.0602 | 27.2 |
| irregular-medium | DART-EV | 5 | 4 | 25 | 13725 | 144 | 45.8 | 433 | 0.463 | 98.6 |
| irregular-medium | FULL-K | 5 | 4 | 25 | 13725 | 145 | 164 | 427 | 0.464 | 98.9 |
| irregular-medium | FULL-S | 5 | 4 | 25 | 13725 | 508 | 450 | 934 | 0.638 | 128 |
| irregular-medium | REPAIR-S | 5 | 4 | 25 | 13725 | 516 | 123 | 943 | 0.64 | 128 |
| irregular-small | DART-EV | 5 | 2 | 10 | 1296 | 5.88 | 1.71 | 23.7 | 0.0968 | 30 |
| irregular-small | FULL-K | 5 | 2 | 10 | 1296 | 6.08 | 7.61 | 23.2 | 0.105 | 30 |
| irregular-small | FULL-S | 5 | 2 | 10 | 1296 | 13.5 | 14.4 | 31.2 | 0.145 | 30.4 |
| irregular-small | REPAIR-S | 5 | 2 | 10 | 1296 | 13.2 | 1.69 | 32.1 | 0.139 | 30.5 |
