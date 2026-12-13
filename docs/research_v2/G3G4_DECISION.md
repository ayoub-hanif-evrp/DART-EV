# Gates G3/G4 decision (STEP 11)

**Pilot:** `cert-dynamic-pilot-v1`  
**Decision:** `ITERATE`  
**Validity:** `PASS`  
**G2 context:** `ITERATE`  
**11B:** `NOT_AUTHORIZED`

## Median T_M (non-repeating synthetic)

| Method | Median T_ms |
|---|---|
| `cert-dynamic` | 3.704099999999999 |
| `cert-static` | 6.5075 |
| `demand-driven` | 0.2528 |
| `index-topk` | 0.217 |
| `selective-demand` | 0.29469999999999996 |
| `snapshot-cache` | 1.3689999999999998 |

## Flags

- dyn beats static: `True`
- dyn beats selective: `False`
- Casablanca: `{'status': 'SKIPPED', 'reason': 'missing network env; no download'}`

## Rationale

Dynamic reuse beats static certified ablation sometimes, but not selective/demand baselines after full lifecycle costs. Center paper on static certification services or improve invalidation reuse before a major dynamic campaign.

## Redesign

Reduce full-clear frequency with proved worsening-only reuse; measure survival rates; do not authorize 11B without separate request.

## Note

No certified-lazy exact speedup claims (G2). No 11B adaptive controller without separate authorization.
