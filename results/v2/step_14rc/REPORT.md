# STEP 14R-C limited evaluation

**Implementation gate:** PASS

**Scientific gates G2 / G3–G4:** remain `ITERATE` (unchanged; no forced PASS)

## Disclosure

Complete exact queries on the realism fixture discover the full reachable component (**43/43** states; **42** movements). Root-only expansion savings are **not** complete-query graph reduction.

## Method comparison (matched fixture, exact top-2)

| Method | Status | Expanded | Discovered | Movements | L=U |
|---|---|---|---|---|---|
| explicit_graph_adapter | EXACT | 41 | (full graph) | 42 | [37, 38] |
| implicit_chrono_full | EXACT | 41 | 43 | 42 | [37, 38] |
| implicit_chrono_incr | EXACT | 41 | 43 | 42 | [37, 38] |
| implicit_certdir_incr | EXACT | 41 | 43 | 42 | [37, 38] |

Incremental instrumentation (chrono/certdir): `full_recomputes=1`, `incremental_updates=40`, `rows_recomputed=280`, `signature_changes=159`.

Synthetic seeds 1–5: incremental ranks match full recompute; `mismatch_repairs=0`.

## C0 repairs (summary)

- `site_time` refuses incomplete `n_states()` scans; uses discovery-independent terminal index.
- Implicit digest includes roads/vehicle/hist/motion/semantics; mutation invalidates.
- Physical keys vs discovery IDs documented; expansion-order tests.
- `replay_materialized` avoids discovered-graph rebuild for witnesses.
- Known-charge missing rank (L=U=∞) → `CERTIFIED_INSUFFICIENT`.

## Not claimed

- G2/G3/G4 PASS
- Complete-query graph reduction vs explicit
- Bound compression (disabled by default)
