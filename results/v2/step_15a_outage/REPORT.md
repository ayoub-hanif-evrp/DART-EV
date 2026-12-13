# STEP 15A — Outage-resilient charging accessibility

**Status:** `PASS`
**15B physical reliability:** `DEFERRED`

## Model (explicit)

Up to `f` distinct physical sites may be disabled; outages known before
route selection; roads/times/energy unaffected. Then
`R_outage(k,f)=R_(k+f)` and `ΔR=R_(k+f)-R_(k)` when both finite.

Not a physical safety guarantee. No claim of route-disjointness,
independent power supplies, correlated outages, queues, or en-route discovery.

## Validation (enumeration)

- Cases: **19**; matches identity: **19/19**
- All match: **True**

## Application panels

- Synthetic external (`synthetic_external_v1`): 3 sites, 48 rows
- Resilience fixture: 8 sites, median ΔR=4
- Casablanca primary inventory: 4 snapped sites; network resolved=True

## Insights enabled by rank indexing

A single all-site (or top-(k+f)) threshold query yields the entire outage
ladder `R_(1)…R_(k+f)` without enumerating `C(S,f)` deletion scenarios at
query time. Enumeration is used only for tiny validation.

## Limitations

1. Deterministic known-outage model only.
2. Casablanca city-scale outage maps not executed (insufficient neighborhood station counts for meaningful k+f; no unauthorized downloads).
3. Fixture / synthetic panels are not field reliability evidence.
4. STEP 15B independently calibrated physical reliability is deferred.

## Gate

Outage metric implemented and verified under stated assumptions; application findings deposited; 15B deferred; no unsupported operational claims.

