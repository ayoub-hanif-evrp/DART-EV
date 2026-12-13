# STEP 14R-D1 limited evaluation

**Implementation gate:** PASS (conditional 14R-D soundness repairs)

**Scientific gates G2 / G3–G4:** remain `ITERATE`

Previous STEP 14R-D receipts under `results/v2/step_14rd/` are **unchanged**.

## Audit findings

| ID | Finding | Verdict | Repair |
|---|---|---|---|
| D1.1 | INSUFFICIENT_SITES from missing finite uppers | **CONFIRMED** | Require certified missing kth rank (L=U=∞) plus exact finite prefix + distinct witnesses |
| D1.2 | `any()` threshold match drops multiplicity | **CONFIRMED** | Distinct-site assignment preserving threshold multiplicity |
| D1.3 | `reachable_forward(τ-1)` on `feasible_upper` | **CONFIRMED** | Replay-only feasibility; path-level τ-1 only for `exact_minimal` |
| D1.4 | Incomplete status/mode validation | **CONFIRMED** | `status_table.py`; unknown/incompatible/unsupported statuses rejected |
| D1.5 | Checker required explicit Graph | **CONFIRMED** | `check_certificate_model` + physical keys; expansion-order portable |
| D1.6 | Digest bump without cache invalidation | **CONFIRMED** | Frozen inputs; mutation raises; `bump_revision` clears successor + CostView caches |
| D1.7 | Ancestor-closure always recomputed | **CONFIRMED** | Documented; signature-stopping I1' implemented and tested vs full DP |
| D1.8 | Complexity understated | **CONFIRMED** | Full verification vs coverage distinguished; **no sublinear claim** |

## Non-claims

- Sublinear checking
- G2/G3/G4 PASS
- 14R-E dynamic reuse
