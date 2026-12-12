# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **06** — Minimal certified lazy fine-grid solver |
| Last completed status | `PASS` |
| Next eligible step | **07** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Service contract | `docs/research_v2/SERVICE_CONTRACT.md` |
| Problem contract | `docs/research_v2/PROBLEM_CONTRACT.md` |
| Baseline harness | `docs/research_v2/BASELINE_HARNESS.md` |
| Static proof | `proofs/certification_static.md` |
| Certified solver | `src/dart_ev/certified/` (`solve`) |
| Literature matrix | `docs/research_v2/LITERATURE_MATRIX.md` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–05 | `PASS` | Through Gate G1 proof draft |
| 06 | `PASS` | Lazy fine solver; oracle sandwich + caps |
| 07–16 | `NOT_STARTED` | Next: tighter envelopes / abstractions (07) |

## Blockers / disclosures

- ICDE 2026 ABSTRACT_ONLY; novelty = hypothesis.
- Origin-scaling demand timings `REQUIRES_RERUN`.
- Coarse-time certification out of v1.
- STEP 06 uses Graph-backed `G*` (lazy H materialization); no large campaign.

## User decisions

- Finish each step completely before stopping (incl. local commit).
