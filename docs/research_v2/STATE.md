# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **02** — Re-establish exact baseline and independent correctness oracle |
| Last completed status | `PASS` |
| Next eligible step | **03** — Literature audit and formal problem contract |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` (Step 02 work uncommitted on top of `743b5de`) |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` (unchanged) |
| Service contract | `docs/research_v2/SERVICE_CONTRACT.md` (`dart-ev-reference-service-v1`) |
| Oracle corpus | `results/v2/baseline_oracle/` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` (not moved) |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00 | `PASS` | Verified freeze; re-verified after Steps 01–02 |
| 01 | `PASS` | Reporting corrections; origin-scaling demand timings `REQUIRES_RERUN` |
| 02 | `PASS` | Service contract; path oracle; corpus freeze; full pytest 124 passed / 1 skipped |
| 03–16 | `NOT_STARTED` | Not authorized |

## Blockers / disclosures

- Origin-scaling demand timings remain `REQUIRES_RERUN` (Step 01).
- Locked `forward_oracle.py` left unchanged; new oracle lives in `path_oracle.py`.
- Full CI matrix not re-run remotely this step (local full pytest PASS).

## User decisions

- “next” after Step 01 → execute Step 02 only; stop before Step 03.
