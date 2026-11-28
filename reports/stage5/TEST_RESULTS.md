# Stage 05 test results

## Unit tests (executed)

```text
python -m pytest tests/test_stage5_corrections.py tests/test_stage5_estimators.py -q
.......................                                                  [100%]
```

- `tests/test_stage5_corrections.py` — assignment map, endpoints, teleport, holdout guard, timing identity
- `tests/test_stage5_estimators.py` — F0–F6 causality, empty bins, F4 n=0, F6 missing q, origin edge, ablations

## Integration / campaign checks

| Check | Result |
|-------|--------|
| Historical audit reproduction | PASS (Gate C / probe medians match) |
| Holdout unseal blocked | PASS (Gate C fail) |
| Interference batched vs isolated | Material (median \|Δ\|≈524 s) → isolated protocol |
| Calibration isolated probes | 432/432 roles; median duration ≈535 s |
| Primary isolated probes | 1800/1800 roles; 1237 unique; median duration ≈429 s; 0 negative request-to-arrival |
| F6 lock without test leakage | PASS (commit before primary) |
| Gates / analyze on primary | Executed → `DESCRIPTIVE-ONLY`; `accounting_complete=true` (1800/1800 joined) |
| Spatial isolated probes | 864/864 roles; 525 unique |
| Microscopic snap replay (6 cases) | PASS — 6/6 completed; median Δ −22 s |
| Publication figures (4 main + supplements) | Regenerated (`figure_manifest.json`) |
| Clean-clone worktree | See `CLEAN_CLONE_REPRO.md` / `.json` |

## Known fixed defect

`parallel_probes` initially used `tripinfo[0]` (background vehicle). Fixed to join by `probe_id` before confirmatory primary panel (`3d33d51`).

Integrity cardinality previously reported `outcome_rows_missing=1800` when auditing already-joined `role_outcomes`; fixed to treat `duration_s` as joined outcomes.
