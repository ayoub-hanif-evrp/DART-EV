# Confirmatory revision-count correction

The Phase 2 confirmatory traces do not all contain 100 revisions.

From `configs/flagship/holdout_traces_phase2.json` and `results/flagship/confirmatory/rows.jsonl`:

| Stratum | Traces | Revisions per trace |
| --- | ---: | ---: |
| repeating_local | 6 | 100 |
| nonrepeating_local | 6 | 100 |
| mixed_local_broad | 6 | 100 |
| short_reopen_noop | 6 | 20 |
| origin_sensitivity | 6 | 50 |

Each stratum has 60 deposited rows (6 traces × 5 methods × 2 timing repeats). Summaries that describe the confirmatory campaign as uniformly 100 revisions are incorrect for `short_reopen_noop` and `origin_sensitivity`. Deposited timings are unchanged.
