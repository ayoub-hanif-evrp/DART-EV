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

**Update rule.** After expanding `v`:

1. Initialize virtual lower rows for newly reached frontier children of `v`.
2. Let `A` be `{v}` union all expanded ancestors of `v` under `pred` (states that
   can reach `v` via reverse expanded arcs).
3. Recompute exact (or virtual) rows for states in `A` in **decreasing layer
   order**.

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
