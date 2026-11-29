# P4 preflight

The researcher conditionally authorized P4 after independent acceptance of P3-R1 at `32e59ef`. The approved physical setup, candidate routes, named SUMO binary, historical inputs and forecast definitions remain frozen. The approval record binds the supplied review by SHA-256. The P4 implementation preserves the pilot code and artifacts and derives its route, draw, environment, origin and coverage denominators from the locked manifest. Degrees of freedom and bootstrap replicate size come from the draw registry and observed coverage. A missing draw is retained in the planned registry and blocks the full-cohort interval.

The preflight reads the accepted pilot predictions, physical summaries and decision records directly from the reviewed Git commit. The generalized estimator must reproduce all primary route selections, case coverage and draw-level results before the lock can be written. The separate verifier uses per-site loss order statistics for the oracle and independently selects routes, adjudicates deadlines and recomputes selected-loss and regret contrasts, t intervals and draw-bootstrap multiplicities. Inputs for the preflight are developmental only. No new simulated traffic or evaluation predictions are required for this comparison.

| Committed pilot check | Expected result |
|---|---:|
| Complete oracle and known-selected cases | 15/15 each |
| Exact primary draw contrasts | +19.4, −10.1 and −5.8 s |
| Equal-weight mean and 95% t interval | +1.17 s, [−38.42, +40.75] s |
| Primary policy decisions | 150 |
| Multiple minimax-optimal pairs | 92/150 |
| Hash-selected pair with a higher minimum | 63/150 |

The committed-data replay reproduced each value exactly except for display rounding. Origin 1499539057 supplied 96.4% of the net recurring C-A versus H-A benefit and 79.6% in disruption. The all-origin means were 40.47 s and 41.13 s. The diagnostic exclusion gave 1.83 s and 10.50 s. C-A versus H-T gave 1.47 s and 8.40 s. The registered lexicographic rule changed 63 route pairs and no site pairs in the pilot. These observations motivate the secondary checks and leave the original primary panel intact.

### Developmental route-level trace

The accepted pilot rows for origin 1499539057 identify the ranking error. H-A paired Marina route q22 with Afriquia route q19 in all six draw-arm cases. C-A, H-T and F0 paired q22 with Massira route q23 in all six cases, which matched the restricted oracle. H-A predicted q19 at 679.5 s and q23 at 749.9 s. H-T predicted 729.0 s and 510.0 s. Experienced in-motion values averaged 869.0 and 674.0 s in R and 841.3 and 677.7 s in U, respectively. Thus H-A inverted the relative cost while H-T and C-A ranked the alternatives in the experienced order. H-A used 2.91 km of free-flow fallback on q19 and 4.04 km on q23. H-T fallback was 1.59 and 2.27 km. H-A applied one speed floor per q23 evaluation. Planned connector allowances were 134.5 s for q19 and 95.3 s for q23, while their actual mean dwells were 201.3 and 134.7 s in R and 182.7 and 135.0 s in U. The joint support, primitive and junction differences inform the registered evaluation diagnostic. These pilot observations do not establish a single causal driver. [Committed prediction records](../../results/stage5_1/p3_r1/factorial_predictions.json) · [Committed physical outcomes](../../results/stage5_1/p3_r1/execution_outcomes.json)

The 9 focused regressions exercise 3-, 16- and 20-draw manifests, missing draws, invalid and censored routes, duplicate IDs, incorrect joins, unknown oracle bounds, shared losses, exact deadline behavior, cancellation, choice tie-breaking and one-site feasibility. The full suite returned 113 passed and one opt-in historical integration test skipped. Focused lint also passed. These tests support the implementation checks. The actual scientific analysis still depends on the planned physical runs and their recorded validation.

The preflight observed 102.38 GB free. The 20-draw p90-based projection was 56.80 GB raw and 6.41 hours at four workers. The physical provision requires 90 GB available for 20 draws or 75 GB for the 16-draw contingency. The reserve combines simulation raw output, archive, packaging and free disk. At launch recheck capacity against the exact locked requirement. A frozen budget or integrity stop retains the completed and failed records for review without replacing cases. [Resource and pilot reanalysis evidence](../../results/stage5_1/p4/preflight.json) · [Unit-check record](../../results/stage5_1/p4/preflight_tests.json) · [Approval](../../results/stage5_1/p4/approval.json)
