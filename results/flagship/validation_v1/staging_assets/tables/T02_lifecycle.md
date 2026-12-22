| Study | Workload | Trace | Index (ms) | Rebuild/index | Demand/index | Selective/index | Snapshot/index | Fastest/index | Fastest method |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-00 | 24108.198 | 0.881 | 1.304 | 1.637 | 0.770 | 0.770 | snapshot-cache |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-01 | 25501.556 | 0.924 | 1.264 | 1.595 | 0.704 | 0.704 | snapshot-cache |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-02 | 25552.340 | 0.959 | 1.239 | 1.584 | 0.768 | 0.768 | snapshot-cache |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-03 | 25405.016 | 0.971 | 1.291 | 1.543 | 0.769 | 0.769 | snapshot-cache |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-04 | 22039.150 | 1.088 | 1.252 | 1.689 | 0.781 | 0.781 | snapshot-cache |
| historical | mixed local/broad | flagship-h2-mixed_local_broad-05 | 23994.817 | 0.960 | 1.271 | 1.615 | 0.766 | 0.766 | snapshot-cache |
| historical | cyclic local | flagship-h2-nonrepeating_local-00 | 600.244 | 4.271 | 18.131 | 2.707 | 18.207 | 2.707 | selective-demand |
| historical | cyclic local | flagship-h2-nonrepeating_local-01 | 494.477 | 1.096 | 22.631 | 1.573 | 21.763 | 1.096 | index-rebuild |
| historical | cyclic local | flagship-h2-nonrepeating_local-02 | 525.221 | 1.101 | 20.869 | 1.377 | 20.512 | 1.101 | index-rebuild |
| historical | cyclic local | flagship-h2-nonrepeating_local-03 | 582.528 | 3.920 | 19.338 | 2.543 | 19.038 | 2.543 | selective-demand |
| historical | cyclic local | flagship-h2-nonrepeating_local-04 | 561.795 | 0.937 | 19.609 | 1.306 | 19.530 | 0.937 | index-rebuild |
| historical | cyclic local | flagship-h2-nonrepeating_local-05 | 606.200 | 3.485 | 16.154 | 2.089 | 17.059 | 2.089 | selective-demand |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-00 | 261.515 | 0.985 | 10.408 | 1.350 | 1.114 | 0.985 | index-rebuild |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-01 | 483.130 | 1.034 | 11.199 | 1.527 | 1.419 | 1.034 | index-rebuild |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-02 | 756.761 | 4.474 | 9.136 | 2.587 | 1.207 | 1.207 | snapshot-cache |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-03 | 204.305 | 1.126 | 11.698 | 1.674 | 1.246 | 1.126 | index-rebuild |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-04 | 389.957 | 1.027 | 10.907 | 1.393 | 1.360 | 1.027 | index-rebuild |
| historical | origin sensitivity | flagship-h2-origin_sensitivity-05 | 529.232 | 1.214 | 10.094 | 1.363 | 1.493 | 1.214 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-00 | 548.938 | 0.994 | 19.997 | 1.271 | 1.261 | 0.994 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-01 | 538.428 | 1.001 | 20.242 | 1.384 | 1.525 | 1.001 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-02 | 396.640 | 1.045 | 23.997 | 1.406 | 1.477 | 1.045 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-03 | 413.672 | 0.951 | 19.977 | 1.372 | 1.388 | 0.951 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-04 | 415.231 | 0.971 | 20.304 | 1.324 | 1.373 | 0.971 | index-rebuild |
| historical | repeating local | flagship-h2-repeating_local-05 | 454.214 | 1.027 | 20.803 | 1.480 | 1.500 | 1.027 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-00 | 481.765 | 1.002 | 5.167 | 1.453 | 1.618 | 1.002 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-01 | 475.953 | 1.056 | 5.270 | 1.494 | 1.566 | 1.056 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-02 | 503.865 | 0.981 | 5.031 | 1.340 | 1.553 | 0.981 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-03 | 527.921 | 0.935 | 4.705 | 1.273 | 1.409 | 0.935 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-04 | 493.563 | 1.014 | 5.134 | 1.398 | 1.620 | 1.014 | index-rebuild |
| historical | short reopen/noop | flagship-h2-short_reopen_noop-05 | 458.785 | 1.087 | 5.065 | 1.556 | 1.574 | 1.087 | index-rebuild |
| prospective | mixed_local_broad | val1-mixed-00 | 28845.633 | 1.082 | 1.252 | 1.560 | 0.902 | 0.902 | snapshot-cache |
| prospective | mixed_local_broad | val1-mixed-01 | 26576.220 | 1.062 | 1.233 | 1.638 | 0.856 | 0.856 | snapshot-cache |
| prospective | mixed_local_broad | val1-mixed-02 | 20947.480 | 1.040 | 1.190 | 1.588 | 0.885 | 0.885 | snapshot-cache |
| prospective | mixed_local_broad | val1-mixed-03 | 13162.410 | 1.050 | 1.131 | 1.609 | 0.911 | 0.911 | snapshot-cache |
| prospective | noop | val1-noop-smoke | 547.142 | 1.004 | 1.292 | 1.512 | 1.226 | 1.004 | index-rebuild |
| prospective | unique_local | val1-primary-00 | 661.058 | 1.008 | 1.108 | 1.450 | 18.542 | 1.008 | index-rebuild |
| prospective | unique_local | val1-primary-01 | 599.490 | 1.003 | 1.252 | 1.368 | 16.966 | 1.003 | index-rebuild |
| prospective | unique_local | val1-primary-02 | 627.890 | 6.314 | 11.960 | 3.201 | 11.446 | 3.201 | selective-demand |
| prospective | unique_local | val1-primary-03 | 337.717 | 3.570 | 6.318 | 2.637 | 12.075 | 2.637 | selective-demand |
| prospective | unique_local | val1-primary-04 | 170.425 | 1.212 | 1.430 | 1.636 | 3.147 | 1.212 | index-rebuild |
| prospective | unique_local | val1-primary-05 | 329.288 | 1.154 | 1.293 | 1.483 | 13.536 | 1.154 | index-rebuild |
| prospective | unique_local | val1-primary-06 | 469.193 | 7.973 | 15.633 | 6.534 | 15.841 | 6.534 | selective-demand |
| prospective | unique_local | val1-primary-07 | 521.241 | 7.953 | 16.035 | 4.901 | 16.363 | 4.901 | selective-demand |
| prospective | unique_local | val1-primary-08 | 486.136 | 1.254 | 1.224 | 1.385 | 21.804 | 1.224 | demand-maintained |
| prospective | unique_local | val1-primary-09 | 566.347 | 1.097 | 1.460 | 1.484 | 18.084 | 1.097 | index-rebuild |
| prospective | unique_local | val1-primary-10 | 591.353 | 6.308 | 13.220 | 3.411 | 13.475 | 3.411 | selective-demand |
| prospective | unique_local | val1-primary-11 | 377.450 | 3.265 | 5.838 | 2.327 | 10.225 | 2.327 | selective-demand |
| prospective | unique_local | val1-primary-12 | 134.591 | 1.230 | 1.489 | 1.340 | 3.089 | 1.230 | index-rebuild |
| prospective | unique_local | val1-primary-13 | 337.773 | 0.972 | 1.067 | 1.360 | 12.668 | 0.972 | index-rebuild |
| prospective | unique_local | val1-primary-14 | 448.554 | 8.214 | 15.887 | 6.670 | 15.611 | 6.670 | selective-demand |
| prospective | unique_local | val1-primary-15 | 642.170 | 6.337 | 14.235 | 3.931 | 14.404 | 3.931 | selective-demand |
| prospective | repeated_input | val1-repeat-00 | 671.150 | 1.103 | 1.233 | 1.433 | 1.378 | 1.103 | index-rebuild |
| prospective | repeated_input | val1-repeat-01 | 691.022 | 0.970 | 1.406 | 1.389 | 1.313 | 0.970 | index-rebuild |
| prospective | repeated_input | val1-repeat-02 | 547.056 | 6.567 | 13.583 | 3.532 | 1.110 | 1.110 | snapshot-cache |
| prospective | repeated_input | val1-repeat-03 | 343.354 | 1.068 | 1.078 | 1.147 | 1.228 | 1.068 | index-rebuild |
| prospective | inventory_10 | val1-sites10-00 | 822.518 | 1.246 | — | — | — | 1.246 | index-rebuild |
| prospective | inventory_10 | val1-sites10-01 | 1153.592 | 1.053 | — | — | — | 1.053 | index-rebuild |
| prospective | inventory_10 | val1-sites10-02 | 1651.560 | 9.739 | — | — | — | 9.739 | index-rebuild |
| prospective | inventory_10 | val1-sites10-03 | 1260.062 | 1.142 | — | — | — | 1.142 | index-rebuild |
