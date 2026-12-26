# Figure captions

All numbers below are read from `source_data/*.csv`, which are written by `src/dart_ev/flagship/final_figures.py` from the committed result files. No experiment was rerun. Times are wall-clock lifecycle times unless noted. "DART-EV" is top-k repair. Sites above 3 are hypothetical additions (light grey band in every site-count axis); 3 sites are the curated stations S1–S3.

## Figure 1. Study area

**(a)** Central Casablanca road network used in all experiments (6,268 SUMO roads, WGS 84 / UTM 29N). Green squares: the three curated charging stations S1–S3. Open circles: the 97 hypothetical sites added in the 100-site scenario (placement seed 2026120401). Triangles: the eight trip origins A–H used by the validation blocks. Magenta: the four disrupted road segments R1–R4 (south to north). **(b)** Detail of R1–R4 next to S1 (ticks mark segment ends).

Notes for the text: each block uses four origins and one local road. B00 ABCD/R2, B01 ACBE/R1, B02 FDGA/R2, B03 EABG/R4, B04 HGFB/R3, B05 BCHE/R2, B06 EBGA/R4, B07 ADCG/R2. Edge IDs: A 1499532548, B 1499522986, C 1499518741, D 392582856, E 1499520886, F 1499538401, G 1499535070, H 1499531309; R1 1499532895, R2 1499532894, R3 1499532893, R4 1499534836. Hypothetical sites are not real stations.

## Figure 2. DART-EV mechanism (schematic)

Illustrative 4 × 5 time-expanded DAG with three terminal sites and k = 2; costs are synthetic, but labels and repair are computed by the same backward rule (distinct-site minimum starting charge, k-truncated rows). **(a)** Each state stores its k best (site, charge) labels, computed backward in time. **(b)** One arc cost increases (arrow); its tail state and the 9 states upstream of it (orange) are the only states whose labels can change. **(c)** Repair processes dirty states in reverse topological order and propagates to predecessors only when a row changes: 5 states are recomputed (including the tail), 2 change (filled), 3 recompute to the same row and stop propagation (bar), and 5 of the 9 upstream states are never visited. The toy is not drawn from the case-study network.

## Figure 3. Computational scalability

Eight validation blocks, mixed 20-revision lifecycles, 3 repeats per block and method (24 jobs per point), seed 2026120401. **(a)** Lifecycle time; small symbols are per-block medians of 3 repeats, lines join the across-block medians. DART-EV rises from 3.48 s (3 sites) to 21.3 s (100 sites); full per-site rebuild rises from 3.84 s to 36.7 s. **(b)** Paired per-block speedups (one symbol per block, line = median). Full rebuild / DART-EV: 1.09, 1.09, 1.15, 1.33, 1.74 at 3, 10, 25, 50, 100 sites; 5 of 24 block ratios at ≤ 25 sites are below 1. Full / top-k rebuild isolates indexing (1.02 → 1.55; 6 of 24 ratios at ≤ 25 sites below 1). Top-k rebuild / top-k repair isolates repair on mixed workloads (1.06–1.13; 6 of 40 below 1).

## Figure 4. Index efficiency

**(a, b)** Cold queries on B00, 300 s horizon, 4 origins, 3 placement seeds (symbols) × 3 repeats; lines are medians over seeds. **(a)** Label reduction of the top-k index relative to the full per-site index: 57/76/86 % at k = 1 and 0/5/25 % at k = 10 for 25/50/100 sites; seeds differ by at most 1 percentage point, so seed symbols sit under the median markers. **(b)** Cold speedup (full / top-k, ratio of repeat medians per seed). At 100 sites it falls from 1.37 (k = 1) to 1.07 (k = 10); at 25 and 50 sites the seed medians stay within 0.98–1.16 and fall below 1 at 25 sites, k = 5 and 50 sites, k = 10. **(c)** Process working set after index construction on B00 (3 seeds × 3 repeats, line = median). At 100 sites: graph only 285 MiB, + top-k index 296 MiB, + full per-site index 348 MiB. The y-axis starts at 0.

## Figure 5. Dynamic repair versus rebuild

**(a, b)** Historical corrected-timing study: 3 curated sites, 100-revision traces, 8 blocks, 3 repeats. **(a)** Top-k rebuild / top-k repair per block (bar = median): local-low 2.01 (1.58–2.28), local-high 6.24 (3.79–7.55), mixed 1.07 (0.99–1.12; one block below 1). **(b)** The underlying paired medians (log scale); grey lines join the same block. **(c)** 20-revision prefixes across site counts. Solid: mixed prefix, 8 blocks (final evaluation; same data as the light-grey contrast in Fig. 3b), median 1.06–1.13. Dashed, open: local-high prefix on B00 only (scale study v1, 3 repeats), 2.54 at 3 sites to 4.31 at 100 sites. The two curves differ in workload and sample size and are not paired.

## Figure 6. Cache effectiveness

Three curated sites, B00, 3 repeats per cell (small symbols); lines join medians. **(a)** Controlled 100-revision traces versus target hit rate. Uncached DART-EV stays at 0.50–0.56 s and cached top-k repair at 0.81–0.87 s at every hit rate, so caching does not pay on these cold-dominated traces. Cached demand search falls from 3.37 s (hit rate 0) to 0.74 s (hit rate 1). **(b)** Controlled traces at hit rate 0.5 versus length (20–200 revisions; length-200 traces are independent 200-revision workloads). Dotted: cold-initialization time included in the total. **(c)** Natural B00 prefixes (log scale). Mixed (solid): uncached 3.81, 8.82, 18.8 s at 20, 50, 100 revisions versus cached top-k 1.47, 1.48, 1.55 s and cached demand 1.78, 2.39, 3.36 s. Local-high (dashed): hit rate 0, so caching only adds overhead (DART-EV 0.52–0.59 s, cached top-k 0.81–0.85 s, cached demand 2.21–6.94 s). Natural length-200 cells are omitted because the source traces contain 100 events and those cells executed 100 revisions. **(d)** Achieved hit rate: controlled traces match their targets exactly; natural mixed 0.70–0.74; natural local-high 0.

## Figure 7. Charging accessibility

Corrected accessibility (recomputed from full per-site rows, 380 origin rows, 0 certificate mismatches). Primary panel: 8 blocks × 4 origins = 32 origin-block positions per cell, seed 2026120401, 300 s horizon. Positions share origins and are not independent. **(a)** Share of positions with at least k reachable distinct sites. With the 3 curated stations, 2/32 positions reach a second site and none reaches a third; all 32 reach 10 sites only at 100 sites. Rush-hour counts are identical to normal for every k and site count and are not drawn. **(b)** Positions that still have k reachable sites after the loss of any one site (single outage, f = 1); numbers are counts out of 32. At 3 sites only 2/32 positions survive an outage at k = 1. **(c)** Extra starting charge needed for the second-best site (R2 − R1). Symbols are positions (n = 2 at 3 sites, 26 at 10 sites, 32 otherwise); lines are medians: normal 36.7, 23.9, 36.8, 35.7, 23.5 Wh; rush hour 63.4, 28.5, 32.1, 42.2, 31.4 Wh. The 3-site median rests on two positions.

## Figure 8. Temporal scalability

Cold queries (allsite-rebuild versus topk-rebuild) at four routing horizons. Groups: 5 min (final evaluation rank panel, k = 2, seed 2026120401, 4 origins, 3 repeats); 10 min (scale study v2, a separate frozen study, 4 origins, 3 repeats); 15 min and 30 min (final evaluation horizon panel, raised expansion caps). Daggers (†) mark single-origin cells: 15 min at 50 and 100 sites (1 repeat) and 30 min at 25 sites (2 repeats); other cells use 4 origins and 3 repeats. Cells with different origin counts are not directly comparable. **(a)** Cold time per repeat (symbols) and median (bar). **(b)** Speedup as ratio of medians; filled = 4 origins, open = 1 origin. Speedup is near 1 with 3 sites at every horizon (1.08 at 15 min, 1.01 at 30 min) and reaches 2.66 at 10 min / 100 sites and 3.74 at 15 min / 100 sites†. **(c)** Expanded graph size; states grow from 0.07–0.09 M at 5 min to 1.71–1.77 M at 30 min. **(d)** Peak resident memory. The top-k index uses less memory in most cells, but slightly more at 15 min / 100 sites† (5.69 vs 5.64 GiB) and 30 min / 25 sites† (7.22 vs 6.78 GiB).

## Supplementary Figure S1. Placement seeds

B00, mixed 20-revision lifecycles, three placement seeds (filled, lines), plus B04 at 25 and 100 sites for the same seeds (open). 3 repeats per point. **(a)** Full / top-k rebuild. **(b)** Full rebuild / DART-EV. At 25 sites seed 2026120401 is below 1 in both panels (0.90 and 0.99); at 100 sites all seeds give 1.43–1.49 (a) and 1.62–1.68 (b) on B00 and 1.62–1.69 (a) and 1.88–2.06 (b) on B04.

## Supplementary Figure S2. Per-block ratios

Paired ratios of medians for every block (rows; local disrupted road shown) and site count, mixed 20-revision lifecycles, seed 2026120401, 3 repeats. **(a)** Full / top-k rebuild. **(b)** Top-k rebuild / top-k repair. Colour is centred at 1 (purple < 1 < orange); every cell is annotated.

## Supplementary Figure S3. Deadline effect on accessibility

B00, 3 seeds × 4 origins = 12 positions per cell, normal condition, 5-min (open, dashed) versus 10-min (filled, solid) horizon. At 3 sites the seeds add no sites, so the three seeds replicate the same 4 origins. **(a)** Positions with ≥ k reachable sites. With 3 curated stations, rank 2 goes from 0/12 at 5 min to 9/12 at 10 min; at 25 sites rank 10 goes from 5/12 to 12/12. **(b)** R2 − R1 per position. At 3 sites, R2 exists only at 10 min (n = 9, median 210 Wh); at 25 and 100 sites the values are unchanged between deadlines (medians 27.4 and 23.6 Wh).

## Table. Exactness

`Table_exactness.{md,tex}` and `source_data/Table_exactness.csv`. Five independent checks, 0 mismatches each: incremental graph versus fresh reconstruction, top-k ranks versus full per-site ranks, and the forward certificate (447 origin-phases each); final answers of all 1,142 timed jobs versus a fresh all-site rebuild; and 380 corrected accessibility rows.
