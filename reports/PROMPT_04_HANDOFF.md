# PROMPT 04 HANDOFF — Confirmatory validation

**Final verdict: DESCRIPTIVE-ONLY**

Starting/reviewed commit: `3f3853c378f417d14d135a6849eb92354d3a60df`.  
Holdouts **locked** after Gate C fail. **Do not begin Stage 05** without supervisor authorization for a descriptive paper only.

---

## Gates

| Gate | Result | Notes |
|------|--------|-------|
| V | **PASS** | 2430/2430 witnesses; time_match 100% |
| P | **PASS** | 14/45 (≥20%); coverage 100% |
| C | **FAIL** | Median B1−B3 **+75.5 s**, 60% dests ≥60 s, but pair coverage **77.5% < 80%** |
| M | Formal +1 s / +5.6 pp | Material disagreement with ~75 s model (sign agree 61%) |
| H | **LOCKED** | Not unsealed after C fail |

## Corrected vs Stage 03 “78 s”

| Quantity | Value |
|----------|-------|
| Stage 03 frozen-field worst-loss median | +78.1 s |
| Stage 04 sequential fixed-pair median (complete pairs) | **+75.5 s** |
| Frozen primary-only paired median | ≈ +3.2 s |
| Matched SUMO probe median | **+1.0 s** |
| Extreme diagnostic: Stage3 median worst | ~7003 s |
| Extreme diagnostic: SUMO median max alt | **~285 s** |
| Extreme diagnostic: sequential median | ~798 s |

Regime sequential medians: normal +111 s, rush +119 s, night +32 s. Energy binding SOC 15–80%: **0%**. RCSP certification audit: **100%** unconstrained-time-feasible shortcuts (324/324). Speed-integrate − sequential median ≈ **−14.6 s**.

## Remaining audits completed (this completion pass)

- Stage 4 sensitivities (12 dest): SOC/margin/age/p_aux/CCS + outages + speed-integrate
- Extreme diagnostic probes (6 cases, 24/24 trips)
- Full figure set PNG/PDF/SVG + source tables
- RCSP `no_pred_chain` / enum cap → `unresolved`; cert audit
- Literature + live DTA deadline (31 Jan 2027)
- Clean-check import/CLI/path hygiene: **ok**
- pytest: suite green (1 skipped)

## Supported / unsupported

**Supported:** Descriptive accessibility variation under causal snapshots; non-binding energy at ordinary SOC; Stage 03 evaluator extremes are not physical journey times.  
**Unsupported:** Validated operational VOI; GO-ANALYSIS-VALIDATED; DART win; energy-routing novelty.

## Reproduce

`reports/stage4/REPRODUCIBILITY.md` — includes `sensitivities`, `extreme-probes`, `figures`, `clean-check`.
