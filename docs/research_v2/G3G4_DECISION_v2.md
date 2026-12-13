# Gates G3/G4 decision v2 (STEP 14R-G)

**Pilot:** `cert-revised-pilot-v2`  
**Decision:** `ITERATE`  
**Validity:** `PASS`  
**G2 v2 context:** `ITERATE`  
**11B:** `NOT_AUTHORIZED`  
**Timing contract:** `dart-ev-timing-v2`  
**Origin diversification:** implemented (repeat fraction on primary; remainder alternates)

## Median T_M (lifecycle)

| Method | Median T_ms |
|---|---|
| `cert-dynamic` | 1.7871000000000004 |
| `cert-static` | 2.4068 |
| `demand-driven` | 0.1073 |
| `index-topk` | 0.0715 |
| `selective-demand` | 0.1225 |
| `snapshot-cache` | 0.41180000000000005 |

## Paired median ratios (baseline / cert-dynamic)

{
  "cert-static_over_cert_dynamic": 1.3085124978150673,
  "selective-demand_over_cert_dynamic": 0.061273743016759794,
  "demand-driven_over_cert_dynamic": 0.05513359760341331
}

## Flags

- dyn beats static: `True`
- dyn beats selective: `False`
- dyn beats demand: `False`
- Casablanca: `RAN`

## Rationale

Genuine seeded reuse improves on cold static certified ablation, but does not yet beat selective-demand / demand-driven lifecycle medians. Dynamic certification remains scientifically useful as a correctness/maintenance contribution; not yet a top-tier performance campaign.

## Redesign

Measure witness survival and seeded expand savings on larger revisions; do not authorize 11B controller without separate request.

## Note

Historical `G3G4_DECISION.md` preserved. No 11B adaptive controller without separate authorization. No confirmatory-v1.
