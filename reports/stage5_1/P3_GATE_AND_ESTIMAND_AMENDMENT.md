# P3 authorization and pre-outcome amendment

The researcher conditionally authorized P3 following independent acceptance of P2 at `3ef5f13`. The P2 freeze remains authoritative for the route menu, three pilot draws, clocks, intervention, eligibility and analysis. This amendment records the order of execution and an independent calculation of the frozen contrast. It was prepared before any P3 outcomes.

## Disruption gate comes first

Run the three frozen pilot draws in recurring and disrupted conditions with no probe. Use the two predeclared stopped information cutoffs of 1440 and 2040 s and one continuing control per draw and condition through 3960 s. The continuing controls supply recovery evidence after 3900 s and background teleport accounting through 3900 s. Use the exact frozen lane list, restore each original posted speed at 3900 s, verify sampled limits on every step, and compare lane permissions. Check the common R/U traffic state and event streams immediately before activation. No save/load branch is used.

In each 300 s information window, match exact vehicle IDs with complete physical passages of the frozen directed corridor in both conditions. Each qualifying passage starts at the recorded exit from the connector or link immediately preceding the first corridor edge and ends at the last corridor external-edge exit. This clock includes intervening junction time. Require a witnessed interior traversal and complete finite ordered exit records through the corridor. Exclude teleport-affected passages and separately count incomplete and unverifiable records. The window applies to the exit clock in each arm, using an open left and closed right boundary. Full-passage estimates are conditional on observable completion in both arms. The same rule applies to the disjoint reference corridor. Preserve the unpaired counts.

A draw qualifies in a window when it has at least five shared physical passages, at least a 25 s median paired duration increase, and disrupted vehicle-second-weighted corridor speed at most 80% of recurring speed. Both windows require two of three qualifying draws. The continuing controls also screen for U teleport incidence above 2% of departed vehicles or an increase over R above one percentage point in at least two draws, using records through 3900 s. Record upstream waiting vehicle-seconds, entering and discharge counts, and per-lane occupancy independently of the pass logic. A blocked gate stops the probe campaign. Any design revision requires new researcher approval.

## Independent selected-loss calculation

The primary estimand remains the P2 draw-level interaction of the historical-minus-current restricted regret contrast. Within a case, primitive and environment, the bounded oracle (L^*) is common to H and C, so

```text
(L_H - L*) - (L_C - L*) = L_H - L_C
```

Independently reconstruct the selected losses by taking the maximum restricted loss across the two physically selected routes. Join by exact execution and site ID, requiring two distinct sites. Compute the selected-loss interaction and the primary regret interaction on the identical class of complete paired cases and require agreement within (10^{-9}) s. Compare at the case and draw levels, with the same origin/time weights.

Report primary complete-oracle coverage and supplementary selected-choice coverage separately. The latter retains cases in which all four factorial cells have known selected losses in both environments, even when an unselected candidate prevents complete oracle identification. Report the point-selected denominator, unknown-loss bounds and the planned feasible denominator. Keep the selected-choice analysis supplementary.

For all-feasible bounds on the primary contrast, use cancellation before taking bounds. Within a case, derive (L_H-L_C) directly from route-loss intervals. Reuse the same unknown when a route is shared by both choices. Equal selected sets have exact zero contrast, even when a shared loss is unknown. Propagate these bounds through the signed difference across R and U and the equal-primitive average. Keep individual regret bounds for presentation of method-specific regret, with one common oracle. Pilot effect direction is never a gate input.
