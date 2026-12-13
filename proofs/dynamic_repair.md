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

**v1 implementation default:** treat every nonempty `dirty` set as **mixed/unknown** unless a no-op. Optionally attempt witness salvage via independent replay. Never keep an outdated `EXACT` / known-charge status across a nonempty revision without re-certification.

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

**v1 membership:** if any edited arc’s new Inverse is outside the recorded family, or terminal coverage changes, membership fails → invalidate lowers. Unknown membership → invalidate (never assume). This is investigated and tested; it is **not** a performance claim.

---

## Dependency / cost accounting

Track: discovery of dirty sources, witness revalidation attempts, full clears, refine time, checker time. Do not claim update complexity ∝ invalidated certificate count alone.
