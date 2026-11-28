# P3 manipulation check

**Decision `STOP_MANIPULATION_FAILED`.** The frozen slowdown met the replication requirement at 1440 s and failed it at 2040 s. P3 stopped after the matched no-probe controls. An intervention revision requires researcher authorization. The ten-draw confirmatory design remains provisional.

The independent reviewer accepted P2 at `3ef5f139b374bf34a4b1ca879a36eba6f452e4ba`. The gate and estimand amendment were committed at `352c15c820f55f71dc799af0e9786043857e1408` before any P3 outputs. Both the original analysis and a separate raw-record implementation reproduce the decision below.

## Prespecified decision

Three fixed pilot traffic draws each produced recurring (R) and disrupted (U) controls. SUMO replayed each condition from time zero with the matched demand and seed. Each of the two 300 s decision windows required at least two of three draws with at least five shared physical full-corridor passages, a median paired U−R duration of at least 25 s, and a U/R ratio of vehicle-second-weighted corridor speed of at most 0.80. Pairing used exact vehicle IDs with a witnessed physical corridor traversal and a completed travel clock in both arms. The entire paired duration includes internal junction time. The analysis excludes teleport-affected and unverifiable passages and retains condition-specific counts in the compact audit. This estimates the duration contrast for vehicles observed to finish in both conditions within the respective cutoff window.

| Cutoff (s) | Draw | Shared passages | Median U−R duration (s) | U/R speed | Frozen criterion result |
|---:|---|---:|---:|---:|---|
| 1440 | pilot01 | 12 | +41.5 | 0.624 | Pass |
| 1440 | pilot02 | 10 | +36.5 | 0.629 | Pass |
| 1440 | pilot03 | 10 | +34.0 | 0.723 | Pass |
| 2040 | pilot01 | 14 | +3.5 | 0.973 | Duration and speed fail |
| 2040 | pilot02 | 13 | +21.0 | 1.168 | Duration and speed fail |
| 2040 | pilot03 | 14 | +36.0 | 0.831 | Speed fails |

Support passed in all six draw-windows. At 2040 s, the recurring speeds ranged from 4.05 to 4.84 m/s under an unrestricted posted speed of 27.78 m/s. All three recurring means were already below the intervention cap of 9.723 m/s. Over that window, the reported halting shares were lower in U on all three draws and the observed discharge counts were higher in U (43 vs 35, 43 vs 33, and 41 vs 34). The disjoint reference corridor had median paired changes of −2 to +2 s across the six draw-windows, with seven or eight matched passages per comparison. These observations describe the compound traffic response to the cap and do not identify a mechanism. Full-passage pairing cannot measure effects for vehicles unfinished in either arm by the cutoff. The six windows describe three synthetic realizations and cannot support a population-level effect estimate.

## Physical intervention and control integrity

SUMO records verify the intervention on nine edges and all 27 declared lanes over 781.27 m. TraCI changed the posted speed from 27.78 to 9.723 m/s at 1020 s and maintained the reduced setting at every recorded step until 3900 s. The continuing U controls restored every original limit at 3900 s and verified the setting for the remaining 60 s of observation. Lane permissions matched the original permissions. This is observed restoration of the posted settings. The recovery of traffic conditions was outside the measured gate.

| Draw | R vehicles with a teleport / departures | U vehicles with a teleport / departures | Frozen background flag |
|---|---:|---:|---|
| pilot01 | 16 / 5998 | 19 / 5998 | Clear |
| pilot02 | 6 / 5998 | 6 / 6000 | Clear |
| pilot03 | 15 / 5998 | 16 / 5999 | Clear |

The largest U vehicle teleport rate through 3900 s was 0.317%. The background review flag would be raised by rates above 2% or an increase above one percentage point in at least two draws. Zero draws were flagged. R/U pre-intervention state and arrival/departure event streams matched exactly. Stopped and continuing controls with the same environment matched at each cutoff. Reported seeds and SUMO version were read from the raw simulator headers and checked against the execution plan. Mechanisms that could affect post-insertion divergence remain untested because these runs had no probes.

## Execution and evidence accounting

| Process group | Planned or ceiling | Executed | Valid | Censored | Invalid | Missing or unexecuted |
|---|---:|---:|---:|---:|---:|---|
| Matched controls stopped at cutoffs | 12 | 12 | 12 | 0 | 0 | 0 missing |
| Continuing matched controls | 6 | 6 | 6 | 0 | 0 | 0 missing |
| Core route probes | 336, conditional | 0 | 0 | 0 | 0 | 336 gated off |
| Mechanism diagnostics | 24 maximum, conditional | 0 | 0 | 0 | 0 | All gated off |

The controls used 176.6 s of wall time and 451,837,802 raw bytes on the execution host, within the three-hour and 18 GB limits. The core and diagnostic budgets remain unused. No stage 5.1 confirmatory demand or predictions were generated, and no confirmatory outcomes were inspected. The P3 gate provides no empirical estimates of factorial prediction error, regret, deadline accessibility, decision diversity, exposure-group contrasts, connector and SOC sensitivity, draw-level precision, or post-insertion divergence. A final experimental protocol lock requires a successful, independently reviewed pilot.

## Selected losses and causal checks

The pre-outcome amendment preserves the P2 primary regret estimand and records how to independently compute the historical-minus-current difference from each estimator's two selected route losses. The common oracle cancels algebraically within a case. The supplementary coverage rule requires known selected losses in each factorial cell and environment, including cases where an unselected route prevents exact oracle identification. The implementation reuses shared unknown route losses when computing contrast bounds and records distinct denominators for complete oracle, known selected losses, and planned feasible cases. Synthetic regression tests check the cancellation and bounds, including comparison against enumerated losses. Empirical agreement and denominators require authorized probe outcomes.

Cutoff tests exclude future and straddling aggregation bins and passages completed after a cutoff. An independent raw implementation reconstructs the paired passages and weighted speeds from the archived vehicle route, trip and interval outputs. It checks exact matched IDs and durations, verifies control manifests and event traces, and recomputes the frozen gate. Representative estimator prediction reconstruction remains unevaluated. Suite result was 102 passed with one opt-in historical long SUMO test skipped. The 18 P3 runs were executed separately in SUMO.

## Review files

| Evidence | Path |
|---|---|
| Pre-outcome gate and mathematical amendment | [P3_GATE_AND_ESTIMAND_AMENDMENT.md](P3_GATE_AND_ESTIMAND_AMENDMENT.md) and [stage5_1_p3_gate.yaml](../../configs/stage5_1_p3_gate.yaml) |
| Per-draw manipulation rows and detailed observations | [manipulation_windows.csv](../../results/stage5_1/p3/manipulation_windows.csv) and [manipulation_check.json](../../results/stage5_1/p3/manipulation_check.json) |
| Standalone verification and independent results | [stage5_1_p3_review.py](../../scripts/stage5_1_p3_review.py) and [independent_raw_control_audit.json](../../results/stage5_1/p3/independent_raw_control_audit.json) |
| Complete no-probe simulator inputs and records | [Archive parts and per-part checksums](../../results/stage5_1/p3/archive_parts) and [review_evidence_index.json](../../results/stage5_1/p3/review_evidence_index.json) |
| Machine-readable phase status | [status.json](../../results/stage5_1/p3/status.json) |

The archive includes the 18 runs' original SUMO commands, raw event traces, edge and lane aggregates, vehicle routes and trips, sampled intervention records, execution manifests and seeded synthetic demand. Its index records each payload member's byte count and SHA-256. The external index also records the overall archive hash. From a checkout, the command below checks each numbered part, reconstructs the archive, and verifies the raw evidence. It needs Python 3.11 or newer and about 452 MB of temporary storage. Use the pinned network hash and source DOI in the archived plan and attribution manifest for network provenance when replicating SUMO runs.

```text
python scripts/stage5_1_p3_review.py --assemble results/stage5_1/p3/archive_parts --archive p3_control_evidence.tar.xz
```

Independent review can reproduce the disruption decision without estimator outcomes. Any intervention redesign and further simulation require renewed researcher authorization.
