# Scientific findings — reviewer extension

Study `flagship-reviewer-extension`. Frozen scenarios: `configs/flagship/reviewer_extension/`. Production run: `run_production/` (540/540 jobs ok, 0 threshold mismatches, 16/16 predetermined oracle checks ok). Smoke: `run_smoke/`, not pooled. Previous result directories were not modified. The manuscript was not rewritten.

New measurements and reanalyses are labeled separately below.

## Scope of the new campaign

Eight independently seeded blocks, 30 revisions, 3 timing repeats, k = 2, 300 s horizon, 5 s step, the three curated charging sites. Origins are nested prefixes of a block-specific ordered sample of 32 edges drawn from the frozen 64-edge pool. Roads, severities, durations, reopenings and rush-hour scans were chosen from seeds and road class/location only. No scenario was replaced after timing. Cross-scenario snapshot caching was disabled. Demand memoization and reuse across graph no-ops were retained.

Primary panel: queried origins 1, 4, 16, 32, with the materialized origin set equal to the queried set. Complementary panel: blocks rx-b00–rx-b03, graph materialized for all 32 origins, queries restricted to 1, 4 or 32 of them. Forward baseline: raw-sample propagation and shared integer binary search on rx-b00 and rx-b01 at 1 and 4 origins.

Experimental unit: the scenario block. Timing repeats are not independent scenarios. Revisions within a block are not independent scenarios.

One retained degeneracy: rx-b02 with one queried origin has a 1-state, 0-arc cold graph and no effective revision. It is kept.

## 1. When does incremental indexing outperform demand-driven evaluation?

New measurement. On the primary panel, top-k repair has a lower median lifecycle than maintained demand on every block at 4, 16 and 32 queried origins. Median paired ratios (demand / repair): 1.24 (IQR 1.08–1.34) at 4 origins, 1.71 (1.66–1.76) at 16, and 2.00 (1.96–2.07) at 32. Against selective demand the corresponding medians are 1.56, 1.70 and 1.86, all eight blocks above 1.

The advantage is a query-cost effect. At 32 origins the median query component is 0.002 s for repair, 10.6 s for maintained demand and 6.4 s for selective demand. Repair answers from retained labels; demand methods recompute origin-reachable rows.

## 2. When does it not?

New measurement.

- At 1 queried origin the median demand/repair ratio is 1.09, but 3 of 8 blocks favor maintained demand (ratios 0.78, 0.98, 0.99). Selective demand is fastest on rx-b02. Rebuild is fastest on 3 blocks and repair on 4.
- Against rebuild, repair is not consistently faster at 1 or 4 origins (4/8 and 3/8 block ratios below 1). From 16 origins every block favors repair, but the median lifecycle ratio is only 1.20–1.21.
- Complementary panel, same 32-origin graph: querying 1 origin, maintained demand (median 7.70 s) and selective demand (7.85 s) beat repair (9.44 s). At 4 queries the three are close (demand 9.79, repair 9.42, selective 10.06). At 32 queries repair is fastest (9.23 vs demand 18.79). Holding the graph fixed, demand-driven evaluation remains preferable at the lowest query volume.
- Forward binary search is slower than all four methods on both tested blocks: about 0.10 s and 0.64 s at 1 origin, and 23.8 s and 13.4 s at 4 origins, versus repair medians 0.06–0.27 s and 1.9–3.5 s. It is a correct low-volume baseline here, not a faster one.
- Broad rush-hour revisions do not give repair an update-time advantage over rebuild (median update speedup 0.97).

No universal break-even origin count exists. The first origin count at which repair beats maintained demand is 1 on five blocks and 4 on three blocks.

## 3. What explains the computational advantage?

New measurement, plus a reanalysis of archived counters.

On graph-changing local revisions in the new campaign, the median recomputed-state fraction α is 0.00114 and the median update speedup of rebuild over repair is 100 (all 321 such revision records above 1). Median label-maintenance time is 0.20 ms and median reconciliation time is 0.53 ms. About 54% of recomputed local rows change signature.

On broad revisions, median α is 0.89, median update speedup is 0.97, and reconciliation (median 538 ms) dominates label maintenance (median 108 ms). Label maintenance never exceeded reconciliation on these broad revisions. The lifecycle gap versus rebuild stays near 1.2 even at 32 origins because broad scans and graph maintenance, not label repair, dominate the 30-revision update total.

Reanalysis of `results/flagship/final_audit/run_corrected_timing/rows.jsonl`, matching block and timing repeat: median ratios of cumulative repaired rows to rebuilt rows are 0.61% (local-high), 4.73% (local-low) and 47.27% (mixed). These reproduce the previously reported values. They are cumulative lifecycle ratios, not the fraction of the graph touched by one revision. The new per-revision α is the latter quantity.

## 4. How does increasing query volume affect the competing methods?

New measurement. Median primary lifecycle times, repair / rebuild / demand / selective, in seconds:

| Queried origins | Repair | Rebuild | Demand | Selective | Median cold states |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.57 | 0.55 | 0.56 | 0.80 | 5,586 |
| 4 | 3.58 | 3.65 | 4.32 | 5.50 | 29,962 |
| 16 | 7.08 | 8.35 | 11.78 | 11.71 | 54,665 |
| 32 | 9.47 | 11.36 | 18.61 | 17.18 | 70,855 |

Increasing origins enlarges the graph, so the primary panel mixes graph growth with query volume. The complementary panel separates them: repair and rebuild times stay near 9.2–11.7 s across 1, 4 and 32 queries on the fixed 32-origin graph, while demand and selective times rise from about 7.7–7.9 s to 17.2–18.8 s. Extra queries are cheap for the index and expensive for demand evaluation.

## 5. Do independently selected disruptions support the previous conclusions?

New measurement. Yes, with the same qualifications already required by earlier campaigns.

The eight blocks were not selected for locality or answer churn. At 32 origins, 59 of 240 repeat-0 revisions are graph no-ops, 181 change the graph, and 60 change the returned thresholds. Repair is the fastest method on all 8 blocks at 16 and 32 origins, on 5 of 8 at 4 origins, and on 4 of 8 at 1 origin. Previous claims of universal or large lifecycle speedups are not supported. Previous claims of a localized-repair advantage, and of near-parity on mixed or broad work, are supported.

Secondary analysis, graph-changing revisions only. No-ops remain in the primary lifecycle. Post-cold time is summed over revisions that changed the materialized graph, then paired by block. At 32 origins the median demand/repair ratio is 2.15 (IQR 2.10–2.23) and the rebuild/repair ratio is 1.25 (1.21–1.28). At 1 origin, rx-b02 is omitted from this ratio because it has no graph-changing revision; the other seven blocks have median demand/repair 1.13, with one block below 1. Table: `tables/secondary_effective_speedups.csv`.

Localized versus broad revisions. Each block has 24 local revisions and 6 broad scans. Median post-cold times at 32 origins, in seconds:

| Revisions | Repair | Rebuild | Demand | Selective |
| --- | ---: | ---: | ---: | ---: |
| 24 local | 0.030 | 2.46 | 8.05 | 2.95 |
| 6 broad | 7.97 | 7.54 | 8.90 | 12.23 |

On broad revisions, rebuild is slightly faster than repair on 7 of 8 blocks at 32 origins (median rebuild/repair 0.96). Demand is close to repair on broad revisions and much slower on local ones. The full lifecycle stays near a 1.2 repair advantage over rebuild because the six broad scans dominate absolute time. Table: `tables/localized_vs_broad.csv`.

## 6. What is the actual memory advantage?

Reanalysis of `results/flagship/scale_v1/run_scale_v1/tables/memory.csv`. No new memory campaign was run.

At 100 sites the archived peaks are 346.023 MiB full-site index, 304.359 MiB top-k index, and 302.574 MiB graph-only. Retained labels are 623,434 versus 154,317, a 75.25% reduction in labels. Process memory falls by 12.04% from the full-site index to the top-k index, and the top-k index is only 1.785 MiB above the graph-only process. A label-compression percentage is not a process-memory percentage. The compiled graph remains the large term. At 3 and 25 sites the three peaks differ by less than 1 MiB and the ranking is within measurement noise.

## 7. How does initial battery charge affect multi-site accessibility?

Reanalysis of corrected thresholds in `accessibility_corrected.json`. Unavailable ranks are not treated as zero. The unit is the origin-block position: 8 blocks × 4 origins, seed 2026120401, 300 s. Positions share origins and are not independent origins. Extra placement seeds were not pooled.

Capacity is 26.8 kWh and the reserve is 1.34 kWh. Every finite rank threshold in the primary panel lies between 1.40 and 1.79 kWh. Above about 1.8 kWh, the reachable-site count of each position is already the count attained at full capacity.

- Three curated sites, normal: all 32 positions reach one site between 1.457 and 1.736 kWh. Only 2/32 reach a second site, at 1.750 kWh. None reaches a third. Rush hour shifts the first-site thresholds upward (range 1.526–1.765 kWh) but the availability counts are unchanged. No rank vector is identical between normal and rush hour.
- 25 sites, treated as a hypothetical inventory: all 32 positions reach three sites by 1.686 kWh in the normal condition. The same saturation below 1.8 kWh holds at 10, 50 and 100 sites, with higher ranks becoming available only once the inventory is large enough.

Multiple reachable sites are predeparture accessibility redundancy. They are not a certified sequential fallback after a failed charging stop.

## 8. Which claims are supported by the new results?

- Incremental top-k repair is the fastest of the four uncached exact methods when many origins are queried on these independent 30-revision blocks.
- The mechanism is localized label repair plus cheap label lookup. Broad forecast changes erase the update-time advantage.
- Demand-driven evaluation can be preferable at one queried origin, including when a large graph is already materialized.
- Independently selected disruptions, including no-ops, multi-road events, reopenings and rush-hour scans, preserve that scoped conclusion.
- Exact thresholds agree across methods on every successful matched job.

## 9. Which existing claims require qualification or correction?

- Do not describe the Phase 2 confirmatory campaign as 100 revisions on every stratum. `short_reopen_noop` has 20 revisions and `origin_sensitivity` has 50. See `CONFIRMATORY_REVISION_CORRECTION.md`.
- Do not claim a universal break-even query volume. The crossover versus demand is block-dependent at 1 origin and disappears, in demand's favor, when only one origin is queried on a 32-origin graph.
- Do not equate the archived cumulative recomputation ratios (0.61%, 4.73%, 47.27%) with per-revision α.
- Do not present label compression as process-memory reduction. At 100 sites the verified figures are 75.25% fewer labels and 12.04% lower peak process memory than the full-site index.
- Full-battery geographic reachability overstates the charge needed for multi-site access on this model: the stored thresholds saturate below 1.8 kWh, far below the 26.8 kWh capacity. That statement is limited to the deposited Casablanca thresholds.
- Rush-hour and normal availability counts can match while the underlying thresholds differ. Earlier identical-count statements remain true; they are not threshold identity.

## 10. Which figures and tables should enter the manuscript?

Add these three figures; do not add a larger set.

- `figures/FigA_query_volume.pdf`: lifecycle time and post-cold time versus queried origins, four methods, block points and medians.
- `figures/FigB_mechanism.pdf`: per-revision update speedup versus α, and reconciliation versus label time, with local and broad revisions distinguished.
- `figures/FigC_charge_accessibility.pdf`: charge-dependent shares for j = 1, 2, 3 at 3 curated sites and at 25 hypothetical sites. The axis stops at 4 kWh because every finite threshold is below 1.8 kWh; shares are unchanged from 4 kWh through capacity.

Recommended replacements or qualifications of existing displays:

- Use FigA rather than a new query-volume panel if the manuscript currently has none. It should not replace the eight-block site-count scalability figure, which answers a different question.
- Use FigB to replace any mechanism display that reports only headline speedups.
- Use FigC, or a table of the same thresholds, wherever accessibility is currently shown only at full charge or only as rank counts.

Tables to cite: `tables/lifecycle_by_origins.csv`, `tables/paired_speedups.csv`, `tables/breakeven_by_block.csv`, `tables/complement_lifecycle.csv`, `tables/forward_baseline.csv`, `tables/revision_taxonomy.csv`, `tables/graph_sizes.csv`, `tables/secondary_effective_speedups.csv`, `tables/localized_vs_broad.csv`.

## Correctness

All 540 production jobs returned ok. Matched phase digests agree across methods, including the forward baseline on its four cells. Untimed replay walked every revision and checked cold, 10, 20 and 30 on rx-b00 and rx-b01 at 1 and 4 origins against a fresh graph, an all-site reference, and the independent forward certificate: 16/16 phases, 0 errors.

The same replay compared each checked phase with the immediately preceding revision. Newly reachable states, deleted arcs, and changed terminal records on the maintained graph matched the fresh graph on every checked phase. Several transitions were no-ops. Non-empty examples: rx-b00 at 4 origins, revision 30, added 1,053 reachable states, deleted 33,679 arcs, and changed 4 terminal records; rx-b01 at 4 origins, revision 30, added 1,434 states, deleted 17,228 arcs, and changed 4 terminal records. Existing unit tests were not rerun as a new validation campaign.
