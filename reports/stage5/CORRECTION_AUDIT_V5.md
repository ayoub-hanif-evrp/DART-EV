# Stage 5 correction audit (Prompt 05 V2 §3)

| Stage 4 / audit defect | Location | Correction | Module / test | Status |
|------------------------|----------|------------|---------------|--------|
| Probe dedupe loses second policy/role association | `stage4/probes.py` route key omits policy | Many-to-one `execution_key` vs `assignment_key`; join back all roles | `assignment_map.py`; `test_shared_path_*`, `test_join_outcomes_restores_all_roles` | **Implemented** |
| `worst()` on incomplete pairs after join loss | `probes.py` aggregation | Cardinality audit flags missing secondary; contrasts require finite both policies | `audit_cardinality`, `worst_pair_contrast`; `test_missing_secondary_*`, `test_nonfinite_contrasts_*` | **Implemented** |
| Join by policy label instead of trip key | Historical contrasts | Execution key includes scenario/seed/dep/origin/arrival/profile/hash/version | `build_assignment_table`; historical audit retained | **Implemented** |
| Inconsistent RCSP vs SUMO origin (end of edge vs pos 0) | Routing / probe geometry | Shared origin edge, `departPos=0`, origin in SUMO route, end-of-site arrival, initial-edge cost on estimates | `endpoints.py`; `test_endpoints_shared_origin_*` | **Implemented** |
| origin==site position mismatch | Edge conventions | `origin_equals_site` + `adjust_model_estimate_s` | `endpoints.py` | **Implemented** |
| Missing `tripinfo.teleported` treated as zero | `battery_parse` / summaries | `teleport_count=None` when absent; probe invalid if unknown or >0 | `teleport_audit.py`; `test_incomplete_trip_*`, `test_missing_tripinfo_not_zero_*` | **Implemented** |
| Background teleports while per-trip count zero | SUMO summary vs tripinfo | `parse_summary_teleport_max` separate from tripinfo | `teleport_audit.py` | **Implemented** |
| Probe teleport not invalidating outcomes | Probe QC | `classify_probe_completion` + `probe_teleport_invalid` | `teleport_audit.py` | **Implemented** |
| Unconditional holdout unseal | `stage4/freeze.py` | `holdout_guard` blocks when Gate C failed; CLI non-zero exit | `holdout_guard.py`, `freeze.unseal_holdouts`; `test_holdout_unseal_blocked_*` | **Implemented** |
| Gate V only on export, not reload | Witness integrity | `independent_validator.load_witness_table` + hash/time recompute | `independent_validator.py` | **Implemented** |
| Empty path / corrupt hash passed | `verify.py` (Stage 4 fix) | Regression retained | `test_empty_path_*`, `test_wrong_hash_*` | **Verified** |
| arrival−requested vs duration+delay | Probe timing | `verify_arrival_timing_identity` | `assignment_map.py`; `test_delayed_insertion_identity_*` | **Implemented** |
| Exact tie common path both policies | Paired contrasts | `worst_pair_contrast` exact zero | `test_paired_case_common_path_exact_tie` | **Implemented** |
| Configured horizon vs sparse bins | Stage 4 cases / edgeData | Documented in historical audit; no holdout release | `historical_audit.py` / `RESEARCHER_AUDIT_REPRODUCTION.md` | **Audited** (unchanged C FAIL) |
| Extreme panel Stage 3 worst duplicated | `extreme_probes.py` | Labeled diagnostic in historical audit | `historical_audit.py` | **Audited** |
| Sign agreement on nonfinite diffs | Legacy probe code | Excluded from `worst_pair_contrast` / finite filters | `test_nonfinite_contrasts_*` | **Implemented** |

Fresh campaign endpoint-corrected runs (`configs/stage5.yaml`, 216 primary cases) are **not** executed in this task; geometry and assignment contracts are frozen in code/tests for P0 execution.