# Historical and calibration audit (Stage 05)

## Historical Stage 04 reproduction

Independent reproduction is in `reports/stage5/RESEARCHER_AUDIT_REPRODUCTION.md` and `results/stage5/historical_audit/`.

| Quantity | Reproduced |
|----------|------------|
| Gate C finite pairs | 314/405 (77.53%) |
| Gate C median B1−B3 | +75.506 s |
| W/T/L | 237/10/67 |
| Corrected probe duration median | −1.0 s (16/2/18) |
| Corrected request-to-arrival median | −6.5 s (15/2/19) |
| Common sequential∩micro subset | 26 cases; sign agree 17/26 |

Stage 04 DESCRIPTIVE-ONLY and Gate C FAIL holdouts remain locked.

## Training / F5

- Seeds: 20261211, 20261212 × normal/rush_hour/night
- edgeData hashes differ across seeds (stochastic variation present; still not independent demand days)
- F5 field: 103595 bin cells, 36179 pooled edges; provenance in `results/stage5/training/f5_field/`

## Calibration

- Seed 20261213; 6 destinations from freeze (`1499537699`, …)
- Planned 54 cases; 432 role assignments; 302 unique executions
- Probe completion: 420/432 roles (97.2%)
- Labels: 293 unique completed routes → `calibration_labels.csv`
- F6 locked (`results/stage5/calibration/f6_locked.json`): **λ=200 veh·s, θ=60 s**, calibrated=true, complete fraction=1.0
- Default (50,180) dest-balanced MAE ≈ 83.2 s; selected (200,60) ≈ 79.9 s

## Leakage controls

- Test seeds 20261201/20261202 unused until after F6 lock commit `b4c413a`
- Calibration destinations disjoint from primary 12 and spatial 6
- Legacy Friday/Ramadan and Stage 04 spatial holdouts not unsealed
