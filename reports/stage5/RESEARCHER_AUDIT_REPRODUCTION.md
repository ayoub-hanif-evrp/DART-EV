# Stage 04 researcher historical audit — independent reproduction

Generated UTC: `2026-11-27T22:07:10.286434+00:00`

Artifacts: `results/stage4/development_cases.csv`, `development_paths.csv`, `probes/development/{probe_results,probe_contrasts,probe_plan}.json/csv`, simulation metas, `extreme_probe_summary.json`. Machine-readable outputs: `results/stage5/historical_audit/`.

## 1. Gate C (development k=2 sequential fixed-pair)

| Metric | Reproduced | Researcher target |
|--------|------------|-------------------|
| Finite B1/B3 pairs | **314/405** (77.5309%) | 314/405 (77.5309%) |
| Median B1−B3 (s) | **75.506125** | 75.5061 |
| W/T/L | **[237, 10, 67]** | [237, 10, 67] |
| B3 vs B2 median (s) | **12.906030** | 12.9060 |
| B2 vs B1 median (s) | **0.000000** | 0.0 |

Pair coverage ≥80%: **False** (Gate C fail unchanged if median/coverage criteria unmet).

## 2. Microscopic probe panel (12 dest × 3 regimes, dep=1500 s)

### Join and role recovery

- Planned role assignments (paths): **144** (researcher: 144)
- Unique SUMO trips in plan/results: **132** / **132** (researcher: 132)
- Join key: `(case_dest, scenario, departure_s, site_id, path_hash)` — not policy alone
- Reconstructed trip rows: **144**; missing after join: **0**
- Cases (dest×scenario) with **both policies** each having both roles **before** join (raw results): **24** / 36 (target 24)
- Policy×case groups with both roles **after** reconstruction: **72** (target 72 = 36×2)
- B3 groups with only one stored role in raw results: **12** (target 12)
- Late departures (`depart_actual` > requested): **78** (target 78)

### Corrected B1−B3 worst fixed-pair (rejoined roles)

**Trip duration** (max of primary/secondary `duration_s`):
- Median **-1.0000** s; mean **14.1667** s; W/T/L **[16, 2, 18]** (target median −1.0, W/T/L [16,2,18])

**Arrival minus requested** (max of `arrival_actual − departure_s` per role):
- Median **-6.5000** s; mean **6.0000** s; W/T/L **[15, 2, 19]** (target median −6.5, W/T/L [15,2,19])

15‑min deadline success: B1 **33/36**, B3 **35/36** (target 33/36 and 35/36).

Superseded Stage 04 stored contrasts (`probe_contrasts.csv` / `probe_summary.json`): median Δ **1.0000** s, W/T/L **[18, 0, 18]** (reported +1 s / 18-0-18 — artifact of deduplicated routes and `worst()` on incomplete pairs).

## 3. Common subset: sequential vs microscopic (finite sequential B1/B3)

- Cases with both finite sequential and reconstructed microscopic contrasts: **26** (target 26)
- Median sequential Δ (B1−B3): **1.1694** s (target +1.1694)
- Median microscopic duration Δ: **-2.0000** s (target −2.0)
- Median microscopic arrival−requested Δ: **-7.0000** s (target −7.0)
- Sign agreement (duration): **17/26** (65.38%)

Do not compare Gate C median (~75 s over 314 development pairs) with the 36-probe microscopic median; cohorts differ.

## 4. Horizon metadata (configured vs parsed edgeData)

Configured `total_horizon_s`: **7200.0** (run summaries report `end_s=7200`).

| Scenario | `cost.horizon_end_s()` | Last bin begin | Cases `horizon_s` | `run_summary.end_s` |
|----------|------------------------|----------------|-------------------|---------------------|
| normal | 4500.0 | 4440 | 4500.0 | 7200 |
| rush_hour | 6660.0 | 6600 | 6660.0 | 7200 |
| night | 4500.0 | 4440 | 4500.0 | 7200 |

Development replay uses `min(7200, horizon_end_s())`; sparse parser/`horizon_s` in cases reflect **observed** cost coverage, not SUMO wall clock alone.

## 5. Extreme diagnostic panel

- Extreme panel copies Stage-03 outcome-selected worst_s onto each policy row; SUMO and Stage-04 sequential max differ materially. Diagnostic only.
- Cases with identical `stage3_worst_s` on B1 and B3 rows: **6/6**
- Median SUMO max **284.5** s vs Stage‑03 worst **7002.89** s vs Stage‑04 seq max **797.86** s

## Reproduction deltas

- `gate_C_finite_pairs`: OK — actual `314`, target `314`
- `gate_C_median`: OK — actual `75.5061250753603`, target `75.5061`, Δ=0
- `gate_C_wtl`: OK — actual `[237, 10, 67]`, target `[237, 10, 67]`
- `probe_median_duration`: OK — actual `-1.0`, target `-1.0`, Δ=0
- `probe_wtl_duration`: OK — actual `[16, 2, 18]`, target `[16, 2, 18]`
- `probe_median_arrival_requested`: OK — actual `-6.5`, target `-6.5`, Δ=0
- `common_subset_n`: OK — actual `26`, target `26`
- `late_departures`: OK — actual `78`, target `78`
- `both_policies_complete_before`: OK — actual `24`, target `24`
- `both_roles_after_policy_groups`: OK — actual `72`, target `72`

All mismatches are reported without forcing Stage 04 files to match researcher rounding.