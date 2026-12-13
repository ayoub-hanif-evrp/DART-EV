# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **10** — Certificate-preserving dynamic maintenance (G3a) |
| Last completed status | `PASS` (narrowed under G2 `ITERATE`) |
| Gate G2 | `ITERATE` |
| Gate G3a | `PASS` |
| Next eligible step | **11** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Dynamic module | `src/dart_ev/certified/dynamic_repair.py` |
| Dynamic proof | `proofs/dynamic_repair.md` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–09 | `PASS` | G2=`ITERATE` |
| 10 | `PASS` | Conservative invalidate + witness salvage; no speedup claims |
| 11–16 | `NOT_STARTED` | Next: dynamic pilot (G3/G4) — keep performance claims gated |

## Blockers / disclosures

- User `next` after G2 treated as authorize **narrowed** Step 10 (correctness only).
- Exact-mode certified-lazy speedups still not claimed (G2).
- Casablanca fine-grid pilot still SKIPPED without network env.

## User decisions

- Finish each step completely before stopping (incl. local commit).
- `next` after G2 `ITERATE` → narrowed Step 10.
