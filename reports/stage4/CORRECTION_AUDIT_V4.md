# Correction Audit V4

| Issue | Location | Old → New | Regression test | Evidence |
|-------|----------|-----------|-----------------|----------|
| Frozen departure retrospective | `experiment.py` / `sensitivities.py` `time_realized_factory` | All edges at `depart_t` → Stage4 `sequential_replay` advances clock; Stage3 mode preserved as `realized_frozen_departure` | `test_sequential_realized_uses_later_bin_not_departure_snapshot` | Dual columns `seq_*` vs `frozen_departure_*` |
| Horizon extrapolation | `_realized_tt` / `traverse` | Unlimited stale after last bin → censor when entry/arrival exceeds horizon | `test_horizon_censor_beyond_last_bin` | `seq_status=censored`; drainage horizon 7200 s |
| k-specific T_k | Stage3 reused k=2 choice for k=1 rows | `_choice_for_k` recomputes order statistic per k | `test_k_order_statistic_differs` | Separate k=1/k=2 rows |
| Fixed-pair worst loss | `worst_single_site_loss` only | Add `fixed_pair_worst_loss = max(t1,t2)` as primary Gate C metric | `test_fixed_pair_worst_is_max` | `fixed_pair_worst_s` column |
| H predicted fallback | Stage3 `rr if ok else pr` | Keep only sequentially evaluable union members | code review | H notes `bounded_hindsight_union_sequential_only` |
| Empty-path corrupt hash | `verify.py` `pass` | Fail with `path_hash_mismatch_empty` | `test_empty_path_corrupt_hash_fails` | FAIL on corrupt hash |
| Verify B1 with causal times | Stage4 smoke | Match policy cost field (FF for B1, causal for B3) | Gate V time_match | After fix |
| Drainage edgeData | `simulate.py` end=3600 only | Stage4 derived end=7200, no new demand | first-hour tt diff sample = 0 | `results/stage4/simulations/*/run_summary.json` |
| Workbook 441 vs 440 | `workbook_tti.py` | Documented; no force-drop | `workbook_row_audit.json` | 441 rows retained |
| `no_pred_chain` certified ok | `rcsp.py` | → `unresolved`, `certified=False` | code + cert audit | no false-ok |
| Enum path cap | `enumerate_best_path` | → `unresolved` | `test_enumerate_path_cap_is_unresolved` | not truncated-certified |
| Speed-integrated alt | `stage4/speed_integrate.py` | Piecewise bin speed integration | `test_speed_integrated_differs_*` | median Δ vs seq ≈ −14.6 s |

Stage 03 artifacts immutable. Old G4/G6 FAIL; Gate D FAIL unchanged (DART negative comparator only).
