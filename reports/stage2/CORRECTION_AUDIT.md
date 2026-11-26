# Stage 2 Correction Audit

Starting commit: `329ee301c6b9652d4f7a95d28fee969c8fe08b67` (Stage 01 REVISE). Stage 01 results and reports preserved.

| Defect | File/function | Fix | Test | Before → After |
|--------|---------------|-----|------|----------------|
| Causal uses `begin <= t` | `traffic/costs.py` `_causal_tt` | Completed intervals only: `end <= as_of`; frozen `ForecastSnapshot` | `tests/test_traffic_costs_v2.py` | Interval 900–960 usable at 900 → only at ≥960 |
| Along-route lookahead | `traverse` causal | Snapshot frozen at departure; no advance of info | `test_causal_snapshot_frozen_no_lookahead` | Future bins along route usable → blocked |
| Retrospective nearest future | `_retrospective_tt` | Containing interval; age fallback flagged imputed | `test_realized_uses_containing_interval_not_nearest_future` | Borrowed future → no |
| Reserve always causal | `routing/reserve.py` | Mode + snapshot args | `test_cache_does_not_collide_across_sites` | Always causal → mode-aware |
| Continuation cache collision | `_CONTINUATION_CACHE` | Instance cache; key includes site_id, mode, energy, inventory | same | Wrong site_id possible → guarded |
| Dest edge double-count | `continuation_energy_to_site` | Score `path[1:]` | `test_continuation_skips_destination_edge_energy` | Full dest energy → skipped |
| Snap at segment start | `network/graph.py` `snap_xy_to_edge` | Projected along-edge position | `test_snap_uses_projected_position` | position=acc start → projected |
| Outgoing without legal turns | `build_passenger_graph` | Prefer passenger-legal connections | integration graph build | Unchecked → filtered when available |
| `w_combo` mixes units | `routing/paths.py` | Normalize by `time_scale_s` / `energy_scale_kwh` | `test_w_combo_normalized_and_unique_paths` | s+kWh → dimensionless |
| F at SOC=100% only | `pilot/run_v2.py` | F/H at each SOC; G6 frontier table | smoke pilot / `test_f_selects_at_low_soc` | Fixed route threshold → reselect |
| G6 unmatched minima | `pilot/gates.py` | `gates_v2.gate_g6_v2` matched scenario+departure | `test_g6_requires_matched_conditions` | Cross-regime min → matched |
| G1 soft (3 sims) | `_gate_g1` | Require all 5 + workbook | `test_g1_requires_all_five_and_workbook` | Soft pass → strict |
| G2 ok-only denom | `_gate_g2` | All development ODs | gates_v2 | Biased → full denom |
| G3 status==ok as replay | `_gate_g3` | Independent key-join replay | `independent_replay.py` | 7346/7560 claim → corrected |
| G4 key mismatch / T paths | `_gate_g4` | `G4_od_tt_fraction`; S geometry; energy vs MAE | gates_v2 | Silent default / T → fixed |
| G5 max not median | `_gate_g5` | Median across matched conditions | gates_v2 | max → median |
| Sites unfiltered by connector | `_load_sites` | `data/site_filter.py` Type2-conservative | `test_site_connector_filter_*` | 4 sites for Dacia → 3 |
| Workbook empty TTI | `traffic_workbook.py` | Multi-row header + numeric TTI detect | workbook_parse_v2.json | 0 → 3073 detected (still <73920) |
| P_aux=0 confounder | energy validation | Disclosed; aux sensitivity without gate-chasing | `energy/validation_v2.json` | Hidden → documented |

Original Stage 01 gate JSON left at `reports/OPPORTUNITY_AUDIT.json` / `results/stage1/gates_copy.json`.
