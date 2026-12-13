# Scalable certificate verification — STEP 14R-D / 14R-D1

**Companion to** `proofs/certificate_checker.md` and `src/dart_ev/certified/status_table.py`

## Separation of concerns

| Activity | When | Uses `full_direct`? |
|---|---|---|
| Certificate verification (service) | Every issued certificate | No (evidence mode) |
| Research / development oracle | Tractable corpora, pilots | Yes (oracle mode) |
| Path-enumeration / forward oracles | Tiny graphs | Separate modules |

## Prop. V1 — Exactness from L=U on a covered H

**Assumptions.** Bound policies are admissible (F1 / site_time / spatial as documented); H claims are successor- and terminal-complete; ranked L/U are computed by the independent rebuild used by the checker; finite exact ranks have distinct-site witnesses (multiplicity preserved).

**Claim.** If L_j = U_j finite for each required rank j, then the certified threshold equals the true distinct-site rank threshold R*_j **of the reference model restricted to the certified claim**. For global EXACT on G*, H must have no unresolved optimistic frontier contribution that could lower some other site below τ_j; equivalently every required rank is exact on the rebuilt rows, which already include admissible frontier lowers.

**INSUFFICIENT_SITES.** Requires the kth rebuilt rank to be certified missing (L_k = U_k = ∞) **and** an exact finite prefix with distinct-site witnesses. Missing finite uppers while L_k is finite do **not** prove unreachability (undiscovered destinations may remain on the frontier).

## Prop. V2 — Known-charge from rank endpoints

U_j ≤ b with j distinct feasible witnesses at battery b ⇒ CERTIFIED_FEASIBLE; b < L_j or missing rank (∞) ⇒ CERTIFIED_INSUFFICIENT. Claimed battery/j must bind the request.

## Prop. V3 — Feasible vs exact-minimal witnesses

A `feasible_upper` witness is validated by signed-sample replay of its arc sequence at the claimed threshold. It is **not** required to be a globally minimal path in G*. Path-level exact minimality (`exact_minimal`): the same sequence is infeasible at τ−1 when τ > reserve. Global `reachable_forward` searches are **not** part of evidence mode.

## Complexity (normative — do not claim sublinear checking)

Let n_H be expanded materialized states, m_H their generated successor arcs, S retained destination labels per row, k the request rank, W the number of witnesses, and L_w the witness hop length.

| Component | Evidence-mode cost |
|---|---|
| Model / request identity | Θ(input fingerprint) — topology/forecast hash; not |G*| |
| Materialized generation + coverage | Θ(n_H + m_H) successor/terminal equality |
| Lower/upper DP reconstruction | Θ(n_H · (m̄ + S log S)) on H, not on G* |
| Rank sorting | Θ(S log S + k) |
| Witness replay | Θ(Σ_w L_w · samples) signed-sample |
| Remaining forward searches | **0** in evidence mode; oracle mode may add `full_direct` + optional `reachable_forward` |

**Coverage-checking complexity** is the n_H + m_H term. **Full verification complexity** is the sum of all rows above. Neither is sublinear in |H|. Neither is claimed sublinear in |G*|. Oracle `full_direct` is Θ(|G*| · energy DP) and is **not** part of the service verifier.

## Non-claims

- Sublinear checking (not claimed).
- Detection of all shared TCB defects without oracle corpora.
- That evidence mode is cheaper on every instance (measure separately).
