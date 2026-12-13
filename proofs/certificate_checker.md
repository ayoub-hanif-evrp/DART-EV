# Independent certificate checker — STEP 08

**Format:** `dart-ev-cert-v1`  
**Code:** `src/dart_ev/certified/certificate_format.py`, `certificate_checker.py`

---

## Trusted computing base (TCB)

| Component | Role | Independence note |
|---|---|---|
| Input `Graph` / forecast expansion | Fine reference `G*` | Trusted input; errors here are model errors |
| `Inverse` / sample semantics | Energy algebra | Shared with solver; cross-checked via `full_direct` / `forward_oracle` |
| `replay_arcs` | Witness forward simulation | Shared helper; sample-level, not Index |
| `full_direct`, `reachable_forward` | Independent reference | Used by checker for claim validation |
| Bound lemmas (F1, E1–E2) | Soundness of L/U | Proof drafts; checker tests empirically |
| This checker | Accept/reject certificates | Must not trust solver status flags alone |

**Not independent / not used as sole evidence:** solver `request_digest`/`model_digest` compared only to each other; Index rows; solver `status` without oracle re-validation.

---

## What the checker verifies

1. Format id and request parse.
2. Live recomputation of `model_digest` / revision / step / units.
3. Rebuild of materialized `H` from claimed expanded state IDs; full successor and terminal coverage per expanded row.
4. Frontier site-set admissibility under `baseline` / `site_time`.
5. Independent witness replay + forward minimality (`τ` feasible, `τ−1` not when `τ>r`).
6. Rank sandwich `L≤R*≤U` and exact/tolerance flag honesty vs `full_direct`.
7. Status-specific oracle checks (`EXACT`, `INSUFFICIENT_SITES`, known-charge, unreachable).

---

## Limitations (normative)

- Frontier / expanded coverage checks enumerate claimed states and live successors — **not** sublinear; large instances are not “independently certified” by a self-hash alone.
- Fresh bound rebuild may differ from nested solver envelopes; sandwich vs `R*` is the soundness gate (warnings may note numeric drift).
- Checker shares energy algebra with the solver; tiny-instance oracles catch shared-model bugs.
- Overhead must be measured separately (`CheckReport.checker_ms`) and included in certified end-to-end comparisons.

---

## Mutation / adversarial policy

Any corrupted witness, rank, digest, revision, terminal, distinctness, false EXACT, or false known-charge claim must be **rejected**. False rejection of honest certificates is a quality defect; **false acceptance blocks further certified performance claims**.
