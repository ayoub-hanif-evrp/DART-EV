# Claim → evidence matrix (Stage 05)

| Manuscript / report claim | File / filter | Denominator | Estimate | Uncertainty | Status |
|---------------------------|---------------|-------------|----------|-------------|--------|
| Stage04 Gate C 314/405, median +75.506 s | `results/stage5/historical_audit/historical_audit_summary.json` | 314 finite pairs / 405 planned | +75.506 s; WTL 237/10/67 | — | Supported (historical) |
| Corrected Stage04 probe median duration Δ −1 s | same + `corrected_probe_contrasts.csv` | 36 cases | −1 s; 16/2/18 | — | Supported (historical) |
| Corrected request-to-arrival median −6.5 s | same | 36 | −6.5 s; 15/2/19 | — | Supported (historical) |
| Primary integrity ≥90% | `results/stage5/gates_v5.json#integrity_gate` | 900 k=2 groups; 1800/1800 outcomes joined | 100% both seeds; accounting_complete | — | Supported |
| F1 dest-balanced MAE primary | `results/stage5/analysis/estimator_summary_primary_test.csv` | 1237 unique routes | 361.6 s | bootstrap in gates | Supported |
| F5 best causal MAE | same | 1237 | 56.8 s | — | Supported |
| F6 does not beat F5 | `gates_v5.json#mitigation_screen.F6` | same matched set | ΔMAE vs F5 −5.4 s | CI below 0 | Supported (negative) |
| F4 does not beat F5 | mitigation F4 | same | ΔMAE vs F5 −83.8 s | CI below 0 | Supported (negative) |
| Diagnosis screen PASS | gates | — | FAIL (disagree 5.1%<10%) | — | Unsupported as PASS |
| Mitigation screen PASS | gates | — | FAIL | — | Unsupported as PASS |
| B3 vs BH median ≥60 s benefit | operational | 216 common | −6 s | boot [−28, 6] | Unsupported |
| Energy non-binding at 30% SOC | `critical_soc_summary.json` | site thresholds | med SOC_min≈0.371 | — | Supported (modeled) |
| Snap sensitivity dominates traffic | snap summary + microscopic | 756 modeled; 6 micro | modeled median \|ΔT\|=0; micro median Δ −22 s | max modeled ~107 s; micro max \|Δ\| 31 s | Unsupported (does not dominate F1 MAE) |
| VALIDATED-MEASUREMENT-CONTRIBUTION | FINAL_DECISION | screens | DESCRIPTIVE-ONLY | — | Unsupported |
| Batched probes valid | interference_summary | 9 pairs | median \|Δ\| 524 s | — | Unsupported |

Scripts: `dart_ev.stage5.analyze`, `gates_v5`, `historical_audit`, `critical_soc`, `snap_sensitivity`, `interference`, `parallel_probes`.
