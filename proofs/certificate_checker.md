# Independent certificate checker — STEP 08 / 14R-D

**Format:** `dart-ev-cert-v1`  
**Code:** `src/dart_ev/certified/certificate_format.py`, `certificate_checker.py`

---

## Verification modes (14R-D)

| Mode | API | `full_direct`? | Role |
|---|---|---|---|
| **evidence** (default) | `check_certificate(..., verification="evidence")` | **No** | Certificate verification from sufficient local evidence |
| **oracle** | `oracle_crosscheck_certificate` / `verification="oracle"` | **Yes** | Development / research sandwich on tractable graphs |

Evidence verification establishes accept/reject from:

1. Live model and request identity (digests, revision, units, step).
2. Materialization rebuild with complete successor/terminal coverage.
3. Optimistic frontier site-set admissibility under the bound policy.
4. Independent L/U rebuild on H; claimed ranks must match.
5. Distinct-site witness replay; per-threshold forward feasibility/minimality.
6. Status semantics derived from independent L/U (EXACT ⇒ L=U; KC via U≤b / b<L; ∞ ranks).

Oracle mode adds the exhaustive `full_direct` rank sandwich and status cross-check. It is **not** required for certificate acceptance in production service accounting.

---

## Trusted computing base (TCB)

| Component | Role | Independence note |
|---|---|---|
| Input `Graph` / forecast expansion | Fine reference `G*` | Trusted input; errors here are model errors |
| `Inverse` / sample semantics | Energy algebra | Shared with solver; cross-checked via oracle mode / `forward_oracle` on tiny graphs |
| `replay_arcs` | Witness forward simulation | Shared helper; sample-level, not Index |
| Bound lemmas (F1, E1–E2) | Soundness of L/U on H | Proof drafts; evidence mode trusts these lemmas |
| `reachable_forward` | Per-threshold witness checks | Not `full_direct`; still graph search |
| `full_direct` | Exhaustive reference | **Oracle mode only** |
| This checker | Accept/reject certificates | Must not trust solver status flags alone |

**Not independent / not used as sole evidence:** solver self-hashes without live recompute; Index rows; solver `status` without evidence rebuild.

---

## Soundness sketch (evidence mode)

**Prop. V1 (exact from sandwich).** If the rebuilt materialization H is successor/terminal-complete for claimed expansions, frontier optimistic sites are admissible, and independently computed ranks satisfy L_j = U_j (finite or both ∞), then by the static certification lemmas L_j ≤ R*_j ≤ U_j implies L_j = U_j = R*_j. Therefore EXACT status is justified without executing `full_direct`.

**Prop. V2 (known-charge).** With the same hypotheses: U_j ≤ b ⇒ at least j distinct sites are feasible at battery b; b < L_j or (L_j,U_j)=(∞,∞) ⇒ fewer than j sites are feasible. Witness obligations apply whenever a finite upper is claimed under EXACT/TOLERANCE.

**Limitations.** Evidence mode does not by itself detect shared TCB bugs in the energy algebra; retain oracle mode + independent path/forward oracles on development corpora. Coverage checks remain enumerative in |H| — **not** claimed sublinear.

---

## What each mode verifies

### Evidence (default)

1. Format id and request parse / validation.
2. Live recomputation of `model_digest` / revision / step / units / `request_digest`.
3. Rebuild of materialized H; full successor and terminal coverage per expanded row.
4. Frontier site-set admissibility under `baseline` / `site_time` / `spatial`.
5. Independent L/U rebuild; claimed ranks must equal fresh ranks; flag honesty.
6. Distinct-site witness obligations (multiplicity preserved). Signed-sample replay.
   `feasible_upper`: feasibility only. `exact_minimal`: same path infeasible at τ−1.
7. Status-specific evidence checks per `status_table.py` (INSUFFICIENT_SITES requires
   certified missing kth rank; do not infer unreachability from missing uppers).

### Oracle (additional)

8. Rank sandwich L≤R*≤U and status honesty vs `full_direct` / `reachable_forward`.

---

## Limitations (normative)

- Coverage and full verification are both at least linear in |H| (see `scalable_verification.md`). **Do not claim sublinear checking.** Checking is **not sublinear**.
- Evidence mode performs **no** `reachable_forward` / `full_direct` searches.
- Implicit verification binds portable physical keys; discovery IDs are not portable.
- Evidence mode soundness rests on bound lemmas + coverage; shared energy TCB bugs require oracle / path-oracle corpora.
- Overhead must be measured separately (`CheckReport.checker_ms`, `oracle_ms`) and included in certified end-to-end comparisons.
- No sublinear checking claim is made in STEP 14R-D.

---

## Mutation / adversarial policy

Any corrupted witness, rank, digest, revision, terminal, distinctness, false EXACT, or false known-charge claim must be **rejected**. False rejection of honest certificates is a quality defect; **false acceptance blocks further certified performance claims**.
