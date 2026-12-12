# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **05** — Static certification proof draft (Gate G1) |
| Last completed status | `PASS` |
| Next eligible step | **06** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Service contract | `docs/research_v2/SERVICE_CONTRACT.md` (`dart-ev-reference-service-v1`) |
| Problem contract | `docs/research_v2/PROBLEM_CONTRACT.md` (`dart-ev-cert-problem-v1`) |
| Baseline harness | `docs/research_v2/BASELINE_HARNESS.md` (`dart-ev-baseline-harness-v1`) |
| Static proof | `proofs/certification_static.md` (`dart-ev-cert-static-proof-v1`) |
| Literature matrix | `docs/research_v2/LITERATURE_MATRIX.md` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00 | `PASS` | Verified archive freeze |
| 01 | `PASS` | Horizon-separated compression; origin-scaling demand timings `REQUIRES_RERUN` |
| 02 | `PASS` | Path oracle + service contract |
| 03 | `PASS` | Literature matrix + problem contract v1 |
| 04 | `PASS` | Selective demand, snapshot cache, smoke harness |
| 05 | `PASS` | Fine lazy frontier proofs; coarse quotients out of v1 |
| 06–16 | `NOT_STARTED` | Next: minimal certified lazy fine-grid solver |

## Blockers / disclosures

- ICDE 2026 Zhang et al. full text: `ABSTRACT_ONLY` this audit.
- Novelty gap is a **hypothesis**, not a priority claim.
- Origin-scaling demand timings still `REQUIRES_RERUN` (Step 01).
- Classic single-destination A* scoped out of matched `rank_thresholds` (Step 04).
- Coarse-time certified relaxation **blocked** until a separate coverage proof (Step 05 G1 narrowing).

## User decisions

- Finish each step completely before stopping (incl. local commit of step deliverables).
