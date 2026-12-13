# Static scalability pilot (STEP 09 / Gate G2)

**Config:** `cert-static-pilot-v1` (`C:\Users\AYOUB\OneDrive - EMSI\Bureau\PHD_WORK\DART-EV\configs\cert_static_pilot_v1.yaml`)
**Decision:** `ITERATE`
**Validity:** `PASS`

## Rationale

Exact mode often matches full reachable expansion (limited state savings vs demand-driven), but known-charge/tolerance/capped probes show early-decision value. Focus redesign on tighter envelopes / early-stop policies before a major campaign; dynamic repair (Step 10) is optional only if user accepts narrower static certified-decision scope.

## Key measurements (synthetic exact mode, uncapped cert)

- Median materialized fraction cert / index: 0.375 / 1.0
- Median states cert / demand: 4 / 4
- Median total ms cert(+checker) / index / demand: 2.4466 / 0.15769999999999998 / 0.0995
- Median checker ms: 1.026
- Known-charge certified rows: 24
- Tolerance-met rows: 72
- Capped early decisions: 123
- Rows: 528

## Casablanca panel

- Status: `SKIPPED`
- Detail: missing env DART_EV_TEST_NETWORK_JSON; no download performed

## Proposed redesign

Strengthen frontier bounds (site_time default trial in pilot only; Prop. F2 spatial exclusions); prioritize known-charge/tolerance service panels; avoid claiming exact-mode speedups over demand-driven without new evidence.

## Note

All instances preserved in `rows.json`, including slower-than-baseline runs.
