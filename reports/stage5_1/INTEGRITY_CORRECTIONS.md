# P0 integrity checkpoint

| Work completed | Verification | Result |
|---|---|---|
| Seed and telemetry audit | Unique keys within each archived seed and exact across-seed joins | Primary 486/486 and spatial 216/216 route matches had identical measurements. All 2,064 rows across primary, calibration and spatial were completed with blank teleport status. |
| Interference audit | Nine exact probe IDs across 12 committed tripinfo XML files, with raw SHA-256 and published values retained | Corrected median absolute difference 2 s, p90 52 s, maximum 120 s. Two differences exceeded 30 s. The archived median was 524 s. |
| Reserve and endpoint audit | Recomputed 972 legacy site rows, then included full origin-edge energy using the pinned network | Corrected legacy medians were 7.124% minimum and 7.325% time-optimal. Including the origin, medians were 7.239% and 7.461%, with maxima 8.667% and 9.282%. All 972 site rows were nonbinding at 30% under the surrogate. |
| Statistical audit | Distinct cluster labels for each bootstrap draw, exact BR case keys | Archived F1 95% percentile interval 241.8–467.6 s. Corrected descriptive interval 233.3–554.8 s over the same provisional labels. BR denominator 36, with 36 paired records. |
| Regressions | Full configured pytest suite, new tests plus earlier tests | 93 passed, 1 opt-in long SUMO test skipped. Windows pytest temporary folders used inherited ACLs in the test launcher. |

The 30% battery state is the departure condition and leaves a 6.7 kWh budget above the 5% reserve. Archived paths and the corrected legacy threshold arithmetic use a distance surrogate. The original Stage 5 output files retain their historical diagnostic status. The seed and telemetry findings invalidate their claimed matched replications. Their results and original verdict were preserved at the baseline commit.

The new run path binds identity to the network, demand, state, executable, simulator version, physical route, profile, experiment/configuration, intervention, both seeds and time. A manifest and its hashed outputs must agree before an execution can produce a valid record. Exact route and role keys distinguish a simulation from its reuse among policies. The retained shared legacy CLI helpers are historical tools. Their archived configurations and aggregate XML are insufficient to replace step-level evidence.

This checkpoint supports moving to the authorized P1 integration diagnostics. The actual quality of restored state, seeded trajectories, measured travel times, endpoint checks and censoring classification requires the P1 tests.
