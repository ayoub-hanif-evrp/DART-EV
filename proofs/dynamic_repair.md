# Certificate-preserving dynamic maintenance — STEP 10

**Document id:** `dart-ev-cert-dynamic-v1`  
**Scope under G2 `ITERATE`:** correctness and stale-certificate rejection. **No** certified-lazy speedup claims.

---

## Assumptions

| Id | Assumption |
|---|---|
| D1 | Fixed grid / deadline / capacity / reserve / query source semantics within a session. Changing those → `UNSUPPORTED` reset. |
| D2 | Revisions are `Graph.apply(Batch)` edits (arc upsert/delete, terminal enable/disable) on a shared state-ID domain. |
| D3 | Conservative soundness beats reuse aggressiveness: if coverage of new alternatives cannot be proved, invalidate. |

---

## Revision classes (proof obligations)

| Class | Meaning | Lower bounds | Upper witnesses |
|---|---|---|---|
| No-op | `dirty=∅`, revision unchanged | Keep | Keep |
| Worsening-only | No new routes/terminals; transforms pointwise ≥ old | Old L remain valid | Must revalidate |
| Improving-only | Old paths preserved; transforms pointwise ≤ old | May be invalid | Old verified U may remain if path preserved |
| Mixed / unknown | Rewires, mixed energy, new reachability | Invalidate | Revalidate / drop |

**14R-E implementation:** classify batches *before* `Graph.apply` using analytic Inverse dominance (no battery scan). After a nonempty revision:

1. Revalidate witnesses by signed-sample replay (surviving paths are real upper bounds once re-materialized).
2. Refresh the previous expanded set plus witness/dirty states and **continue** refinement (`seed_expanded`) instead of discarding H and calling a cold `solve()`.
3. Recompute L/U on the live refreshed H so certificates still match independent evidence rebuild.
4. `reuse=False` remains the cold-solve ablation.

Never keep an outdated identity (`model_digest` / revision) across a nonempty revision. Exact ranks are kept only if the refreshed H still certifies them.

---

## Invalidation coverage

Edits may affect unmaterialized outgoing rows, create newly reachable states, enable terminals, or improve omitted paths. Therefore:

1. Version all results by `(graph.revision, model_digest, request_digest)`.
2. On nonempty dirty: clear cached certificate status; rebuild or repair `H`; recompute L/U; refine as needed.
3. A previous winning witness remaining feasible does **not** prove continued optimality.
4. Worst-case global rebuild remains correct and is the explicit fallback (`reuse=False`).

---

## Revision-stable envelopes (10C hypothesis)

An Inverse-parameter family envelope (`f_↓,h_↓,c_↑`) may lower-bound a revision only if **both**:

1. every concrete Inverse in the revision remains dominated by the envelope (Prop. E1), and  
2. temporal/terminal coverage still includes every site the envelope assumes.

**14R-E membership:** `inverse_requirement_le(envelope, variant)` on Inverse breakpoints (O(1) per variant), not `range(r, C)`. Fail-closed if any variant is not dominated; then refresh the stored family. **Not** a performance claim.

---

## Dependency / cost accounting

Track: discovery of dirty sources, witness revalidation attempts, full clears, refine time, checker time. Do not claim update complexity ∝ invalidated certificate count alone.
