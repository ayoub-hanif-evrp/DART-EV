# Gate G2 decision (STEP 09)

**Pilot:** `cert-static-pilot-v1`  
**Decision:** `ITERATE`  
**Validity:** `PASS`

## Supporting measurements

| Metric | Value |
|---|---|
| Median cert materialized fraction (exact, uncapped) | 0.375 |
| Median index materialized fraction | 1.0 |
| Median cert states / demand states | 4 / 4 |
| Median total ms cert(+checker) / index / demand | 2.4466 / 0.15769999999999998 / 0.0995 |
| Median checker ms | 1.026 |
| Known-charge certified | 24 |
| Tolerance met | 72 |
| Capped early decisions | 123 |
| Validity failures | 0 |
| Casablanca panel | SKIPPED |

## Rationale

Exact mode often matches full reachable expansion (limited state savings vs demand-driven), but known-charge/tolerance/capped probes show early-decision value. Focus redesign on tighter envelopes / early-stop policies before a major campaign; dynamic repair (Step 10) is optional only if user accepts narrower static certified-decision scope.

## Redesign proposal

Strengthen frontier bounds (site_time default trial in pilot only; Prop. F2 spatial exclusions); prioritize known-charge/tolerance service panels; avoid claiming exact-mode speedups over demand-driven without new evidence.

## User choice (next)

Per master prompt: the user decides whether to iterate Step 07/09, pivot, or retain a narrower exact algorithm paper. Step 10 (dynamic maintenance) should not proceed as a performance claim if this gate is `NO_GO` / `NO_GO_NARROW` without an explicit user override.

### Follow-up (2026-12-13)

User sent `next` after G2 `ITERATE`. Interpreted as authorize **narrowed Step 10** (certificate safety / conservative invalidation only). Certified-lazy **speedup** claims remain disallowed until envelope redesign or a new pilot overturns G2.
