# Flagship Phase 2 confirmatory protocol — FROZEN

**ID:** `flagship-confirmatory-phase2-v1`  
**Protocol SHA-256:** `74b37b7590db74701e014c13e9bfb0d351cca146c61d606db28827b1d2e77de4`  
**Holdout traces:** `configs/flagship/holdout_traces_phase2.json` (SHA-256-stable seeds; not builtin `hash`)  
**Status:** executed — see `results/flagship/confirmatory/`

## Design (as frozen)

| Item | Value |
|---|---|
| Networks | Casablanca confirmatory (isolated process); InTAS compact matched panel |
| Strata | repeating_local; nonrepeating_local; mixed_local_broad; short_reopen_noop; origin_sensitivity |
| Traces | 6 independent holdouts/stratum (`flagship-h2-*`) |
| Revisions | 100 long; 20 short; 50 origin-sensitivity; prefixes 1/5/10/25/50/100 |
| Methods | index-topk, index-rebuild, demand-maintained, selective-demand, snapshot-cache |
| Service | identical threshold-only queries; k=2; budget 300 s; step 5 s |
| Origins | 4 primary; sensitivity {1,4,8} |
| Timing reps | 2 isolated processes; method order shuffled per (trace,rep) |
| Jobs | 30 traces × 5 methods × 2 reps = **300** |
| Fail-closed | threshold mismatch vs rebuild reference; worker failure stops campaign |
| Wall budget | 6 h authorized |

## Stopping / integrity notes

1. OnlineIndex revision sync after `append_isolates` (mixed state expansion) — bounded correctness repair.
2. Builtin `hash` seed bug discovered mid-campaign; contaminated partial archived under `archive_partial_hash_incident/`; full restart with SHA-256 seeds.
3. Operational worker timeout floor 600 s (frozen soft timeout remains 180 s in protocol YAML).
4. Scientific criteria not changed after observing holdout results.

## Deposits

- Raw: `results/flagship/confirmatory/rows.jsonl`
- Manifest: `execution_manifest.json`, `protocol.sha256`
- Analysis: `ANALYSIS.json`, `SCIENTIFIC_DECISION.md`, `T_confirmatory_ratios.md`
- InTAS: `results/flagship/confirmatory/intas/`
- Application: `results/flagship/application/`
