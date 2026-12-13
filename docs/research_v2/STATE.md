# DART-EV-Cert research state

| Field | Value |
|---|---|
| Immutable checkpoint | `b12b92c` (`research/dart-ev-cert-v2`) |
| Active iteration branch | `research/dart-ev-cert-14r` |
| Last completed substep | **14R-B** — Implicit fine-grid reference model |
| Last completed status | `PASS` |
| confirmatory-v1 | **DEFERRED** — frozen, not executed |
| Gate G2 / G3–G4 / G5 | `ITERATE` (historical pilots) / `NOT_STARTED` |
| Next eligible | **14R-C** — incremental bound propagation (**not authorized**) |
| Archive authority | `8ab156a` — verify PASS |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–14A | `PASS` (checkpoint `b12b92c`) | Preserved on v2 branch |
| 14R-A | `PASS` | Identity v2, checker hardening, timing contract |
| **14R-B** | `PASS` | `ImplicitFineGridModel` ≡ explicit CostView expand; avoidance instrumented |
| 14R-C–H | `NOT_STARTED` | Sequential auth per plan |
| 15–16 | `NOT_STARTED` | After methodology gates |

## Blockers / disclosures

- Pilot timing summaries `REQUIRES_RERUN` under equal-service contract.
- G2/G3/G4 narrative unchanged on deposited pilot JSON (negative results preserved).
- No confirmatory launch.
- `GraphReferenceModel` retained as explicit-graph adapter; implicit path uses `solve_model`.
