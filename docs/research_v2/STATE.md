# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **08** — Independent certificate checker |
| Last completed status | `PASS` |
| Next eligible step | **09** |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| HEAD (local research) | see `git log -1` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Certificate format | `dart-ev-cert-v1` |
| Checker | `src/dart_ev/certified/certificate_checker.py` |
| Checker smoke | `results/v2/checker_smoke/summary.json` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00–07 | `PASS` | Through envelopes |
| 08 | `PASS` | Independent checker; mutations rejected; no false accept in corpus |
| 09–16 | `NOT_STARTED` | Next: static scalability pilot (G2) |

## Blockers / disclosures

- Checker coverage enumeration is **not** sublinear; large “self-hashed” certs are not independently certified.
- Default bound policy remains `baseline`.
- Origin-scaling demand timings `REQUIRES_RERUN`; ICDE ABSTRACT_ONLY.

## User decisions

- Finish each step completely before stopping (incl. local commit).
