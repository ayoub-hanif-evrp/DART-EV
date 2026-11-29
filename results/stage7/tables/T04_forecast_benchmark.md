# Held-out forecast benchmark

Seconds for in-motion route time and Wh for peak energy. Route-level summaries describe forecast quality over correlated paths. E-D-ext excludes internal connectors and is a separate sensitivity. Observed support is the route length share with observations or a supported historical fallback. Ranking uses menus with at least two valid arrival clocks.

| Arm | Measurement | Method | Valid routes | Draws | MAE | Bias | P90 AE | Critical-SOC MAE (pp) | Mean observed length share | Mean fastest-prediction rank loss (s) | Classified ranking menus |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R | energy | E-D | 477 | 20 | 398.41 | -397.148 | 681.371 | 1.487 | NA | NA | NA |
| R | energy | E-D-ext | 477 | 20 | 587.902 | -587.902 | 929.229 | 2.194 | NA | NA | NA |
| R | energy | E-HT | 477 | 20 | 152.976 | 22.339 | 315.909 | 0.571 | NA | NA | NA |
| R | energy | E-duration | 477 | 20 | 155.607 | -0.287 | 321.655 | 0.581 | NA | NA | NA |
| R | energy | E-entry | 477 | 20 | 152.718 | 22.32 | 312.04 | 0.57 | NA | NA | NA |
| R | energy | E-fixed | 477 | 20 | 152.805 | 22.547 | 311.449 | 0.57 | NA | NA | NA |
| R | time | CA | 477 | 20 | 115.643 | -94.057 | 214.796 | NA | 0.537 | 12.033 | 120 |
| R | time | CT | 477 | 20 | 129.08 | -122.825 | 250.687 | NA | 0.562 | 11.392 | 120 |
| R | time | F0 | 477 | 20 | 256.125 | -256.125 | 396.62 | NA | 0 | 40.8 | 120 |
| R | time | H+C-entry | 477 | 20 | 93.293 | -82.764 | 194.289 | NA | 0.708 | 0.783 | 120 |
| R | time | H+C-fixed | 477 | 20 | 94.654 | -84.72 | 193.673 | NA | 0.709 | 0.783 | 120 |
| R | time | H-TD | 477 | 20 | 92.747 | -81.706 | 190.511 | NA | 0.708 | 0.783 | 120 |
| R | time | HA | 477 | 20 | 88.582 | -65.445 | 186.631 | NA | 0.589 | 0.783 | 120 |
| R | time | HT | 477 | 20 | 111.204 | -101.381 | 220.785 | NA | 0.612 | 0.783 | 120 |
| U2 | energy | E-D | 477 | 20 | 397.907 | -396.641 | 680.983 | 1.485 | NA | NA | NA |
| U2 | energy | E-D-ext | 477 | 20 | 587.399 | -587.399 | 920.326 | 2.192 | NA | NA | NA |
| U2 | energy | E-HT | 477 | 20 | 151.499 | 22.938 | 315.353 | 0.565 | NA | NA | NA |
| U2 | energy | E-duration | 477 | 20 | 153.584 | 0.194 | 322.667 | 0.573 | NA | NA | NA |
| U2 | energy | E-entry | 477 | 20 | 151.269 | 22.852 | 313.127 | 0.564 | NA | NA | NA |
| U2 | energy | E-fixed | 477 | 20 | 151.331 | 23 | 313.285 | 0.565 | NA | NA | NA |
| U2 | time | CA | 477 | 20 | 102.525 | -81.145 | 193.822 | NA | 0.532 | 12.508 | 120 |
| U2 | time | CT | 477 | 20 | 118.178 | -108.975 | 220.337 | NA | 0.563 | 13.583 | 120 |
| U2 | time | F0 | 477 | 20 | 245.156 | -245.156 | 381.479 | NA | 0 | 28.783 | 120 |
| U2 | time | H+C-entry | 477 | 20 | 81.351 | -70.946 | 171.607 | NA | 0.708 | 0 | 120 |
| U2 | time | H+C-fixed | 477 | 20 | 82.742 | -71.433 | 170.645 | NA | 0.71 | 0 | 120 |
| U2 | time | H-TD | 477 | 20 | 80.97 | -70.735 | 170.902 | NA | 0.708 | 0 | 120 |
| U2 | time | HA | 477 | 20 | 76.36 | -55.217 | 164.055 | NA | 0.589 | 0 | 120 |
| U2 | time | HT | 477 | 20 | 99.53 | -90.429 | 195.606 | NA | 0.613 | 0 | 120 |
