# Stage 05 final scientific report

**Verdict:** `DESCRIPTIVE-ONLY`  
**Starting commit:** `51438b4eacb1f6b1c1e6b8ee54369a1d74e557c8`  
**Protocol freeze:** `7f8307c` · **Corrected F6 lock:** `3d33d51`

## Headline findings (corrected isolated probes)

Primary panel: 12 destinations × 3 regimes × 3 departures × 2 seeds = **216** cases; **1800/1800** role assignments completed; **1237** unique isolated SUMO trips.

| Estimator | Dest-balanced MAE (s) | Median AE (s) | Median bias (est−act, s) |
|-----------|----------------------|---------------|---------------------------|
| F0 | 199.9 | 192.5 | −192.5 |
| F1 | **361.6** | 133.7 | −117.0 |
| F4 | 140.6 | 125.3 | −125.2 |
| **F5** | **56.8** | **42.3** | −33.5 |
| F6 (λ=200, θ=60) | 62.3 | 43.0 | −29.1 |
| F2 (retrospective) | 446.0 | 128.9 | — |
| F3 (retrospective) | 158.5 | 148.9 | — |

- **Integrity:** PASS (100% finite k=2 pairs both seeds).
- **Diagnosis screen:** FAIL — F1 MAE ≫ 60 s on both seeds, but B3/F1 15‑min deadline disagreement only **5.1%** (<10% threshold).
- **Mitigation screen:** FAIL — F4/F6 improve on F1, but **neither beats F5** (historical baseline); bootstrap CI for MAE reduction vs F5 does not stay above zero.
- **Operational screen:** FAIL — B3 vs BH median request-to-arrival benefit **−6 s** (fresh aggregate information does not beat historical routing); BR vs BH median **0 s** on the 36-case subset.
- **Integrity accounting:** 1800/1800 role outcomes joined (`accounting_complete=true`).
- **Snap microscopic (P2):** 6/6 paired alternative-snap probes completed; median duration Δ **−22 s** (geometry uncertainty ≪ F1 MAE).
- **Figures:** four main panels regenerated (`fig01_study_map`, pred-vs-actual, `fig03_mechanism_primary_test`, `fig04_deadline_accessibility`) plus SOC CDF and snap-sensitivity supplements.
- **Critical SOC:** site SOC_min / SOC_fast medians ~0.37; none below 30% continuation SOC (energy non-binding under stated assumptions).
- **Interference:** batched probes material (median |Δ|≈524 s) → confirmatory runs isolated; tripinfo must be joined by `probe_id` (background-first-row bug fixed before final panel).

## Interpretation

Causal edgeData (F1) is a poor absolute travel-time field for these access paths, but deadline classification still often agrees because errors are large yet same-signed. A simple historical traversal field (F5) is the strongest causal predictor; reliability-weighted F6 and completed-traversal F4 do not deliver incremental accuracy beyond F5 on this frozen panel. Fresh causal routing (B3/BR) does not improve experienced accessibility over BH.

## Limitations

Partial Type2 inventory; synthetic SUMO demand replications (not independent demand days); street-edge charger proxies; two evaluation seeds; shared network for “spatial” edges; no live outages/queues; no field EV validation.

## Publication recommendation

Modest short paper / technical report as a **measurement-validation study with negative mitigation result**, after supervisor review. Not an algorithmic routing contribution. DTA 2027 short-paper deadline check: see `LITERATURE_POSITIONING_V5.md` (reverify live site before any submission).
