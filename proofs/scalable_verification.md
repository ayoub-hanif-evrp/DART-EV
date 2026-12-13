# Scalable certificate verification — STEP 14R-D

**Companion to** `proofs/certificate_checker.md`

## Separation of concerns

| Activity | When | Uses `full_direct`? |
|---|---|---|
| Certificate verification (service) | Every issued certificate | No (evidence mode) |
| Research / development oracle | Tractable corpora, pilots | Yes (oracle mode) |
| Path-enumeration / forward oracles | Tiny graphs | Separate modules |

## Prop. V1 — Exactness from L=U on a covered H

**Assumptions.** Bound policies are admissible (F1 / site_time / spatial as documented); H claims are successor- and terminal-complete; ranked L/U are computed by the independent rebuild used by the checker.

**Claim.** If L_j = U_j for each required rank j, then the certified threshold equals the true distinct-site rank threshold R*_j on the reference model.

**Argument.** Admissible optimistic lowers and feasible uppers satisfy L_j ≤ R*_j ≤ U_j. Equality of the endpoints forces equality with R*_j. Witnesses for finite U_j independently establish attainability.

## Prop. V2 — Known-charge from rank endpoints

U_j ≤ b ⇒ CERTIFIED_FEASIBLE is sound; b < L_j or missing rank (∞) ⇒ CERTIFIED_INSUFFICIENT is sound. Claimed battery/j must bind the request.

## Non-claims

- Sublinear checking (coverage remains Θ(|H| + witness work)).
- Detection of all shared TCB defects without oracle corpora.
- That evidence mode is cheaper on every instance (measure separately).
