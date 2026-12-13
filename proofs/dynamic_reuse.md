# Genuine dynamic certificate reuse — STEP 14R-E

**Depends on:** `proofs/dynamic_repair.md`, `proofs/resource_envelopes.md` (E1)

## Proposition R1 (worsening-only lowers)

If every edited Inverse satisfies `F_old(q) ≤ F_new(q)` on `[r,C]`, deleted arcs/terminals only remove options, and no new arc/terminal is added, then `R*_new ≥ R*_old` in the extended order. Any admissible lower bound on the pre-revision model remains admissible after the revision.

## Proposition R2 (revalidated witnesses as uppers)

A witness whose signed-sample replay still succeeds on the live graph, ending at an eligible terminal for its site, is a feasible upper bound after the revision. It is **used** by re-materializing its states into H, not as an unchecked cached number.

## Proposition R3 (analytic Inverse dominance)

`F(q)=max(f, q+h)` for `q≤c`, else `∞`. Comparing `F_a ≤ F_b` on `[r,C]` reduces to evaluations at `{r, C}` and the breakpoints `{f-h, c}` of each map. This is equivalent to scanning every integer battery and is what `inverse_requirement_le` implements.

## Implementation obligations

- Classify **before** `Graph.apply`.
- Refresh previous expanded IDs + dirty/witness states; continue refinement (`seed_expanded`).
- Independent evidence verification after revision.
- `reuse=False` cold solve remains the ablation.
- Mixed/improving revisions must not keep stale exact ranks.

## Non-claims

- Lifecycle speedup vs selective-demand / static cert (G3/G4 remain ITERATE).
- Completeness of classification for arbitrary rewires (those are mixed).
