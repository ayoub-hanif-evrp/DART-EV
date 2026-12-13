# DART-EV-Cert research state

| Field | Value |
|---|---|
| Immutable checkpoint | `b12b92c` (`research/dart-ev-cert-v2`) |
| Active iteration branch | `research/dart-ev-cert-14r` |
| Last completed substep | **14R-H** — Confirmatory-v2 protocol freeze |
| Last completed status | `PASS` (protocol only; execution not authorized) |
| confirmatory-v1 | **DEFERRED** — frozen, not executed, unchanged |
| confirmatory-v2 | **PROTOCOL_FROZEN** — awaiting explicit execution approval |
| Gate G2 / G3–G4 / G5 | `ITERATE` (v2) / `ITERATE` (v2) / `NOT_STARTED` |
| Next eligible | Explicit approval to **execute confirmatory-v2**, or STEP 15 / pivot — **not** silent launch |
| Archive authority | `8ab156a` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–14A | `PASS` | Checkpoint `b12b92c` |
| 14R-A–G | `PASS` | Through revised equal-service pilots |
| **14R-H** | `PASS` | confirmatory-v2 protocol + checksum + refuse-gated runner |
| 15–16 | `NOT_STARTED` | — |

## Blockers / disclosures

- confirmatory-v2 must not launch without `Approve confirmatory-v2 execution`.
- G2/G3/G4 remain ITERATE — campaign is correctness/characterization, not performance GO.
- InTAS / MoST / BNetzA remain `PENDING_USER_DOWNLOAD_AUTH`.
- Casablanca evidence remains neighborhood-only.
