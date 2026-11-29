# Stage 8 independent audit

`scripts/stage8_audit.py` reconstructs the choices and physical decision labels separately from the production scorer. It independently checks draw-weighted residual medians, replay keys, forecast chronology, seed disjointness, the distinct-site threshold order statistic, missing-outcome bounds, exact interval areas, dense-grid checks, paired t intervals and whole-draw bootstrap resamples.

The source checks bind the historical cutoffs to raw no-probe observations on the first and last fresh draws. The raw route sample includes those draws, all failed or unknown runs and near-reserve cases. The independent SUMO reader compares physical state and event prefixes to each matched continuing control. The compact reader evaluates all issued decision rows against the frozen policy and computed physical outcome.

All test evidence is distinguishable from Stage 7 retrospective material. Model choices use training and validation only. Primary safe arrival and reserve violation rates use all assigned requests, including abstentions. Conditional breach rates separately use selected routes and show their known-status coverage and missing bounds. Confidence intervals use draws, with routes and SOC observations dependent within draws.

The interval bands on the continuous threshold curves are pointwise. Identification bounds from unknown route outcomes are reported separately from draw-level uncertainty. The supplemental `stage8_check_statistics.py` reader independently recomputes the capped-loss contrasts, chosen-route bootstrap denominators and joint verdict. The expanded seed check covers 343 tracked or prior engineering records and scans 191 distinct prior seed values. None coincide with the sealed Stage 8 namespace.

[Independent numeric audit](../../results/stage8/audit.json) · [Before-outcome forecast check](../../results/stage8/issue_precheck.json) · [Clean compact reproduction](../../results/stage8/reproduction.json)

The fresh audit passed for all 10,080 decisions and 60 raw probe witnesses. The fresh ledger contains 284 valid outcomes, three verified censors and one invalid teleport. All were retained. The independent supplemental arithmetic matched the verdict and 18 paired fresh comparisons, including capped loss and chosen-route breach uncertainty. [Supplemental check](../../results/stage8/audit_statistics.json)

A clean sparse checkout at audited commit `23fcb3d32a1d86a206937bf964cf4adec33077c2` reproduced 44 analysis, table, CSV and plotted files byte for byte. All six emitted PNGs were inspected. The regression suite passed 130 tests and skipped the one legacy opt-in test. Before and after checks matched 109 Stage 7 compact files, the prior P5/P6 hashes, and the Stage 7 full raw archive and member index hashes. The Stage 8 archive was re-read and verified across 3,121 members. [Reproduction](../../results/stage8/reproduction.json) · [Archive receipt](../../results/stage8/archive.json)
