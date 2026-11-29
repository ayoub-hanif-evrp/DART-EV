# Design And Gate


The unit is the independent demand/behavior draw. All earlier cohorts reuse frozen Stage 7 records. See development_precision.csv for both permitted allocations and measured runtime projections.

| Stage | Draws | Arms | Predicted routes/arm | Probe records | Gate | No-probe controls | Valid | Censored | Invalid | Missing | Run coverage (%) | Complete menu coverage (%) | First to last probe (s) | Median probe runtime (s) | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Training | 12 | R/U1 | 16 | 384 | — | — | — | — | — | — | — | — | — | — | — |
| Validation | 8 | R/U1 | 16 | 256 | GO | — | — | — | — | — | — | — | — | — | — |
| Stage 7 exposed retrospective | 20 | R/U2 | 24 | 960 | — | — | — | — | — | — | — | — | — | — | — |
| Stage 8 fresh | 12 | U2 | 24 | 288 | — | 24 | 284 | 3 | 1 | 0 | 99.653 | 98.611 | 1510.445 | 29.614 | SUPPORTED_SELECTIVE_POLICY |
| adequate_u1_precision_at_cap | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
| archetype_and_arm_guard | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
| changed_decisions | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
| directional_consistency | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
| joint_development_targets | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
| useful_vs_validation_tuned_distance | — | — | — | — | True | — | — | — | — | — | — | — | — | — | — |
