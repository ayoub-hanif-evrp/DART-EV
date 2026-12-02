# Computation by path and phase

| Method | Phase | N | Field (ms) | Discovery (ms) | Mapping (ms) | Mutation (ms) | Labels (ms) | Query (ms) | Serialize (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DART-EV | restriction | 25 | 0.02 | 0.24 | 0.01 | 0.05 | 1.60 | 0.15 | 0.03 |
| Full rebuild | restriction | 25 | 0.02 | 0.24 | 0.01 | 0.05 | 6.78 | 0.15 | 0.03 |
| All-site repair | restriction | 25 | 0.02 | 0.24 | 0.01 | 0.05 | 1.98 | 0.15 | 0.03 |
| All-site rebuild | restriction | 25 | 0.02 | 0.24 | 0.01 | 0.05 | 6.50 | 0.15 | 0.03 |
| DART-EV | reopening | 25 | 0.01 | 0.43 | 0.03 | 0.10 | 1.94 | 0.08 | 0.02 |
| Full rebuild | reopening | 25 | 0.01 | 0.46 | 0.03 | 0.10 | 16.12 | 0.08 | 0.02 |
| All-site repair | reopening | 25 | 0.01 | 0.46 | 0.03 | 0.10 | 2.40 | 0.08 | 0.02 |
| All-site rebuild | reopening | 25 | 0.01 | 0.48 | 0.03 | 0.10 | 16.31 | 0.08 | 0.02 |
| DART-EV | recent observations | 25 | 4.55 | 274.55 | 2.94 | 6.79 | 22.98 | 0.15 | 0.03 |
| Full rebuild | recent observations | 25 | 5.69 | 269.73 | 2.95 | 6.90 | 103.10 | 0.15 | 0.03 |
| All-site repair | recent observations | 25 | 4.93 | 275.35 | 2.92 | 7.32 | 22.88 | 0.15 | 0.03 |
| All-site rebuild | recent observations | 25 | 5.67 | 272.22 | 2.92 | 7.08 | 99.77 | 0.15 | 0.03 |

# Amortization of a single-origin threshold request

| Draw | Common graph setup (ms) | Index build (ms) | Forward thresholds (ms) | Indexed witness query (ms) | Query break-even |
| --- | --- | --- | --- | --- | --- |
| 1 | 176.2 | 57.7 | 343.0 | 0.060 | 1 |
| 2 | 29.1 | 0.0 | 0.0 | 0.004 | 1 |
| 3 | 2,236.0 | 495.9 | 7,703.5 | 0.109 | 1 |
| 4 | 2,476.2 | 754.5 | 9,962.6 | 0.145 | 1 |
| 5 | 909.6 | 196.1 | 2,964.2 | 0.128 | 1 |

The forward baseline returns thresholds on the same graph. DART-EV also reconstructs its indexed paths. Break-even is a projection holding per-query time constant.

# Measured query batches on one development graph

| Requests | Method | Process repetitions | Query batch (ms) | Total with setup (ms) |
| --- | --- | --- | --- | --- |
| 1 | Forward on demand | 3 | 178.116 | 460.38 |
| 1 | Indexed witnesses | 3 | 0.028 | 358.41 |
| 4 | Forward on demand | 3 | 657.235 | 941.54 |
| 4 | Indexed witnesses | 3 | 0.063 | 358.43 |
| 8 | Forward on demand | 3 | 1,248.475 | 1,536.08 |
| 8 | Indexed witnesses | 3 | 0.084 | 358.47 |

The batches alternate two fixed origins on the same 300 s, 5 s grid graph. Neither method caches completed queries. All thresholds agree. The indexed method includes witness reconstruction and index construction in the applicable columns.

# Localized source exposure

| Sequence | Matched phases | Different time arcs | Median edits | New state mean | Median full-pipeline ratio |
| --- | --- | --- | --- | --- | --- |
| 1 | 10 | 10 | 2,588 | 0.0 | 0.85 |
| 2 | 10 | 0 | 0 | 0.0 | 0.97 |
| 3 | 10 | 10 | 43 | 0.0 | 94.80 |
| 4 | 10 | 10 | 80 | 0.0 | 52.01 |
| 5 | 10 | 0 | 0 | 0.0 | 1.02 |

The primary comparison includes every workload. A supplied corridor revision can lie outside the queried paths. Full rebuild avoids recomputing rows when the graph patch is empty.

# Matched cold-build development request

| Construction | Total (ms) | Expansion (ms) | Graph compile (ms) | Index (ms) | Peak (MiB) |
| --- | --- | --- | --- | --- | --- |
| Earlier | 3,877.1 | 810.0 | 2,525.2 | 633.9 | 516.0 |
| Current | 1,608.4 | 296.9 | 933.3 | 265.3 | 290.8 |

The same two origins, 300 s horizon and 2 s grid produced identical responses in three matched process pairs. The separate profiler calls are excluded from these medians.
