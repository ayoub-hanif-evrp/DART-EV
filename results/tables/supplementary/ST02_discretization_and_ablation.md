# Clock discretization on fixed development paths

| Grid (s) | Paths | Median padding (s) | p90 padding (s) | Median threshold difference (Wh) | Median actual arrival error (s) |
| --- | --- | --- | --- | --- | --- |
| 1 | 12 | 20.0 | 44.5 | 0.0 | 19.0 |
| 2 | 12 | 40.0 | 83.2 | 0.0 | 39.5 |
| 5 | 12 | 95.5 | 222.4 | 0.0 | 94.5 |

The reference propagates the forecast along the same path on a continuous clock. The numerical padding adds no physical idle energy.

# Eight-origin search at 300 s compared with the 1 s index

| Grid (s) | Origins | Membership or order changes | Witness path changes | Finite first pairs | Median absolute first threshold shift (Wh) |
| --- | --- | --- | --- | --- | --- |
| 2 | 8 | 1 | 2 | 8 | 0.0 |
| 5 | 8 | 3 | 4 | 6 | 0.0 |

Search witnesses can change with resolution. The fine discrete baseline and the continuous-clock fixed-route reference answer different questions.
