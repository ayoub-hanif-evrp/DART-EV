# P3-R1 fresh early-window manipulation check

The pre-outcome freeze was committed at `b7c005687cf88db04251d56cf97569af3fb65121`. It records the three fresh demand and behavior seed pairs and the conditional schedule. This checkpoint applies to the `(1140,1440]` information window for a 1500 s decision. The earlier two-window protocol remains a failed developmental attempt. The speed cap, lanes, route panel, simulator binary and thresholds carry forward from that attempt.

| Independent draw | Shared full passages | Median paired U−R passage time (s) | Vehicle-second-weighted U/R speed | Gate |
|---|---:|---:|---:|---|
| r1pilot01 | 13 | +34.0 | 0.660 | Pass |
| r1pilot02 | 13 | +37.0 | 0.646 | Pass |
| r1pilot03 | 11 | +28.0 | 0.658 | Pass |

All three fresh draws clear the fixed 5-passage, +25 s and 0.80 criteria, above the required two draws. Six controls stopped at 1440 s and six matched controls continued to 3960 s. All 12 processes completed. The 27 declared lane limits matched the intended 9.723 m/s after activation and the original posted setting for 60 seconds after restoration at 3900 s. Lane permissions, paired pre-intervention states and event streams, and same-environment cutoff replay checks passed. No draw hit the teleport review criterion. The highest U incidence was 63 of 5998 departing background vehicles (1.050%), compared with 43 of 6000 (0.717%) in its paired recurring run. The controls consumed 126.1 s and 452,196,422 raw bytes. The original P3 controls separately used 176.6 s and 451,837,802 bytes.

## Entry cohort

This diagnostic follows witnessed entries in `(1140,1440]` through 3960 s. The primary manipulation gate uses a different set of observations defined by exits, as originally frozen.

| Draw | R entered / still on corridor at cutoff | U entered / still on corridor at cutoff | Entered and completed in both | Median paired increase (s) |
|---|---:|---:|---:|---:|
| r1pilot01 | 15 / 5 | 15 / 8 | 15 | +31.0 |
| r1pilot02 | 13 / 3 | 12 / 6 | 12 | +41.5 |
| r1pilot03 | 14 / 6 | 14 / 8 | 14 | +32.0 |

All 83 witnessed entry records subsequently reached the corridor exit by the continuing-control horizon without teleport contamination. The middle draw had one recurring-only entry in the window and a separately tracked intended user whose physical entry was unwitnessed. Including the late exits confirms a paired duration penalty in this entry cohort, with conditioning on physical entry in both arms for the comparison. The controls establish the planned early traffic contrast. Estimator effectiveness, realized delay on the EV routes and post-insertion traffic divergence require the conditional probe pilot.

The separate raw checker rebuilt the exact paired passage clocks, weighted speeds and gate classification from all 12 executions. It verified 141 archived members. The GitHub evidence uses numbered parts with an overall and per-part SHA-256. From the checkout, reconstruct and recheck the original raw controls with:

```text
python scripts/stage5_1_p3_review.py --assemble results/stage5_1/p3_r1/gate_archive_parts --archive p3_r1_gate_evidence.tar.xz
```

[Manipulation audit](../../results/stage5_1/p3_r1/manipulation_check.json) · [Standalone raw audit](../../results/stage5_1/p3_r1/independent_raw_control_audit.json) · [Entry cohort and vehicle IDs](../../results/stage5_1/p3_r1/entry_cohort.json) · [Gate archive parts](../../results/stage5_1/p3_r1/gate_archive_parts)
