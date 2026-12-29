# Package 3 physical conclusion

**Verdict:** `PACKAGE3_PHYSICAL_COMPLETE`

**Evidence:** `cases.json`, `outcomes.json`, `ablations.json`, `raw_readback.json`, `summary.json`, `traces.json.gz`, `results/verification/package3_physical_receipt.json`.  
**Protocol/lock:** `configs/physical_validation_package3.yaml` / `.lock.json` (sealed `2026-12-04T21:21:30Z` before outcomes).  
**Diagnosis:** `diagnosis_step8_rank2.md` (Step 8 deposits unchanged).  
**Predictor:** `historical_motion` retained (`change: none`). Reserve-buffer comparator **deferred**.

## Accounting

- Plans / predictions / valid outcomes: **56 / 56 / 56**; controls: **16**; independent raw readbacks: **56**.
- Seeds (disjoint from prior panels): `291001…291015` odd sequence; 8 paired draws (`test-01`…`test-08`).
- Same-SOC contract: **ok=True** on all 16 rank1/rank2 pairs (equal charge; distinct sites).
- Traffic: paired SUMO demand draws; Casablanca geometry observed; battery trajectories simulated; three approach proxies; charger queue unknown.

## Step 8 diagnosis (unchanged evidence)

- Four predicted-feasible rank-2 routes violated reserve by **14.818 / 37.050 / 71.069 / 71.069** Wh.
- Rank-1 vs rank-2 used **different** initial charges (`threshold_rank + signed 80 Wh`); not same-SOC backups.
- Ablations do not support switching the production predictor → retain `historical_motion`; no buffer tuned on held-out panels.

## Fresh panel (same predictor)

| Scope | n valid | Arrival MedAE (s) | Reserve FP | Joint notes |
| --- | ---: | ---: | ---: | --- |
| `rank1_same_soc` | 16 | 23.0 | 0 | joint TP8/FP0/TN8/FN0 |
| `rank2_same_soc` | 16 | **63.0** | **0** | all TN (both ranks infeasible at common SOC) |
| `rank1_deadline` | 8 | 35.5 | 0 | time FN=4 (conservative late predictions) |
| `ordinary_common_soc` R1/R2 | 4+4 | 25.5 / 49.0 | 0 / 0 | all TP |
| `near_reserve_stress` R1/R2 | 4+4 | 16.5 / 61.0 | 0 / **2** | stress over-represents borderline R2 |

Same-SOC replayed alternatives: modeled-feasible-both **0**, physically-feasible-both **0**, disagreement **0** (16 paired valid). At rank-1 near-threshold common charge, a second modeled/physical alternative was not jointly feasible in this panel.

## Scope / limitations

Desired outcomes met on this holdout for same-SOC rank-2 arrival MedAE (~63 s) and zero same-SOC reserve FP under the retained predictor. Near-reserve stress still shows rank-2 reserve risk (2 FP / 4). Not on-road validation; not a safety or zero-failure operational claim. The mathematical accessibility method was unchanged.
