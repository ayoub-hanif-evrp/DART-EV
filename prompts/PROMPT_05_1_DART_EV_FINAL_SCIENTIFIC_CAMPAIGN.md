# PROMPT 05.1 — DART-EV: Scientific Integrity, Experimental Identification and Final DTA 2027 Paper Campaign

**Version:** 1.0 · 28 November 2026  
**Repository:** https://github.com/ayoub-hanif-evrp/DART-EV  
**Target:** 11th International Symposium on Dynamic Traffic Assignment (DTA 2027)  
**Role:** Principal transportation researcher + SUMO experimentalist + skeptical reviewer + reproducibility engineer  
**Execution policy:** Start with integrity correction and small integration tests. STOP at mandatory human approval checkpoints. Never launch a large campaign merely because unit tests pass.

---

## 0. Mission and non-negotiable scientific standard

Produce a **competitive, technically defensible, publication-quality short paper** for DTA 2027. Aim for compelling quantitative results, interpretable mechanisms, meaningful operational effect sizes, robust controls, strong figures and an auditable research artifact. The desired result is not another large software framework, nor an artificially successful algorithm. A well-identified positive, negative, conditional or mixed result is acceptable. A trivial, underpowered, confounded or unverifiable result is not.

The central research question is:

> Under recurring and nonrecurring congestion, how do the freshness and measurement primitive of traffic information influence experienced route choice, charging-access travel times, redundancy-aware accessibility and decision regret?

Working title (only if both environments are validly evaluated): **The Value of Fresh Traffic Information for Electric Vehicle Charging Accessibility under Recurring and Nonrecurring Congestion: A Microscopic Simulation and Decision-Regret Analysis.**

Fallback title if perturbation evidence is inadequate: **Aggregate Travel-Time Estimation and Experienced EV Charging Accessibility: A Controlled Microscopic Validation Study in Casablanca.**

Do not assume current information is better, historical information is worse, or a hybrid wins. Do not aim to obtain a particular p-value. Great results mean a credible effect (or credible absence of one), a physically interpretable explanation, and operational implications that survive reasonable sensitivity checks. Report contradictory findings and uncertainty. No cherry-picking destinations, routes, departures, demand draws, incidents, seeds, metrics or favorable panels after seeing confirmatory results.

This prompt supersedes Stage 5 as the prospective experimental plan; Stages 1–5 remain immutable exploratory/historical artifacts. Do not silently overwrite old outcomes or retroactively relabel their gates. Do not reopen Stage 4 locked holdouts (Friday prayer/Ramadan) to rescue a result. Do not add a DUE/SO solver, RL, GNN, metaheuristic, or a new routing algorithm unless separately authorized. The study is conditional, low-penetration route-choice analysis on a dynamically loaded network, not an equilibrium assignment or a network-wide intervention.

### 0.1 Conference fit and deadlines (verify at start and before final manuscript)

Official pages checked on 28 November 2026:

- https://dta2027.org/about/ — time-dependent networks, dynamic assignment, simulation, route/departure choice, real-time management, computational/data-driven modeling and evolving mobility systems.
- https://dta2027.org/submissions/ and https://dta2027.org/key-dates/ — live pages show **31 January 2027** short-paper deadline, **1 March 2027** notification, **9–11 June 2027** symposium at Université Gustave Eiffel, Champs-sur-Marne, France. Older indexed copies showed 15 January. Use **15 January 2027 as conservative internal manuscript-ready target** unless researcher decides otherwise. Length/template/review criteria were not yet announced; recheck, save dated evidence, never invent conference requirements.

Position the contribution as **value of traffic information for route choice on a time-dependent network**, with charging sites and redundancy as a concrete decision application. Explicitly connect instantaneous versus experienced costs, route selection under imperfect information, nonrecurring congestion and implications for information provision. Do not suggest that using SUMO automatically makes the work a DTA model. Do not submit or contact the organizers without explicit permission.

## 1. First action: inspect and freeze the actual repository

1. Read README, pyproject, configs/stage1–5, all Stage 4/5 reports, prompts, CLI, tests, and `paper/manuscript.md`, `paper/main.tex`, `paper/references.bib`. Inspect the actual modules named in §2 and committed compact/raw results. Verify the current Git commit with `git rev-parse HEAD`, not a tree SHA. Review baseline referred to as `34c67b9` in the two independent reviews; verify whether it is a commit/tree and whether the latest revision differs. Record actual SHA, branch, dirty status, data versions/licenses, platform, Python/SUMO/TraCI versions and binaries. Do not assume a current file still contains an old defect.
2. Preserve existing artifacts with hashes and provenance. Use a dedicated branch, e.g. `stage5-1-integrity-final`, and new paths `configs/stage5_1.yaml`, `src/dart_ev/stage5_1/`, `results/stage5_1/`, `reports/stage5_1/`, `paper/stage5_1/` (shared fixes may touch earlier source but not overwrite historical outputs). Record actual commands/commits, changes and unresolved blockers. No destructive Git operations, credentials or personal absolute paths in published artifacts.
3. Generate `reports/stage5_1/BASELINE_AND_REVIEW_RESPONSE.md`: each review finding, file/line, independent evidence, correction, regression test, integration evidence, status. Treat the numbers below as reviewed historical claims to reproduce, not guaranteed correct new results.
4. Inspect hardware/time budget and available raw files, check SUMO version compatibility, route files and network hashes. If missing resources, report exact recovery steps; do not simulate from invented data. Freeze the phase A plan before changing the implementation.

## 2. Phase A — scientific integrity repair (mandatory P0)

### A1. Actual seeds and simulation realization

Reviewed source path `src/dart_ev/stage5/parallel_probes.py::_one_probe` invokes `src/dart_ev/energy/probes.py::_run_scenario_with_probes` without passing a seed to SUMO. `backgrounds.py` passes `--seed`; probe execution writes requested seed as metadata without applying it. The reviewed primary CSV contains 1,237 records, with 486 cross-seed route matches and all 486 exactly identical duration, delay, arrival and energy. Reproduce these counts from the baseline CSV using keys `(scenario, requested_dep_s, origin_edge, path_hash)` with validated cardinality. Check calibration, spatial, interference, snap and all other probe callers.

- Make seed an explicit required argument for every scientific simulation. Record full argv, effective seed (query effective option if supported), SUMO version, configuration hash, demand hash, RNG/demand seed separately, execution ID, start/end, return code, stdout/stderr hash and output hashes. Refuse a successful record if execution manifest is missing or inconsistent.
- Do not mistake different seed labels for different realized traffic. Verify different seeds affect a deliberately stochastic fixture; same input/seed replay must be reproducible within declared tolerance. A deterministic case may legitimately be identical, but document why.
- Audit old data as **PROVISIONAL / INVALID FOR CLAIMED MATCHED REPLICATION**, not necessarily invalid for all exploratory uses. Do not relabel old output as corrected.

### A2. Correct vehicle identity, interference and outcome joins

`stage5/interference.py` selects `parsed[0]` in isolated runs. Independently reparse all 12 committed XML files (three batched and nine isolated); join by exact probe ID, reject duplicates/missing. Reviewers report corrected absolute differences in seconds: night `[0,2,0]`, normal `[1,35,120]`, rush `[11,5,1]`; median 2 s, not 524 s. Verify raw XML, all nine IDs and durations, preserve before/after tables. Two cases exceed 30 s; batching cannot be declared safe based on median alone.

- Separate physical execution identity from role assignments. Preserve many-to-one mapping using keys including realization, environment, t0, origin/arrival edge AND positions, vehicle profile, physical route hash, simulator/experiment version. Hash canonical full external route (including origin) and separately verify actual physical route sequence. Validate one-to-one execution outcomes and many-to-one joins, require exactly two distinct sites for k=2; no weaker fallback merges or `iloc[0]` when multiple matches exist.
- Require actual departure/arrival, valid duration, timing identity `arrival - requested = duration + insertion delay` within one step, correct probe ID, no unrelated vehicles, valid SUMO return, route verification and endpoint position tolerance defined before run. Check reported `routeLength` as diagnostic, not proof of route identity. Fail on unknown or malformed values (including NaN/Inf); write strict JSON. Test route hash collisions and empty/origin=site routes explicitly; if same-edge geometry cannot be represented, exclude with reason at planning, not based on outcome.
- Keep isolated one-trip branches as primary unless independent pilot demonstrates acceptable batching across strata AND the researcher explicitly approves it. Optional batching pilot: at least 18 paired probes across conditions, report median, p90, max, sign/ranking/deadline changes and background effects; propose median <=5 s and p90 <=30 s plus no unexplained >60 s or changed deadline classification, subject to pre-pilot approval. Do not tune batch size on confirmatory outcomes.

### A3. Teleportation, censoring and actual traversal

`parallel_probes.py` accepts unknown teleport status via `bool(None)==False`; all reviewed primary (1,237) and calibration (302) rows have empty teleport status while completed=True. Strict audit helper exists but isn't enforced. Fix all callers and the historical traversal parser; absence of an XML attribute is not evidence of zero.

- Prefer TraCI per-step `simulation.getStartingTeleportIDList()` / `getEndingTeleportIDList()` plus full log and route trace. Keep warnings enabled. Record probe and background events separately. Confirm collector completeness from start/restore to horizon and exact IDs. If using logs as alternative, validate against TraCI on a fixture and document all relevant teleport mechanisms; missing logs => unknown. Test an intentionally teleported vehicle and incomplete event stream. Consider disabling teleports only as a separate sensitivity with identical policy across arms; gridlock/censoring must not disappear.
- A probe with verified teleport, removal, unexpected reroute, failed execution, missing trace or unknown QC is not a valid physical traversal. Preserve outcome status and reason; never convert unknown to a successful trip. Background teleportations can contaminate edge traversal measurements: reject affected traversals, report rate by environment/realization and sensitivity; investigate material background artifacts before continuing.
- Use full traversal observations only. Exclude partial first/last background edges unless positions prove full traversal, teleported passages and malformed exit times. Do not interpret background `vehroute` silence as evidence that all journeys were physical. Correct handling of junction/internal-edge time must be verified with a tiny instrumented network. Use actual edge entry/exit trace and deterministic ID ordering; retain turn/junction delay as a diagnostic if primitives assign it differently.

### A4. Energy and endpoint consistency

Use existing representative Dacia profile only after checking current configuration: usable C=26.8 kWh, departure SOC=0.30, terminal safety reserve b=0.05, alpha=0.117249 kWh/km, auxiliary load=0 in primary surrogate. Available energy is `B=C*(SOC-b)=6.7 kWh`. Never add current SOC to reserve. Correct `critical_soc.py` and every report/figure/JSON predicate:

```
SOC_min(site)  = b + E_min(site)/C
SOC_fast(site) = b + E_fast(site)/C
no feasible route if SOC < SOC_min
binding on time-optimal route if SOC < SOC_fast and a feasible alternative exists
nonbinding if SOC >= SOC_fast (within tolerance)
```

If SOC_min>SOC, classify infeasible, not merely binding. Distinguish equality tolerance and unreachable sites. Corrected arithmetic-only legacy thresholds: median minimum 7.124%, median fastest 7.325%, max minimum 8.589%, max fastest 9.204%; regenerate because old endpoint geometry may differ. Prior `energy_binding_at_soc30=true` conflicts with manuscript. Include regression fixtures (zero-length, equality, infeasible, nonbinding, faster infeasible/slower feasible), correct initial edge energy, same route time/energy/endpoint convention in all methods. Document battery model limits; do not claim actual low-SOC energy validation from fully charged probe traces. If auxiliary-power sensitivity is performed, use 0.3/0.8/1.5 kW only as clearly labeled engineering assumptions; avoid combinatorial runs.

### A5. Statistical integrity and legacy gates

Fix `stage5/analyze.py::destination_cluster_bootstrap`: resampled duplicate destinations must retain multiplicity (bootstrap already-computed destination means directly or assign each resampled cluster a unique draw ID). Test analytic sample `[10,100,300]` drawn A,A,C => 106.6667, not 155. Check paired joins, weights, missingness and no double-counting shared executions. Legacy `gates_v5.py`: enforce all configured coverage/tail/deadline loss conditions if recomputing an audit, correct BR planned denominator (36, not 216), verify sign conventions and endpoint clock, per-seed thresholds (AND/OR as contract specifies). Preserve legacy frozen results and original FAIL; label corrected legacy audit separately. Do not reuse these arbitrary pass/fail scientific gates as requirements for the new paper. New gates govern integrity and precision, not favorable results.

### A6. Regression tests and execution quality

Add focused tests for each finding, synthetic fixture with unrelated background first tripinfo, missing/duplicate IDs, malformed XML, command seed propagation, cached output mismatch, route/position mismatch, teleport unknown and positive, origin edge, censored outcomes, bootstrap duplicate draws, causal timestamp leakage, paired contrast sign, candidate oracle nonnegative regret, shared route mapping, and actual k=2 distinct-site combinations. Tests must fail on the defective behavior; show pre-fix reproduction and post-fix result. Run relevant legacy tests, lint/type checks as practical and document failures. All config/data/hash changes invalidate cached outcomes, including `--force` truly forcing a rerun. Cache identity must include executable/version, demand, state, network, intervention, vehicle and config hash. Do not silently reuse historical calibration labels or F6 lock.

**P0 stop / approval:** provide actual patch summary and tests, review response matrix, corrected raw XML audit, SOC arithmetic, and a machine-readable integrity checklist. Request researcher approval to run Phase B. No large experiments yet. If fixes are impossible, record BLOCKED and stop rather than moving on.

## 3. Phase B — prove the experiment before scaling (mandatory P1)

Primary preferred execution architecture: record background traffic and its state at decision time t0, then branch alternative probe routes from that common pre-decision state. Explore SUMO `--save-state.rng`, `--save-state.precision`, `--load-state`, TraCI `simulation.saveState`/`loadState`, and a separate new process with original route inputs. **State saving is not guaranteed to preserve every internal car-following/lane-changing state, scheduled vehicle or cross-platform RNG state.** Test this; do not claim exact matched counterfactuals merely because state files exist.

1. Use same SUMO version/platform/thread settings, input files, signals, demand realization and event schedule for each alternative. Load pending demand exactly once; check arrival/departure counts and IDs after restore. Preserve original RNG state and document precision. Create a canonical state fingerprint before route injection: simulation time, sorted vehicle ID/edge/lane/position/speed/route, pending demand if observable, signal state/phase/time, restrictions, active event state, and provenance. Compare state fingerprints and hash observation cutoff data. Establish numeric tolerances before test (e.g. 1e-3 m and m/s for serialized state; exact IDs/lane/phase/times). Explain any unavailable field. Never claim latent state identity from observable fingerprint alone.
2. Compare uninterrupted no-probe background to restored no-probe continuation on an instrumented fixture and realistic network (at least 60–300 s, then full horizon on a small set). Require same IDs, departure/arrival events and signal schedule within declared tolerances; inspect speed/position traces and aggregate costs. Compare repeated identical probe branch results. Compare restored versus from-zero replay for at least 3 routes across normal/rush and perturbation; justify whether restore is sufficiently faithful. If not, fall back to from-zero replay with **probe injected only at t0 via TraCI** and verify actual pre-t0 fingerprints/observations match. Do not pre-add a probe that alters RNG before t0. If replay also fails, stop and resolve.
3. Post-t0 background differences are legitimate effects of probe insertion/route choice, but quantify them on a small diagnostic set. Report background travel time, counts, throughput and probe-induced divergence. Use identical matched starting states, not an assertion that full post-decision background trajectories remain identical. Probes are counterfactual single-driver alternatives, not a simultaneous fleet.
4. Validate time-dependent cost measurement on a small network with a controlled red signal, changing speed, queue, origin/end positions and internal junctions. Check path-clock arithmetic, completed observation windows, travel time from timestamps vs speed-derived approximation and causality. Use explicit route traces and tripinfo comparison. Test actual different seeds, future observation contamination and a known teleport. Verify arrival at intended site-edge endpoint rather than claiming physical charging bay access.
5. Run limited integration cohort (suggested 12–24 unique route executions plus no-probe controls; not a performance study). Include at least two distinct real demand/RNG draws, repeated identical route and same t0, night/rush or normal/rush, one perturbed condition, different sites, known shared route, and a deliberately censored/teleported fixture. Audit outputs manually from raw XML/events, independent of production aggregator. A second validation script must compute identity, timing and endpoint checks from raw records without importing the result summary functions.
6. Optional rerun small Stage 5 reference subset (e.g. 6–12 cases covering old extremes/ordinary cases) to estimate impact of corrections; report historical versus corrected as diagnostic, not confirmatory. Do **not** automatically rerun all 1,237 Stage 5 probes or recalibrate old F6 simply to reproduce a confounded study. Prioritize new design. If F6 is retained, recalibrate using corrected pilot only.

**P1 integrity pass conditions:** zero unexplained metadata/ID/route/clock mismatches, zero unknown probe QC among records labeled valid, all negative fixtures detected, actual effective seeds verified, common pre-decision observable state proven within approved tolerance, restore/no-probe comparison acceptable or validated replay fallback, correct causal cutoff, reproducible route results and traceable artifacts. Censored trips may exist and must be recorded. Do not demand that all real congested trips finish; demand complete accounting and correct validity classification. If any condition fails, STOP. Submit `INTEGRATION_AUDIT.md`, manifest, state differences, raw checks and proposed runtime budget for approval before protocol/pilot.

## 4. Phase C — freeze a focused scientific experiment (mandatory P2)

### C1. Research hypotheses, primary estimand, interpretation

Primary operational question: does the advantage of fresh information (relative to historical) in bounded two-site decision regret change between recurring and nonrecurring congestion? Secondary: analogous effect on same-route estimation MAE, main measurement-primitive effect, deadline coverage, tail errors, and mechanisms explaining variation.

- H1 (mechanism): completed full-edge traversal and speed-derived measurements yield different experienced path-time errors, particularly at junctions/queues and low support.
- H2 (conditional): historical information can be competitive in recurring traffic.
- H3 (primary): freshness may have larger value under nonrecurring congestion than recurring conditions. Sign is a hypothesis, not a success criterion.
- H4 (decision): lower travel-time MAE need not imply lower experienced regret or better accessibility.

Choose **one primary contrast** before the pilot is unblinded to confirmatory data: equal-weighted freshness-by-environment interaction on two-site restricted decision regret (defined §6). Predeclare the two measurement-specific interactions as secondary, and the same contrast on path MAE as key secondary. If pilot shows regret is structurally zero because route choices have no diversity, revise the candidate design once using training/pilot evidence only, log it, and re-freeze. Do not choose the primary outcome based on which produces the largest observed difference. Effect scales 30 s and 60 s are proposed interpretation anchors, not pass thresholds; justify by expected journey duration/operational relevance on pilot, freeze before test. Use interval estimates rather than promising significance.

### C2. Core factorial design: 2 × 2 × 2, repeated measures

| Information freshness | Aggregate speed-derived (A) | Completed full traversals (T) |
|---|---|---|
| Historical (H) | H-A | H-T |
| Current (C) | C-A | C-T |

Evaluate the four estimators under **R: recurring** and **U: nonrecurring** conditions. Each shares the same planned route candidates, physical endpoints, vehicle, background realization within each environment, timestamp and actual outcome for a given route. All four predictors are computed cheaply from a common set of executed routes, not four separate microscopic campaigns.

Control all avoidable construction differences:

- Use a common observation window width W (proposed 300 s), same clock bins, identical declared information latency and freeze at t0. Use complete windows ending at/before decision cutoff; historical training samples the corresponding within-scenario clock window in prior training draws, current uses that window in the current no-probe background only. Completed traversals qualify by exit time <= cutoff (and within window), even when entry preceded the window; no unfinished journey can be labeled complete at t0. State precisely how aggregate speed uses vehicle-seconds and how traversal windows use exit times. Historical data are from separate prior synthetic realizations, never from future test outcomes. Both historical/current receive the same known recurring regime and t0; do not leak future intervention details to either.
- Aggregate A: `tau_A = length / weighted_mean_speed` with sampledSeconds weights; implement safe treatment of zero/near-zero speeds, empty intervals and clipping if used, same rule in H-A and C-A. SUMO edgeData travel time is speed-derived approximation; not actual traversal. Completed T: arithmetic mean of observed full physical traversals (predeclare), with identical edge/junction convention; historical mean over pooled eligible observations within the time bin. Do not compare mean vs median only in one cell. If using explicit movement/turn cost, apply same convention or isolate as a secondary diagnostic; document residual differences in what A and T measure. Counts and vehicle-seconds are distinct units; never treat sampledSeconds as independent samples.
- Freeze comparable support criteria, common max age/latency, missingness/fallback and valid cost rules, with rationale. Primary all-route decision comparison may use a **single neutral free-flow fallback** for all missing cell estimates, to avoid confounding by a different prior; sensitivity uses the same frozen pooled historical prior for all cells (clearly label historical information in C). A paired-common-support analysis on edges/routes with all four observations is required as a diagnostic, with denominators and coverage; do not quietly remove low-support cases from primary. Historical samples naturally may have more observations: quantify effective support, use optional deterministic matched-count/one-training-draw sensitivity if feasible, distinguish freshness from amount of information. Acknowledge factorial is a controlled comparison of operational estimators, not a universal causal effect of freshness or measurement independent of sampling/selection mechanisms.
- Keep departure snapshot path sum as primary for all four methods. It is causal at t0 and deliberately not a prediction of future evolving link states. A common causal time-indexed historical-profile propagation or a turn-aware estimate may be a single labeled diagnostic if budget permits; no future edgeData/realized exit times used for routing. Retrospective sequential/speed integration allowed only as noncausal diagnostics. No hindsight route selection.
- **Baseline F0** free-flow, and H-T (strong historical) are mandatory. Optional one hybrid, only if useful: reliability blend of C-T with H-T, calibrated exclusively on disjoint pilot/training, includes H-T-only weight zero and C-T-only weight one in search, lock parameters. Do not prioritize a hybrid if factorial already answers question. No claim of new estimator mathematics.
- Export per-route predictions with path hash, cutoff, time bin, route-edge count, fallback fractions weighted by length/time, mean age, counts/support, signal/turn proxy and estimate. Archive raw edge contributions for a stratified fixed subset including extreme costs (audit after scoring, not filter). Log values excluded by physical rules; don't truncate tails post hoc.

### C3. Demand and nonrecurring intervention

Use Casablanca-SUMO as a synthetic benchmark on a real OSM network, NOT observed Casablanca travel-time data. Synthetic one-year expansion does not constitute independent observed days. Use source rush-hour demand as proposed primary regime for a focused paper; one normal-regime check may be optional if explicitly frozen and budget allows. Keep old Stage 4 holdouts locked. Re-verify provenance and any claimed calibration against real data; do not claim field validation. For genuinely varied **synthetic** realizations, freeze a demand-generation mechanism before test (e.g. bounded departure jitter and small volume variations on existing valid OD routes, with explicit seed, unique IDs, no negative times, correct order, no demand outside simulated horizon). Preserve plausible OD mix and route permissions; quantify actual departures, counts, flows, speed and congestion; report changes vs source archetype. Distinguish demand RNG from SUMO behavioral RNG. No claim of independent field days.

For each evaluation draw, generate R and U using the **same base demand, behavior seed and vehicle profile**; U receives one predeclared localized, temporary nonrecurring disruption. Proposed: nonzero speed reduction or capacity restriction at a corridor selected using training geometry and traffic exposure only; do not close every admissible path or make stations inaccessible by design. Fix exact mechanism (SUMO implementation, affected edges/lanes, timing, severity and duration), avoid mixing speed reduction and capacity restriction as if equivalent. Pick a plausible perturbation with visible traffic effects using **training/pilot traffic diagnostics only**, not route regret or estimator wins. Keep event active early enough for a full observation window before the first evaluation t0 and throughout intended exposure; document if it ends while some trips run. Separate onset and recovery analysis only if predeclared. Historical fields remain trained on R; fresh fields observe actual R/U at t0 and do not receive future intervention labels/parameters. Verify event implemented by lane permissions/speed/count/queue traces; quantify physical manipulation check (speed, flow, queue, affected/unaffected corridors, gridlock/teleport rates). If no meaningful change in traffic, revise on pilot then freeze, or report perturbation failure; no severity tuning on test. Include exposed and unexposed origins selected from training geometry and report both without claiming citywide generalization.

### C4. Route candidates and EV relevance

Use documented partial three Type2-compatible site inventory from Stage 5 (verify canonical IDs, access/type evidence, uncertainty, snap alternatives and licenses). State partial inventory, no actual charging, queue, operational availability or electricity-service validation. Maintain common site-edge proxies with physical endpoints. Freeze the main snap and one documented alternative sensitivity, based on geometry not favorable results.

Candidate set per origin: for each site, at most two distinct feasible loopless routes (one free-flow shortest and one historically plausible alternative, e.g. shortest under H-T with deterministic tie-break or training-only diversity criterion). Choose deterministic alternative diversity rule (e.g. minimum difference in edge length overlap, predeclared maximum detour ratio, connected passenger-allowed turns); if no alternative, record it, never invent a path. Candidate generation uses training network/costs only, no test outcomes or U-specific information. Freeze candidate hash and route list before confirmatory runs; same candidates across all four estimators, all draws, R/U and SOC levels, provided physical permissions remain valid. Exclude unreachable origins by pre-outcome graph checks with flow diagram. A separate unrestricted router comparison is optional and explicitly exploratory; do not claim candidate-set oracle is global optimum. Verify connectivity and actual route traversability using SUMO; no silent fail-open graph permission checks.

Primary access SOC 30% and reserve 5%, evaluate same executed paths across 8%, 10%, 15%, 30% departure SOC (proposed, confirm before freeze; below reserve invalid). Compute modeled feasibility by energy of full physical path, independent of observed journey outcomes when selecting route. Compute critical SOC and feasible site counts k=1/2. Use low SOC sensitivity to demonstrate **when EV feasibility constrains candidate choice**, not artificially lower primary SOC until a benefit appears. Report if energy remains nonbinding; then distinguish generic multi-facility traffic-information results from EV-specific feasibility results. No charging-service or citywide equity claims. With aux=0, geometry-based feasibility can be reused without extra simulations; low-SOC result is modeled surrogate, not a low-battery driving experiment. If time-dependent energy considered, only causal costs for selection and explicit retrospective feasibility sensitivity, no leakage.

### C5. Cohort, replication and budget (proposed defaults; freeze before test)

Select origins using deterministic geography/distance/exposure strata and graph connectivity, independent of test outcomes. Start with **8 primary origins, 2 decision times (e.g. 1500 and 2100 s if event timing permits), 6 independent synthetic evaluation demand/behavior draws, 2 environments, <=6 routes per case**. This is 192 case-environment combinations, <=1,152 microscopic single-route branches, reused by all four estimators, multiple SOC levels and deadlines. Actual size depends on route availability and deduplication. This is a proposed scope ceiling, not a demand to spend resources. Freeze all IDs and draws. Four or more training draws (R), two or three pilot draws disjoint from training/test; generate genuinely different demand realizations and behavior seeds, not repeated metadata. Select a fixed algorithm for seeds, hash actual demand inputs. No test run or outcome inspection until freeze and approval; if previously exposed, register replacement before analysis.

Use pilot paired realization-level variation to estimate attainable precision (FHWA guidance on replication; not pretend 6 draws imply high power). Report interval width or approximate minimum detectable effect for chosen primary interaction using conservative pilot variance, with sample-size rationale. Six draws may provide wide uncertainty; prioritize independent draws rather than increasing correlated paths. Propose a one-time increase/reallocation before freeze if feasible and approved, within stated computational cap; never adapt sample size after seeing confirmatory effect. If limited budget, reduce origins/times and retain as many independent draws as possible; disclose precision limitation. Avoid unbounded Stage 5 reruns. Budget separately for training background runs, pilot, full branch executions, optional snap/normal robustness. Record estimated wall-clock/storage from measured pilot, maximum workers and stop condition, checkpointing/resume. If cap exceeded, stop and request approval rather than quietly trimming panel.

### C6. Protocol and approvals

Write immutable `configs/stage5_1.yaml`, `protocol.md`, manifest with all hypotheses, primary/secondary estimands, weights, candidate generation, splits, actual seeds, event schedule, cutoff, fallback, QC, horizon, exclusions, practical effect scales, planned denominators, statistical analysis, sensitivity and resource cap. Use new seeds and a hash/commit; outputs tied to exact protocol. Audit all assumptions with supervisor.

**P2 stop / approval:** deliver DTA fit + literature gap, explicit frozen candidate/experiment plan, power/precision approach, exact pilot vs test split and budget. Request approval to run only Phase D pilot. No test predictions/outcomes may be generated yet. If protocol changes after pilot, version and reapprove before test. Do not use pilot outcomes as confirmatory.

## 5. Phase D — pilot and final lock (mandatory P3)

Run the approved pilot only, covering all four estimators, R/U, and low-SOC calculations; e.g. 3–4 origins, 2 t0, 2 draws, 2 environments, <=6 routes. Pilot is for checking measurement validity, support, route diversity, exposure, censoring, performance/storage and feasibility of planned precision. Verify each factor actually changes intended information, and candidate choices are not mechanically identical across every cell. Include a controlled toy example where route ranking changes as traffic changes; this is a test, not a result target.

Produce pilot summary with complete planned/executed/valid counts, physical state checks, event manipulation, route choice diversity, fallback/support fractions, censoring, runtime and data volume. If a cell lacks data, fix comparability using a pre-outcome rule and explicitly revise freeze. Optional hybrid calibration (if approved) only on pilot labels; include pure H-T and C-T in candidate weights, justify all choices and lock. Do not choose an event/route/origin based on making a preferred estimator win. Do not remove a difficult cohort to make MAE look smaller. If resource constraints or structural identifiability make the main study untenable, recommend a narrower honest paper instead of running blind.

**P3 stop / approval:** issue final protocol lock/hash, pilot diagnostics, independent verification, precision/runtime budget and planned route counts. Obtain explicit researcher approval before confirmatory campaign. Pass conditions concern integrity, manipulation validity and adequate design, not favorable performance. No further parameter/metric/selection changes after confirmatory exposure. If a new material implementation bug is discovered during test, halt, preserve exposure log, correct and obtain approval for a replacement cohort or explicitly label affected analysis exploratory; do not conceal.

## 6. Phase E — confirmatory decision and prediction analysis (P4)

### E1. Estimands and consistent clocks

For each case c=(origin,t0,draw,environment), candidate route p and site s:

- In-motion actual `Y(c,p)=arrival_actual-depart_actual`; compare predicted path duration `T_hat_m(c,p)` with Y for MAE, signed errors and tail metrics.
- Request-to-arrival actual `Z(c,p)=arrival_actual-t0`, including insertion delay. Use Z for operational accessibility/regret. A duration prediction is not a request-to-arrival prediction; either explicitly use duration estimates as decision scores (primary) or add a separately frozen causal delay estimate in a sensitivity. If comparing predicted deadlines to observed request-to-arrival, label clock mismatch/proxy and report motion-only and request-clock classification separately; do not conflate.
- `T_hat_m` is sum over physical route edge costs in the common departure snapshot, including initial edge and consistent terminal geometry. Costs are finite, nonnegative under contract. Deterministic tie-break (site ID, route hash). All route scores use only available t0 information.
- Site cost is minimum predicted score among modeled-energy-feasible candidates to that site. k=1 chooses one best site-route; k=2 chooses two distinct sites and a route for each minimizing max predicted score. Interpret k=2 as two **alternatives** if either one of two selected sites is unavailable before departure; max is a worst-case access proxy, not a tour or live stochastic outage probability. Compute T1/T2, feasible sites, site choice and pair identities. Never aggregate a one-site outcome as a complete k=2 pair.

### E2. Bounded candidate-set oracle and regret (primary DTA contribution)

Let A_k(c,SOC) contain feasible choices of k distinct site-route alternatives based on modeled energy and known permissions, frozen independently of microscopic outcomes. For a choice a, `L(c,a)=max_{p in a} Z(c,p)`. Policy m chooses `a_m=argmin_a max_{p in a} T_hat_m(c,p)` and the experienced hindsight reference chooses `a*=argmin_a L(c,a)`. Then

`Regret_m(c)=L(c,a_m)-min_{a in A_k} L(c,a)`.

This is a bounded ex-post oracle on identical candidate geometry and same pre-decision state, not attainable information and not a network-wide/system-optimal dynamic solution. Enumerate the tiny candidate pair set independently; ensure regret >=0 within tolerance. Calculate regret at k=2, SOC=30% primary, k=1 and other SOC secondary. Report true choice infeasibility separately; if A_k empty, regret undefined for every method, denominator still reported. No claiming two counterfactual probes are physically driven together.

Handle failure and censoring before test: use a common decision-relative horizon H (proposed 1800 s; simulator may run longer to verify completion/teleports, but cutoff is uniform). For a fully valid observed physical journey, use `min(Z,H)`; a journey confirmed still pending at H with complete tracking contributes H to restricted loss and a non-success at deadlines <=H. Unknown telemetry/teleport/invalid route is **unknown**, not a physically observed delay; for primary compute restricted regret bounds using unknown route loss in [0,H] (or tighter proven bounds), with valid reference and selected-pair uncertainty propagated by enumerating choices or conservative interval arithmetic. Report point estimates on complete oracle cases only with coverage, plus bounds/sensitivity on all feasible planned cases; do not drop unknown routes from the oracle and claim global or complete regret. Horizon-capped regret and physical completion fraction are both mandatory; report uncapped complete-case regret separately. No inf-inf arithmetic. Integrity accounting must cover 100% planned records and no known defects in those declared valid. Proposed minimum complete valid oracle-case coverage 90% overall and in each environment; if below, report bounds/limited evidence and seek review, not data deletion or extra runs aimed at improving effect. Distinguish censoring from QC failure, and document selection bias.

### E3. Factorial contrasts and statistical inference

Define an equal-weighted per-realization outcome for each estimator and environment: average over the fixed origins, departure times and (for MAE) candidate route sets with explicitly specified hierarchy (each origin equally weighted, each time equally, each route within origin-time equally; do not let origins with more candidates dominate). Do not mix route- and assignment-weighted denominators. Use common feasible matched case panel for the primary paired contrasts, report missing/bounds separately. For metric M where lower is better:

```
V_A,R = M(H-A,R) - M(C-A,R)
V_T,R = M(H-T,R) - M(C-T,R)
V_A,U = M(H-A,U) - M(C-A,U)
V_T,U = M(H-T,U) - M(C-T,U)
Delta_A = V_A,U - V_A,R
Delta_T = V_T,U - V_T,R
Delta = (Delta_A + Delta_T)/2   # primary on restricted k=2 regret
```

Positive Delta means the value of current information increases under nonrecurring conditions (it does NOT imply current always wins). Also compute measurement-type contrast `M(A)-M(T)` within freshness/environment and `Delta_T-Delta_A` as three-way interaction. Report absolute seconds and relative effects only where denominator is meaningful. Provide all four cells per environment, signs, CIs, case counts and per-realization values. For regret, compute on identical eligible site-route pairs. Do not select an arm based on performance then compare against a weaker baseline only.

**Unit of independent replication:** synthetic demand/behavior draw, paired R/U and all methods within draw; origins, times, route geometries and shared links are correlated. Primary inference conditional on frozen origin/time sample. Calculate paired realization-level contrast first, show each draw and mean with 95% t interval (assumptions/df explicit; with few draws interpret cautiously), optional paired draw-level bootstrap with multiplicity preserved (e.g. 10,000 draws, frozen seed). If reporting medians, distinguish median of paired differences vs difference of medians. Never treat 1,152 executions or thousands of estimator rows as independent replications. Secondary destination sensitivity may resample origin clusters while retaining multiplicity; cannot establish independent traffic days; leave-one-origin/draw-out diagnostics, no spatial independence claim. Avoid asymptotic mixed effects with only a handful of independent draws unless justified. If using significance tests, declare family/adjustment before confirmatory; primary one contrast, secondary exploratory with multiplicity caveat. No equivalence claim from nonsignificance; use predeclared practical threshold and interval interpretation. Report uncertainty from conditional synthetic design, not field sampling.

### E4. Secondary metrics and mechanisms

- Common-route MAE, median AE, signed bias, RMSE, p90/p95 AE, under/overestimation, worst cases and coverage; show tails without hiding extremes. Report aggregate and per-realization values. Distinguish path MAE from k=2 pair prediction error.
- Empirical deadline coverage at 5,10,15,20,30 minutes and CDF (k=1/2). Keep primary deadline 15 min as descriptive continuity, show where decisions differ near deadlines. Denominators include all planned feasible cases and bounds for unknowns; separately modeled feasibility across all origins. Report full classification confusion matrices if predicted/actual clocks compatible, sensitivity/specificity only when denominators exist. No assuming failures are successes or vice versa.
- Policy comparisons against F0 and historical H-T, rank concordance within origin/site, selection changes, win/tie/loss, worst-case pair cost, number of feasible sites, regret distribution and decision reversals. Report ties transparently; no divide by zero relative regret.
- Mechanism: predeclared support/age strata, junction/turn delay and queue proxies, fallback share, route length, disruption exposure, and link-overlap. Explain whether fresh data fails due to sparse support, stale observation, completed-traversal survivor bias, speed-derived travel-time approximation, turn-delay allocation, downstream temporal evolution or route-selection error. Plot representative routes selected by deterministic criteria (e.g. largest predeclared error percentile and typical case) and label as diagnostic; no causal mechanism claim from correlation alone. Audit extreme rows back to raw events. Do not fabricate causal regression effects.
- Sensitivities: W=60 vs 300 s if support permits; common fallback alternative; low SOC; snap alternative (small predeclared subset), demand/realization effects; optional no-teleport comparison if feasible and consistent. Distinguish primary locked analysis from exploratory follow-ups. Do not run every cross-product. For any materially altered outcome, explain uncertainty rather than selecting a favorable version.

### E5. Great-results standard, without outcome manipulation

A compelling paper should quantify at least one operationally interpretable mechanism with effect size and uncertainty: e.g. freshness value differs between recurring and disrupted conditions; measurement primitive changes extreme errors; accurate predictions fail to improve choice; or robust historical information remains competitive despite disruption. Provide precise conditions, coverage and limitations. A strong positive result is welcome, but only if it beats strong controls on paired held-out outcomes, survives per-draw inspection and is not driven by one outlier or a manipulated event. A well-bounded negative result or heterogeneity finding can also be strong. If intervals are too wide, state that the study is inconclusive; never call lack of significance proof of no effect. No goal of forcing superiority, no favorable-result gate, no test-driven changes. Improve *design* before test, not results after test.

**P4 deliverable / stop:** full outcome manifest, raw trace hashes, predictions, all decision scores, route/role accounting, QC/censoring table, numerical summaries and logs. Do not draft claims of superiority until independent Phase F audit. Preserve all failures and protocol deviations; if discovered integrity violation, stop, mark affected outcomes invalid, seek explicit approval for corrective rerun.

## 7. Phase F — independent numerical and artifact audit (P5)

Implement a small independent checker (different code path, no imports from main result aggregation). It must rebuild route identity, counts, SOC thresholds, estimator errors, k=1/2 selection, bounded oracle/regret, interactions, deadline rates, realization weights and bootstrap multiplicity from frozen predictions and raw/compact outcomes. Cross-check actual commands and state fingerprints, no leakage, no duplicate seeds, no invalid trip called valid. Randomly audit a predeclared subset of raw trips plus extreme/error/censored cases; verify one complete case by hand. Require exact categorical counts and agreed numeric tolerance. Record discrepancy ledger and resolution. Independent reviewer can access raw artifacts or a checksum-indexed archive; do not publish unverifiable hashes alone if raw traces can be shared. Separate compact figure regeneration from full simulation reproduction. Clean clone must run focused integration fixture and regenerate all main tables/figures; record full-campaign reproduction instructions and what has NOT been rerun. Never call a compact replot a full independent reproduction.

**P5 stop / approval:** provide `INDEPENDENT_AUDIT.md`, `CLAIM_EVIDENCE_MATRIX.md`, reproducibility manifest and verdict: VALIDATED for this conditional simulation / LIMITED evidence / INVALID. A valid result need not be positive. Request explicit approval before publication draft. Any unresolved critical defect blocks affected claims.

## 8. Phase G — DTA 2027 manuscript and figures (P6)

Recheck official conference requirements. Create complete standalone `paper/stage5_1/main.tex` (and PDF if toolchain available), source `.bib`, editable figures and data, and manuscript Markdown. Use official template when published; otherwise a concise provisional 4–6 page target (not official requirement), adapt once confirmed. No fake author details; placeholders only until supplied. Compile with references/figures resolved and inspect every page. Do not submit automatically. Explain any remaining blockers.

Suggested scientific narrative:
1. Problem: route choice with imperfect time-dependent information, instantaneous versus experienced costs, recurring versus nonrecurring congestion; charging access is a constrained multi-site decision. Related work shows historical/current and link/path prediction are established, so explain precisely the incremental controlled comparison and regret question.
2. Methods: four estimator cells, common time/support conventions, candidate-set accessibility and oracle/regret, common-state branches, synthetic demand draws and event, primary interaction and uncertainty. Distinguish what is causal at departure from hindsight evaluation.
3. Results: manipulated traffic states and coverage; factorial estimation error; primary interaction on experienced regret with intervals and per-draw variation; deadline/redundancy/energy sensitivity; mechanisms. Avoid report-only acronyms and internal gate history in main narrative. Report nulls and unfavorable results.
4. Discussion: when to use current vs historical observations for guidance; possible routing implications, limits (partial inventory, street proxy, modeled energy, synthetic demand, limited draws, candidate-set oracle, low penetration, no DUE/SO). Do not claim actual Casablanca charger reliability or adoption impacts.
5. Conclusion: specific quantitative results backed by audited data, future work not grand promises.

Main figures (prioritize 3–4; do not produce decorative dashboards):
- Fig 1: map with valid candidate corridors, charger proxies, selected origins and disruption; compact schematic of matched decision-time state branches if space permits. Scale/legend, sources and OSM attribution; no false charger precision.
- Fig 2: factorial estimator error and primary freshness × environment contrast (paired draw points + uncertainty; seconds), with support/coverage annotation; optional tail inset.
- Fig 3: experienced k=2 regret / primary interaction, each draw and interval, bounded oracle definition. Show whether estimation accuracy translates into decisions. If needed combine with Fig 2 into two aligned panels.
- Fig 4: deadline coverage curve and/or critical SOC/access feasibility sensitivity; choose based on predeclared scientific relevance, include other as supplement. Curves and counts from frozen panel, not hand-drawn outcomes.

Use vector PDF/SVG, PNG previews, legible typography, colorblind-safe palette, consistent units and axes, no hidden tail clipping (log/zoom only labeled). Each figure has source CSV, script, caption, sample size and hash. Include a concise main results table with effects, intervals and denominators. No placeholder figures in final PDF. Avoid reporting more digits than timestep/uncertainty supports. Build README explaining actual science and how to reproduce; mention Stage 5 integrity corrections transparently in supplement/change log, not as main scientific contribution. Publish artifact license/provenance and archive instructions. No promises of novelty not established by literature.

**P6 final handoff:** compiled manuscript (or precise toolchain blocker), source package, main figures, source tables, bibliography, claim matrix, clean-clone test, final scientific verdict and recommended title. Explicitly identify any unsupported claims, remaining limitations and deviations. Stop major development. Do not auto-launch a new research stage to chase a preferred result.

## 9. Required file and command outputs

Adapt to existing CLI conventions rather than duplicating entire project. Provide one documented command per phase (e.g. `python -m dart_ev.cli stage5-1 audit`, `integration`, `freeze`, `pilot`, `run`, `analyze`, `verify`, `paper`); implement actual commands before documenting them. Every command must validate phase approval/lock and provenance. No implicit confirmatory run when invoking analysis or plotting. Human approval tokens/records bound to protocol hash; do not self-approve. Explicit stage status: `NOT_RUN`, `BLOCKED`, `PASS_INTEGRITY`, `LIMITED`, `VALIDATED`, etc., never fake PASS. Recommended artifacts:

```
configs/stage5_1.yaml
reports/stage5_1/BASELINE_AND_REVIEW_RESPONSE.md
reports/stage5_1/INTEGRITY_CORRECTIONS.md
reports/stage5_1/INTEGRATION_AUDIT.md
reports/stage5_1/CONFERENCE_AND_LITERATURE.md
reports/stage5_1/PROTOCOL.md
reports/stage5_1/PILOT_REPORT.md
reports/stage5_1/INDEPENDENT_AUDIT.md
reports/stage5_1/CLAIM_EVIDENCE_MATRIX.md
reports/stage5_1/REPRODUCIBILITY.md
results/stage5_1/{freeze,approvals,exposure_log,provenance}.json
results/stage5_1/{training,pilot,confirmatory}/...
results/stage5_1/analysis/{route_errors,case_decisions,regret,contrasts,deadline,critical_soc,coverage,per_draw}.csv
results/stage5_1/analysis/{summary,integrity,uncertainty}.json
paper/stage5_1/{main.tex,manuscript.md,references.bib,figures/}
```

At each checkpoint provide an executive table: what was actually executed, what passed, what failed, concrete evidence links, resource use, next action and STOP/approval needed. Acknowledge uncertainty and negative findings. Do not claim future work already performed. All commits should be small, meaningful and reviewable; no auto push unless authorized.

## 10. Literature and official documentation — research anchors and search tasks

The following sources were located/rechecked during preparation on 28 November 2026. Use primary publisher/official pages, verify authors, year, title, DOI, full text/accessibility and relevance before citing; no fabricated metadata or sweeping novelty claim. Search recent DTA symposia programs/papers, TRB/TRC/TRB-B/Transportation Science/Networks and Spatial Economics/Journal of Transport Geography for closest work on information value, link/path cost estimation, disrupted traffic and charging accessibility. Search 2023–2026 as well as foundational work. Record exact query, date, verified source, comparison to this study, and limitations. Inspect prior DTA proceedings when available rather than inventing acceptance criteria. Prioritize 8–12 relevant sources for a short paper, not a massive bibliography. Where only an abstract is accessible, label evidence accordingly. Do not rely on this prompt as a cited scientific source.

### Conference and simulator
- DTA 2027: https://dta2027.org/about/ ; https://dta2027.org/submissions/ ; https://dta2027.org/key-dates/
- SUMO SaveAndLoad (RNG preservation, pending demand, omitted model internals): https://sumo.dlr.de/docs/Simulation/SaveAndLoad.html
- SUMO TraCI change simulation state: https://sumo.dlr.de/docs/TraCI/Change_Simulation_State.html
- SUMO edge/lane measures (speed-derived travel time, weighted aggregation): https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html
- SUMO vehicle routes and exit times: https://sumo.dlr.de/docs/Simulation/Output/VehRoutes.html
- SUMO teleport causes and observations: https://sumo.dlr.de/docs/Simulation/Why_Vehicles_are_teleporting.html ; https://sumo.dlr.de/docs/TraCI/Simulation_Value_Retrieval.html
- SUMO routing and dynamic user assignment (distinguish from present study): https://sumo.dlr.de/docs/Simulation/Routing.html ; https://sumo.dlr.de/docs/Demand/Dynamic_User_Assignment.html
- FHWA 2019 Traffic Analysis Toolbox Vol. III, alternatives analysis and stochastic replications: https://ops-dr.fhwa.dot.gov/publications/fhwahop18036/chapter6.htm ; https://ops.fhwa.dot.gov/trafficanalysistools/tat_vol3/sectapp_b.htm
- Casablanca-SUMO synthetic benchmark: https://doi.org/10.5281/zenodo.21794792 — inspect actual pinned version, licenses, archetype inputs; synthetic not field days.

### Established traffic-information research (direct novelty challenges)
- Chen & Chien (2001), *Dynamic Freeway Travel-Time Prediction with Probe Vehicle Data: Link Based Versus Path Based*, https://doi.org/10.3141/1768-19 — link versus path/movement measurement already studied.
- Chien & Kuchipudi (2003), *Dynamic Travel Time Prediction with Real-Time and Historic Data*, https://doi.org/10.1061/(ASCE)0733-947X(2003)129:6(608) — historical data can be strong under peak conditions; freshness comparison not new by itself.
- *Dynamic routing under recurrent and non-recurrent congestion using real-time ITS information*, https://www.sciencedirect.com/science/article/pii/S0305054811001195 — explicit recurring/nonrecurring dynamic routing predecessor. Verify author/year/DOI; do not claim first comparison.
- *A framework for efficient dynamic routing under stochastically varying conditions*, https://www.sciencedirect.com/science/article/pii/S019126152200056X — recurrent and nonrecurring stochastic conditions, dynamic routing methods. Contrast conditional bounded departure choice with full dynamic routing.
- Zheng & van Zuylen, *Urban link travel time estimation based on sparse probe vehicle data*, https://www.sciencedirect.com/science/article/pii/S0968090X12000575 — sparse traversal inference and measurement support. Verify final journal year/DOI (early online and issue years can differ).
- *Revealing the day-to-day regularity of urban congestion patterns with 3D speed maps*, https://doi.org/10.1038/s41598-017-14237-8 — predictability of recurrent urban congestion.
- Chiabaut & Faitout, *Traffic congestion and travel time prediction based on historical congestion maps and identification of consensual days*, https://doi.org/10.1016/j.trc.2020.102920 — historical/current map prediction.
- *Multi-class within-day dynamic traffic equilibrium with simultaneous path-and-departure-time choices and strategic travel time information*, https://www.sciencedirect.com/science/article/pii/S0968090X25002736 — information/behavior/traffic feedback, unlike low-penetration conditional study.
- *Day-to-day route choice and congestion management under information heterogeneity*, https://www.sciencedirect.com/science/article/abs/pii/S136655452600102X — recent information heterogeneity / non-equilibrium route choice. Verify bibliographic details and full relevance.

### Accessibility and energy application
- Bimpou & Ferguson (2020), *Dynamic accessibility: Incorporating day-to-day travel time reliability into accessibility measurement*, https://doi.org/10.1016/j.jtrangeo.2020.102892 — accessibility and travel-time uncertainty are established.
- Rajan et al. (2021), *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles*, https://doi.org/10.4230/OASIcs.ATMOS.2021.11 — starting charge/buffer maps and robust energy feasibility; critical SOC not a novel construct.
- *Charging accessibility and its implications for optimal infrastructure distribution* (publisher result 2026), https://www.sciencedirect.com/science/article/pii/S0966692326002711 — dynamic travel data and EV accessibility already active research; verify final metadata.
- Recheck Stage 5 references (inventory uncertainty, station occupancy routing, trajectory-based accessibility) against publisher pages, verify DOI/title/author correspondences before inclusion. Remove unsupported or irrelevant citations.

**Literature gap to test, not proclaim:** Does the combination of controlled measurement primitive × information freshness × traffic environment, matched microscopic counterfactuals, and multi-site energy-feasible charging-access decision regret offer incremental evidence beyond existing historical/current routing and accessibility studies? If closely matching work exists, narrow contribution to a transparent benchmark, conditional quantitative finding or methodological validation. Do not claim a first without evidence. Explain what each closest study already solves and what this experiment measures differently.

## 11. Immediate instruction to the executing agent

Begin Phase A only. Inspect and verify current repository, reproduce the two reviewers' concrete defects from committed code and raw records, repair them and run regression tests. Deliver the P0 evidence package and stop for researcher approval. Do not launch the confirmatory campaign, alter held-out results, rewrite the paper as validated, or claim a positive outcome before the prescribed integrity and protocol gates. If researcher explicitly approves multiple successive phases, honor the specified boundaries; never bypass P1/P3/P5 evidence checks.

The desired outcome is a great DTA 2027 research paper, with genuinely strong and meaningful results **because the experimental question and measurement system are strong**, not because the code is designed to produce a winning answer.
