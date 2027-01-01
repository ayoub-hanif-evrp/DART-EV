# Writing-agent handoff: review 2

This note is the scientific handoff for the focused review-2 revision and the later counting cleanup. The manuscript was not rewritten. Historical deposits, sealed follow-up inputs, the published dataset and the DOI were left unchanged. New protocol files are under `configs/flagship/review2/`. New measurements are under `results/flagship/review2/`. Reviewed baseline: commit `f90f189d7f1623689f10ae9566aee1b4ba0b5c69`. The review-2 deposit itself is commit `2381296158e2a3ce106c1d1228d2e5adf5ee2dcd`.

Labels: **archived** means read from a previous deposit; **reanalyzed** means recomputed from archived rows or recovered traces; **newly measured** means produced in this revision.

The algorithm, inverse profiles, truncation, tie handling, update logic and forecasting model were not changed. No discrepancy required a method change.

## What this revision was asked to settle

1. At one departure charge, do both selected routes meet the reserve and the 600 s deadline?
2. How do the computational costs of preserving those choices change with the time step?
3. What changes in forecast lookups during a trip?

A later focused cleanup corrected the forecast-bin counting rule, two reporting descriptions, and the remaining figure, dataset-staging and optional 25-site work. Those corrections are incorporated below.

## Machine, timers and simulator

Newly observed in this revision: Windows 11 (`Windows-11-10.0.26300-SP0`), CPython 3.12.10, `13th Gen Intel(R) Core(TM) i7-13700`, 16 cores and 24 logical processors, one worker process per timed lifecycle, `OMP_NUM_THREADS=1` and matching BLAS/NumExpr limits, `perf_counter_ns`. Isolated process peak working set is recorded after each lifecycle.

Historical follow-up metadata recorded the platform processor string `Intel64 Family 6 Model 183 Stepping 1, GenuineIntel` and 24 logical processors. It did not record the Win32 processor name. Treat the i7-13700 identification as newly observed.

The timing contract is unchanged from the corrected follow-up: `cold_ms` includes graph construction, index or baseline initialization, and the initial query; `lifecycle_ms = cold_ms + update_ms + query_ms`. Shared topology, footprint and forecast-field preparation stay outside the clock.

SUMO was configured as 1.28.0. Rebuilt control manifests report `SUMO 1.28.0`. Vehicle capacity 26,800 Wh, reserve 1,340 Wh. Demand seeds 691201 / 691205. Simulation seeds 691202 / 691206. Placement seed 2026120401. Issue 900 s.

## Inventory, events, selection, rounding and fallback

The primary inventory is the three curated Casablanca access proxies. `_site_topology(ctx, 3, 2026120401)` returns those three real stations and adds no hypothetical sites. The optional 25-site inventory keeps the three real stations and adds 22 hypothetical geometry-only sites with the same placement seed. Those extras are not field-validated chargers.

Timing workloads reuse the frozen reviewer-extension traces `rx-b00`–`rx-b03`. Origins were sampled from the frozen 64-edge pool. Disruption roads were drawn by class and by the half-plane opposite the arterial midpoint. Selection used seeds and road attributes only. No timing probe was used. Event times stay in physical seconds. Disruptions were not regenerated.

The 30-revision template mixes local slowdowns, restorations (`None` restores the undisturbed normal forecast), **three broad rush-hour revisions and three corresponding broad restorations**. The rush revisions occupy template positions 12, 14 and 29, followed by restorations at positions 13, 15 and 30. Local windows receive a 0–4 s seed jitter. Restoration after a rush revision is recorded as `restoration_broad`; restoration after a local revision is `restoration_local`.

Energy uses 10 ticks per Wh. A movement duration is rounded by `snap(duration, step) = max(step, ceil(duration/step)*step)`. Planning thresholds in the timing jobs are integer ticks.

Forecast bins are 300 s. Fallback tiers, in order, are `turn_bin`, `external_bin`, `turn_pooled`, `external_pooled` and `free_flow`, with support threshold 4 and prior strength 6. A local event can append `+planned`. The first movement lookup adds insertion time; later lookups use the rounded entry clock. `CostView.row` bins by `issue + layer*step + insertion`, while a replayed witness path advances the clock by the rounded movement duration.

## 1. Common-energy two-site validation

Sources: sealed `configs/flagship/reviewer_followup/sumo_cases_sealed.json`; archived `sumo_new_screen.json`, `sumo_new_estimates.json` and `sumo_new_bracket.json`; recovered traces under `tmp/reviewer-followup-sumo/`.

Integrity, reanalyzed: 96 unique cases, 91 sealed, 5 with no modeled second route. The five incomplete cases are `1499518965-rush_hour`, `1499522369` in both conditions, and `1499542495` in both conditions. The remaining 43 pairs have distinct sites, ordered model thresholds and distinct routes. No integrity issue was found.

For each complete pair and margin `m` in `{0, 25, 50, 100, 150}` Wh, both routes were given `B = R2 + m`. Each simulated entry requirement was compared with `B` at full precision. A pair succeeds only if both requirements are at most `B` and both routes meet the deadline. All tested charges stayed inside `[1340, 26800]` Wh.

Derived both-pass counts, reanalyzed from the archived estimates:

| Added Wh | Normal | Rush hour | Combined |
|---:|---:|---:|---:|
| 0 | 19/22 | 4/21 | 23/43 |
| 25 | 21/22 | 4/21 | 25/43 |
| 50 | 22/22 | 10/21 | 32/43 |
| 100 | 22/22 | 19/21 | 41/43 |
| 150 | 22/22 | 21/21 | 43/43 |

At +50 Wh the estimates give 32 both-pass, 8 only-first, 3 only-second and 0 neither. None of the 215 pair-margin classifications lies within 1 Wh of the estimated joint boundary. The failed/successful bracket charges assign the same class as the point estimates on every pair and margin.

Four rush-hour pairs have a simulated ordering reversal: the rank-1 required charge exceeds the rank-2 required charge. They are `1499520914`, `1499530971`, `38503001` and `579550540`. The model order remains `R1 < R2` on every pair.

Archived trace audit, reanalyzed: 91 screens and 182 brackets. Departure tick capacity matched the requested charge on every trace. Reconciled minima, including departure and terminal tripinfo capacity, matched the stored minima. No trace reached 0 Wh or 26,800 Wh. Maxima were recorded on all 273 traces, so absence of clipping is verified rather than inferred. Screen minima range from 1,264.957 Wh to a screen maximum of 2,521.3 Wh. Bracket minima reach 1,339.0 Wh. On 90 of 91 screens the terminal capacity is below the tick-only minimum; that is a recording fact, not a reserve success.

### Direct +50 Wh confirmation

Newly measured. The rebuilt controls matched the archived state and prefix hashes at 900 s, demand hashes, network hash, seeds and SUMO 1.28.0. All 43 rank-2 screens were already at `R2 + 50` Wh, with valid status, matched prefixes, the sealed route and the same seed and vehicle. Those 43 observations were reused. The 43 first routes were replayed separately at the same `R2 + 50` charge. Alternatives were never inserted together.

All 43 new probes were valid, prefix-matched, started at the requested charge, stayed inside `(0, 26800)` Wh and arrived within 600 s. Direct and derived decisions agreed on all 43 pairs: normal 22/22 both-pass; rush hour 10 both-pass, 8 only-first, 3 only-second.

The three only-second failures are rush-hour pairs whose first route fell below the 1,340 Wh reserve at the common charge: `1499520914` (minimum 1,285.357 Wh), `1499530971` (1,337.154 Wh) and `38503001` (1,322.547 Wh). The eight only-first failures are rush-hour pairs whose second route missed the reserve. A failed prescribed route does not rule out a different path to the same site.

### Bounded k = 2 versus complete-site witnesses

Newly measured on all 48 origin-condition cases at 600 s and 5 s. Bounded `k = 2` labels matched the complete-site first two ranks on site identity, integer threshold and route sequence. Those complete-site witnesses are the paths that were sealed and simulated: 91 sealed route witnesses, all matching. No equal-energy route disagreement was observed.

Tables: `tables/pairs_derived.csv`, `tables/margin_summary.csv`, `tables/pairs_direct50.csv`. Figure source: `figures/FigV1_pair_margins_source.csv`. Publication figure: `figures/FigV1_common_energy.pdf`.

## 2. Matched time-resolution benchmark

Newly measured. Four frozen blocks, eight materialized origins, nested query prefixes 4 and 8, `k = 2`, deadline 300 s, issue 900 s, three actual sites, steps 1/2/5 s, 30 physical-second revisions, three randomized repeats, four methods. 288/288 lifecycles completed. No resource limit, timeout or worker failure. Every job built exactly three sites. The selected step reached graph construction, movement rounding, updates and correctness checks.

Cross-method phase digests matched on every cell. Four-origin answers matched the corresponding eight-origin subset at initialization and all 30 revisions. Independent forward certificates and optimized forward ranks on `rx-b00`, at phases 0, 10, 20 and 30, for both query prefixes and all three steps, returned no errors. Source: `timing3/correctness.json`. Independent recount of the 288 lifecycle rows reproduced every block ratio below.

Aggregation: median lifecycle within a block, then comparator time divided by repair time, then median, range and wins across the four blocks.

| Step | Queries | Rival | Median ratio | Range | Repair wins |
|---:|---:|---|---:|---|---:|
| 1 s | 4 | rebuild | 1.277 | 1.191–1.377 | 4/4 |
| 1 s | 4 | maintained demand | 1.467 | 1.123–1.546 | 4/4 |
| 1 s | 4 | selective demand | 1.539 | 1.167–1.640 | 4/4 |
| 1 s | 8 | rebuild | 1.309 | 1.176–1.351 | 4/4 |
| 1 s | 8 | maintained demand | 1.985 | 1.531–1.994 | 4/4 |
| 1 s | 8 | selective demand | 1.967 | 1.483–2.028 | 4/4 |
| 2 s | 4 | rebuild | 1.280 | 1.042–1.333 | 4/4 |
| 2 s | 4 | maintained demand | 1.451 | 1.150–1.476 | 4/4 |
| 2 s | 4 | selective demand | 1.483 | 1.110–1.634 | 4/4 |
| 2 s | 8 | rebuild | 1.284 | 1.120–1.450 | 4/4 |
| 2 s | 8 | maintained demand | 1.940 | 1.428–2.168 | 4/4 |
| 2 s | 8 | selective demand | 1.889 | 1.608–2.058 | 4/4 |
| 5 s | 4 | rebuild | 1.206 | 1.106–1.222 | 4/4 |
| 5 s | 4 | maintained demand | 1.289 | 1.153–1.496 | 4/4 |
| 5 s | 4 | selective demand | 1.415 | 1.238–1.530 | 4/4 |
| 5 s | 8 | rebuild | 1.220 | 0.960–1.525 | 3/4 |
| 5 s | 8 | maintained demand | 1.585 | 1.406–1.919 | 4/4 |
| 5 s | 8 | selective demand | 1.640 | 1.342–1.791 | 4/4 |

The unfavorable 5 s, eight-query rebuild cell is `rx-b02`: repair median 6.381 s, rebuild median 6.126 s, ratio 0.960. Repair remains faster on the other three blocks.

Absolute cost rises sharply at finer steps. The median of the four block-median repair lifecycles at eight queried origins is 74.280 s at 1 s, 27.231 s at 2 s and 5.217 s at 5 s.

Repair recomputed-fraction medians, with denominator equal to the sum of post-revision state counts, are 0.179 at 1 s, 0.179 at 2 s and 0.181 at 5 s. Broad updates and restorations after rush cost much more than local updates. At 1 s the repair median update is 9,466 ms on a broad revision, 11,137 ms on a broad restoration, and 6.4 ms on an effective local revision. Graph no-ops are cheaper still: 1.0 ms median at 1 s.

This 8-origin panel is a separate control. Do not mix it with the existing 32-origin 5 s Table 5 / follow-up demand comparison, and do not extrapolate these ratios to a finer grid. On the earlier 32-origin 5 s follow-up, maintained demand was faster than repair at one query. That result is not contradicted by this smaller materialized graph.

Cold 1 s graphs reach 419,551–528,399 states and isolated peaks of 1,316–2,276 MiB. The 5 s graphs are 31,695–48,064 states.

### Optional 25-site panel

A separate 25-site inventory was probed because the three-site panel finished within limits. One 1 s, eight-origin repair lifecycle built 25 sites, 826,765 cold states and a 2,637 MiB peak, in 143.6 s.

The first 288-lifecycle 25-site attempt completed 23 successful 1 s jobs on `rx-b00` and was stopped because each such lifecycle takes several minutes. Those 23 jobs were preserved. The panel was later resumed from those files and completed **288/288** lifecycles. Every job built 25 sites. No resource limit, timeout or worker failure occurred. The largest observed graph had 883,243 states and 2,138,478 arcs, inside the fine limits of 1,200,000 states and 4,000,000 arcs. The largest isolated peak was 3,777 MiB. The longest lifecycle was 365.5 s.

Cross-method phase digests matched on every 25-site cell. Four-origin answers matched the corresponding eight-origin subset. Independent recount of the 288 lifecycle rows reproduced the ratios below. The same aggregation was used as on the three-site panel.

| Step | Queries | Rival | Median ratio | Range | Repair wins |
|---:|---:|---|---:|---|---:|
| 1 s | 4 | rebuild | 1.513 | 1.374–1.556 | 4/4 |
| 1 s | 4 | maintained demand | 1.727 | 1.284–1.772 | 4/4 |
| 1 s | 4 | selective demand | 1.468 | 1.191–1.602 | 4/4 |
| 1 s | 8 | rebuild | 1.502 | 1.404–1.583 | 4/4 |
| 1 s | 8 | maintained demand | 2.156 | 1.849–2.375 | 4/4 |
| 1 s | 8 | selective demand | 1.938 | 1.673–2.060 | 4/4 |
| 2 s | 4 | rebuild | 1.501 | 1.328–1.547 | 4/4 |
| 2 s | 4 | maintained demand | 1.644 | 1.213–1.663 | 4/4 |
| 2 s | 4 | selective demand | 1.422 | 1.168–1.487 | 4/4 |
| 2 s | 8 | rebuild | 1.527 | 1.362–1.558 | 4/4 |
| 2 s | 8 | maintained demand | 2.106 | 1.815–2.277 | 4/4 |
| 2 s | 8 | selective demand | 1.724 | 1.626–1.791 | 4/4 |
| 5 s | 4 | rebuild | 1.332 | 1.228–1.367 | 4/4 |
| 5 s | 4 | maintained demand | 1.355 | 1.007–1.495 | 4/4 |
| 5 s | 4 | selective demand | 1.227 | 1.011–1.321 | 4/4 |
| 5 s | 8 | rebuild | 1.349 | 1.218–1.387 | 4/4 |
| 5 s | 8 | maintained demand | 1.916 | 1.477–1.993 | 4/4 |
| 5 s | 8 | selective demand | 1.508 | 1.391–1.643 | 4/4 |

Repair was faster than every comparator in every 25-site block. The closest cells are 5 s, four queries, `rx-b02`: maintained demand 1.007 and selective demand 1.011. Absolute cost remains high: the median of the four block-median repair lifecycles at eight queried origins is 114.056 s at 1 s, 49.336 s at 2 s and 13.332 s at 5 s. Repair recomputed-fraction medians are 0.192 at 1 s, 0.192 at 2 s and 0.190 at 5 s.

The 22 extra sites remain hypothetical geometry-only placements. The primary three-site ratios stay the main computational claim. The 25-site panel is a completed optional scale check, not a field validation of those extra sites.

Tables: `tables/timing3_jobs.csv`, `tables/timing3_ratios.csv`, `tables/timing25_jobs.csv`, `tables/timing25_ratios.csv`. Figure source: `figures/FigV2_timing_ratios_source.csv`. Publication figure: `figures/FigV2_temporal_resolution.pdf`. Individual jobs: `timing3/jobs/`, `timing25/jobs/`.

## 3. Forecast dynamics and 1 s to 5 s rank loss

Forecast audit, newly measured, outside the timing clock. 144 selected 5 s witnesses were replayed: 18 primary 300 s routes, 35 new-origin 300 s routes and 91 new-origin 600 s routes.

A route is counted as multi-bin when its **movement lookups occupy more than one 300 s bin**. A final movement that starts in the next bin is a new lookup and is counted. Crossing a bin boundary during the last movement, with no later lookup, is recorded separately and is not counted.

At 300 s every audited route kept all movement lookups in bin 3. Counted multi-bin routes: 0. Issue 900 s lies at the start of that bin, and a 300 s deadline ends at 1,200 s.

At 600 s, **63 of 91** routes have movement lookups in more than one bin. Two of those 63 routes change bin only because the final movement starts in the next bin: origin `1499538658`, rank 2, in both normal and rush hour. No audited 600 s route crossed a bin boundary during the last movement without a subsequent lookup. Of the 63 counted routes, 36 have at least one bin switch that changed duration, energy or fallback tier.

| Panel | Condition | Rank | Routes | Multi-bin | Final lookup starts next bin | Last crossing without lookup | Cost-changing switch |
|---|---|---:|---:|---:|---:|---:|---:|
| new 600 s | normal | 1 | 24 | 10 | 0 | 0 | 7 |
| new 600 s | normal | 2 | 22 | 22 | 1 | 0 | 12 |
| new 600 s | rush hour | 1 | 24 | 10 | 0 | 0 | 5 |
| new 600 s | rush hour | 2 | 21 | 21 | 1 | 0 | 12 |

One observed historical switch changed a cost. Origin `-392494587`, normal, rank 2, edge `1499532668` to `422280732`: the observed lookup at 1,200 s is in **bin 4**, duration 7.480 s, tier `external_pooled`. The same movement evaluated at the previous clock, 1,190 s, is in **bin 3**, duration 7.709 s, tier `external_bin`. Energy also changed.

A separately labeled within-bin local event on edge `1499529905` at clock 910 s changed duration from 1.027 s to 1.050 s and the tier from `free_flow` to `free_flow+planned`. A between-revision check on edge `420918583` at clock 915 s changed duration from 1.070 s under the normal forecast to 1.215 s under rush hour.

Paired 1 s to 5 s losses, reanalyzed from the follow-up grids: first ranks 15/63 lost (primary 0/16, new 15/47); second ranks 16/21 lost (primary 7/9, new 9/12). All 31 lost ranks exceed 300 s after the existing 5 s route replay. Deadline slack on the 1 s witness ranges from 0 to 47 s, median 8 s. Movement counts range from 21 to 50, median 39.

Tables: `tables/forecast_counts.csv`, `tables/rank_losses.csv`. Figure source: `figures/FigV3_forecast_counts_source.csv`.

## Resource failures and remaining limitations

The three-site and 25-site timing panels had no resource failure. Both panels stayed inside their configured state and arc limits.

The common-energy result is a prescribed-route check. A failed witness does not prove that no other path to the same site is feasible. Four simulated energy-ordering reversals remain, even though the model still ranks `R1 < R2`. Absolute repair cost at 1 s is about fourteen times the 5 s lifecycle on the three-site panel, and about 8.6 times on the 25-site panel. The 25-site extras are hypothetical. Rank-2 availability at 5 s remains sparse: 21 finite 1 s second ranks, of which 16 are lost after 5 s padding. No independent 25-site forward-certificate campaign was run; 25-site numerical checks are the cross-method and nested-prefix agreements.

## Archived dataset

`EV-Charging-Accessibility-Dataset/` contains folders 01–09 as described in its README. `08_experimental_results/` currently holds confirmatory, evidence closure, final audit, final eval, final scientific validation, reviewer extension, scale v1, scale v2 and validation v2. It does not contain the reviewer follow-up or this review-2 deposit. Missing follow-up and review-2 materials are staged in `dataset_update/` for a later archive update. Do not publish and do not change the DOI. The published archive was not modified.

## Files for the writing agent

- Protocol: `configs/flagship/review2/protocol.json`, `manifest.json`
- Pair analysis: `pairs_derived.json`, `pairs_direct50.json`
- Direct SUMO: `sumo_direct50.json`, `sumo_rank2_reuse.json`, `sumo_control_identity.json`, `direct50_trace_audit.json`
- Trace and k=2 checks: `archived_trace_audit.json`, `k2_crosscheck.json`
- Timing: `timing3/rows.jsonl`, `timing3/analysis.json`, `timing3/correctness.json`, `timing3/summary.json`
- Optional 25-site panel: `timing25_probe/probe.json`, `timing25/status.json`, `timing25/rows.jsonl`, `timing25/analysis.json`, `timing25/jobs/`
- Forecast and rank loss: `forecast_audit.json`, `rank_losses.json`
- Figures: `figures/FigV1_common_energy.pdf`, `figures/FigV2_temporal_resolution.pdf`
- Dataset staging: `dataset_update/`
- Commands: `COMMANDS.md`
