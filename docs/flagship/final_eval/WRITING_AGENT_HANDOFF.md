# Writing-agent handoff for the final evaluation

This note is not manuscript prose. The core algorithm was left unchanged. Scale v1 remains the local-high inventory study. Scale v2 remains the mixed-prefix, cache, memory and historical-cap horizon follow-up. This study is the multi-block, multi-seed, rank, cache-length, longer-horizon and accessibility close.

Use `results/flagship/final_eval/run_final_eval/` and `docs/flagship/final_eval/CLAIM_EVIDENCE_LEDGER.md`.

Do not use `tables/accessibility.csv` or the frozen accessibility job. Use `accessibility_corrected.json`.

## Defensible findings

1. Across eight blocks and four roads, bounded labels become a rebuild-time effect as the hypothetical inventory grows. Eight-block median all-site rebuild / top-k rebuild is 1.021, 1.002, 1.058, 1.234 and 1.553 at 3, 10, 25, 50 and 100 sites. At 100 sites every block ratio is above 1.42.
2. The 100-site rebuild advantage persists across three B00 placement seeds: 1.425, 1.446 and 1.493. B04 extra seeds at 100 sites give 1.667 and 1.619.
3. On these mixed 20-revision prefixes, repair is near parity with rebuild. Eight-block median top-k rebuild / top-k repair is 1.057 to 1.134. The large scale-v1 local-high repair ratios should not be quoted for mixed revisions.
4. Label reduction at k=2 grows from 0 at 3 sites to about 9.7%, 33.6%, 58.1% and 74.4% at 10, 25, 50 and 100 sites. Working-set reduction is much smaller: at 100 sites, 296.2 MiB versus 350.4 MiB.
5. Increasing k reduces compression. At 25 sites, k=10 retains essentially the all-site label set. At 100 sites, k=10 still reduces labels by 25.1% and the cold ratio remains 1.079.
6. Caching is beneficial only when post-cold work is expensive and scenarios recur. Controlled 3-site traces remain cold-dominated even at hit rate 1 and lengths up to 200. Natural mixed prefixes with hit rates 0.70–0.74 make cached repair faster than uncached repair, including 1.546 s versus 18.761 s at 100 revisions. Local-high prefixes have hit rate 0 and cached repair is slower.
7. The historical 100-revision mixed cache wins and the later 20-revision controlled losses are therefore different workloads. Cold identity overhead, about 0.36–0.41 s, explains the short-trace losses.
8. Under predeclared raised caps, the scheduled 15-minute and 30-minute cells completed. Compression helps more as inventory or graph size grows, except at 1800 s and 3 curated sites, where all-site / top-k is 1.015. Peak RSS reached about 7.6 GiB.
9. With three curated sites, a first site is available on the primary panel, but a second site is rare: 2/32 normal and 2/32 rush block-origin positions. Hypothetical density and a 600 s deadline restore higher ranks on the measured cases. These are sensitivity results, not observed charger deployments.
10. Correctness checks on the scheduled certificates and timing-job agreements found 0 mismatches. The frozen accessibility job failed because of k=2 label truncation; the corrected analysis found 0 mismatches on 380 origin rows.

## Negative results and limitations

- Sites above 3 are hypothetical.
- Mixed-prefix repair advantage is small. Some block cells have repair slower than rebuild.
- B00 seed 2026120401 at 25 sites has rebuild ratio 0.900. Compression is not a uniform win at 25 sites.
- Eight blocks are not eight independent traffic draws. Four roads are used; B03 and B06 share a road.
- Natural cache traces stop at 100 revisions. Scheduled length-200 natural cells executed 100 revisions.
- 900 s at 50 and 100 sites, and 1800 s at 25 sites, used one origin. 1800 s at 50 and 100 sites was not scheduled.
- One machine, 16 GB RAM. Longer-horizon jobs exceeded the historical 2400 MiB note.
- Accessibility positions repeat origins across blocks. Rank-2 availability at 3 sites is 2/32 positions, not 2/32 independent origins.
- Certificates cover the scheduled traces, not every historical revision.
- The working tree is uncommitted.
- Scale-v2 writing-agent notes that listed the tree as uncommitted, and that treated 900/1800 as unfinished, are superseded for those horizon cells only by this study.

## Comparisons across baselines

| Contrast | Where it is supported | Where it is not |
| --- | --- | --- |
| All-site rebuild vs top-k rebuild | 50 and 100 sites; longer horizons at 25+ sites | 3–25 sites on mixed 20-revision lifecycles; 1800 s with 3 sites |
| Top-k rebuild vs top-k repair | Small mixed-prefix advantage, about 1.06–1.13 | Not the scale-v1 local-high effect |
| All-site repair vs top-k repair | 100 sites, median about 1.37 | Small inventories |
| Cached repair vs uncached repair | Natural mixed prefixes | Controlled traces and local-high prefixes |
| Cached repair vs cached demand | Mixed and low-hit workloads | Hit rate 1, where the two caches converge |
| Full per-site vs top-k memory | Index-row size and working set at large inventories | Label reduction as a RAM claim |

## Figures

- `results/flagship/final_eval/run_final_eval/figures/blocks_ratios.png`
- `results/flagship/final_eval/run_final_eval/figures/placement_rebuild_ratios.png`
- `results/flagship/final_eval/run_final_eval/figures/rank_compression.png`
- `results/flagship/final_eval/run_final_eval/figures/memory_working_set.png`
- `results/flagship/final_eval/run_final_eval/figures/cache_length.png`
- `results/flagship/final_eval/run_final_eval/figures/cache_workloads.png`
- `results/flagship/final_eval/run_final_eval/figures/horizon_times.png`
- `results/flagship/final_eval/run_final_eval/figures/accessibility_ranks.png`

## Still outside this pass

- Clean-commit replication of the historical 432-job timing study.
- Four-origin 15-minute queries at 50 and 100 sites.
- 30-minute queries at 50 and 100 sites.
- Natural cache traces longer than the frozen 100-revision validation schedules.
- Zhang et al. full text and the missing reviewed DOCX.
