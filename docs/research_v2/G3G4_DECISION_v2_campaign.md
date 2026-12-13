# Gates G3/G4 decision — confirmatory-v2-amendment-02

**Decision:** `ITERATE`  
**Validity:** `PASS`  
**11B:** `NOT_AUTHORIZED`

## Evidence

Median certified-service lifecycle T_ms:

| Method | Median |
|---|---:|
| cert-dynamic | 33.70 |
| cert-static | 38.15 |
| demand-driven | 0.53 |
| index-topk | 0.23 |

Dynamic seeded reuse beats static cert ablation but not demand/index. Bound tables not retained across revisions.

## Implication

Dynamic certification is a maintenance/correctness contribution, not a lifecycle performance win for a top-tier speedup claim.
