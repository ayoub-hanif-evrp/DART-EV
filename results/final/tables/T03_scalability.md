# Build and peak memory

| Case | Method | States | Arcs | Sites | k | Build median (ms) | Peak median (MiB) | Amortized per patch (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| casa-footprint | DART-EV | 79056 | 79169 | 3 | 2 | 43.05 | 172.4 | 163.11 |
| casa-footprint | FULL-K | 79056 | 79169 | 3 | 2 | 43.41 | 172.0 | 176.98 |
| casa-footprint | FULL-S | 79056 | 79169 | 3 | 2 | 44.42 | 171.9 | 180.53 |
| casa-footprint | REPAIR-S | 79056 | 79169 | 3 | 2 | 41.64 | 172.0 | 175.28 |
| casa-subgraph | DART-EV | 20367 | 19827 | 3 | 2 | 7.81 | 60.3 | 32.89 |
| casa-subgraph | FULL-K | 20367 | 19827 | 3 | 2 | 9.13 | 60.3 | 36.81 |
| casa-subgraph | FULL-S | 20367 | 19827 | 3 | 2 | 8.23 | 60.4 | 37.94 |
| casa-subgraph | REPAIR-S | 20367 | 19827 | 3 | 2 | 7.67 | 60.0 | 34.73 |
| grid-k2 | DART-EV | 6076 | 20020 | 25 | 2 | 24.85 | 50.2 | 42.73 |
| grid-k2 | FULL-K | 6076 | 20020 | 25 | 2 | 25.17 | 50.3 | 50.37 |
| grid-k2 | FULL-S | 6076 | 20020 | 25 | 2 | 131.41 | 61.3 | 149.96 |
| grid-k2 | REPAIR-S | 6076 | 20020 | 25 | 2 | 132.71 | 60.9 | 137.45 |
| grid-k4 | DART-EV | 6076 | 20020 | 25 | 4 | 38.65 | 50.8 | 55.46 |
| grid-k4 | FULL-K | 6076 | 20020 | 25 | 4 | 38.99 | 50.9 | 66.51 |
| grid-k4 | FULL-S | 6076 | 20020 | 25 | 4 | 133.21 | 61.3 | 151.65 |
| grid-k4 | REPAIR-S | 6076 | 20020 | 25 | 4 | 131.52 | 60.9 | 137.28 |
| grid-k8 | DART-EV | 6076 | 20020 | 25 | 8 | 64.27 | 53.9 | 77.33 |
| grid-k8 | FULL-K | 6076 | 20020 | 25 | 8 | 64.44 | 53.9 | 94.83 |
| grid-k8 | FULL-S | 6076 | 20020 | 25 | 8 | 129.32 | 61.2 | 151.20 |
| grid-k8 | REPAIR-S | 6076 | 20020 | 25 | 8 | 133.81 | 60.9 | 137.49 |
| grid-sites10 | DART-EV | 6076 | 20020 | 10 | 4 | 33.37 | 50.4 | 54.32 |
| grid-sites10 | FULL-K | 6076 | 20020 | 10 | 4 | 33.54 | 50.7 | 61.90 |
| grid-sites10 | FULL-S | 6076 | 20020 | 10 | 4 | 52.66 | 52.7 | 81.67 |
| grid-sites10 | REPAIR-S | 6076 | 20020 | 10 | 4 | 52.39 | 52.8 | 68.51 |
| grid-sites50 | DART-EV | 6076 | 20020 | 50 | 4 | 43.03 | 50.7 | 57.21 |
| grid-sites50 | FULL-K | 6076 | 20020 | 50 | 4 | 45.13 | 51.1 | 70.76 |
| grid-sites50 | FULL-S | 6076 | 20020 | 50 | 4 | 261.06 | 72.8 | 267.78 |
| grid-sites50 | REPAIR-S | 6076 | 20020 | 50 | 4 | 256.65 | 72.7 | 235.58 |
| grid-small | DART-EV | 1024 | 3084 | 3 | 1 | 1.47 | 25.3 | 4.73 |
| grid-small | FULL-K | 1024 | 3084 | 3 | 1 | 1.49 | 25.3 | 5.26 |
| grid-small | FULL-S | 1024 | 3084 | 3 | 1 | 2.14 | 25.3 | 6.02 |
| grid-small | REPAIR-S | 1024 | 3084 | 3 | 1 | 2.14 | 25.3 | 5.47 |
| irregular-large | DART-EV | 58644 | 256256 | 100 | 4 | 820.62 | 343.6 | 1199.09 |
| irregular-large | FULL-K | 58644 | 256256 | 100 | 4 | 842.50 | 343.9 | 1470.82 |
| irregular-large | FULL-S | 58644 | 256256 | 100 | 4 | 11633.60 | 943.8 | 10602.32 |
| irregular-large | REPAIR-S | 58644 | 256256 | 100 | 4 | 11808.64 | 944.7 | 8738.52 |
| irregular-medium | DART-EV | 13725 | 59304 | 25 | 4 | 144.65 | 96.8 | 222.16 |
| irregular-medium | FULL-K | 13725 | 59304 | 25 | 4 | 144.59 | 97.0 | 241.68 |
| irregular-medium | FULL-S | 13725 | 59304 | 25 | 4 | 526.32 | 126.4 | 620.67 |
| irregular-medium | REPAIR-S | 13725 | 59304 | 25 | 4 | 523.46 | 126.2 | 603.08 |
| irregular-small | DART-EV | 1296 | 5329 | 10 | 2 | 6.24 | 28.0 | 10.77 |
| irregular-small | FULL-K | 1296 | 5329 | 10 | 2 | 6.33 | 28.2 | 12.72 |
| irregular-small | FULL-S | 1296 | 5329 | 10 | 2 | 13.33 | 28.8 | 19.93 |
| irregular-small | REPAIR-S | 1296 | 5329 | 10 | 2 | 13.58 | 28.6 | 17.89 |

Lifetime process peak includes the runtime, graph, labels, patch allocation, queries and consistency fingerprinting.
