# Flagship Phase 1 pilot — strong baselines (development)

Median lifecycle ms and median paired ratios (baseline ÷ index-topk). Not holdouts.

| Workload | index-topk | rebuild | demand-maint | selective | snapshot | rebuild/idx | demand/idx | selective/idx | snapshot/idx |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| larger_exposed_U2 | 1200 | 5246 | 16105 | 4143 | 50904 | 4.378× | 13.429× | 3.456× | 42.403× |
| mixed_local_broad | 26665 | 27540 | 39058 | 34217 | 124562 | 1.038× | 1.468× | 1.283× | 4.686× |
| nonrepeating_local_U1 | 715 | 546 | 9932 | 711 | 56382 | 0.767× | 13.863× | 1.000× | 78.943× |
| reopen_and_noop_short | 1024 | 1235 | 2836 | 1171 | 12743 | 1.263× | 2.930× | 1.244× | 13.157× |
