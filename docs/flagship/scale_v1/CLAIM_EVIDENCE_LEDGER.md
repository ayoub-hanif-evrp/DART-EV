# Scale v1 claim-evidence ledger

Authority for the new measurements is `results/flagship/scale_v1/run_scale_v1/`. Historical corrected-timing ratios remain in `results/flagship/final_audit/run_corrected_timing/` and are not pooled with this run.

| Claim | Status | Evidence | Writer note |
| --- | --- | --- | --- |
| Full per-site DP returns the same k thresholds as DART-EV on the completed scale-v1 jobs | Supported | 388/388 method jobs agreed with a fresh all-site rebuild; network checks 24+24 origin-phases, 0 mismatches | Exactness remains conditional on the discrete model and complete graph edits. |
| Label compression is zero on the primary three-site inventory | Supported again | Core lifecycle labels 16503 vs 16503; reduction 0.0 | Hypothetical sites above 3. |
| Label reduction grows with hypothetical inventory at k=2, 300 s | Supported | 10 sites 10.2%; 25 sites 32.6%; 50 sites 58.5%; 100 sites 75.2% on the core lifecycle rows | These percentages are label counts, not RAM. |
| Bounded labels reduce lifecycle time versus all-site rebuild | Supported only above the sparse inventories | All-site rebuild / top-k rebuild medians: 0.989 at 3 sites, 1.001 at 10, 1.134 at 25, 1.517 at 50, 2.171 at 100 | At 3 and 10 sites the rebuild contrast is near 1. Absolute medians: 100 sites 15.605 s vs 7.189 s. |
| Incremental repair remains cheaper than rebuild as inventory grows | Supported on this prefix | Top-k rebuild / top-k repair: 2.535, 3.118, 3.646, 3.763, 4.308 | Absolute top-k repair medians: 0.369 s to 1.669 s. |
| Label reduction is equivalent to proportional memory reduction | Unsupported | Isolated peak RSS all-site minus top-k: about 0 MiB at 3 and 25 sites, 7.4 MiB at 50, 41.7 MiB at 100. Graph-only RSS at 100 sites is 302.6 MiB | Report process memory separately from label counts. |
| Rank 2 is available on the three-site B00 origins | Unsupported on this panel | Cold and final rank 2 finite at 0/4 | 10 hypothetical-inclusive sites: 3/4. 25, 50 and 100 sites: 4/4. |
| 15-minute and 30-minute horizons are established at the primary batch size | Unsupported / incomplete | 900 s ran only at 1 origin and 3 sites. 1800 s hit the historical state cap at 600002 states | Do not infer 30-minute scalability. |
| Cache hits make cached repair faster than uncached repair on the 20-revision three-site traces | Unsupported; contradicted | Uncached top-k medians 0.338–0.363 s. Cached top-k medians 0.656–0.674 s at every achieved hit rate, including 1.00 | Cold identity cost dominates this short lifecycle. Request p95 falls on hits. |
| Cached demand / cached repair shrinks as achieved hit rate rises | Supported on these traces | 2.912 at hit rate 0; 1.041 at hit rate 1.00 | Direction: ratio above 1 means cached repair is faster. At hit rate 1 both methods are near 0.67–0.70 s. |
| Target hit rate 0.25 was achieved | Unsupported | Achieved median hit rate 0.15 | Report achieved rates. |
| Historical mixed median 2.0363 | Unchanged historical result | `run_corrected_timing` | Do not replace it with the scale-v1 cache panel. The workloads differ. |
