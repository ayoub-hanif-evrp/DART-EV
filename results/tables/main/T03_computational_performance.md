# Causal update performance

| Change | Boundary | Pairs | Draws | DART-EV median / p90 (ms) | Full rebuild median / p90 (ms) | Paired speed ratio [95% interval] | Rebuild faster |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Broad | After discovery | 25 | 5 | 26.4 / 163.6 | 110.0 / 388.1 | 2.40 [0.82–6.98] | 7/25 |
| Broad | Full pipeline | 25 | 5 | 297.8 / 1,010.3 | 390.5 / 1,493.7 | 1.31 [0.95–1.59] | 7/25 |
| Local | After discovery | 50 | 5 | 1.8 / 12.8 | 13.8 / 358.7 | 0.92 [0.79–166.13] | 25/50 |
| Local | Full pipeline | 50 | 5 | 3.3 / 18.8 | 20.8 / 361.4 | 1.02 [0.85–94.80] | 21/50 |

Missed the 1.5-fold local end-to-end goal with lower endpoint above one. The historical 1.13-fold result used a separate offline workload. Online rows include each repeat’s field work. Upstream observation acquisition and input loading are excluded. Historical sealed fair campaign (108 jobs, 105 ok, 3 resource_limit, 0 mismatches): lifecycle medians on-demand 1.239, forward 2.119, rebuild 1.000. **Package 1 amendment:** the 1.239× / 2.119× lifecycle ratios are **INVALID as equal-service evidence** (timing defects A–D; `docs/timing_contract_correction.md`). Historical 1.5× goal remains missed. Unequal-service headlines are not confirmatory. **Active confirmatory campaign (Package 2; timing contract package1-corrected-v1):** 114/114 ok, 0 mismatches; scenario designs on a shared historical-motion model. Lifecycle medians vs maintained top-k — on-demand 1.763 (p90 2.868, wins 46/48), forward 3.271, rebuild 0.860 (10/48 wins), all-site 0.812. Compression at S=100 k=2: label reduction 0.788 with median S_x=6 (S=3 real approaches: reduction 0). Sparse 100-revision rebuild/repair ≈ 5.06. Verdict EXACT_METHOD_DEMONSTRATED_CONDITIONAL_BENEFIT. Ratios are run-level descriptive summaries over 16 scenario designs × 3 repeats; repeats are not independent traffic draws. Ratio direction baseline/DART-EV. Conditional benefit; short-cluster rebuild often faster.
