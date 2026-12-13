# DART-EV-Cert research state

| Field | Value |
|---|---|
| Immutable checkpoint | `b12b92c` (`research/dart-ev-cert-v2`) |
| Active iteration branch | `research/dart-ev-cert-14r` |
| Last completed substep | **14R-E** — Genuine dynamic certificate reuse |
| Last completed status | `PASS` (implementation gate) |
| confirmatory-v1 | **DEFERRED** — frozen, not executed |
| Gate G2 / G3–G4 / G5 | `ITERATE` / `ITERATE` / `NOT_STARTED` |
| Next eligible | **14R-F** — realistic network integration (**not authorized**) |
| Archive authority | `8ab156a` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–14A | `PASS` | Checkpoint `b12b92c` |
| 14R-A–D1 | `PASS` | Through implicit evidence verification |
| **14R-E** | `PASS` | Classified revisions; seeded H refine; analytic Inverse dominance |
| 14R-F–H | `NOT_STARTED` | Await auth |
| 15–16 | `NOT_STARTED` | — |

## Blockers / disclosures

- Complete exact queries still materialize the full reachable fine component (43/43 on fixture).
- Bound compression **not** enabled by default.
- Evidence checking is **not** claimed sublinear.
- Dynamic reuse is correctness + seeded continuation, **not** a G3/G4 speedup claim.
- G2/G3/G4 unchanged (`ITERATE`).
- confirmatory-v1 not executed.
