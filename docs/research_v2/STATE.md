# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **07** — Stronger admissible resource/temporal envelopes |
| Last completed status | `PASS` |
| Next eligible step | **08** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Static proof | `proofs/certification_static.md` |
| Envelope proof | `proofs/resource_envelopes.md` |
| Certified solver | `src/dart_ev/certified/` (default `bound_policy=baseline`) |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–06 | `PASS` | Through minimal certified solver |
| 07 | `PASS` | `site_time` opt-in; envelope library; baseline remains default |
| 08–16 | `NOT_STARTED` | Next: independent certificate checker |

## Blockers / disclosures

- Default bound policy remains Step 06 `baseline` (ablation/fallback).
- Compact Inverse envelope is sound for lowers only; not promoted as default pull.
- Coarse-time certification still out of v1.
- Origin-scaling demand timings `REQUIRES_RERUN`; ICDE ABSTRACT_ONLY.

## User decisions

- Finish each step completely before stopping (incl. local commit).
