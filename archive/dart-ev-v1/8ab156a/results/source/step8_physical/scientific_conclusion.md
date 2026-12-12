# Step 8 scientific conclusion (both ranks + near-deadline)

**Verdict:** `STEP8_PANEL_COMPLETE`

**Panel:** 6 paired demand seeds `290001…290011`, 2 arms, scopes `rank1` / `rank2` / `rank1_deadline` → 36 planned probes, **36 valid**, 12 matched controls, **36/36 independent raw readbacks**. Lock sealed `2026-12-04T17:44:26Z`. Traffic independence: paired demand draws.

## Rank 1 (selected-witness timely prediction)

- Arrival MedAE **29.5 s**, MAE 38.3 s, p90 AE 98.8 s; margin MedAE **31.1 Wh**, MAE 48.1 Wh.
- Joint confusion **8/0/4/0**; false feasible among predicted feasible **0**.
- Actual late under the indexed horizon: **0** (timely by construction of that horizon).

## Rank 2 (same initial state; distinct sites; availability-change arm)

- All 12 sealed pairs have **distinct** rank-1/rank-2 station IDs.
- Arrival MedAE **63.0 s**, margin MedAE **53.4 Wh** (larger errors than rank 1 on this panel).
- Joint **4/4/4/0**; false feasible among predicted feasible **0.5** (4 FP). Remaining false-feasible cases are reported, not hidden.
- These probes are alternatives from the same initial state, not sequential trips from rank 1.

## Near-deadline stress (`rank1_deadline`)

- Same sealed rank-1 route and SOC; deadline = predicted arrival ± 12 s before outcomes.
- Actual late: **6/12**; predicted late: **8/12**. Late class is supported under this sealed stress, not under the indexed horizon.
- Time confusion: TP 4 / FP 0 / TN 6 / FN 2. Joint false-feasible among predicted feasible is undefined (no predicted-feasible joint positives under this tight deadline cohort).

## Ablations / reserve buffer / priors

- Ablation predictors recomputed on sealed routes only (216 rows); no extra SUMO for predictor-only comparisons.
- Reserve-buffer comparator: **deferred** (no separate development-only calibration sealed; test set not used to tune).
- Historical 144-route two false-feasible outcomes remain visible and are not overwritten.
- Existing 144-route and 32-probe deposits unchanged.
