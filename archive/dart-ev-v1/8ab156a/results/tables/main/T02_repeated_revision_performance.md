# Table 2. Total time for a cold start plus 100 network revisions

| Workload | DART-EV (s) | Full rebuild (s) | Maintained-graph search (s) | DART-EV speedup over full rebuild | DART-EV speedup over maintained-graph search | Threshold mismatches |
| --- | --- | --- | --- | --- | --- | --- |
| Repeated restriction on U1 | 1.10 | 4.25 | 10.57 | 3.91× | 9.70× | 0 |
| Repeated restriction on U2 | 1.06 | 4.38 | 11.00 | 4.14× | 10.40× | 0 |
| Restriction, reopening and unchanged periods | 0.98 | 3.21 | 8.03 | 3.26× | 8.16× | 0 |
| U1 restriction plus network-wide changes | 19.34 | 24.88 | 28.83 | 1.29× | 1.49× | 0 |

Times are medians of 3 repeats. Speedups are medians of the 3 paired per-repeat ratios (other method ÷ DART-EV). Every method answers the same threshold batch for 4 origins after the cold start and after each revision (101 batches; 300 s horizon, 5 s time step, 3 real sites, k = 2).
