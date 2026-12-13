# Gate G2 decision v2 (STEP 14R-G)

**Pilot:** `cert-revised-pilot-v2`  
**Decision:** `ITERATE`  
**Validity:** `PASS`  
**Timing contract:** `dart-ev-timing-v2`  
**Supersedes comparability of:** historical `G2_DECISION.md` timing (deposit preserved)

## Supporting measurements

| Metric | Value |
|---|---|
| Median cert-chrono-incr states / demand states | 2.0 / 3.0 |
| Median service ms cert / index / demand | 2.11515 / 0.07235 / 0.050199999999999995 |
| Median solver-only ms cert | 1.09105 |
| Median checker ms | 0.9656 |
| Paired median demand/cert (service) | 0.02525421632352373 |
| Paired median demand/cert (solver) | 0.04738028748441403 |
| Paired median chrono/certdir (solver) | 0.9702459786251694 |
| Known-charge certified | 120 |
| Tolerance met | 96 |
| Capped early decisions | 114 |
| Validity failures | 0 |
| Casablanca panel | RAN |

## Rationale

14R repairs preserve correctness and equal-service accounting, and known-charge / tolerance / capped probes still show early-decision value, but exact-mode certified refinement does not yet demonstrate a clear median advance over demand-driven under total_service_ms. Meaningful scientific advance for a top-tier *performance* paper is not established; certification-service contribution remains the stronger framing.

## Redesign proposal

Tighten envelopes / certificate-directed gains on realistic sizes; keep exact-mode speedup claims banned until a holdout confirmatory shows paired service ratios > 1 with independent scenario count.

## Note

No confirmatory-v1 execution. No city-scale Casablanca campaign. Exact-mode speedup claims remain banned unless this gate is GO_CONDITIONAL **and** an independently reviewed confirmatory-v2 confirms holdout ratios.
