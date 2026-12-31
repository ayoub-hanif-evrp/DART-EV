# Writing-agent handoff: reviewer follow-up

This note is the scientific handoff for the focused revision. The paper was not rewritten. Historical deposits, the published dataset, locks and previous figures were left unchanged. New protocol files are under `configs/flagship/reviewer_followup/`. New measurements are under `results/flagship/reviewer_followup/`.

Labels used below: **archived** means read from a previous deposit; **reanalyzed** means recomputed from archived rows or recovered traces; **newly measured** means produced in this revision.

A later timing correction replaced the first 252 follow-up clocks. Those first jobs excluded graph and index initialization from `cold_ms`. They are preserved as superseded evidence under `results/flagship/reviewer_followup/superseded_query_only_timing/`. Use only the corrected demand and forward measurements below.

## What the revision was asked to settle

1. How large is the simulated reserve error on a prescribed witness, and what might explain it?
2. Does the reported traffic contrast survive finer time steps on the same origins?
3. When does maintaining the index repay its cost against strong exact alternatives?

The index, inverse transforms, tie rules, repair semantics, primary 5 s results and frozen experiments were not changed.

## Machine, timers and simulator

Newly measured campaigns used Windows 11, CPython 3.12.10, one worker process per timed lifecycle, `OMP_NUM_THREADS=1` and the matching BLAS/NumExpr thread limits, and `perf_counter_ns`. Peak memory, where recorded, is the process peak working set. Logical processors on the measurement machine: 24. CPU identification in the demand summary is the platform processor string only.

The corrected timing contract includes graph construction, index or baseline initialization, the initial query, revisions and subsequent queries. Component times are stored separately as `init_ms`, `initial_query_ms`, `cold_ms`, `update_ms` and `query_ms`. `lifecycle_ms = cold_ms + update_ms + query_ms`. Shared topology, footprint and forecast-field preparation remain outside the clock, matching the historical reviewer-extension protocol.

SUMO was configured as 1.28.0. The new control manifests report observed version `SUMO 1.28.0`, step length 1 s, and the original vehicle parameters: 26,800 Wh capacity, 1,340 Wh reserve, 1,015 kg, 800 W auxiliary, 0.65 recuperation. Demand seeds were 691201 (normal) and 691205 (rush hour). Simulation seeds were 691202 and 691206. Fitting seeds 691001/691003/691005/691007 and earlier validation seeds 691101/691105 were excluded.

Historical timing provenance records Windows, CPython 3.12.10 and the same processor family. Several historical thread and memory fields remain unknown where the deposit does not record them.

## 1. Archived evidence, reanalyzed

Source ledger: `results/flagship/reviewer_followup/ledger.json`.

### Complete-site counts and the 32 positions

Experiment A after `3de083ea` is the complete-site deposit. The superseded top-k truncation directory was not used.

At 300 s the 32 block positions per condition are eight unique origins. Repeated positions of the same origin and condition have identical ranks. Source: `results/flagship/final_scientific_validation/experiment_a/rows.jsonl`, 64 block-position rows.

At 1,742 Wh, reanalysis of those rows and `tables/accessibility_by_charge.csv` gives:

| Accounting | Normal | Rush hour |
|---|---:|---:|
| Weighted positions with a first rank at or below 1,742 Wh | 32/32 | 20/32 |
| Equal-weight unique origins | 8/8 | 5/8 |

The three rush-hour failures are `1499532548`, `1499520886` and `1499531309`. These eight primary origins remain separate from the eight distance-stratified sensitivity origins.

### Experiment B is not the primary traffic panel

Experiment B used the frozen sensitivity eight, not `VALIDATION_ORIGINS`. Finite first ranks at 1, 2 and 5 s are 16, 14 and 8 of 16. Finite second ranks are 6, 2 and 2. Source: `results/flagship/final_scientific_validation/experiment_b/rows.jsonl`.

### The 540 jobs and the 16 reference phases

`results/flagship/reviewer_extension/run_production/rows.jsonl` contains 540 successful jobs: 384 primary, 144 fixed-graph complement and 12 forward. Timing repeats are 0, 1 and 2. They are repeated clocks, not independent scientific cases. Those 540 jobs include initialization.

The separate correctness file `run_production/correctness.json` has 16 checks: blocks `rx-b00` and `rx-b01`, query volumes 1 and 4, phases 0, 10, 20 and 30. All checks matched a fresh graph and the stored digests. Cross-method digest matches, these fresh forward checks, and SUMO comparisons are different objects and should not be added together.

### Memory and label storage

These three quantities are different.

- Inventory panel, 100 sites, repair: retained-label medians 142,308 versus 555,482, a 74.38% reduction. Source: `results/flagship/final_eval/run_final_eval/findings.json` blocks. This is the figure nearest the previously quoted 74.4%.
- Cold k=2 label reduction on the rank panel is 75.07%. Same findings file, `rank`.
- Current working set, Fig4c, 100 sites, seed 2026120401: top-k 296.172 MiB versus all-site 350.379 MiB, a 15.47% reduction. Other placement seeds: 15.00% at 2026120402 and 15.20% at 2026120403. Source: `paper/figures/final/source_data/Fig4c_memory.csv`.
- The same memory panel has a 75.25% label reduction at seed 2026120401. That is not the inventory-panel 74.38%.
- Current working set is not peak RSS, and neither figure is the earlier scale-v1 peak-memory result.

The later grid campaign recorded process peak working set after sequential builds in one process. Those values accumulate and are not comparable per-resolution memory measurements. Isolated workers were not used. Do not compare `median_peak_rss_mib` across 1, 2 and 5 s grids.

### The 6.239× local-high result

Recomputed from `results/flagship/final_audit/run_corrected_timing/rows.jsonl` using only uncached `index-topk` and `index-rebuild` jobs. Repeats were median-aggregated inside each block, then the paired rebuild/repair ratio was median-aggregated over eight blocks.

| Quantity | Local low | Local high |
|---|---:|---:|
| Graph no-ops | 84 | 13 |
| Revisions changing requested answers | 15.5 | 85 |
| Cumulative changed-arc counter | 571.5 | 329.5 |
| Cumulative recomputed rows for repair | 13,953.5 | 10,299 |
| Repair lifecycle, seconds | 0.463 | 0.427 |
| Rebuild lifecycle, seconds | 0.970 | 2.694 |
| Median paired speedup | 2.012× | 6.239× |

The deposited local-high ratio is 6.238966918628263. Rebuilding still performs discovery and mapping. It skips label reconstruction only when the graph batch is empty. `changed_arcs` is a cumulative arc counter, not a count of unique roads.

A separate counter replay of the same 16 traces, outside the original clocks, found median cumulative dirty states 322 on local-low and 316 on local-high, and median unique physical roads touched equal to 1 on both families. Source: `results/flagship/reviewer_followup/counter_replay.json`. More effective updates can therefore coexist with fewer cumulative changed arcs and similar dirty-state totals. The local generator changes a small road set; high versus low changes how often those disturbances alter answers.

The mixed 100-revision panel has median rebuild/repair 1.065×. The roughly 0.97× broad-update figure belongs to the later 30-revision reviewer panel, not to this 100-revision table. On that reviewer panel, broad revisions at 32 origins have median rebuild/repair near 0.96. Source: `results/flagship/reviewer_extension/SCIENTIFIC_FINDINGS.md` and `tables/localized_vs_broad.csv`.

## 2. Simulator discrepancy

### Original 16 paired cases, reanalyzed

Raw batteries were recovered from the original sealed probe directory and re-read. All 32 trips are valid, prefixes match, and each pair has identical elapsed time. Traces have the same length, identical speed sequences and identical signed increments. No pair clips at capacity. Minimum charge includes the departure sample through the stored minimum convention, and a 100 Wh increase in entry charge raises the minimum by 100 Wh in every pair.

The diagnostic

`E_required = E_start + 1,340 - minimum_observed_charge`

is therefore applicable on these traces.

The +50 Wh reserve failures are confirmed: 2/8 rank-1 cases and 5/8 rank-2 cases. All five rank-2 failures are among the six rank-2 cases whose deadline was extended beyond 300 s. Rank, path length and horizon remain confounded on this original panel. Source: `results/flagship/reviewer_followup/sumo_original_pairs.json` and `tables/sumo_original_pairs.csv`.

Across the 16 above-threshold probes, signed model error has MAE 60.4 Wh, median 35.9 Wh, maximum 166.9 Wh and minimum −52.0 Wh. Two cases have negative signed error: `1499519943-rush_hour-r2` at −17.10 Wh and `1499536640-rush_hour-r1` at −52.05 Wh. Only the second produced a false-infeasible below-threshold decision. Neither negative case is a +50 Wh reserve miss.

A realized-kinematics replay of the unchanged vehicle coefficients is close to SUMO consumption: median SUMO-minus-replay gap 6.3 Wh overall, 13.2 Wh on the seven +50 Wh failures and 5.1 Wh on the other nine. The forecast path underestimates realized consumption by a median 85.3 Wh on the failures and 19.2 Wh on the others. Failures also have longer routes and longer elapsed times: median 52 edges and 369 s versus 11 edges and 122 s. This comparison supports forecast-trajectory disagreement as the larger term. It does not isolate a single causal mechanism, and it is not a fitted safety margin. Source: `sumo_original_energy_diagnostics.json`.

### New matched panel, newly measured

Before any new energy or SUMO outcome, 24 origins were frozen with seed 2026123001: eight near, eight mid and eight far, excluding both earlier eight-origin panels. No stratum shortfall occurred. Source: `configs/flagship/reviewer_followup/origins.json`.

Witnesses were sealed at a common 600 s deadline on the 5 s grid. Of 96 origin–condition–rank cases, 91 had a witness and 5 rank-2 cases had no second time-reachable site. No deadline was extended and no failure was replaced. Source: `configs/flagship/reviewer_followup/sumo_cases_sealed.json`.

All 91 screen probes at threshold +50 Wh were valid and prefix-matched. Direct +50 Wh false-feasible outcomes: 14/91. All 14 are rush-hour reserve misses. None missed the 600 s deadline. Rank 1: 6/48. Rank 2: 8/43. Normal traffic: 0 false-feasible at +50 Wh on this panel. Only two traffic realizations were evaluated. Do not generalize the rush-hour concentration to all traffic conditions.

Each estimated boundary was checked by two further probes: one at the estimate minus 1 Wh and one at the estimate plus 1 Wh. The confirmed interval is therefore 2 Wh wide. All 91 estimated cases had the below probe infeasible and the above probe feasible. Signed error, simulator minus model, on 91 cases:

| Statistic | Value |
|---|---:|
| MAE | 48.34 Wh |
| RMSE | 62.09 Wh |
| Median | −14.50 Wh |
| Maximum | 125.04 Wh |
| Minimum | −253.39 Wh |
| Empirical 90th percentile | 67.31 Wh |
| Rank-1 MAE / median / max | 37.23 / −2.96 / 125.04 Wh |
| Rank-2 MAE / median / max | 60.75 / −25.51 / 105.16 Wh |

The sample covers 24 origins, 68 distinct witness edge sequences and two traffic draws. Repeated below/above probes are paired observations of the same route and traffic realization. Where both ranks are finite, 43 pairs, rank-2 error exceeds rank-1 error in 18 pairs; the median rank-2 minus rank-1 error is −14.13 Wh. Rank is not a uniform error amplifier on this common-deadline panel.

The most negative case is `1499518965-normal-r2`: model threshold 2,471.3 Wh, estimated required entry 2,217.9 Wh. The model can overestimate as well as underestimate.

Threshold-derived false-feasible counts, using the estimated boundary, denominator 91:

| Added charge | False-feasible |
|---|---:|
| 0 Wh | 38 |
| 25 Wh | 25 |
| 50 Wh | 14 |
| 100 Wh | 6 |
| 150 Wh | 0 |
| 200 Wh | 0 |

Only the +50 Wh row is a direct observation. The other margins are derived from the estimated thresholds. The +50 Wh derived count matches the direct observation, 14/91. Near-boundary uncertainty from the 2 Wh-wide confirmed interval affects one case at 0 Wh and one case at 25 Wh. These are empirical counts on this panel. They are not a recommended universal margin.

SUMO can continue at zero charge. The decision used here required both the deadline and the 1,340 Wh reserve throughout.

Figure: `figures/FigR1_route_error.pdf` and `.png`, source `figures/FigR1_source.csv`. Caption should state the 91 estimated cases for the error panel and the denominators 91 for derived margins, with the direct +50 Wh point using 91 observed probes.

## 3. Time grids

Primary origins were rebuilt at 1, 2 and 5 s, 300 s deadline. The fresh 5 s ranks reproduce Experiment A on 16/16 origin-condition cases. No build hit a resource limit. Source: `grids/reproduction_5s.json` and `grids/rows.jsonl`.

On the eight primary origins, a first rank exists in 8/8 cases at every grid and both conditions. The 1,742 Wh decision is:

| Grid | Weighted normal | Weighted rush | Equal-origin normal | Equal-origin rush |
|---|---:|---:|---:|---:|
| 1 s | 32/32 | 22/32 | 8/8 | 6/8 |
| 2 s | 32/32 | 22/32 | 8/8 | 6/8 |
| 5 s | 32/32 | 20/32 | 8/8 | 5/8 |

The traffic contrast survives finer steps. It is slightly smaller at 1 s and 2 s because rush-hour origin `1499531309` has first threshold 1,719.4 Wh on those grids and 1,761.3 Wh at 5 s. The 5 s grid also reports one time-only site for that rush-hour case, while the 1 s grid reports two.

Decisions at 1,500, 1,650 and 1,800 Wh are unchanged across the three grids on the primary panel. At 1,800 Wh both conditions are 32/32 and 8/8. Paired rush-minus-normal first-rank differences, all eight origins finite: median 38.75 Wh at 1 s and 2 s, range −9.4 to 120.3 Wh; median 47.45 Wh at 5 s, range −7.1 to 120.3 Wh.

Second-rank availability on the primary panel is grid-sensitive: 5 and 4 of 8 at 1 s, 4 and 3 at 2 s, and 1 and 1 at 5 s, normal then rush hour.

The new 24-origin sample is separate. At 300 s, first-rank availability is 24/24 and 23/24 at 1 s, 23/24 and 22/24 at 2 s, and 16/24 and 16/24 at 5 s. Second-rank availability on that sample is 7/24 and 5/24 at 1 s, 3/24 and 3/24 at 2 s, and 2/24 and 1/24 at 5 s. At 600 s and 5 s, all 48 origin-condition builds succeed, 48/48 have a first rank and 43/48 have a second rank. That 600 s row is the second-rank application count for the new SUMO panel.

Lost ranks from 1 s to 5 s: 31. Gained ranks: 0. For every lost rank, replaying the finer witness with 5 s advancement produces a rounded elapsed time above 300 s. The fixed-path padding bound is therefore consistent with deadline loss after coarser rounding. Source: `grids/lost_rank_padding.json`. This replay uses the current forecast field; it is not a frozen-duration arithmetic check.

A writing recommendation, not a new experiment: use the 1 s results as the principal reference for the accessibility application, and retain 5 s for the computational benchmarking. Distinguish those purposes explicitly. The 1 s grid remains a finer reference, not continuous time.

Figure: `figures/FigR2_time_grids.pdf`. Keep the primary and new stratified samples separate in the caption. The figure now shows first-rank availability, second-rank availability, the 1,742 Wh equal-origin decision by grid, and the equal-origin charge curves.

## 4. Computational comparison

### Constant-graph demand, newly measured after the timing correction

Existing Q = 1, 4 and 32 complement cells were not reused. Implementations, machine state and the missing Q = 2, 8 and 16 cells were not demonstrably comparable. All six volumes were rerun for repair, maintained demand and selective demand: 216/216 timed lifecycles succeeded, with no cross-method digest mismatch. Source: `demand/rows.jsonl`, `demand/summary.json` and `demand/analysis.json`.

These corrected clocks include initialization. Median cold times on the 32-origin graph are 1,208 ms for repair, 1,171 ms for maintained demand and 1,405 ms for selective demand. The superseded query-only campaign had reported an index cold median of 0.028 ms because construction finished before the clock started.

The graph always contains the same 32 origins. Repair lifecycle medians stay near 6.9–7.9 s across Q. Demand methods become more expensive as more origins are queried.

Maintained demand / repair, median of four block ratios, and repair win counts:

| Q | Median ratio | Range | Repair faster |
|---|---:|---:|---:|
| 1 | 0.815 | 0.799–0.965 | 0/4 |
| 2 | 0.895 | 0.829–1.019 | 1/4 |
| 4 | 1.035 | 0.945–1.235 | 2/4 |
| 8 | 1.298 | 1.146–1.372 | 4/4 |
| 16 | 1.487 | 1.416–1.788 | 4/4 |
| 32 | 2.059 | 1.892–2.112 | 4/4 |

Selective demand / repair: median 0.824, 0.920, 1.079, 1.275, 1.432 and 1.783 at Q = 1, 2, 4, 8, 16 and 32. Repair is faster in 0/4, 1/4, 2/4, 4/4, 4/4 and 4/4 blocks.

A universal crossover at four origins is not supported. On this constant graph, maintained demand is cheaper in every block at one queried origin, usually cheaper at two, mixed at four, and slower from eight onward. Including initialization reduced the high-Q ratios relative to the superseded query-only clocks. Four blocks support only a descriptive statement. Non-monotone block curves are retained in `tables/demand_ratios.csv` and Figure R3.

Untimed checks on `rx-b00` at phases 0, 10, 20 and 30, for Q = 1 and 32 on the 32-origin graph, matched the independent certificate and the optimized forward ranks. Source: `correctness.json`. Cross-method phase digests matched on every timed cell. The fresh-certificate checks remain a sampled subset, not every revision of every cell.

### Original and optimized forward search

Archived original forward binary search, reanalyzed on the two matched primary blocks with query-dependent graph extent, was slower than all four methods by median lifecycle time. Those archived clocks include initialization.

| Block | Q | Original forward | Repair | Rebuild | Maintained demand | Selective demand |
|---|---:|---:|---:|---:|---:|---:|
| rx-b00 | 1 | 0.101 s | 0.056 s | 0.057 s | 0.067 s | 0.078 s |
| rx-b00 | 4 | 23.806 s | 3.540 s | 3.820 s | 4.687 s | 5.850 s |
| rx-b01 | 1 | 0.642 s | 0.267 s | 0.243 s | 0.262 s | 0.359 s |
| rx-b01 | 4 | 13.430 s | 1.881 s | 1.868 s | 2.211 s | 2.937 s |

The manuscript suggestion that forward binary search was competitive at one origin is not supported by these two matched blocks.

The benchmark-only optimized forward method was then retimed on the same subset with initialization included: 36/36 jobs, no digest mismatch. Median lifecycle times:

| Block | Q | Repair | Maintained demand | Optimized forward |
|---|---:|---:|---:|---:|
| rx-b00 | 1 | 0.054 s | 0.052 s | 0.090 s |
| rx-b00 | 4 | 4.066 s | 4.064 s | 18.518 s |
| rx-b01 | 1 | 0.213 s | 0.218 s | 0.412 s |
| rx-b01 | 4 | 1.543 s | 1.835 s | 8.880 s |

The optimized method remains slower than repair and maintained demand on every cell. On `rx-b00` at Q = 1 and Q = 4, maintained demand is slightly faster than repair after initialization is included. Original and optimized designs must be reported separately. Untimed checks on `rx-b00` Q = 1 and 4 with query-dependent extent matched the certificate.

### Comparator documentation

`DemandDrivenBackward` evaluates the same backward recurrence as the index, but only on states reachable from the requested origin. It memoizes rows until `graph.revision` changes, then clears the cache. A query walks the reachable subgraph in post-order and retains at most k labels per state. Shared rows mean it is not an independent fresh search for every origin. Work is proportional to the queried reachable subgraph; memory is the cached rows for those states.

`SelectiveDemandCache` memoizes exact top-k rows with dependency sets on outgoing arcs, children and terminals. After a graph update it marks dirty sources and cached parents. Additions or state-list growth force a conservative clear. Identity-only changes are detected when stored arc or terminal sets no longer match the live graph. Unchanged rows are reused. A no-op revision with an unchanged revision counter leaves the cache intact. It is also a shared demand cache, not a fresh independent search.

The optimized forward baseline reuses one time order, stores maximum attainable charge only, caches complete site sets by start charge, and may stop a predicate count early. A partial count is never stored as a complete answer. The original `propagate_max_charge` checker was not modified.

## Claim changes

- Do not describe the original 16 SUMO cases as evidence that rank itself causes reserve failure. Deadline extensions and longer paths are confounded there.
- On the new common-deadline panel, +50 Wh reserve misses are 14/91 and occur only under rush hour in the two evaluated traffic draws. Median signed error is negative: the model is often conservative, while the upper tail still exceeds 100 Wh.
- Do not advertise a fitted or universal safety margin. The 150 Wh and 200 Wh rows are empirical counts on 91 cases.
- Describe the SUMO boundary check as probes at the estimated threshold ±1 Wh, forming a 2 Wh-wide confirmed interval.
- The 5 s traffic contrast at 1,742 Wh remains, but the finer grids give 22/32 rather than 20/32 rush-hour positions. Report both weighted and equal-origin counts.
- Coarse grids hide first-rank availability on the new stratified 300 s sample and hide many second ranks even on the primary origins.
- Do not claim a universal demand crossover at four origins. After the timing correction, maintained demand is cheaper than repair in 4/4 blocks at Q = 1.
- Do not use the superseded query-only follow-up clocks.
- Do not claim that original forward binary search was competitive on the two matched blocks.
- Keep 6.239× as a local-high 100-revision result. Keep the broad-update near-parity result in the 30-revision reviewer panel.
- Keep 74.38% label reduction, 15.47% current working-set reduction and peak RSS as separate statements.
- Do not compare sequential grid peak-RSS values across time resolutions.

## Attribution

Rajan, Baum, Wegner, Zündorf, West, Schieferdecker and Delling, ATMOS 2021, p. 3, already describe inverse consumption profiles: https://doi.org/10.4230/OASIcs.ATMOS.2021.11

Dorfman, Kaplan, Tarjan and Zwick, ESA 2023, Section 7, cover minimum initial charge and graph reversal: https://doi.org/10.4230/LIPIcs.ESA.2023.42

The remaining claim is distinct-site truncation under monotone transfers, together with exact identity-sensitive repair.

## Remaining limitations

- SUMO remains a simulator check of prescribed witnesses. A failed witness does not prove that every path is infeasible.
- Only two traffic realizations were evaluated on the new SUMO panel.
- The realized-kinematics replay uses the same vehicle coefficients on observed speeds. It is a diagnostic, not a second certified energy model.
- Four timing blocks cannot support a population crossover claim.
- Fresh-certificate checks cover selected `rx-b00` phases, not every revision of every timed cell.
- Fixed-graph Q-prefix answers were not separately matched against the corresponding subset of the Q = 32 answers.
- The 1 s grid is a finer reference, not continuous time.
- Historical thread settings and some memory definitions are incompletely recorded.
- Grid peak working-set values are cumulative process peaks from sequential builds.
- Raw SUMO traces are retained outside the compact result directory. Case-level outcomes and diagnostics are inside it.
- No field measurements were added.

## File index

- Frozen design: `configs/flagship/reviewer_followup/protocol.json`, `origins.json`, `sumo_cases_sealed.json`, `manifest.json`
- Ledger and timing explanation: `results/flagship/reviewer_followup/ledger.json`, `counter_replay.json`, `tables/local_repair_work.csv`
- Original SUMO reanalysis: `sumo_original_pairs.json`, `sumo_original_energy_diagnostics.json`
- New SUMO panel: `sumo_new_screen.json`, `sumo_new_estimates.json`, `sumo_new_bracket.json`, `sumo_new_summary.json`, `tables/sumo_new_cases.csv`
- Grids: `grids/rows.jsonl`, `grids/new_origins_600s.jsonl`, `grids/summary.json`, `grids/lost_rank_padding.json`, `tables/grid_*.csv`
- Corrected demand and forward: `demand/`, `forward/`, `tables/demand_ratios.csv`, `correctness.json`
- Superseded query-only timing: `superseded_query_only_timing/`
- Figures: `figures/FigR1_route_error.*`, `figures/FigR2_time_grids.*`, `figures/FigR3_demand_ratios.*` with matching source CSVs
- Commands and tests: `COMMANDS.md`, `test_outcomes.json`
