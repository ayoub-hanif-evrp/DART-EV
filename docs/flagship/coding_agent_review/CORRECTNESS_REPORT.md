# Correctness report

This report separates mathematical claims from the checks that were actually run. It does not replace the proofs.

## Contract

The implemented query returns up to `k` exact minimum starting-charge thresholds for distinct physical sites on a finite time-increasing DAG. Arcs carry ordered signed integer samples. A transition is rejected if the intermediate battery would fall below reserve `r`; otherwise the battery is clipped at capacity `C`. Sites, not connectors, are counted once. Intermediate charging is outside the model.

Rank `j` is finite at charge `q` if and only if at least `j` distinct sites are reachable at `q`. Missing ranks are infinity, not zero. A cache hit may return a stored threshold vector without a live witness.

## What the deposited checks cover

| Check | Coverage | Result |
| --- | --- | --- |
| Corrected timing agreement | 432/432 jobs, six methods, frozen v2 traces | PASS; cross-method answers agree in the verified run |
| Frozen service certificates | 15 cases, 280 origin-phases | 280/280, 0 mismatches |
| Finite ranks certified | counted from those records | 298 |
| Unanswered ranks | counted separately | 262 |
| Live witness replay | materialized phases only | 234/234 |
| Ten-site sensitivity | same selected cases, seven hypothetical additions | 240/240 |
| Exhaustive city charge enumeration | not attempted | 0 of 280 |
| Selected correctness tests re-run on 2026-12-24 | oracle, adversarial exactness, repair, snapshot cache, inverse, final audit, validation v2 | 69 passed |

The service certificates rebuild fresh graphs from the requested absolute fields and check finite ranks with forward propagation. Cache-hit comparisons use the cached vector against a fresh answer for the requested field. A threshold-only hit is not treated as a returned path.

## Limits of the empirical check

Exactness of repair and truncation remains conditional on complete graph edits, correct compiled maps, and sufficient cache keys. The 280 certificates are a frozen sample of B00, B01, B02, B04, and B06. They are not a proof for every city state and every charge.

Witness replay applies to materialized phases. A cache hit is not evidence that a live witness was returned.

Digest agreement among methods that share the same graph builder does not by itself exclude a shared model defect. The forward certificate is the independent check used on the frozen sample.

No mismatch was found in the completed checks above. Untested coverage remains untested.
