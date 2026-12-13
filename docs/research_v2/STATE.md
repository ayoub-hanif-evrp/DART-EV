# DART-EV-Cert research state

| Field | Value |
|---|---|
| Immutable checkpoint | `b12b92c` (`research/dart-ev-cert-v2`) |
| Active iteration branch | `research/dart-ev-cert-14r` |
| Last completed substep | **14R-C** — Incremental bounds + C0 repairs |
| Last completed status | `PASS` (implementation gate) |
| confirmatory-v1 | **DEFERRED** — frozen, not executed |
| Gate G2 / G3–G4 / G5 | `ITERATE` / `ITERATE` / `NOT_STARTED` |
| Next eligible | **14R-D** — scalable certificate verification (**not authorized**) |
| Archive authority | `8ab156a` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–14A | `PASS` | Checkpoint `b12b92c` |
| 14R-A | `PASS` | Identity v2, checker, timing contract |
| 14R-B | `PASS` | Implicit fine grid (smoke); complete exact = full reachable |
| **14R-C** | `PASS` | C0 repairs; incremental DP; cert-directed frontier; spatial bound |
| 14R-D–H | `NOT_STARTED` | Await auth |
| 15–16 | `NOT_STARTED` | — |

## Blockers / disclosures

- Complete exact queries still materialize the full reachable fine component (43/43 on fixture).
- Bound compression **not** enabled by default (14R-C2 obligations open).
- G2/G3/G4 unchanged (`ITERATE`); no forced scientific PASS.
- confirmatory-v1 not executed.
