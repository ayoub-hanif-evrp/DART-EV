# P5 independent P4 audit

**Verdict. VALIDATED for the frozen conditional simulation.** The full raw and numerical reconstructions found zero material discrepancies. The 20 synthetic draws support the registered interaction for the fixed origins, candidate paths and cutoff. The upper 95% interval endpoint is below the prespecified 30 s interpretation scale. Independent acceptance of P5 and separate authorization are required before manuscript preparation.

## Frozen evidence and execution

| Verification | Evidence |
|---|---|
| Complete raw archive | Rehashed 11,868,976,904 compressed bytes and all 12,151 indexed members. The embedded and external indices agreed and cover 54,829,077,772 uncompressed bytes. SHA-256 is `1e8c93f13ba1b5f04f7ce375a43dd25ceb2a7b7c600c4340c26d8a804ba1de66`. |
| Scientific lock | Lock commit `e32a76c3ea06d92eaa6e1594abbe2d06ea8e8885` and reviewed commit `6de4976bb97e1a54d14430219bc7c203a6005db5`. All 43 frozen file hashes matched. A Git history check found zero intervening edits to these paths during P4. The network, source demand and SUMO executable matched the pinned digests. |
| Draw generation and execution identity | All 20 generated inputs matched the locked demand jitter, ordered departure clocks and 6,000 original vehicle IDs and OD paths per draw. Effective SUMO seeds and inputs agreed across cases within draw, and the independent demand and behavior seed streams were distinct. The audit checked actual commands, configuration and output headers, including lock and forecast chronology. |
| Controls and probes | All 80 matched controls and 1,120 valid probes reconstructed from 10,880 run output files, each bound to both the archive index and its process manifest. The probe checks agree on original route identity, physical endpoints, motion and request-relative clocks, teleport and censoring evidence, and exact common predecision frame, event and cutoff records. No planned probe was invalid, teleported or censored. |
| Physical manipulation | The independently reconstructed control windows met the inherited descriptive criteria in 19/20 draws. The remaining draw is retained. No draw crossed the registered teleport review trigger. Activated and restored effective lane permissions match the intervention schedule. |
| Issued forecasts | All 5,600 method–route costs reconstructed from four historical records and 40 matched current-cutoff records. The audit also recovered 5,600 costs in each of the two registered support sensitivities, 2,000 corridor costs and the support counters. The forecast digest is `6d7ca36a27cb60cf04c97c02738a5bb91e9aaf50cc2526cd2e2cd222c0410a47`. The archived issuance precedes every probe run. |

The raw audit covers every route and control, including both tails of the measured distributions. The pre-existing intentionally censored and teleported toy cases exercise statuses absent from the valid P4 probe panel. Per-run keys, raw binding hashes and audited clocks are available for inspection independently of the summary verdict. [Archive audit](../../results/stage5_1/p5/full_archive_audit.json) · [Run ledger](../../results/stage5_1/p5/raw_run_ledger.csv) · [Physical audit](../../results/stage5_1/p5/raw_audit.json) · [Control reconstruction](../../results/stage5_1/p5/control_reconstruction.json) · [Forecast audit](../../results/stage5_1/p5/forecast_audit.json)

## Numerical reconstruction

The verifier takes the original immutable forecast values after validating them from the causal and historical inputs. It rebuilds feasible alternatives independently from the pinned lane, connector and route geometry. The oracle is the first or second ordered site minimum of experienced bounded request loss. It compares each method's selected routes, physical execution IDs, sites, minimax ties, loss and regret. Twelve analysis settings contribute 2,120 feasible arm cases and 10,600 method selections. Five thresholds contribute 53,000 method-case deadline checks. For 1,060 paired origin–draw cases, the same-arm oracle cancels from the historical-minus-current contrast at both component and combined levels. Categorical selections and deadline results matched exactly. The ledger records tolerances and the observed floating-point differences.

Let the within-arm benefit be the equal mean of historical minus current regret for the aggregate-speed and completed-traversal primitives. The primary interaction is the disrupted-minus-recurring difference in that benefit, averaged equally over the five origins within each draw. The independent unit is the paired demand and behavior draw. The t interval uses 19 degrees of freedom. The registered bootstrap resamples 20 draws with replacement, retains repeated draw multiplicities, and uses 10,000 repetitions and seed 524001. Its primary interval is [8.14, 14.34] s. [Numerical audit](../../results/stage5_1/p5/numerical_audit.json) · [Discrepancy ledger](../../results/stage5_1/p5/discrepancy_ledger.json) · [Full verified tables](../../results/stage5_1/p5/verified_tables.json)

| Estimate | Mean (s) | 95% paired draw t interval (s) | Interpretation |
|---|---:|---:|---|
| Two-site, 30% SOC primary interaction | +11.15 | [7.7532, 14.5468] | Confirmatory, SD 7.2578 s, positive in all 20 draws, 100/100 complete origin–draw pairs |
| Recurring benefit | +7.65 | [2.72, 12.58] | Decomposed prespecified effect, 100 cases |
| Disrupted benefit | +18.80 | [13.27, 24.33] | Decomposed prespecified effect, 100 cases |
| One-site interaction | −0.18 | [−3.78, 3.42] | Prespecified sensitivity, 100 pairs |
| Two-site minus one-site interaction | +11.33 | [6.16, 16.50] | Additional post-confirmatory exploratory contrast, positive in 19/20 draws |
| Exposed minus comparison origin interaction | +16.50 | [8.55, 24.45] | Additional post-confirmatory exploratory contrast, 40 versus 60 origin–draw pairs |

The two additional contrasts use within-draw subtraction. They describe the observed panel under the registered selections and exposure strata. Group comparison and choice size did not identify a causal effect of exposure assignment or redundancy.

| Origin | Primary interaction (s) | Pairs |
|---|---:|---:|
| 730160329 | +35.35 | 20 |
| 1499543106 | +6.75 | 20 |
| −588459076 | +11.55 | 20 |
| 1499539057 | +2.10 | 20 |
| 1499521291 | 0.00 | 20 |

Origin 730160329 contributes 35.35/55.75 = 63.4% of the net equal-origin interaction sum. This is concentration among the sampled origins. [Contrast table](../../results/stage5_1/p5/contrasts.csv) · [Draw effects](../../results/stage5_1/p5/draw_effects.csv) · [Claim-to-evidence matrix](CLAIM_EVIDENCE_MATRIX.md)

### Complete arithmetic check for one case

For draw `test01` at origin `1499539057`, the 30% SOC menu has five routes at three distinct sites. Each probe departed at the 1,500 s request time. Subtracting that time from physical arrival gives the request losses below. The 1,800 s cap leaves every listed loss unchanged. The issued route costs are displayed to two decimals. Route choice was checked using the original precision.

| Route | Site | Experienced R/U (s) | H-A | H-T | C-A R/U | C-T R/U | F0 |
|---|---|---:|---:|---:|---:|---:|---:|
| q19 | Afriquia | 798/803 | 679.53 | 728.95 | 697.12/727.89 | 669.17/671.84 | 496.63 |
| q20 | Afriquia | 908/907 | 1034.95 | 731.22 | 895.63/927.51 | 690.87/698.29 | 549.51 |
| q21 | Marina | 574/576 | 711.95 | 447.12 | 636.91/663.21 | 422.96/424.07 | 385.04 |
| q22 | Marina | 497/488 | 404.62 | 394.46 | 405.59/390.79 | 393.08/392.49 | 387.10 |
| q23 | Massira | 700/697 | 749.86 | 510.00 | 684.76/708.62 | 476.67/482.97 | 403.73 |

The eight distinct-site pairs have the second-lowest site minimum as their oracle, 700 s in R and 697 s in U. The frozen tie rule resolves equal predicted maxima by ordered site/path identity. H-A selects q19/q22 with experienced maxima of 798 and 803 s. H-T, C-A, C-T and F0 each select q22/q23 with maxima of 700 and 697 s. H-A regrets are 98 and 106 s, and the other four regrets are zero. The equal-primitive benefits are 49 and 53 s, giving a +4 s interaction. The selected-loss arithmetic gives `((803 − 697) − (798 − 700))/2 = 4` as well. At the 600 s deadline H-T predicts success in both arms, while its experienced two-site request and motion clocks both exceed 600 s. [Run ledger](../../results/stage5_1/p5/raw_run_ledger.csv) · [Archive file index](../../results/stage5_1/p4/full_archive_index.json)

## Interpretation and limits

- H-T is a competitive baseline. C-A's advantage over H-T is −15.27 s [−25.51, −5.03] in recurring traffic and +0.32 s [−10.81, 11.45] under disruption. C-T has the lowest observed disrupted mean regret at 23.69 s. Both current estimators have higher whole-route MAE than their historical counterparts in both arms. Historical estimators pool four training cutoff records. Current estimators use one matched current cutoff, with different effective support, pooling and fallback shares. The interaction compares the registered strategies. It cannot identify the isolated effect of information age. [Method comparison](../../results/stage5_1/p5/method_comparison.csv)
- The two approaches have the same mean experienced corridor penalty, +41.75 s. Short-approach draw SD is 16.97 s and long-approach draw SD is 61.59 s, a ratio of 3.63. Positive delays occur in 20/20 and 14/20 draws, respectively. Each of the six negative long-approach draw outcomes occurs despite positive C-A corridor forecasts for both matched routes. Physical entry occurs 143–159 s after the cutoff on the short approach and 450–783 s on the long approach. Geometry, queue evolution and route-specific traffic histories also vary by approach. [Corridor draw table](../../results/stage5_1/p5/corridor_draws.csv)
- At 8% SOC, connector-inclusive paths retain two-site feasibility at 1/5 unique origins and 20/100 paired cases. The external-only sensitivity gives 3/5 and 60/100. At 10% the values are 4/5 and 80/100 versus 5/5 and 100/100. Both geometry conventions retain 5/5 and 100/100 at 15% and 30%. Feasibility uses a distance-based engineering surrogate and a partial three-site inventory. Charging service and battery consumption were unmeasured. [SOC feasibility](../../results/stage5_1/p5/soc_feasibility.csv)
- The route outcomes are simulated counterfactuals starting from common observed predecision states. Traffic can evolve differently after each probe insertion. Set regret uses the maximum of two separately observed routes within the same frozen menu. This measures the penalty of the chosen set within that menu. Joint backup-route reliability, charging queues, station uptime, outage probabilities and real-world traffic effects are outside the evidence scope. [Publication wording and limits](CLAIM_EVIDENCE_MATRIX.md)

## Reproducibility and review

An isolated local clone of `beacc93bc12f121326487bb6b5160a0c10900703` started with a clean worktree. Eight actual SUMO 1.28.0 fixture processes passed all eight checks, including the deliberately censored and teleported probes, common predecision state, changed-seed trajectory and physical clock. Five compact tables and eight figure files regenerated with the committed hashes. The two checked-in map source tables also matched. The initial fixture attempt exposed a relative state-output path in the P5 wrapper. Its stderr was retained locally and the retry used the corrected absolute scratch path. The repository suite recorded 113 passes with the opt-in long SUMO smoke test deselected. [Clean-checkout record](../../results/stage5_1/p5/clean_checkout_audit.json)

Full raw verification uses the 11.87 GB archive and was conducted offline with zero new confirmatory runs. GitHub carries the checksum index and P4 raw witnesses for a registered subset. The clean clone regenerates the compact release from the verified numerical data. [Reproduction instructions](P5_REPRODUCIBILITY.md) · [Figures and sources](../../results/stage5_1/p5/figures/README.md) · [Conference and narrative notes](P5_NARRATIVE_AND_DTA.md) · [Frozen results manifest](../../results/stage5_1/p5/results_manifest.json)
