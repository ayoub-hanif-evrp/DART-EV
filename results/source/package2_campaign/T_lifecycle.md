# Package 2 — corrected lifecycle and long-revision results

Ratio = baseline / DART-EV (larger favors maintained top-k). Timing contract `package1-corrected-v1`.

## Short scenario designs (16 designs × 3 reps = 48 ok)

| Comparator | Median ratio | p90 | Wins (>1) | Losses |
| --- | ---: | ---: | ---: | ---: |
| demand-driven | 1.763 | 2.868 | 46 | 2 |
| forward | 3.271 | 7.504 | 47 | 1 |
| index-rebuild | 0.860 | 1.244 | 10 | 38 |
| index-allsite | 0.812 | 1.099 | 7 | 41 |

Break-even observed: vs demand 46/48; vs rebuild 10/48; vs all-site 7/48.

## 100-revision update-only (4 workloads × 3 reps)

| Workload | Repair ms (median) | Rebuild ms (median) | Rebuild/repair |
| --- | ---: | ---: | ---: |
| sparse_local_U1 | 1,017 | 5,144 | 5.06 |
| larger_exposed_U2 | 1,306 | 5,575 | 4.27 |
| reopen_and_noop | 1,211 | 4,475 | 3.56 |
| mixed_local_broad | 32,622 | 36,551 | 1.04 |

Source: `results/verification/package2_campaign_receipt.json`. Zero threshold mismatches. Historical 1.5× goal miss retained separately.
