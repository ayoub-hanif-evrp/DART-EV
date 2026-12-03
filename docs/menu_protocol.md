# Route-menu comparator protocol (frozen, review step 5)

Machine-readable freeze: `configs/menu_protocol.yaml` (schema 1). This document states the semantics the freeze pins down and why the historical comparator was replaced.

## The historical defect

The decisive panel's static menu (`decisive._capture_keyed_paths` / `_price_keyed_paths`) stored each menu path as time-expanded `(arc id, source state key, target state key)` triples and repriced a path only if the identical timed arc, landing on the identical `(location, layer)` target key, still existed under the new forecast. A travel-time revision that keeps the same physical road sequence legal but lands it on a different time layer therefore discarded the path. The archived 5 missed battery cells (of 160) and the associated gap statistics were produced by that rule; they are retained only as labeled historical diagnostics (corrected to Wh in `docs/unit_correction.md`) and are **not** the corrected accessibility result.

## The corrected comparator

- **Representation.** A menu path is the ordered physical movement sequence (footprint move IDs plus the node sequence from the origin start node to the `site:N` terminal node), the origin, and the station ID. Timed state identities play no role in validity.
- **Replay.** Pricing walks `CostView.row` under the pricing field — the same movement machinery the graph builder uses — so entry times, legal turn/connector delays, clock snapping, event timing, recent-traffic cutoff and insertion delay are recomputed at the replayed clock. The physical sequence is never rerouted.
- **Rejection is only for modeled causes:** `movement-unavailable` (modeled closure, illegal turn, station removed), `deadline` (cannot be taken within the remaining clock), `energy` (no legal starting charge), or representation guards (`terminal-mismatch`, `origin-mismatch`).
- **Pricing** is the exact fixed-sequence inverse fold over the replayed signed samples, in solver ticks internally and Wh only at export (`dart_ev.incremental.units`).
- **Candidates** are earliest-arrival physical paths diversified by successive physical-move banning at 2/3/5/10 paths per site with deterministic node-sequence deduplication. Exact-solver witnesses are not menu candidates (that would disguise an exact algorithm as a cheap heuristic); the exact index and demand-driven comparator remain primary and menus are secondary approximations. Actual menu size, generation and pricing costs are recorded; an empty menu is not proof that no feasible route exists.

## Validation

`tests/test_menu_replay.py` proves: same-grid replay equals expanded-witness pricing; a travel-time revision that rewires timed identities (discarding paths under the old rule) leaves the physical routes legal and exactly repriced; true closure, deadline crossing and station removal reject with the correct reasons; menu limits are monotone with deduplication and never undercut the exact thresholds. The archived-case diagnostic and its explicit denominators are in `results/verification/menu_repricing.json` (development diagnostic, one origin/forecast group — its battery cells are correlated, not independent failures).
