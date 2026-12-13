# Incremental bound maintenance — STEP 14R-C1

## Setting

Let `H` be a materialized subgraph of fine `G*` with expanded set `E` and
frontier `F`. Lower rows use exact inverses on expanded states and optimistic
virtual terminals on frontier states (baseline or admissible `site_time`).
Upper rows use only real expanded terminals and arcs.

## Proposition I1 (incremental update soundness)

Fix a legal expansion of frontier state `v∈F` that adds all fine successors of
`v` into `H` and moves `v` into `E`.

Maintain predecessor sets among expanded states: if expanded `u` has a real
successor to `w`, then `u∈pred(w)`.

**Update rule (14R-C ancestor closure).** After expanding `v`:

1. Initialize virtual lower rows for newly reached frontier children of `v`.
2. Let `A` be `{v}` union all expanded ancestors of `v` under `pred`.
3. Recompute rows for every state in `A` in decreasing layer order.

The 14R-C implementation collected `A` and recomputed **all** of it even when
intermediate signatures were unchanged. That fact is retained as the
`signature_stopping=False` ablation.

**Update rule I1' (14R-D1 signature stopping).** After expanding `v`:

1. Same child initialization.
2. Insert `v` into a decreasing-layer worklist.
3. Recompute the popped state. If **both** lower and upper signatures are
   unchanged, **do not** schedule its predecessors. If a signature changes,
   schedule each predecessor.

**Claim.** I1 and I1' produce the same rows as a fresh complete recomputation.

Unchanged signatures imply unchanged successor labels for every parent, so
parents' rows cannot change. The finite DAG is processed later-layer first,
so a child's final row is visible before its parents are recomputed. □

**Claim.** The resulting lower/upper rows equal those of a fresh complete
recomputation on the same `H`.

**Proof sketch.** Fine `G*` is a DAG under the layer order. Labels of a state
depend only on its successors' labels (and local terminals). After expanding
`v`, the only rows that can change are `v` itself and states that pull labels
through paths containing `v` — exactly the ancestors under `pred` among
expanded states, plus new frontier children of `v` (initialized once).
Processing decreasing layer ensures every successor row is final before its
predecessors are recomputed. States outside `A` have successor labels unchanged
relative to the pre-update assignment on the new `H`, hence their rows are
unchanged. □

## Testing obligation

After every expansion on adversarial and random instances, compare incremental
rows to `compute_lower_rows` / `compute_upper_rows`. On mismatch, rebuild full
and count a failure (soundness first).

## Non-claims

- Incremental maintenance does not by itself reduce fine-grid generation.
- Top-k compression of rows is a separate, opt-in concern (14R-C2).
