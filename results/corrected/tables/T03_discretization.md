# Grid resolution and numerical error

| Grid (s) | Paths | Padding median / p90 (s) | Arrival MedAE (s) | Threshold difference MedAE (Wh) | States | Arcs | Forecast / graph / index / query (ms) | Peak MiB | 600 s graph outcome |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Continuous replay | 12 | 0 / 0 | 23.5 | 0 | Undefined | Undefined | Undefined / Undefined / Undefined / Undefined | Undefined | Fixed path only |
| 1 | 12 | 19.1 / 43.9 | 23.5 | 0 | 400001 | 1062938 | 2.79e+03 / Undefined / Undefined / Undefined | 544 | resource_limit |
| 2 | 12 | 38.1 / 83.3 | 36.5 | 0 | 400001 | 1061043 | 3.22e+03 / Undefined / Undefined / Undefined | 544 | resource_limit |
| 5 | 12 | 96.4 / 218 | 93.5 | 0.6 | 158659 | 420612 | 1.3e+03 / 3.44e+03 / 328 / 0.227 | 544 | ok |
| 10 | 12 | 214 / 535 | 204 | 3.35 | 54015 | 146466 | 448 / 1.05e+03 / 80.5 / 0.0966 | 249 | ok |

Padding comparisons hold the path fixed. Completed search indexes share the same 600 s single-origin development request. The study also attempted shared eight-origin 300 s expansions, with the 1 s graph capped at both issues and the 2 s graph completed. Median and maximum signed-sample quantization bounds were 6.25 Wh and 20 Wh over active forecasts. These are fixed-path accumulation bounds.
