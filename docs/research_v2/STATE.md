# DART-EV-Cert research state

| Field | Value |
|---|---|
| Immutable checkpoint | `b12b92c` (`research/dart-ev-cert-v2`) |
| Active iteration branch | `research/dart-ev-cert-14r` |
| Last completed substep | **14R-H1** — confirmatory-v2 amendments + execution readiness |
| Last completed status | `PASS` (runner/accounting/protocol; **no confirmatory launch**) |
| confirmatory-v1 | **DEFERRED** — frozen, unchanged |
| confirmatory-v2 | **PRESERVED** freeze + **amendment-01** awaiting execution auth |
| Gate G2 / G3–G4 / G5 | `ITERATE` / `ITERATE` / `NOT_STARTED` |
| Next eligible | Explicit `Approve confirmatory-v2-amendment-01 execution` — or STEP 15 after auth |
| Archive authority | `8ab156a` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–14A | `PASS` | Checkpoint `b12b92c` |
| 14R-A–H | `PASS` | Through confirmatory-v2 protocol freeze |
| **14R-H1** | `PASS` | Amendment-01; dry-run 4334 jobs; smoke on 1600x seeds only |
| 15–16 | `NOT_STARTED` | — |

## Blockers / disclosures

- Do not execute confirmatory-v1 or confirmatory-v2 / amendment without explicit non-negated approval.
- Bound tables not retained across dynamic revisions.
- Compression disabled.
- Casablanca proposals are not city-scale evidence.
