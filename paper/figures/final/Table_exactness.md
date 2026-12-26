| Check | Reference | Scope | Checked | Mismatches |
| --- | --- | --- | ---: | ---: |
| Incremental graph = fresh reconstruction | Fresh expansion of the current field | 18 traces (8 blocks × 3/25 sites; 2 extra seeds), cold + 5 mixed revisions; 6 cold 15/30-min cells | 447 origin-phases | 0 |
| Top-k ranks = full per-site ranks | Sparse all-site DP | Same phases as above | 447 origin-phases | 0 |
| Forward certificate of ranks and site IDs | Independent forward oracle | Same phases as above | 447 origin-phases | 0 |
| Final answers of every timed job | Fresh all-site rebuild of the last field | Lifecycle, rank, cache and horizon jobs | 1,142 jobs | 0 |
| Accessibility ranks (k ≤ 10) | Full all-site rows + forward certificate | 95 configurations, 8 blocks, 3 seeds, 300/600 s | 380 origin rows | 0 |
