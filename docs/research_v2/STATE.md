# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **09** — Static scalability pilot (Gate G2) |
| Last completed status | `PASS` (decision `ITERATE`) |
| Gate G2 | **`ITERATE`** — see `docs/research_v2/G2_DECISION.md` |
| Next eligible step | **User choice** after G2: iterate 07/09, authorize narrowed 10, or pivot/narrow paper |
| Next step status | `AWAITING_USER` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Pilot config | `configs/cert_static_pilot_v1.yaml` |
| Pilot results | `results/v2/static_pilot/` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–08 | `PASS` | Through independent checker |
| 09 | `PASS` | G2=`ITERATE`; Casablanca panel SKIPPED (no network env) |
| 10–16 | `BLOCKED_PENDING_G2_USER` | Do not claim certified-lazy speedups without redesign or override |

## Blockers / disclosures

- G2 `ITERATE`: exact mode ≈ demand reachable expansion; early known-charge/tolerance/caps show value; checker often dominates tiny-instance time.
- Casablanca 300s/600s×1s panel not run (`DART_EV_TEST_NETWORK_JSON` unset; no download).
- Origin-scaling demand timings still `REQUIRES_RERUN`.

## User decisions

- Finish each step completely before stopping (incl. local commit).
- After G2: user must choose iterate / pivot / authorize Step 10 under narrowed scope.
