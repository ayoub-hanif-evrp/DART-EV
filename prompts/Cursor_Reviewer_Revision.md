# Cursor task | Focused experimental revision for the charging-accessibility paper

Work on `research/dart-ev-flagship` in `ayoub-hanif-evrp/DART-EV`. I reviewed commit `e2deef921ea5b58be8aef27d099759037b84bb9b`. Check the current HEAD, local changes and subsequent work first. If equivalent evidence already exists, verify and reuse it. Preserve unrelated work. Implement, test, run and summarize the additions below. A plan alone is insufficient.

## Scope and stopping point

The paper studies exact maintenance of the first k minimum departure-energy thresholds for distinct charging sites on a finite time-expanded network. Preserve the index, inverse transforms, tie semantics, repair rules, primary 5 s results and previously frozen experiments. Prioritize three scientific questions.

1. How large is the simulated reserve error on a prescribed witness, and what might explain it?
2. Does the reported traffic contrast survive finer time steps on the same origins?
3. When does maintaining the index repay its cost against strong exact alternatives?

Use a small, separate experiment driver and analysis functions following the existing conventions. Put new protocol files under `configs/flagship/reviewer_followup/` and outputs under `results/flagship/reviewer_followup/`. Reuse existing functions with explicit output destinations. Some existing entry points delete or overwrite rows, so inspect them before invocation. Never rerun them against their original output paths. Keep generated raw simulator files in a separate temporary directory. Do not change the published dataset folder, ZIP, paper, existing figures, locks or previous evidence. Do not publish, push or create a release. If a genuine correctness defect emerges, save a minimal failing example, isolate affected results and report it before changing core semantics. Continue unaffected work.

No new city, battery model, architecture, adaptive discretization algorithm, broad timing sweep, fitted safety margin or elaborate software infrastructure. Record actual outcomes, including reversals and failures. Do not tune workloads to favor any method.

## 1. Extract the evidence already paid for

Start with a read-only analysis and a small machine-readable ledger. The root README describes an older study. Use these sources for the current paper.

| Evidence | Source relative to results/flagship/ |
|---|---|
| Corrected complete-site counts, time grids, sensitivity, sealed probes, InTAS | final_scientific_validation/ |
| Main inventory comparisons and corrected 380-row evaluation | final_eval/run_final_eval/ |
| Primary query demand, constant graph, forward search and dependency measurements | reviewer_extension/run_production/ |
| Local-low and local-high 100-revision lifecycles | final_audit/run_corrected_timing/ |

Read the relevant protocols, source functions and row-level files. Use these checks to detect mix-ups. Investigate differences instead of forcing agreement.

- Experiment A was corrected in `3de083ea`. Use `complete_site_labels` for full-site counts. Never use the superseded truncated directory or infer a complete site count from two retained labels. Distinguish a time-only graph traversal from a capacity-feasible traversal.
- The 540 successful jobs comprise 384 primary, 144 fixed-graph and 12 forward jobs. The 16 fresh independent reference phases are a separate check. Verify how phase digests were compared and list queries, states, blocks, phases, methods and timing repeats covered. Separate cross-method matches, fresh forward checks and SUMO comparisons. Never count timing repetitions as independent validation cases.
- The 100-site label reduction of about 74.4% comes from the inventory panel. The approximately 15.5% current working-set reduction uses a separate memory comparison. Verify seed, machine and aggregation against `paper/figures/final/source_data/Fig4c_memory.csv` and the memory jobs. Give the other placement seeds as a sensitivity check. Separate current working set from peak RSS and theoretical label storage. Do not combine these with the earlier scale-v1 peak-memory figures.
- At 300 s the 32 block positions per condition correspond to eight unique origin IDs. Check repeated-origin agreement and report both weighted position counts and equal-weight unique-origin counts. Keep these origins separate from the eight distance-stratified sensitivity origins.

### Explain the 6.239× result without repeating the timing campaign

Read `final_audit/run_corrected_timing/{rows.jsonl,summary.json,provenance.json}`, `configs/flagship/validation_v2/` and `src/dart_ev/flagship/final_timing.py`. Use only matched uncached `index-topk` and `index-rebuild` jobs. Aggregate repetitions within block before taking the median of paired rebuild/repair ratios. Reconcile the following medians over eight blocks, each with 100 revisions.

| Quantity | Local low | Local high |
|---|---:|---:|
| Graph no-ops | 84 | 13 |
| Revisions changing requested answers | 15.5 | 85 |
| Cumulative changed-arc counter | 571.5 | 329.5 |
| Cumulative recomputed rows for repair | 13,953.5 | 10,299 |
| Repair lifecycle, seconds | 0.463 | 0.427 |
| Rebuild lifecycle, seconds | 0.970 | 2.694 |
| Median paired speedup | 2.012× | 6.239× |

Check the counter definitions and whether rebuilding skips no-ops. More effective updates can coexist with fewer cumulative row recomputations. Verify the pattern within blocks, and explain what the disturbance generator changes. Separate cold, update, query, reconciliation and label work where measured. Report unique physical roads, dirty states and changed arcs as different units. If missing, replay only the 16 original low/high traces once with counters outside the original clocks. Label that replay separately. Do not import the 30-revision query-panel counters into this table. Keep broad-update results, including the roughly 0.97× result, in their correct panel.

## 2. Investigate the simulator discrepancy first

Inspect `src/dart_ev/flagship/final_scientific_sumo.py`, `src/dart_ev/realism/replay.py`, `configs/experiment.yaml` and `final_scientific_validation/experiment_d/{cases_sealed,probe_plan,outcomes}.json`. The existing replay already reads battery traces and checks minimum charge. Retain and verify this behavior.

**Reanalyze all 16 paired cases.** Join by case ID. Verify route, endpoint, time origin, starting charge, seed, prefix, deadline, minimum battery and valid status. Confirm the +50 Wh reserve failures by rank and horizon. There are 2/8 for rank 1 and 5/8 for rank 2. All five rank-2 failures occur among the six rank-2 cases with deadlines extended beyond 300 s. Rank, path length and horizon are confounded. Do not infer that rank itself causes failures.

The stored pairs have identical elapsed times within each pair and a 100 Wh change in minimum battery for a 100 Wh change in entry charge. Use this as a diagnostic. For a fixed trajectory with charge-independent consumption, no charging and no clipping over the relevant range, the implied required entry charge is

    E_required = E_start + reserve - minimum_observed_charge

Verify that the minimum includes departure. Do not assume two summary points prove these conditions. Recover the raw traces or rerun the sealed cases in the new directory. Check trajectory equality, signed increments, battery limits and charge independence. Where clipping occurs, use the ordered signed sequence with the capacity cap and an independent forward feasibility check. Separate actual reserve shortfall from the error relative to the modeled threshold.

**Run a modest new matched validation panel.** Before observing outcomes, freeze 24 new distinct legal origins, targeting eight per existing free-flow distance stratum. Reuse the geometry, proxy exclusions and spacing logic in `final_scientific_validation.py`. Exclude the two existing eight-origin panels. If a stratum cannot supply eight under the spacing rule, report the shortfall. Keep unreachable cases visible. Use the same three proxies, issue 900 s, 26,800 Wh capacity, 1,340 Wh reserve, 0.1 Wh ticks and original vehicle parameters. Use both traffic conditions, the 5 s prediction grid and a common 600 s deadline for both ranks. This gives at most 96 origin–condition–rank cases. Save all selected witnesses before SUMO outcomes. Never extend the deadline selectively or replace failures. Use held-out traffic draws disjoint from fitting and earlier validation seeds. Record the actual demand and simulation seeds. Keep the original 16 cases separate.

1. Run the prescribed witness at model threshold +50 Wh when admissible. Save time-resolved battery, speed, acceleration, lane, position and signed consumption, with the actual simulator version, step and vehicle settings. Match request time, insertion delay, start/end positions, direction, charging behavior and reserve convention. Check for rerouting, teleportation, clipping and prefix mismatches.
2. Estimate the minimum feasible entry charge for the same route and traffic realization. Prefer a verified trace-based estimate with direct simulator checks immediately below and above the estimated boundary, targeting a 1 Wh bracket. Use fixed-seed bisection only after verifying monotonicity and reproducible trajectories. Flag unstable, unresolved or censored cases. Separate deadline misses, no witness, invalid runs and energy failures. A failed route does not exclude another path.
3. Report signed error (simulator minus model), MAE, RMSE, median, maximum and empirical upper-tail error with sample sizes. Give false-feasible counts and denominators for 0, 25, 50, 100, 150 and 200 Wh additional charge. Label direct observations and threshold-derived estimates separately. Report uncertainty from the bracket near each decision boundary. Count repeated probes as paired observations. Compare ranks within the same origin and condition when both are finite. Report distinct origins, unique route geometries and traffic draws.
4. For the seven original failures and matched successes, compare route length, elapsed time, stops, acceleration, auxiliary use and regeneration. If feasible, feed the realized speed history through the unchanged energy model to separate forecast trajectory error from vehicle-model disagreement. Avoid assigning causes without a controlled comparison. Do not fit or advertise a universal safety margin.

SUMO can continue driving at zero charge. The decision requires meeting the deadline and maintaining the reserve throughout. See [SUMO electric vehicle documentation](https://eclipse.dev/sumo/docs/Models/Electric.html).

## 3. Test the traffic result on matched time grids

Reuse `final_scientific_experiments.py`, especially `origin_record`, `build_index`, `_path_padding` and `run_experiment_b`. Do not run the original writer against its old folder.

- Reanalyze Experiment B first. Its eight stratified origins × two conditions give 16 cases. Finite first ranks at 1, 2 and 5 s occur in 16, 14 and 8 cases respectively. Finite second ranks occur in 6, 2 and 2. Existing rows already contain path padding, states, arcs and timings. This panel alone cannot establish whether the main traffic result survives.
- Run 1, 2 and 5 s on the **eight unique primary origins** in `VALIDATION_ORIGINS`, same conditions, placements, issue, forecasts, battery, 300 s deadline and no parameter changes. Map back to the 32 original positions and first verify exact 5 s reproduction against Experiment A. Check both the 32/32 versus 20/32 comparison at 1,742 Wh and its equal-origin counterpart. Also give the full paired distribution of rush-hour minus normal thresholds and the decisions at 1,500, 1,650 and 1,800 Wh. Explicitly count transitions involving unavailable ranks.
- Reuse the new 24 origins from Section 2 for the same 300 s grid comparison where resource limits permit. Keep this as a separate stratified sample. Use their 600 s 5 s builds for the second-rank application analysis. No new long-horizon timing campaign is needed.
- For each rank and grid report lost and gained availability, paired Wh changes only where both ranks exist, site switches versus numerical ties, and time-only counts. Compare matched origins on the same graph semantics. For lost ranks replay the finer witness with coarser advancement and record movement count, cumulative padding, slack and forecast-bin changes. Distinguish rounding on frozen durations from reevaluating time-dependent movements. The fixed-path bound of less than m times the step applies to m fixed positive durations. Treat 1 s as a finer reference.
- Record build time, graph size and comparable memory measurements. Use separate workers for peak memory if necessary. Retain resource-limit rows. Do not count an interrupted build as an unreachable site. Under resource pressure prioritize the original eight primary origins.

## 4. Test the computational comparison fairly

### Constant-graph demand

Use `src/dart_ev/flagship/reviewer_extension.py` and its frozen traces. The original complement used four blocks, while the primary panel used eight and changed graph extent with demand. On the complement, repair beat maintained demand in 0/4, 2/4 and 4/4 blocks at Q = 1, 4 and 32 respectively. A universal crossover at four is unsupported.

Use the existing four complement blocks rx-b00 through rx-b03, materialize the same 32 origins for every method at each phase and query nested prefixes Q = 1, 2, 4, 8, 16, 32. Keep the original 30 revisions, k = 2, 300 s deadline, 5 s grid, three timing repetitions and no snapshot cache. Compare repair, maintained demand and selective demand. Randomize method order reproducibly within cells. Reuse existing Q cells only if the implementations, hardware and timing protocol are demonstrably comparable. Otherwise run these three methods together for all six volumes, at most 216 timed lifecycles. Keep historical rebuild comparisons separate. No need to rerun the 540 jobs.

Include cold construction, updates, cache invalidation and queries. Keep correctness work outside clocks. Compare every requested threshold after initialization and every revision against matching fresh results or a verified reference. Verify that fixed-graph queries match the corresponding subset of the full graph answers. Show each block's ratios, median paired ratios, range and win counts against each rival. Give intervals between tested volumes and retain nonmonotone reversals. Four blocks warrant descriptive conclusions.

### One stronger independent baseline

The existing forward oracle is scientifically useful. In `flagship/independent_certificate.py`, `propagate_max_charge` sorts all graph states on every trial charge, while `ProbeCache` can retain complete predecessor and state arrays. This is unnecessary work for timing threshold-only queries. Preserve the original checker unchanged.

- Add a small benchmark-only forward variant. Reuse a valid time order across probes on one current graph version, refresh on relevant graph changes including in-place edits, keep maximum attainable charge per time-state and evaluate ordered raw samples. Avoid storing predecessor arrays for threshold-only output. Share sufficient feasibility information across rank searches. Early exit once the requested number of distinct sites is reached is valid for that predicate only. Never cache a partial set as a complete answer.
- Match integer units, initial reserve, capacity clipping, multiple terminal states per site, continuation past terminals and unreachable ranks. Include sorting, graph maintenance and all preparation inside the appropriate lifecycle clocks. Never import answers from the index. Test against the full oracle and adversarial small cases before timing.
- Repeat only the original forward subset, rx-b00 and rx-b01, Q = 1 and 4, with the original query-dependent graph extent and three repetitions. Compare the optimized forward method with repair and maintained demand on the same machine and traces. Verify every phase. Report the original and optimized designs separately. If a stronger competitor wins, preserve that result. Do not claim a comparison with an external algorithm unless actually implemented with equivalent semantics.
- Document `DemandDrivenBackward` in `incremental/forward_search.py` and `SelectiveDemandCache` in `comparators/selective_demand.py` from the actual routines. Give concise pseudocode, work and memory bounds, memoization, invalidation, pruning and no-op behavior. Check selective invalidation after additions, deletions and identity-only changes. Do not describe either as a fresh independent search for every origin if computations are shared.

## 5. Deliverables and acceptance

Return one compact result directory containing the frozen design, case-level rows, paired tables, exact commands, test outcomes and `WRITING_AGENT_HANDOFF.md`. Include the actual CPU, OS, language/runtime, worker count, thread settings, timers, memory definition and simulator configuration per campaign where available. Distinguish configured and observed versions. Mark missing historical fields unknown. Do not include private paths, hostnames or personal identifiers.

Produce at most three new publication figures, each with source CSV, vector PDF and 600 dpi PNG. Use legible axes, color-blind-safe colors, distinguishable markers, concise legends, units, and no paragraphs or oversized titles inside plots.

1. Route error by rank with a zero reference and reserve-failure proportions versus margin, with denominators in the caption.
2. Rank availability by grid and paired normal/rush-hour decisions, with distinct samples clearly separated.
3. Constant-graph lifecycle ratios by Q, with all four block values visible and a parity line.

Use a small table for local repair work. No decorative maps. Check figures at journal column width. Keep data and scripts for new measurements separate so the authors can later prepare a versioned Zenodo supplement.

In the handoff, label each result as archived, reanalyzed or newly measured. Give a source path and denominator for each proposed number, explicit changes to claims and all unresolved discrepancies. Flag the current manuscript's suggestion that forward binary search was competitive at one origin. In the original two matched blocks it was slower than all four methods by median lifecycle time. Verify this and report the optimized comparison independently.

Give the writing agent two attribution pointers. Rajan et al. (2021), p. 3, already describe [inverse consumption profiles](https://doi.org/10.4230/OASIcs.ATMOS.2021.11). Dorfman et al. (2023), §7, cover [minimum initial charge and graph reversal](https://doi.org/10.4230/LIPIcs.ESA.2023.42). Keep the focus on distinct-site truncation under monotone transfers and exact identity-sensitive repair. Leave manuscript revisions to the writing agent.

Run focused tests for full-site counts, rank ties, cached answers after edits, ticks versus Wh, clipped regeneration, reserve breaches before arrival, absolute versus elapsed time, invalid trips and aggregation. Check that no historical results changed. If SUMO inputs, archives or compute limits block an experiment, complete independent analyses and give the exact missing input, commands and affected cells. Never substitute simulated outcomes, silently drop a case or report a planned job as completed. Finish with a short summary of findings, remaining uncertainty and files changed. Stop there.
