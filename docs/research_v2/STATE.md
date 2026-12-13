# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **14A** — Confirmatory campaign protocol freeze |
| Last completed status | `PASS` (protocol only) |
| Gate G2 / G3–G4 / G5 | `ITERATE` / `ITERATE` / `NOT_STARTED` |
| Next eligible | **14B execution** of `confirmatory-v1` — **requires explicit user approval** |
| Next step status | `AWAITING_EXECUTION_AUTH` |
| Branch | `research/v2-step01-reporting-corrections` |
| Campaign | `confirmatory-v1` — protocol frozen; no rows yet |
| Second network | `synthetic_external_v1` (`SYNTHETIC_STRESS`) |
| Real external city nets | InTAS / MoST = `PENDING_USER_DOWNLOAD_AUTH` |
| Geo claim scope | Casablanca only; no multi-city generalization |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–13 | `PASS` | G2/G3/G4 = ITERATE |
| 14A | `PASS` | Protocol + budget frozen; execution not launched |
| 14B–14D | `NOT_STARTED` | Await `Approve confirmatory-v1 execution` |
| 15–16 | `NOT_STARTED` | — |

## Blockers / disclosures

- No certified-lazy speedup campaign as success gate (G2/G3/G4).
- Confirmatory runner blocked until user approval phrase (see `CAMPAIGN_APPROVAL.md`).
- Inactive-state GC deferred; 11B not authorized.
- Casablanca panel SKIPPED without `DART_EV_TEST_NETWORK_JSON`.
- InTAS/MoST not downloaded.

## User decisions

- Finish each step completely before stopping.
- Expensive campaigns: protocol first; launch only on explicit approve.
