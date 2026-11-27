# PROMPT 04 HANDOFF — Confirmatory validation

**Final verdict: DESCRIPTIVE-ONLY**

Starting/reviewed commit: `3f3853c378f417d14d135a6849eb92354d3a60df`.  
Stage 03 GO-ANALYSIS is historical only. Holdouts **locked** (no fishing). **Do not begin Stage 05** without researcher authorization for packaging a descriptive paper.

---

## Gates

| Gate | Result | Notes |
|------|--------|-------|
| V validity | **PASS** | 2430/2430 witnesses; time_match 100% |
| P phenomenon | **PASS** | 14/45 dests (≥20%); coverage 100% |
| C decision value | **FAIL** | Median B1−B3 **+75.5 s** & 60% dests ≥60 s, but pair coverage **77.5% < 80%** |
| M probes | Formal +1 s median / +5.6 pp success | **Material disagreement** with model (~75 s); sign agree 61% → operational savings unsupported |
| H holdout | **LOCKED** | Not unsealed after C fail |

## Corrected vs Stage 03 “78 s”

| Quantity | Value |
|----------|-------|
| Stage 03 reported median (frozen-field worst-loss) | +78.1 s |
| Stage 04 sequential fixed-pair median (complete pairs) | **+75.5 s** |
| Stage 04 frozen primary-only paired median | ≈ **+3.2 s** |
| SUMO matched-policy probe median | **+1.0 s** (18/18/18) |

Regime sequential medians: normal +111 s, rush +119 s, night +32 s. Energy binding at SOC 30%: **0%**. B3 vs B2 median +12.9 s (limited route-choice add-on); B2 vs B1 median 0.

## What ran

- Freeze + overlap audit (11/45 dest overlap; 3 unseen holdout dests)
- Drainage SUMO 7200 s × 5 scenarios (first-hour Δtt = 0 vs Stage1)
- Corrected development 45×3×3; paths + sequential replay + censoring
- Extreme-leg audit; workbook 441-row audit
- Matched B1/B3 probes 132/132 completed
- Figures under `results/stage4/plots/`
- pytest: suite green (1 skipped integration as before)

## Supported / unsupported claims

**Supported:** Descriptive accessibility variation under causal snapshot info on Casablanca-SUMO; energy budget largely non-binding; Stage 03 evaluator defects corrected and documented.  
**Unsupported:** Validated operational decision benefit; GO-ANALYSIS-VALIDATED; DART method win; energy-routing novelty; citywide charger census.

## Stage 05 recommendation

Supervisor-optional **descriptive short paper / methods note** only. Do **not** authorize method-superiority Stage 05 packaging aimed at DTA acceptance of a validated VOI claim.

## Reproduce

See `reports/stage4/REPRODUCIBILITY.md`. Key paths: `configs/stage4.yaml`, `results/stage4/`, `reports/stage4/DECISION_GATES.json`.
