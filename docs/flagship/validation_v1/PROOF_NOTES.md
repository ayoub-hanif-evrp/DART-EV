# Proof notes for authors (validation_v1)

These notes restate the flagship theorems against the implemented model. They do not replace `docs/flagship/THEORY.md`.

## Inverse composition

A sample `d` maps battery `b` to `min(C, b-d)` iff `b-d ≥ r`. The predecessor requirement of a downstream charge `q ∈ [r,C]` is therefore `max(r, q+d)` when that value is `≤ C`, else infinity.

Composing samples in reverse order yields a compact map `(shift, floor, cutoff)`:
`requirement(q) = max(floor, q+shift)` if `q ≤ cutoff`, else infinity.
If the feasible predecessor domain is empty, the implementation sets `cutoff < r`.

## Recurrence

At a terminal-eligible state the site threshold is `r` (immediate acceptance) and outgoing moves may also reach the same site later; the stored label is the minimum of immediate eligibility and transformed child labels. Distinct physical sites are identified by site ID, not by connector count.

## Truncation

If every inverse is monotone, retaining the `k` smallest distinct-site labels preserves the `k` order statistics. A tie on threshold is broken by site ID among currently retained candidates. The theorem does not certify that an omitted site ID is unreachable.

## Repair

After a validated batch the graph is a DAG in reverse time. Dirty sources and changed terminals seed reverse-time recomputation. Signature stopping is valid because an unchanged row cannot change any predecessor through that row. Newly appended isolates start with empty rows and must be registered before repair. Witnesses walk current child labels.

## Outage identity

If roads and costs stay fixed and a deletion set is known before route choice, the worst-case `k`th surviving threshold over deletion sets of size at most `f` equals `R_(k+f)`. Both directions: deleting the `f` cheapest sites leaves `R_(k+f)`; any other set of size `≤ f` leaves a surviving `k`th value at most `R_(k+f)`. Missing ranks are infinite; undefined differences are not zero.

## Complexity caveats

Discovery, dirty-set scans, heap operations, candidate sorting, and cache invalidation are charged separately from label repair. Worst-case repair equals rebuild. No output-sensitive end-to-end bound is claimed.
