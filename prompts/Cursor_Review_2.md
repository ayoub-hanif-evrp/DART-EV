# Focused experimental revision for the charging-accessibility paper

Work on `research/dart-ev-flagship`. The reviewed results correspond to commit `f90f189d7f1623689f10ae9566aee1b4ba0b5c69`. Check for subsequent work first. Reuse any equivalent completed tests. Preserve the current paper, historical results, sealed inputs and published data. Keep all additions in a separate experiment and results directory, for example `results/flagship/review2/`.

The aim is to answer two questions. At one departure charge, do both selected routes meet the reserve and deadline? How do the computational costs of preserving those choices change with the time step? Keep the inverse profiles, truncation, tie handling, update logic and forecasting model unchanged. If you find a genuine discrepancy, preserve a minimal failing case and isolate its cause before changing the method. Report unfavorable findings and resource limits.

## 1. Test both selected routes at the same charge

Start with `results/flagship/reviewer_followup/` and its sealed configuration. Read `sumo_cases_sealed.json`, `sumo_new_screen.json`, `sumo_new_estimates.json` and `sumo_new_bracket.json`. Use the existing 24 origins, two traffic realizations, five-second planning grid and 600 s deadline. Match by origin and traffic realization, then rank. Verify unique case IDs, distinct sites, ordered thresholds and route identity. Preserve all 48 origin–condition cases. Five have no modeled second route. List them separately and use the 43 complete pairs for the conditional analysis.

For each pair and margin m in {0, 25, 50, 100, 150} Wh, give both alternatives the same departure charge B = R₂ + m. Compare each simulated entry requirement with B. A pair succeeds if both requirements are at most B and both routes meet the deadline. Report both pass, only first passes, only second passes and neither passes. Check charge bounds, units, validity and route matching. Compute full-precision results and a sensitivity interval from the actual failed and successful bracket charges. Do not round before comparison.

The following independent calculation from the archived estimates is a cross-check. Compute it from the records. Do not use these counts as inputs or targets for the direct simulations.

| Added Wh | Normal, both pass | Rush hour, both pass | Combined |
|---:|---:|---:|---:|
| 0 | 19/22 | 4/21 | 23/43 |
| 25 | 21/22 | 4/21 | 25/43 |
| 50 | 22/22 | 10/21 | 32/43 |
| 100 | 22/22 | 19/21 | 41/43 |
| 150 | 22/22 | 21/21 | 43/43 |

At +50 Wh, the estimates give eight pairs where only the second route fails and three where only the first fails. None of the five margin classifications for any pair straddles the estimated joint boundary within ±1 Wh. Check this directly. Count cases where the simulated ordering reverses, and check robustness using both route brackets.

### Confirm the +50 Wh result directly

Reuse the sealed routes and unchanged SUMO 1.28.0 protocol in `src/dart_ev/flagship/reviewer_followup.py`. Each second route was already screened at R₂ + 50 Wh. If you can verify the identical control state, route, charge, vehicle and seed, reuse that observation and run the 43 first routes at R₂ + 50 Wh. Otherwise rerun both alternatives in a matched batch of 86 independent route replays from the same respective states. Run the alternatives separately. Never insert both vehicles together or visit both sites sequentially.

Check the actual initial Wh, path through the prescribed stop, departure state, full-trip minimum including departure, maximum charge, evidence of clipping at zero or capacity, and arrival within 600 s of the request. The reserve is 1,340 Wh and capacity is 26,800 Wh. Compare direct and derived decisions case by case. For the original 91 screens and 182 boundary probes, inspect raw battery traces if available. Distinguish unrecorded maxima from verified absence of clipping. If controls cannot be reconstructed, retain the derived analysis and identify precisely what could not be observed.

The reference used to select the sealed witnesses constructs complete site rows. Cross-check the bounded k = 2 result on the same cases. Compare thresholds, site identities and route sequences separately. If equal-energy paths differ, label which paths were simulated. A failed prescribed route cannot rule out a different path to the same site.

## 2. Run a matched time-resolution benchmark

Start from the corrected `run_timing_job` in `reviewer_followup.py`. Its step and three-site topology need explicit experiment parameters. Reuse the bounded rebuild path in `reviewer_extension.py`. Ensure the selected step reaches every graph, movement rounding, update and correctness check. Verify the actual number of sites. Never use the superseded query-only timers.

- Freeze four existing trace blocks rx-b00 through rx-b03 before timing. Use the same eight materialized origins per block at every resolution, with nested query prefixes of four and eight. Fix k = 2, deadline 300 s, issue 900 s and the three actual access proxies. Run 1, 2 and 5 s on identical physical revision sequences of 30 updates. Preserve event times in physical seconds. Do not regenerate disruptions for a more favorable result.
- Include bounded repair, bounded rebuild, maintained demand and selective demand. Use three randomized timing repeats per cell in fresh single-worker processes. The primary design has 288 timed lifecycles. A one-block resource pilot is appropriate. If resources permit, repeat with a separate frozen 25-site inventory. Keep that extension separate. Prioritize complete matched three-site results over extra inventory sizes.
- Include graph construction, method initialization, first query, all revisions and subsequent queries. Keep common topology and forecast preparation outside the clock. Report elapsed components, lifecycle time, isolated process peak working set, states, arcs, effective revisions, recomputed fraction with denominator, and finite first and second ranks. Separate broad and local update costs and graph no-ops. Measure diagnostic work outside the comparative clock.
- Compare numerical thresholds at initialization and all 30 revisions across methods at each resolution. Check the four-origin answers against the corresponding eight-origin subset. Verify selected phases independently by fresh forward propagation. Different resolutions can legitimately produce different answers. Log limits or failures explicitly. Compare matched completed blocks and state their number.
- Take medians across repeats within a block, form comparator time divided by repair time within that block, then summarize paired ratios, ranges and wins across blocks. Retain individual block rows. The five-second control in this design covers eight materialized origins. Keep it separate from the existing 32-origin Table 5. Do not extrapolate its speedups to a finer grid.

## 3. Check what changes during a trip

Instrument forecast lookups outside timing. Review `CostView.row` in `realism/online.py` and `Field.movement`, `travel` and `_travel_tick` in `realism/models.py`. The first lookup includes insertion time. Later movements use rounded entry times. Log the actual bin, event activation, fallback tier, duration and energy. Separate historical bin changes, within-bin local event effects and changes between revisions.

Count routes with movement lookups in multiple bins at 300 and 600 s, by condition and rank. Crossing a boundary during the last movement alone does not count. Verify whether switching bins actually changes a cost for the same movement. Give one observed example if available. Otherwise report the absence. Do not manufacture an example. If needed, use an additional, separately labeled departure spanning a boundary.

Verify the paired 1 s to 5 s transitions. The two origin panels together lose 15 of 63 finite first ranks and 16 of 21 finite second ranks. Preserve panel-specific counts. Explain losses using the existing route replay and, where available, deadline slack and movement count.

## 4. Return a compact scientific handoff

Supply the paired case table, margin summary, direct versus derived checks, matched timing rows and summary, forecast audit, resource failures and concise text for the writing agent. Include the exact inventory, local-event generation and restoration rules, timing-blind workload selection, energy rounding, forecast fallback rules and machine identification that records support. Separate newly observed CPU information from historical metadata.

Identify what the archived dataset contains and stage only missing tables and analysis materials for a possible update. Include source data for the final figures. Verify whether the plotting routines match the manuscript figures before claiming they reproduce them. Do not publish or change the DOI. Avoid a general refactor, new routing methods, extra theoretical claims, or a new traffic campaign in this pass.
