# Stage 8 independent audit

`scripts/stage8_audit.py` reconstructs the choices and physical decision labels separately from the production scorer. It independently checks draw-weighted residual medians, replay keys, forecast chronology, seed disjointness, the distinct-site threshold order statistic, missing-outcome bounds, exact interval areas, dense-grid checks, paired t intervals and whole-draw bootstrap resamples.

The source checks bind the historical cutoffs to raw no-probe observations on the first and last fresh draws. The raw route sample includes those draws, all failed or unknown runs and near-reserve cases. The independent SUMO reader compares physical state and event prefixes to each matched continuing control. The compact reader evaluates all issued decision rows against the frozen policy and computed physical outcome.

All test evidence is distinguishable from Stage 7 retrospective material. Model choices use training and validation only. Primary safe arrival and reserve violation rates use all assigned requests, including abstentions. Conditional breach rates separately use selected routes and show their known-status coverage and missing bounds. Confidence intervals use draws, with routes and SOC observations dependent within draws.

[Independent numeric audit](../../results/stage8/audit.json) · [Before-outcome forecast check](../../results/stage8/issue_precheck.json) · [Clean compact reproduction](../../results/stage8/reproduction.json)
