# Supplementary Table 2a. Time-step rounding on fixed development paths

| Time step (s) | Paths | Median added time (s) | 90th percentile added time (s) | Median threshold change (Wh) | Median arrival-time error (s) |
| --- | --- | --- | --- | --- | --- |
| 1 | 12 | 20.0 | 44.5 | 0.0 | 19.0 |
| 2 | 12 | 40.0 | 83.2 | 0.0 | 39.5 |
| 5 | 12 | 95.5 | 222.4 | 0.0 | 94.5 |

Added time is numerical rounding on the discrete clock; it adds no physical idle energy.

# Supplementary Table 2b. Coarser time steps compared with 1 s (8 origins, 300 s horizon)

| Time step (s) | Origins | Site-set or order changes | Path changes | Comparable first options | Median first-option threshold change (Wh) |
| --- | --- | --- | --- | --- | --- |
| 2 | 8 | 1 | 2 | 8 | 0.0 |
| 5 | 8 | 3 | 4 | 6 | 0.0 |

# Supplementary Table 2c. Index builds by horizon and time step

| Origins | Horizon (s) | Time step (s) | Outcome | States | Peak memory (MiB) |
| --- | --- | --- | --- | --- | --- |
| 1 | 300 | 1 | Completed | 176,497 | 407 |
| 1 | 300 | 2 | Completed | 74,011 | 191 |
| 1 | 300 | 5 | Completed | 17,356 | 90 |
| 1 | 600 | 1 | Stopped at state cap | > 600,000 | 337 |
| 1 | 600 | 2 | Stopped at state cap | > 600,000 | 343 |
| 1 | 600 | 5 | Completed | 169,971 | 408 |
| 1 | 1200 | 1 | Stopped at state cap | > 600,000 | 337 |
| 1 | 1200 | 2 | Stopped at state cap | > 600,000 | 343 |
| 1 | 1200 | 5 | Stopped at state cap | > 600,000 | 364 |
| 1 | 1800 | 1 | Stopped at state cap | > 600,000 | 338 |
| 1 | 1800 | 2 | Stopped at state cap | > 600,000 | 343 |
| 1 | 1800 | 5 | Stopped at state cap | > 600,000 | 364 |
| 8 | 300 | 1 | Completed | 501,324 | 1,035 |
| 8 | 300 | 2 | Completed | 207,963 | 477 |
| 8 | 300 | 5 | Completed | 44,711 | 153 |
| 8 | 600 | 1 | Stopped at state cap | > 600,000 | 339 |
| 8 | 600 | 2 | Stopped at state cap | > 600,000 | 351 |
| 8 | 600 | 5 | Completed | 368,584 | 845 |
| 8 | 1200 | 1 | Stopped at state cap | > 600,000 | 340 |
| 8 | 1200 | 2 | Stopped at state cap | > 600,000 | 351 |
| 8 | 1200 | 5 | Stopped at state cap | > 600,000 | 363 |
| 8 | 1800 | 1 | Stopped at state cap | > 600,000 | 339 |
| 8 | 1800 | 2 | Stopped at state cap | > 600,000 | 351 |
| 8 | 1800 | 5 | Stopped at state cap | > 600,000 | 363 |

Builds stop when the time-expanded graph exceeds 600,000 states. Peak memory for stopped builds is the memory reached before stopping.
