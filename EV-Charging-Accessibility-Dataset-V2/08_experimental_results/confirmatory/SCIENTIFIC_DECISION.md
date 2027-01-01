# Flagship Phase 2 — scientific decision

**Decision:** `POSITIVE_SCOPED`

Exact index shows multi-trace advantage on named strata against listed baselines; not universal. Losses/ties retained.

## Correctness

- Rows ok: 300/300 (completion 1.000)
- Threshold mismatches (trace,rep): 0
- Failed workers: 0

## Per-stratum median paired ratios (baseline / index-topk)

| Stratum | n | index ms | rebuild | demand | selective | snapshot | fastest/index |
|---|---:|---:|---:|---:|---:|---:|---:|
| mixed_local_broad | 6 | 24756.607 | 0.960 | 1.268 | 1.605 | 0.768 | 0.768 |
| nonrepeating_local | 6 | 572.161 | 2.293 | 19.474 | 1.831 | 19.284 | 1.595 |
| origin_sensitivity | 6 | 436.543 | 1.080 | 10.658 | 1.460 | 1.303 | 1.080 |
| repeating_local | 6 | 434.723 | 0.998 | 20.273 | 1.378 | 1.433 | 0.998 |
| short_reopen_noop | 6 | 487.664 | 1.008 | 5.100 | 1.425 | 1.570 | 1.008 |

## Strong / loss notes

- strong: mixed_local_broad: median ≥1.60× vs selective-demand
- strong: nonrepeating_local: median ≥19.47× vs demand-maintained
- strong: nonrepeating_local: median ≥1.83× vs selective-demand
- strong: origin_sensitivity: median ≥10.66× vs demand-maintained
- strong: origin_sensitivity: median ≥1.46× vs selective-demand
- strong: repeating_local: median ≥20.27× vs demand-maintained
- strong: repeating_local: median ≥1.38× vs selective-demand
- strong: short_reopen_noop: median ≥5.10× vs demand-maintained
- strong: short_reopen_noop: median ≥1.43× vs selective-demand
- loss: mixed_local_broad: rebuild faster (median ratio 0.960)
- loss: mixed_local_broad: corrected snapshot-cache faster (median ratio 0.768)
- loss: repeating_local: rebuild faster (median ratio 0.998)

## Limitations

- Principal units are independent traces (n=6/stratum target), not timing reps.
- Two timing repetitions only; uncertainty remains large.
- Casablanca primary; InTAS is compact matched panel, not isolated confirmatory.
- Snapshot comparator uses fair scenario digests; retain if faster.

## Side panels

- InTAS: `ok` (Compact same-process panel for algorithmic generalization; not isolated-process )
- Application: deposited under `results/flagship/application/`

STOP after Phase 2 — await independent scientific review. No Phase 3 manuscript.
