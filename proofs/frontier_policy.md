# Certificate-directed frontier selection — STEP 14R-C3

## Proposition P1 (completeness under starvation prevention)

Let `F` be the nonempty frontier. A certificate-directed score may prioritize
states related to unresolved ranks. Maintain a starve counter for every frontier
state, incremented each selection round in which it is not chosen. If any
frontier state's counter reaches `|F|`, select the starved state with least
`(layer, state_id)` next and reset its counter.

**Claim.** Every frontier state is expanded after finitely many selections
(while the frontier remains nonempty and no resource cap stops refinement).
Hence the policy cannot indefinitely ignore a state required for eventual
full expansion. Combined with Prop. R1 (unrestricted refinement terminates on
finite `G*`), certification that depends only on eventual full materialization
remains complete. Heuristic priority affects only efficiency.

## Non-claims

- No claim that certificate-directed order reduces complete-query state counts.
- Tie-breaking is deterministic but arbitrary among equal scores.
