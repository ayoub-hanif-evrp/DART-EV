# Stage 2 Correction Protocol (frozen before comparative outcomes)

**Frozen UTC:** 2026-11-26T18:30:00Z  
**Config:** `configs/stage2.yaml`  
**Starting commit:** `329ee301c6b9652d4f7a95d28fee969c8fe08b67`  
**Stage 01 verdict (unchanged):** REVISE  

## Scope

Bounded corrective stage: fix causal information, selection-at-SOC, independent replay, gate semantics, inventory connector filtering, workbook labeling, and energy confounder disclosure. Re-run the original 84 development ODs under corrected semantics. Do not tune thresholds. Do not inspect holdout policy outcomes. Do not begin Stage 03.

## Preserved evidence

- All of `results/stage1/` and Stage 01 `reports/*` remain immutable.
- Manifest: `results/stage2/stage1_evidence_manifest.json`

## Frozen factors

| Factor | Value |
|--------|-------|
| Development ODs | Stage 01 sample, 84 ODs |
| Holdouts | 16 ODs + friday_prayer / ramadan_iftar locked |
| Departures | 900, 1500, 2100 s |
| Regimes | normal, rush_hour, night |
| k | 1, 2 |
| b | 5% usable |
| SOC grid | 5…100% as Stage 01 |
| Primary energy surrogate | α=0.117249 kWh/km, P_aux=0 (Stage 01 nonnegative fit; disclosed confounder) |
| Aux sensitivity | 0.3 / 0.8 / 1.5 kW engineering assumptions (not used to pass gates) |
| Inventory | documented partial; Dacia Type2-conservative filter |
| Causal info | persistence snapshot; completed intervals with end ≤ as_of; no along-route lookahead |
| Realized eval | containing interval; no nearest-future fill |
| Method label | snapshot_routing_not_exact_tdsp |
| G6 criterion | matched frontier within +10% of T; ≥1 pp SOC; ≥10% ODs |
| Gate thresholds | identical to Stage 01 |

## Decision rule (predeclared)

- **GO-ORIGINAL** only if corrected G1–G3 pass and G4–G6 jointly pass with energy signal > holdout MAE.
- If G6 fails but travel-time accessibility signal is strong → evaluate conditional **time-accessibility** branch (frozen criteria in stage2.yaml).
- Else **NO-GO** or **BLOCKED**.

## Amendments

None at freeze time. Post-outcome exploratory analyses must be labeled exploratory.
