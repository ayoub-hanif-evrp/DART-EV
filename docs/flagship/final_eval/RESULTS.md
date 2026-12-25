# Final evaluation results

Authority: `results/flagship/final_eval/run_final_eval/`. Times are lifecycle medians unless noted. Sites above 3 are hypothetical.

## Eight-block mixed 20-revision lifecycles

| Sites | All-site rebuild / top-k rebuild | Range | Top-k rebuild / top-k repair | All-site rebuild ms | Top-k rebuild ms | Top-k repair ms |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 3 | 1.021 | 0.988–1.173 | 1.057 | 3872.9 | 3813.4 | 3464.9 |
| 10 | 1.002 | 0.957–1.086 | 1.117 | 9697.5 | 9348.9 | 8800.2 |
| 25 | 1.058 | 0.900–1.157 | 1.082 | 14840.4 | 14466.0 | 13921.9 |
| 50 | 1.234 | 1.064–1.310 | 1.105 | 22338.6 | 19271.7 | 18179.3 |
| 100 | 1.553 | 1.425–1.755 | 1.134 | 36707.4 | 23681.8 | 21376.2 |

The rebuild-ratio column is the median of eight block-level paired ratios. The millisecond columns are medians over the 24 jobs per method.

Answer changes on the mixed 20-revision prefixes: 10/20 at 25, 50 and 100 sites on every block. At 3 sites, 20/20 except B04 10/20.

## Placement seeds on B00

| Seed | 3 | 10 | 25 | 50 | 100 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2026120401 | 1.009 | 1.086 | 0.900 | 1.116 | 1.425 |
| 2026120402 | 1.078 | 0.920 | 1.062 | 1.272 | 1.446 |
| 2026120403 | 1.032 | 1.012 | 1.074 | 1.221 | 1.493 |

Values are all-site rebuild / top-k rebuild.

## Rank, cold B00 queries

| Sites | k | All-site / top-k | Label reduction | Median origins with finite rank k |
| ---: | ---: | ---: | ---: | ---: |
| 25 | 1 | 1.059 | 0.574 | 4 |
| 25 | 2 | 1.068 | 0.318 | 4 |
| 25 | 5 | 0.995 | 0.052 | 3 |
| 25 | 10 | 1.072 | 0.000 | 2 |
| 50 | 2 | 1.071 | 0.583 | 4 |
| 50 | 10 | 0.983 | 0.053 | 3 |
| 100 | 1 | 1.416 | 0.862 | 4 |
| 100 | 2 | 1.367 | 0.751 | 4 |
| 100 | 5 | 1.188 | 0.502 | 4 |
| 100 | 10 | 1.079 | 0.251 | 4 |

Each cell has 9 jobs: 3 seeds × 3 repeats.

## Cache

Controlled 3-site traces remain cold-dominated. At length 100, cached-topk stays near 0.81–0.87 s while uncached top-k stays near 0.50–0.56 s, including at hit rate 1.

Natural mixed prefixes:

| Length | Hit rate | Uncached top-k s | Cached repair s | Cached demand s |
| ---: | ---: | ---: | ---: | ---: |
| 20 | 0.70 | 3.809 | 1.465 | 1.778 |
| 50 | 0.72 | 8.823 | 1.481 | 2.386 |
| 100 | 0.74 | 18.761 | 1.546 | 3.361 |

Natural local-high prefixes have hit rate 0. Cached repair is slower than uncached repair.

Scheduled natural length 200 executed 100 revisions because the frozen validation traces contain 100 events.

## Horizons

| Cell | States | Arcs | All-site ms | Top-k ms | Peak RSS MiB |
| --- | ---: | ---: | ---: | ---: | --- |
| 900 s, 3 sites, 4 origins | 661501 | 1695229 | 16509.5 | 15271.5 | 2719 / 2718 |
| 900 s, 25 sites, 4 origins | 778958 | 2000890 | 31989.2 | 19333.2 | 4390 / 3849 |
| 900 s, 50 sites, 1 origin | 617021 | 1583310 | 33227.9 | 14964.5 | 5178 / 3981 |
| 900 s, 100 sites, 1 origin | 643934 | 1646417 | 59091.0 | 15780.4 | 5775 / 5830 |
| 1800 s, 3 sites, 4 origins | 1770419 | 4577236 | 47485.2 | 46797.4 | 6636 / 6553 |
| 1800 s, 25 sites, 1 origin | 1708495 | 4418173 | 94587.4 | 45956.4 | 6940 / 7394 |

Reachable sites at 900 s and 25 sites: 22 or 23 of 25. At 1800 s and 3 curated sites, all four origins reach 3 sites.

## Accessibility, corrected

Primary panel: 8 blocks × 4 origins, seed 2026120401, 300 s. Positions are not independent origins.

| Sites | Condition | Rank 1 | Rank 2 | Rank 10 | Median reachable | Outage k=1,f=1 finite |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 3 | normal | 32/32 | 2/32 | 0/32 | 1 | 2/32 |
| 3 | rush | 32/32 | 2/32 | 0/32 | 1 | 2/32 |
| 10 | normal | 32/32 | 26/32 | 0/32 | 4 | 26/32 |
| 25 | normal | 32/32 | 32/32 | 22/32 | 10 | 32/32 |
| 50 | normal | 32/32 | 32/32 | 26/32 | 20 | 32/32 |
| 100 | normal | 32/32 | 32/32 | 32/32 | 39 | 32/32 |

B00, 3 curated sites, normal, each seed: rank 2 finite 0/4 at 300 s and 3/4 at 600 s. Charge scale is 10 ticks per Wh.
