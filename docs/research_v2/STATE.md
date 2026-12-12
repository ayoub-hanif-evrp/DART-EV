# DART-EV-Cert research state

| Field | Value |
|---|---|
| Last completed step | **01** — Repair reporting, aggregation and timing defects |
| Last completed status | `PASS` (with documented `REQUIRES_RERUN` for origin-scaling demand timings) |
| Next eligible step | **02** — Re-establish exact baseline and independent correctness oracle |
| Next step status | `NOT_STARTED` |
| Branch | `research/v2-step01-reporting-corrections` |
| Frozen commit (archive authority) | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Archive path | `archive/dart-ev-v1/8ab156a/` |
| Archive sealed (UTC) | `2026-12-12T23:03:44Z` |
| Archive manifest SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` (unchanged after Step 01) |
| Corrected outputs | `results/v2/baseline_corrected/` |
| v2 manifest SHA-256 | see `results/v2/verification/v2_manifest.sha256` |
| Release tags preserved | `research-final-v1`, `presentation-final-v1`, `results-final-v1` (not moved) |

## Step board

| Step | Status | Notes |
|---|---|---|
| 00 | `PASS` | Verified freeze; re-verified after Step 01 |
| 01 | `PASS` | 01A corrected; 01B defect confirmed + harness fixed; historical demand timings `REQUIRES_RERUN`; 01C multi-k from deposits |
| 02–16 | `NOT_STARTED` | Not authorized |

## Blockers / disclosures

- Origin-scaling **demand_*** deposited timings cannot be reconstructed; marked `REQUIRES_RERUN` (no campaign launched).
- Per-state identity `L_k = Σ min(k,S_x)` not verifiable from compact deposits (summary stats only).
- Historical sealed `summary.json` / published T01/F03 remain mixed-horizon artifacts; corrected panels live only under `results/v2/`.
- Machine-local raw archives unchanged and not deleted.
- `tmp/` inventory: scratch present; compact deposits + external ZIPs are durable evidence.

## User decisions

- STEP 00 accepted; STEP 01 explicitly authorized.
- Dedicated research branch for checkpoint; no push unless separately authorized.
- Do not start STEP 02 until explicit authorization.
