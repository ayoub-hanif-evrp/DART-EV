# Table 1. Label compression when each state keeps its two best distinct sites (k = 2)

| Charging sites (S) | Site set | Profiles | Median reachable sites | Labels, all sites (thousands) | Labels, two best sites (thousands) | Labels removed |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 3 real proxies | 9 | 1 | 23.4 | 23.4 | 0.0% |
| 10 | 3 real + 7 hypothetical | 6 | 1 | 100.5 | 85.6 | 14.8% |
| 25 | 3 real + 22 hypothetical | 9 | 2 | 254.5 | 157.9 | 38.0% |
| 50 | 3 real + 47 hypothetical | 6 | 4 | 563.9 | 205.5 | 63.6% |
| 100 | 3 real + 97 hypothetical | 6 | 6 | 1,139.5 | 242.0 | 78.8% |

Medians over profiles on a shared graph (8 origins, 300 s horizon, 5 s time step). Labels removed = 1 − two-best labels ÷ all-site labels. This is a count of stored labels, not computer memory. Hypothetical sites are geometry-only placements, not chargers.
