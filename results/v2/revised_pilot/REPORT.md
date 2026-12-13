# Revised scientific pilots (STEP 14R-G)

**Config:** `cert-revised-pilot-v2`
**Timing:** `dart-ev-timing-v2`
**G2 decision:** `ITERATE`
**G3/G4 decision:** `ITERATE`
**Validity G2 / G3:** `PASS` / `PASS`

## G2 rationale

14R repairs preserve correctness and equal-service accounting, and known-charge / tolerance / capped probes still show early-decision value, but exact-mode certified refinement does not yet demonstrate a clear median advance over demand-driven under total_service_ms. Meaningful scientific advance for a top-tier *performance* paper is not established; certification-service contribution remains the stronger framing.

## G2 key measurements (panels A+B exact uncapped, cert-chrono-incr)

- Median states cert / demand: 2.0 / 3.0
- Median service ms cert / index / demand: 2.11515 / 0.07235 / 0.050199999999999995
- Median solver-only ms cert: 1.09105
- Median checker ms: 0.9656
- Paired median demand/cert service: 0.02525421632352373
- Known-charge / tolerance / capped: 120 / 96 / 114

## G3/G4 rationale

Genuine seeded reuse improves on cold static certified ablation, but does not yet beat selective-demand / demand-driven lifecycle medians. Dynamic certification remains scientifically useful as a correctness/maintenance contribution; not yet a top-tier performance campaign.

## Median lifecycle T_M

- `cert-dynamic`: 1.7871000000000004
- `cert-static`: 2.4068
- `demand-driven`: 0.1073
- `index-topk`: 0.0715
- `selective-demand`: 0.1225
- `snapshot-cache`: 0.41180000000000005

## Casablanca neighborhood

- {'status': 'RAN', 'path': 'C:\\Users\\AYOUB\\AppData\\Local\\DART-EV-archives\\realism-correction-31218479fe16\\raw\\network.json', 'root': '1308568107', 'n_rows': 4, 'disclosure': 'Neighborhood smoke only; not city-scale reduction.'}

## Redesign

- G2: Tighten envelopes / certificate-directed gains on realistic sizes; keep exact-mode speedup claims banned until a holdout confirmatory shows paired service ratios > 1 with independent scenario count.
- G3/G4: Measure witness survival and seeded expand savings on larger revisions; do not authorize 11B controller without separate request.

All rows preserved. Oracle validation outside method timers. Historical static/dynamic pilot deposits not rewritten.
