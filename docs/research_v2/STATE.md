# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **11** — Dynamic pilot (Gates G3/G4) |
| Last completed status | `PASS` (decision `ITERATE`) |
| Gate G2 | `ITERATE` |
| Gate G3a | `PASS` |
| Gate G3/G4 | **`ITERATE`** — see `docs/research_v2/G3G4_DECISION.md` |
| Next eligible step | **12** (engineering) or user redesign of 07/10/11 |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| Dynamic pilot | `results/v2/dynamic_pilot/` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–10 | `PASS` | Through G3a dynamic maintenance |
| 11 | `PASS` | G3/G4=`ITERATE`; dyn < static cert, but > selective/demand; 11B not authorized |
| 12–16 | `NOT_STARTED` | Performance claims still gated |

## Blockers / disclosures

- G2+G3/G4 both `ITERATE`: no certified-lazy speedup campaign.
- Casablanca panels SKIPPED (no network env).
- 11B adaptive controller not authorized.

## User decisions

- Finish each step completely before stopping.
- `next` after G2/G3a → continue numbered steps under narrowed (no speedup claim) policy.
