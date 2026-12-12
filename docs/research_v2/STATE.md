# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **03** — Literature audit and formal problem contract |
| Last completed status | `PASS` |
| Next eligible step | **04** or **05** (either order after 03; both depend on 03) |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Service contract | `docs/research_v2/SERVICE_CONTRACT.md` (`dart-ev-reference-service-v1`) |
| Problem contract | `docs/research_v2/PROBLEM_CONTRACT.md` (`dart-ev-cert-problem-v1`) |
| Literature matrix | `docs/research_v2/LITERATURE_MATRIX.md` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00 | `PASS` | Verified archive freeze |
| 01 | `PASS` | Horizon-separated compression; origin-scaling demand timings `REQUIRES_RERUN` |
| 02 | `PASS` | Path oracle + service contract; committed `044957f` |
| 03 | `PASS` | Literature matrix verified/access-tagged; problem contract v1 |
| 04–16 | `NOT_STARTED` | 04 and 05 separately authorizable after 03 |

## Blockers / disclosures

- ICDE 2026 Zhang et al. full text: `ABSTRACT_ONLY` this audit.
- Novelty gap is a **hypothesis**, not a priority claim.
- Origin-scaling demand timings still `REQUIRES_RERUN` (Step 01).

## User decisions

- Finish each step completely before stopping (incl. local commit of step deliverables).
- “next” after Step 02 → complete Step 02 commit, then execute Step 03 fully and stop.
