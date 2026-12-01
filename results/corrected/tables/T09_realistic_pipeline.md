# Geographic pipeline and four-solver timing

| Case / scope | Method | Repeats | Initial graph / build (ms) | Forecast (ms) | Diff (ms) | Mutation (ms) | Solver (ms) | Query / serialize (ms) | Total update pipeline (ms) | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| normal-early / broad | DART-EV | 5 | 778 / 148 | 716 | 47.2 | 524 | 252 | 0.107 / 0.0258 | 1.55e+03 | 421 |
| normal-early / broad | FULL-K | 5 | 765 / 144 | 716 | 45.4 | 515 | 175 | 0.107 / 0.0259 | 1.46e+03 | 420 |
| normal-early / broad | FULL-S | 5 | 780 / 140 | 716 | 44.7 | 518 | 195 | 0.0861 / 0.0204 | 1.47e+03 | 421 |
| normal-early / broad | REPAIR-S | 5 | 769 / 143 | 716 | 45.4 | 522 | 269 | 0.0893 / 0.0211 | 1.56e+03 | 420 |
| normal-early / localized | DART-EV | 5 | 742 / 147 | 396 | 36.6 | 160 | 29.8 | 0.103 / 0.0267 | 623 | 351 |
| normal-early / localized | FULL-K | 5 | 761 / 143 | 396 | 38.3 | 164 | 132 | 0.0901 / 0.0207 | 734 | 351 |
| normal-early / localized | FULL-S | 5 | 768 / 149 | 396 | 37.7 | 152 | 99.2 | 0.0926 / 0.0215 | 689 | 351 |
| normal-early / localized | REPAIR-S | 5 | 740 / 140 | 396 | 37.7 | 152 | 30.5 | 0.0981 / 0.0219 | 617 | 351 |
| normal-fine / broad | DART-EV | 5 | 686 / 128 | 481 | 42.3 | 482 | 288 | 0.105 / 0.0266 | 1.3e+03 | 358 |
| normal-fine / broad | FULL-K | 5 | 697 / 129 | 481 | 40.9 | 494 | 209 | 0.127 / 0.0324 | 1.23e+03 | 358 |
| normal-fine / broad | FULL-S | 5 | 705 / 126 | 481 | 41.5 | 490 | 209 | 0.113 / 0.0266 | 1.22e+03 | 358 |
| normal-fine / broad | REPAIR-S | 5 | 641 / 112 | 481 | 37.6 | 485 | 274 | 0.0923 / 0.0206 | 1.28e+03 | 357 |
| normal-fine / localized | DART-EV | 5 | 602 / 114 | 393 | 32.4 | 3.18 | 33 | 0.106 / 0.0258 | 462 | 288 |
| normal-fine / localized | FULL-K | 5 | 613 / 124 | 393 | 33.5 | 3.27 | 91.3 | 0.111 / 0.0275 | 521 | 288 |
| normal-fine / localized | FULL-S | 5 | 595 / 111 | 393 | 32.2 | 3.67 | 83.4 | 0.0985 / 0.0217 | 512 | 284 |
| normal-fine / localized | REPAIR-S | 5 | 658 / 114 | 393 | 35.6 | 3.4 | 34.7 | 0.0938 / 0.0217 | 467 | 284 |
| rush-late / broad | DART-EV | 5 | 755 / 123 | 615 | 49.1 | 604 | 231 | 0.131 / 0.0347 | 1.5e+03 | 409 |
| rush-late / broad | FULL-K | 5 | 785 / 118 | 615 | 51 | 590 | 165 | 0.13 / 0.0286 | 1.42e+03 | 409 |
| rush-late / broad | FULL-S | 5 | 754 / 128 | 615 | 50.8 | 590 | 175 | 0.122 / 0.0264 | 1.43e+03 | 409 |
| rush-late / broad | REPAIR-S | 5 | 750 / 117 | 615 | 48.2 | 567 | 224 | 0.135 / 0.0274 | 1.45e+03 | 409 |
| rush-late / localized | DART-EV | 5 | 672 / 108 | 430 | 37 | 3.66 | 37.1 | 0.127 / 0.0241 | 508 | 319 |
| rush-late / localized | FULL-K | 5 | 681 / 121 | 430 | 37.6 | 3.64 | 91.2 | 0.129 / 0.0238 | 567 | 319 |
| rush-late / localized | FULL-S | 5 | 670 / 110 | 430 | 38.4 | 3.57 | 87.4 | 0.121 / 0.0218 | 558 | 319 |
| rush-late / localized | REPAIR-S | 5 | 689 / 125 | 430 | 38.8 | 3.57 | 36.6 | 0.122 / 0.0201 | 509 | 318 |
