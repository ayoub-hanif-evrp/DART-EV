# Matched update latency

| Patch | Pairs | DART median/p90 (ms) | FULL-K median/p90 (ms) | Cluster median ratio [95% interval] | DART slowdowns |
| --- | --- | --- | --- | --- | --- |
| noop | 22 | 0.035/0.042 | 0.034/0.043 | 1.00 [0.93, 1.03] | 14 |
| localized | 22 | 12.238/46.128 | 49.935/166.127 | 3.59 [2.40, 4.81] | 0 |
| corridor_closure | 22 | 11.806/114.294 | 46.988/164.189 | 2.18 [2.06, 3.37] | 0 |
| reopening | 22 | 19.095/146.966 | 54.311/203.243 | 1.85 [1.49, 2.78] | 0 |
| random_1pct | 22 | 19.218/122.780 | 39.829/149.384 | 2.51 [1.91, 5.31] | 0 |
| random_5pct | 22 | 41.560/177.770 | 43.255/163.025 | 1.05 [0.96, 1.64] | 8 |
| random_20pct | 22 | 62.095/222.183 | 58.715/210.181 | 0.95 [0.91, 1.05] | 16 |
| global | 22 | 122.232/442.525 | 112.901/429.890 | 0.96 [0.93, 0.96] | 20 |
| reverse_global | 22 | 112.921/416.660 | 97.091/383.181 | 0.93 [0.90, 0.95] | 22 |

End to end includes patch creation, validation and index update. Ratios above one favor repair.
