# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **12** — Graph engineering & isolated memory eval |
| Last completed status | `PASS` |
| Gate G2 / G3–G4 | `ITERATE` / `ITERATE` |
| Next eligible step | **13** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| Memory eval | `results/v2/memory_eval/` |
| Representation change | `Inverse.compile` LRU interning |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–11 | `PASS` | G2/G3/G4 = ITERATE |
| 12 | `PASS` | Inverse intern; isolated per-process RSS; no inactive GC |
| 13–16 | `NOT_STARTED` | Next: independent networks / sites |

## Blockers / disclosures

- No certified-lazy speedup campaign (G2/G3/G4).
- Inactive-state GC deferred pending live-reference proof.
- Casablanca network panels still SKIPPED without env.

## User decisions

- Finish each step completely before stopping.
