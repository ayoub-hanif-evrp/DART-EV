# Scale v2 claim-evidence ledger

Authority: `results/flagship/scale_v2/run_scale_v2/`. Scale v1 and historical corrected timing remain separate.

| Claim | Status | Evidence | Writer note |
| --- | --- | --- | --- |
| The mixed 20-revision prefix changes k=2 answers at 25+ sites | Supported | Answer changes 10/20 at 25, 50 and 100 sites; 20/20 at 3 sites | Sites above 3 are hypothetical. |
| Bounded labels reduce mixed-lifecycle rebuild time | Supported only as inventory grows | All-site rebuild / top-k rebuild: 0.977 at 3 sites, 1.038 at 25, 1.140 at 50, 1.454 at 100. Absolute 100-site medians 45.253 s vs 31.127 s | Near 1 at 3 and 25 sites. |
| Incremental repair remains much cheaper than rebuild on this mixed prefix | Unsupported; near parity | Top-k rebuild / top-k repair: 1.090, 1.114, 1.085, 1.091 from 3 to 100 sites | Scale-v1 local-high ratios 2.535 to 4.308 do not transfer to this mixed prefix. Broad rush revisions dominate. |
| Cache target hit rates were achieved | Supported | Achieved medians 0.00, 0.25, 0.50, 0.75, 1.00 | Scale-v1 missed the 0.25 target. |
| Cached demand / cached repair falls as achieved hit rate rises | Supported | 2.747, 2.119, 2.027, 1.429, 1.040 | Ratio above 1 means cached repair is faster. |
| Cache hits make cached repair faster than uncached repair on these 20-revision traces | Unsupported; contradicted | Uncached top-k medians 0.479–0.571 s. Cached top-k medians 0.921–1.126 s | Cold identity cost still dominates this short lifecycle. |
| Larger cache capacity always makes cached repair faster than cached demand | Unsupported | Mixed-prefix capacity ratios cached-demand / cached-topk: 1.596 at 8 entries, 0.958 at 32, 1.220 at 128, 0.941 at 256. Hit rates 0.50 at 8 and 0.70 at 32/128/256 | Report each capacity. Do not pool with the historical mixed median 2.0363. |
| Label reduction equals proportional process-memory reduction | Unsupported | At 100 sites, current working set all-site minus top-k is 53.8 MiB; recursive index-row sizes are 90.1 MB vs 36.2 MB. Graph-only working set is 284.6 MiB | Cache store itself is about 7.7 KB. Cache-filled RSS also includes later mixed graph states. |
| 10-minute horizon at 50 and 100 sites is feasible under historical expansion caps | Supported, with high memory | 600 s, 4 origins: all-site / top-k rebuild 2.075 at 50 sites and 2.662 at 100 sites. Peak RSS about 3.0/2.4 GiB at 50 sites and 4.7/3.1 GiB at 100 sites | These jobs exceeded the historical 2400 MiB note and still completed. |
| 15-minute and 30-minute horizons are established at four origins | Unsupported | 900 s with 4 origins, 900 s with 1 origin and 25 sites, and 1800 s with 4 origins hit the arc cap | Do not infer 15- or 30-minute scalability from these cells. |
| Historical mixed median 2.0363 | Unchanged historical result | `run_corrected_timing` | Not replaced by scale v2. |
