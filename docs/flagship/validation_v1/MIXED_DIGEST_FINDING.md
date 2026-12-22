# Mixed-trace scenario/graph digest collisions

On each of the six historical mixed traces, two repeated compact scenario keys map to two stored full-graph digests (12 groups).

Live replay of `flagship-h2-mixed_local_broad-00` showed:

- source-reachable normalized graphs (semantic states, directed transitions, sample sequences, terminals) are identical across the colliding occurrences;
- the maintained graph grows from 27,027 to 27,599 states after a broader rush-hour expansion;
- 572 states remain as unreachable isolates after returning to the earlier scenario;
- a fresh expansion of the earlier scenario has 27,027 states, matching the reachable count.

**Disposition:** benign representation difference. Full semantic digests include unreachable isolates retained by append-only registration. Equal threshold outputs are consistent with equivalent reachable graphs. Snapshot keys in the historical study used compact scenario identity under fixed campaign assumptions; isolate retention does not by itself change origin answers.

validation_v1 uses a complete fingerprint and deferred snapshot reconciliation. Historical mixed timing comparisons are retained with this disclosure.
