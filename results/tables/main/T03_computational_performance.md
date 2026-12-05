# Causal update performance

| Change | Boundary | Pairs | Draws | DART-EV median / p90 (ms) | Full rebuild median / p90 (ms) | Paired speed ratio [95% interval] | Rebuild faster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Broad | After discovery | 25 | 5 | 26.4 / 163.6 | 110.0 / 388.1 | 2.40 [0.82–6.98] | 7/25 |
| Broad | Full pipeline | 25 | 5 | 297.8 / 1,010.3 | 390.5 / 1,493.7 | 1.31 [0.95–1.59] | 7/25 |
| Local | After discovery | 50 | 5 | 1.8 / 12.8 | 13.8 / 358.7 | 0.92 [0.79–166.13] | 25/50 |
| Local | Full pipeline | 50 | 5 | 3.3 / 18.8 | 20.8 / 361.4 | 1.02 [0.85–94.80] | 21/50 |

Missed the 1.5-fold local end-to-end goal with lower endpoint above one. The historical 1.13-fold result used a separate offline workload. Online rows include each repeat’s field work. Upstream observation acquisition and input loading are excluded. Historical sealed fair campaign (108 jobs, 105 ok, 3 resource_limit, 0 mismatches): lifecycle medians on-demand 1.239, forward 2.119, rebuild 1.000. **Package 1 amendment:** the 1.239× / 2.119× lifecycle ratios are **INVALID as equal-service evidence** (timing defects A–D; `docs/timing_contract_correction.md`). Historical 1.5× goal remains missed. Unequal-service headlines are not confirmatory.

# Package 2 short equal-service lifecycle ratios (baseline / DART-EV)

| Comparator | Run median | Run p90 | Run wins | Design median | Design wins |
| --- | --- | --- | --- | --- | --- |
| Maintained demand (primary) | 0.978 | 1.413 | 23/48 | 0.955 | 6/16 |
| Fresh-graph demand | 1.672 | 2.829 | 47/48 | 1.784 | 16/16 |
| Forward search | 3.459 | 6.948 | 48/48 | 3.263 | 16/16 |
| Full rebuild | 0.909 | 1.142 | 14/48 | 0.913 | 4/16 |
| All-site maintain | 0.839 | 1.190 | 10/48 | 0.878 | 3/16 |

Short-panel primary comparator is demand-driven search on a maintained graph. Design-level = median of 3 repeats within each of 16 scenario designs, then across designs. Short-panel verdict `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`.

# Package 2 100-revision matched panel (amendment long-revision-demand-maintained-v1)

| Workload | Rebuild/repair update-only | Demand-maintained/repair update-only | Demand-maintained/repair full lifecycle | Rebuild/repair full lifecycle | Mismatches |
| --- | --- | --- | --- | --- | --- |
| Sparse local | 5.70 | 0.34 | 9.70 | 3.91 | 0 |
| Larger exposed | 6.75 | 0.17 | 10.40 | 4.14 | 0 |
| Reopen / no-op | 5.52 | 0.45 | 8.16 | 3.26 | 0 |
| Mixed broad | 1.29 | 0.79 | 1.49 | 1.29 | 0 |

Each revision pays an equivalent threshold query batch. Update-only and full lifecycle are distinct endpoints. Demand-maintained never constructs Index.
 **Active confirmatory campaign (Package 2; timing contract package1-corrected-v1):** 114/114 ok, 0 mismatches; 16 short scenario designs × 3 repeats on a shared historical-motion model. Short-panel maintained-demand design median 0.955 (wins 6/16); run median 0.978. Fresh-graph demand 1.672; forward 3.459; rebuild 0.909; all-site 0.839. Compression at S=100 k=2: label reduction 0.788 (median S_x=6; S=3 reduction 0). Amendment long-revision-demand-maintained-v1: sparse update-only rebuild/repair 5.70; 100-revision full lifecycle maintained-demand/repair median 9.03 (wins 12/12). Short-panel verdict EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE. Long localized revisions with repeated queries favor the index; short panels do not. Ratio direction baseline/DART-EV.