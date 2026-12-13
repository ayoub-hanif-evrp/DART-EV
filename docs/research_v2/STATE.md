# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **13** — Independent networks / site inventories |
| Last completed status | `PASS` |
| Gate G2 / G3–G4 | `ITERATE` / `ITERATE` |
| Next eligible step | **14** (requires campaign plan + compute budget authorization) |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| Second network | `synthetic_external_v1` (`SYNTHETIC_STRESS`, author-owned) |
| Real external city nets | InTAS / MoST = `PENDING_USER_DOWNLOAD_AUTH` |
| Geo claim scope | Casablanca only; no multi-city generalization |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–12 | `PASS` | G2/G3/G4 = ITERATE |
| 13 | `PASS` | Manifest + site grouping + synthetic second net; InTAS/MoST blocked pending auth |
| 14–16 | `NOT_STARTED` | Next: confirmatory campaign (needs explicit approval) |

## Blockers / disclosures

- No certified-lazy speedup campaign (G2/G3/G4).
- Inactive-state GC deferred pending live-reference proof.
- Casablanca network panels still SKIPPED without env.
- InTAS (preferred) and MoST (selected third) not downloaded — standing no-download rule.
- Geographic generalization narrowed to Casablanca city network only.

## User decisions

- Finish each step completely before stopping.
