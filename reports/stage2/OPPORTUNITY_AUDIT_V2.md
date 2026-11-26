# Opportunity Audit V2

**Verdict: REVISE-TIME-ACCESSIBILITY**  
Stage 01 verdict unchanged: **REVISE**.

Machine-readable: `reports/stage2/OPPORTUNITY_AUDIT_V2.json`.

## Corrected gates (v2)

| Gate | Pass | Num/Den | Notes |
|------|------|---------|-------|
| G1 | PASS | 8/8 | All 5 sims + workbook required |
| G2 | PASS | 3 sites; 84/84 A2 coverage | Dacia Type2-conservative filter |
| G3 | PASS | 100 ODs; independent replay 600/600 | Key-join, not status==ok |
| G4 | FAIL | TT 73/84; energy median Δ **0.0** kWh | Energy ≪ MAE 0.130 (P_aux=0) |
| G5 | PASS | 40/84 | Median A2−A1 ≥ 0.25 kWh |
| G6 | FAIL | **0/84** | Max frontier SOC reduction ≈ 0.58 pp < 1 pp |

## Stage 01 vs Stage 02 gate counts

| Gate | Stage 01 | Stage 02 v2 |
|------|----------|-------------|
| G1 | PASS (soft) | PASS (strict) |
| G2 | 4 sites / 84/84 | **3** sites / 84/84 |
| G3 | 7346/7560 status==ok (invalid as independent) | 600/600 key-join match (sampled) |
| G4 TT | 66/84 | 73/84 |
| G4 energy | 0.014 kWh | **0.0** kWh (confounder exposed) |
| G5 | 40/84 (max agg) | 40/84 (median) |
| G6 | 0/84 unmatched | **0/84 matched frontier** |

## Original energy-routing hypothesis

**Failed.** Corrected causal information and F-at-SOC / frontier evaluation still show no actionable same-k SOC headroom (G6). Dynamic energy signal is not distinguishable from model error (G4 energy).

## Sample

84 development ODs from Stage 01 freeze; holdouts locked; primary profile; inventory `stage2_partial_v1`.
