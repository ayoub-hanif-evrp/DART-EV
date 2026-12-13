# Dynamic pilot (STEP 11 / G3–G4)

**Config:** `cert-dynamic-pilot-v1`
**Decision:** `ITERATE`
**Validity:** `PASS`
**11B controller:** `NOT_AUTHORIZED`

## Rationale

Dynamic reuse beats static certified ablation sometimes, but not selective/demand baselines after full lifecycle costs. Center paper on static certification services or improve invalidation reuse before a major dynamic campaign.

## Median lifecycle T_M (synthetic non-repeating)

- `cert-dynamic`: 3.704099999999999
- `cert-static`: 6.5075
- `demand-driven`: 0.2528
- `index-topk`: 0.217
- `selective-demand`: 0.29469999999999996
- `snapshot-cache`: 1.3689999999999998

## Prefix totals at max revisions (median)

{
  "cert-dynamic": 13.592100000000002,
  "cert-static": 23.643000000000008,
  "selective-demand": 0.8897,
  "demand-driven": 0.7141000000000001
}

## Casablanca

- {'status': 'SKIPPED', 'reason': 'missing network env; no download'}

## Redesign

Reduce full-clear frequency with proved worsening-only reuse; measure survival rates; do not authorize 11B without separate request.

All rows preserved in `rows.json`. Cost model: `T_M = B_M + Q_M0 + sum_j(U_M,j + Q_M,j)`.
