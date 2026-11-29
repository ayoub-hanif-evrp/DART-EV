# DART-EV — Stage 7: energy-critical, decision-focused traffic information

**Execution specification for the coding/research agent** | 29 November 2026

Repository: https://github.com/ayoub-hanif-evrp/DART-EV

Starting reference: `27d56652d443f1248f01dc858045ee19569d0245` (verify current HEAD and record any subsequent changes). Accepted P5 checkpoint: `184dd1e350c696ae04fd0a9ab5c9481f436a7af4`. Accepted P5 results ID: `0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2`.

## 0. Mission and non-negotiable boundaries

Act as a senior transportation scientist, statistical experimentalist, EV microsimulation engineer and reproducibility engineer. **Implement and execute a new, substantive scientific campaign; do not merely write a plan, revise a title, polish old results, or produce another collection of plots of the same experiment.** The researcher will write the paper. Do not create or edit a manuscript, abstract, paper conclusions, introduction, LaTeX paper, bibliography for a paper, or submission package. Technical reports, evidence tables, figure captions, source notes and experiment documentation are required and are not manuscript writing.

The aim is to determine whether accounting for downstream traffic evolution and uncertainty in actual simulated energy requirements improves low-charge EV charging-access decisions relative to strong existing methods. Produce scientific results that distinguish when information helps, when it hurts and why. An algorithm that wins only against free flow or a weak historical-speed baseline does not satisfy the aim.

**Good results means valid, independently checked, informative results—not necessarily positive effects.** Never optimize the experimental protocol toward a desired p-value or headline. If the proposed method fails against a credible comparator, report the failure, uncertainty and mechanism. No fabricated data, silent exclusions, post-test hyperparameter changes, repeated holdouts until success, or pretending model-based energy is measured on a real car.

By executing this prompt the researcher initiates a *separate* extension, not a reopening of P4/P5. Preserve all accepted results, locks, source hashes, P6 files and raw archives. Do not edit or replace them. Use new paths, a separate branch such as `research/stage7-energy-critical`, and atomic checkpointed execution. Do not force-push, merge into main, upload private data, purchase resources, delete evidence, or submit to any venue without separate authorization. Local commits and all authorized local experiments are expected. If the environment does not permit a new run, document the precise blocker and complete everything that is feasible.

Do not pause at each phase for routine approval. Work through the stages in order, checkpointing and correcting technical faults. Stop only when the terminal acceptance checklist is satisfied, a genuinely binding resource/access/physical-validity blocker remains after reasonable remedies, or the sealed evidence shows that the scientific hypothesis is unsupported and the complete negative-result package is delivered. Never run indefinitely or continue simulation solely to make an effect significant.

## 1. Why this extension is necessary

Read the actual repository before implementation, especially:

- `paper/stage5_1/MANUSCRIPT.md`, `SUPPLEMENT.md`, `CLAIM_TRACEABILITY.md`, `VERIFICATION.md`, `authorization.json` (read only).
- `reports/stage5_1/P2_DESIGN_EVIDENCE.md`, `P4_PROTOCOL.md`, `P4_RESULTS.md`, `P5_NARRATIVE_AND_DTA.md`, `P5_REPRODUCIBILITY.md`.
- `results/stage5_1/p5/{contrasts.csv,method_comparison.csv,soc_feasibility.csv,corridor_draws.csv,discrepancy_ledger.json,verified_tables.json}`.
- `src/dart_ev/stage5_1/{simulator,measurement,evidence,outcomes,panel,p4_analysis}.py`, `scripts/stage5_1_p4.py`, independent P5 audit scripts.
- `src/dart_ev/stage5/{estimators,f5_train,f6_calibrate,critical_soc,interference}.py`, `src/dart_ev/energy/{probes,battery_parse,model}.py`, vehicle profile YAML and source notes.
- `reports/stage5/FINAL_SCIENTIFIC_REPORT.md` (the previous F6 mitigation did not beat F5; do not rediscover the same weak comparison).

Known results to independently check and preserve:

| Existing finding | Consequence for Stage 7 |
|---|---|
| P4: 20 paired draws, 1,120 valid route outcomes; interaction +11.15 s [7.75, 14.55] | Credible conditional result but modest relative to 30 s interpretation scale. Do not use it as independent validation for Stage 7. |
| At 30% SOC all 28 routes were feasible; at 15% all 28 still feasible | Primary EV constraint did not bind. The new primary estimand must concern energy-critical decisions. |
| At 10% 24/28 routes and 4/5 origins retain two-site feasibility; at 8% 3/28 and 1/5 | Geometry matters, but static distance eligibility is not traffic-dependent physical energy. |
| H-T regret 20.25 s recurring, 28.50 s disrupted; C-T 20.25 and 23.69 s | H-T is a mandatory strong baseline. |
| H-A regret 50.82 / 60.97 s; C-A 35.52 / 28.18 s | Much of previous effect came from one primitive. Do not pool weak and strong comparators to inflate performance. |
| Current methods have worse route MAE; about 47% common observed length support | Forecast error is not a sufficient decision metric; support and pooling require explicit controls. |
| 63.4% net interaction contribution from one origin; one corridor and cutoff | Need fresh geometry, intervention and demand variability; report influence and fixed-panel limits. |
| Prior batched-probe interference was material | Retain isolated one-probe counterfactual runs, not convenient batched evaluation. |

The old two-site minimax loss is the second order statistic of the best site-specific route scores; enumeration and regret arithmetic are not algorithmic novelty. Two distinct destinations also do not demonstrate backup reliability. Do not claim novelty for ordinary routing, historical/current fusion, chance constraints, decision-focused learning, EV energy modeling or dynamic assignment alone. The proposed contribution is their **carefully controlled, entry-time-aware, energy-risk-sensitive charging access decision evaluation, including a mechanism/ablation study on previously unseen disruptions**. Test whether that contribution really holds.

## 2. Research questions and scope

Prioritize one primary question and a small number of mechanistic secondary questions.

**Q1 (primary):** On an independent low-SOC evaluation panel, does a causally available entry-time-aware, uncertainty-aware policy reduce experienced energy-safe access loss relative to the strongest development-selected credible baseline under a held-out disruption family?

**Q2 (mechanism):** Does dynamic traffic information change the actual simulated energy feasibility of the same candidate route, especially near the reserve boundary? When do queueing, stop-and-go, connector traversal, auxiliary consumption and speed changes alter energy-safe route ranking? Are travel-time and energy errors coupled?

**Q3 (method):** Does the value of current information depend on downstream entry horizon, support and the energy budget? Is a historical-current hybrid actually better than a strong historical entry-time profile and a simple fusion baseline? Distinguish forecast quality from decision quality and diagnose why.

**Q4 (secondary):** Do the conclusions persist across a different disruption family, different origins, demand patterns and the original two-site decision? Are apparent benefits concentrated on one origin or an artificially chosen SOC?

Scope: individual departure decisions for one probe EV, frozen candidate paths to compatible charging-site road proxies, conditional on a specified synthetic background traffic model. No network equilibrium, fleet routing, real-time charger availability, charging queues, real-world safety guarantees or network-wide deployment claims. Do not add all of those as unrelated features. The primary decision is one route to one compatible site; two-site access remains a secondary continuity analysis, not the primary headline.

## 3. Literature and methodological contract (before coding)

Read and verify primary sources, using publisher/DOI pages and current SUMO documentation. Create `reports/stage7/LITERATURE_AND_DESIGN.md` with a compact comparison matrix (decision, dynamic information, energy, risk, evaluation, distinction, citation, access date); identify closest counterexamples, not just supportive citations. Search additional papers using combinations of *energy feasible electric vehicle routing, travel-time uncertainty, charging accessibility, decision regret, dynamic travel-time prediction, risk constrained routing, correlated energy and time*. Record search strings and selection criteria. Do not invent DOIs or claim exhaustive novelty. Minimum reading list:

1. Güner, Murat & Chinnam (2012), recurrent/nonrecurrent dynamic routing: https://doi.org/10.1016/j.cor.2011.04.012
2. Chien & Kuchipudi (2003), historical/current travel-time prediction: https://digitalcommons.njit.edu/fac_pubs/13935/ ; hybrid predecessor https://doi.org/10.3141/1855-03
3. *Analysing the impact of travel information for minimising the regret of route choice*: https://www.sciencedirect.com/science/article/pii/S0968090X17303224
4. Elmachtoub & Grigas (2022), Smart Predict then Optimize: https://doi.org/10.1287/mnsc.2020.3922 ; robust decision-focused losses: https://ijcai.org/proceedings/2024/538
5. Baum et al. (2019), energy-feasible routes and charging stops: https://doi.org/10.1287/trsc.2018.0889
6. Graf, Harks & Palkar (2022), energy-feasible dynamic equilibrium: https://doi.org/10.4230/OASIcs.ATMOS.2022.6
7. Dastpak et al. (2024), EV shortest path with online charger occupancy: https://doi.org/10.1016/j.trc.2023.104411
8. *Energy consumption estimation integrated into the Electric Vehicle Routing Problem*: https://doi.org/10.1016/j.trd.2019.01.006 ; congestion/drivetrain energy modeling: https://doi.org/10.1016/j.cor.2024.106710
9. *An energy-efficient reliable path finding algorithm for stochastic road networks with electric vehicles*: https://www.sciencedirect.com/science/article/pii/S0968090X18309094 ; *The electric vehicle routing problem with travel time and energy consumption uncertainty*: https://www.sciencedirect.com/science/article/pii/S1366554525002522
10. Reliable routes on stochastic time-dependent networks: https://doi.org/10.1016/j.trb.2020.05.013 ; a recent context-aware arrival-reserve chance-constraint study: https://www.mdpi.com/2071-1050/18/19/9742 (critically evaluate its semi-synthetic design and quality; not automatic endorsement).
11. Cawley & Talbot (2010), model-selection bias and held-out evaluation: https://jmlr.csail.mit.edu/papers/v11/cawley10a.html
12. SUMO battery: https://sumo.dlr.de/docs/Models/Electric.html ; tripinfo: https://sumo.dlr.de/docs/Simulation/Output/TripInfo.html ; edge measures: https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html ; stationfinder: https://sumo.dlr.de/docs/Simulation/Stationfinder.html
13. Casablanca-SUMO source: https://doi.org/10.5281/zenodo.21794792 ; FHWA microsimulation calibration and replication guidance: https://ops-dr.fhwa.dot.gov/publications/fhwahop18036/chapter5.htm and https://ops.fhwa.dot.gov/trafficanalysistools/tat_vol3/sect6.htm
14. Venue scope (not a requirement to write anything): https://dta2027.org/about/

Explicitly distinguish a synthetic model's internal verification, calibration to observed field measurements, and out-of-sample simulation evaluation. Do not claim external field validation absent field data. If permitted and legally accessible, use independently sourced field traffic/energy summaries as plausibility checks only; record provenance and do not pretend they match the same link/time/vehicle.

## 4. S7-A — infrastructure, inventory, and physical energy truth

### A1. Reproduce before extending

Record HEAD, dirty status, machine/OS, CPU/RAM/free disk, package versions, SUMO executable path/version/hash, source net/demand hashes, license notes. Verify P5 manifest with the existing command; run existing tests and report passed/failed/skipped and reasons. A failure in an old test must be distinguished from a regression. Preserve old files byte-for-byte; record the frozen file hash list. Independently reproduce the old P5 headline using committed draw data. Check available raw archives, but do not require the entire old archive if independent Stage 7 inputs suffice.

### A2. New physical energy instrumentation

Use the pinned SUMO 1.28.0 or explicitly qualify an alternative separately, `Energy/unknown`, verified battery device settings and representative small EV profile (26.8 kWh usable, 1,015 kg as current repository assumptions). Freeze all powertrain, drag, rolling resistance, efficiency, recuperation, constant auxiliary power and mass parameters, their units and sources. Use a documented default/representative model, not a falsely calibrated Dacia Spring. Inspect effective vehicle parameters in SUMO. Treat a second vehicle profile and auxiliary-power/regen variations as prespecified sensitivity if supported by compute or validated trajectory replay; do not relabel model parameters as field measurements.

For the unique probe ID, record every relevant step: time, speed, lane, position, acceleration (or verified finite difference), cumulative gross consumed and regenerated Wh, actual battery capacity Wh, device status, start/end clocks, insertion wait, route length including internal connectors, departure/arrival events, teleport/removal status. Preserve exact identity joins and raw samples. Reconcile the first and final battery ticks against configured capacity and nested tripinfo battery records; the legacy `parse_battery_totals` uses first-last drop and clips at zero, which is insufficient for maximum prefix drawdown and can omit the first increment. Implement a strict new parser rather than assuming this legacy parser is correct for the new label.

At a reference departure SOC with headroom both above and below (e.g. 60%, choose on development only), compute the maximum cumulative net energy requirement along the route, including the initial zero:

`E_peak(p) = max_{0 <= t <= arrival} [E_consumed(0,t) - E_regenerated(0,t)]` (kWh).

Check whether simulator counters represent gross consumption and accepted regeneration, not double-counted net consumption. Compare with actual capacity change and signed per-step energy. Do not clamp individual negative increments or use endpoint net energy as the sole reserve criterion. The basic reserve boundary for a trace without battery saturation is `x_crit = reserve + E_peak/B`. More generally replay the battery recurrence with capacity bounds and validate it using actual low-SOC reruns; flag any clipping, depletion, charge transfer or SOC-dependent behavior. No charging occurs before the proxy endpoint.

**SUMO by default can continue driving at zero charge.** A reference trace is an energy-demand counterfactual, not proof the vehicle arrived with enough energy. Score any reserve crossing as an energy-unsafe outcome even if the reference probe reaches its destination. Test direct low-SOC simulations around the boundary with the same route and state; stop or classify at first reserve breach for physical validation; compare speed/trajectory prefix and crossing time. Do not introduce stationfinder rerouting into the primary fixed-route experiment. Validate that battery instrumentation does not change the predecision state. If energy or vehicle dynamics materially depend on SOC under the chosen model, abandon unvalidated trajectory reuse and use explicit SOC executions for the necessary conditions or mark blocked. For route requests delayed before insertion, separately report request-to-arrival and physical-motion energy; do not invent energy before SUMO insertion. Add a prespecified auxiliary-wait sensitivity if warranted.

Create deterministic fixtures: known energy/regen arithmetic, prefix crossing with later recovery, exact equality, zero-distance/short path, saturation, first/last samples, malformed/duplicate/wrong ID, Wh/kWh, incomplete trip, insertion delay, teleports, invalid battery logs and safe low-SOC reference comparison. Ensure a missing trace is unknown, not zero use. Perform a physics sanity suite (steady speed, stopped auxiliary load, acceleration/braking, connector inclusion) and actual low-SOC witness checks spanning both safe and unsafe cases. Set numerical tolerances from output precision before evaluation; explain deviations. Verify battery trace and tripinfo balance within a prespecified tight tolerance, e.g. max(2 Wh, 0.5% of gross use), or document justified stricter/alternative tolerance before exposure.

### A3. Inventory and geometry

Use provenance-checked, compatible site proxies (Type 2 compatibility; no CCS optional assumption without verification). Keep existing sites as historical comparators. If expanding inventory, preserve source, date, quality, connector and snap uncertainty; no live availability claims. Keep legal directed paths, actual physical endpoints, internal connectors and route hashes. Do not use invented chargers.

## 5. S7-B — experiment design, resource planning, and data separation

### B1. Independent variation rather than more seeds on the old corridor

Design a compact balanced panel using a geometry/training-only screen. Target at least six fixed evaluation origins (prefer eight), at least three compatible sites, and roughly 24–36 diverse legal routes across all origins. Include distance-shortest, nominal time-shortest, training-historical time-shortest and a distinct detour/low-overlap alternative where feasible; deduplicate exact routes and document any missing alternatives. Ensure exposure and comparison origins are spatially distributed and not chosen using held-out effects. Include at least two geographically new origins, preferably two entirely held-out origins whose route outcomes are never used to fit or tune models. If impossible, explicitly narrow the claim; do not call a shared-origin test spatial generalization. Freeze candidate menu per origin, endpoint positions, overlap, reachability and site compatibility before evaluation.

Use matched no-event R and two separately designed disruption families, U1 and U2, with new corridor geometry or genuinely different capacity mechanism/temporal profile (e.g. bounded speed reduction vs lane-capacity loss with legal alternative access). Do not recreate the P4 restriction as the only event. Prefer two different underlying synthetic demand archetypes or controlled demand-intensity variation beyond departure jitter. A single test draw can have matched R/U1/U2 arms; keep demand, behavior seed, route endpoints and request clock matched across relevant arms. Declare which cases share a seed. Consider two cutoff/request strata (early and later) if budget allows; use predeclared clock assignment, not observed outcome screening. Use training-only pilot checks to establish physically meaningful interventions and retained routes. A weak or reversed intervention on a valid evaluation draw is retained. Do not condition results on successful disruption response.

Primary evaluation family U2 must be unseen in supervised model fitting and tuning, except geometry, declared intervention class and pre-cutoff information made available at decision time. Physical feasibility can be tested in a distinct engineering pilot with separate seeds; do not use U2 pilot outcome labels for policy tuning or corridor selection by policy gain. Secondary U1 tests unseen seeds in a known family, with matched R. Avoid broad 'out-of-distribution' claims beyond these specified changes.

### B2. Development-only screening and energy-critical SOC

Predeclare candidate SOC grid (e.g. 6, 8, 10, 12, 15, 20, 30%) and reserve 5%. Select a primary near-reserve band using ONLY reference-model development energy thresholds, with a deterministic rule independent of which policy wins: among contiguous three-grid-level bands below 20%, maximize the proportion of origin–SOC menus that have at least one feasible and at least one infeasible route in the development panel; break ties by highest number of origins with mixed feasibility, then lower band. Require at least 30% mixed-feasibility development menus and at least half of origin–SOC menus to have a feasible route. These are design goals, not post-test exclusions. For entirely held-out origins, use geometry-only eligibility or a predictor trained elsewhere, never their realized route labels. If necessary adjust geometry/SOC grid once on development, record the original and rationale; never after evaluation. If energy remains nonbinding, declare headroom failure and deliver a feasibility diagnosis rather than forcing a positive finding. Keep the complete SOC grid for descriptive sensitivity; 30% is a nonbinding control, not the new primary result.

### B3. Split, power/precision and resources

Use distinct demand/behavior seed namespaces, immutable manifests, no reuse of P4 evaluation draws as new independent tests. Legacy outcomes may inform development only, with a documented data lineage. A suggested preferred design is >=12 training draws and >=8 validation/calibration draws (R/U1), plus >=20 independent evaluation draws shared across matched R/U1/U2. Prefer 24–30 evaluation draws if supported by a pre-exposure precision/budget calculation. Do not inflate n by counting origin, route, SOC or paired arms independently. If separate calibration and model selection subsets are impractical, use grouped nested development resampling with a clearly separate final calibration procedure; do not use evaluation labels for either. Reserve spatial holdout origins by geometry rule before supervised fitting.

Compute exact run count: sum of candidate routes × draw-arm-request cells + no-probe controls + low-SOC validation reruns. Example: 24 routes, 20 matched R/U1/U2 evaluation draws = 1,440 isolated evaluation probes, not 1,440 independent observations. Twelve training and eight validation R/U1 draws add 960 probes before controls. Measure p50/p90 run time and bytes in pilot. Forecast disk and wall requirements, reserve at least 15% free working space, enforce resource caps, use restartable execution and limited workers. Reuse a verified reference trajectory across SOCs only after A2. Share causal observations across methods; do not run a simulator per predictor. Use probe-only high-frequency outputs plus sufficient exact background-state and causal control evidence; preserve raw audit witnesses and all required run records. If reducing historical logging, demonstrate that no required evidence is lost and record raw retention scope accurately. Keep raw archives out of Git; checksum manifests and compact witnesses instead.

Estimate expected CI half-width from independent development draws for a 30 s loss-scale effect and separately reserve-violation uncertainty; register a target (e.g. half-width <=20 s for the primary paired mean if practical). Choose final sample size once, before evaluation, by precision and actual capacity, not direction or p-value. Preferred minimum 20 evaluation draws; 16 allowed only as a documented pre-exposure capacity fallback with limited-evidence label. If U1 evaluation is unaffordable, prioritize matched R/U2 and declare U1 development only. If geometry or compute cannot support the minimum defensible design, retain a narrower proof-of-concept designation instead of falsely claiming comprehensive validation. No ad hoc sample expansion after outcomes are known.

Commit `SPLIT_MANIFEST.json`, geometry, data lineage, seed/draw registry, resource plan, power/precision estimate, outcomes/estimands and acceptance criteria before the first evaluation probe. Holdout control inputs may be generated for causal observations only; keep future logs inaccessible to forecast code.

## 6. S7-C — methods and strong comparisons

Use the same feasible menu, data permissions, request time, cutoff convention, connector treatment, reserve, loss and adjudication for every method. Distinguish availability of historical profile information from access to the actual future test traffic. No observed entry/exit clock or realized battery value may enter a causal predictor. Use a stopped no-probe control for current observations, retaining the predecision-state and event matching design. Historical profiles are from training runs, not other portions of the same test simulation. Fit on training only, choose hyperparameters on development groups, and freeze parameters plus predictions before any corresponding evaluation probe execution or outcome access.

### C1. Mandatory time estimators

| ID | Method |
|---|---|
| F0 | Nominal free flow (weak sanity reference only). |
| HA, CA | Historical and current aggregate-speed snapshots from P4, with audited support rules. |
| HT, CT | Historical and current completed-traversal snapshots, with common fallback; strong mandatory comparisons. |
| H-TD | Historical time-dependent traversal profile evaluated at predicted downstream entry time, with supported time bins, interpolation/fallback and internal movement allowance. |
| H+C-fixed | Simple historical/current fusion, constant shrinkage coefficient tuned on development, time-dependent where appropriate. This prevents attributing ordinary fusion to the new method. |
| H+C-entry | Proposed entry-horizon/support-dependent fusion described below. |

Use supported windows and weighting consistent with SUMO definitions. Aggregate speed is not the mean experienced traversal time. Implement H-TD and time-dependent fusion without peeking at actual downstream arrival clocks. Start at the request or modeled departure according to the declared clock; advance using predicted nonnegative costs, with common internal connectors. If claiming FIFO, test arrival functions on dense time grids and enforce monotone interpolation or explicitly restrict to path scoring without FIFO claims. Handle unsupported bins and edges with a fixed fallback ladder; record route-length coverage, sample size, age and uncertainty. The known scheduled event restoration is not given to one method alone: either no method receives future event schedules or run a separately labeled equal-information scenario.

A concrete interpretable candidate, subject to development qualification:

`tau_e(t) = H_e(t) + w_e(t) * (C_e(t_cut) - H_e(t_cut))`

`w_e(t) = [n_eff/(n_eff+kappa)] * exp(-(t-t_cut)/lambda)`

Here t is predicted edge-entry time, `n_eff` is a declared primitive-specific support measure, and the anomaly is defined on comparable cutoff windows. Clamp to physically defensible bounds, account for unsupported observations and connectors; use `w=0` where required. Tune a small predeclared grid of kappa/lambda on grouped development, including w=0 and constant-weight variants. Check the previous F6 failure rather than assuming this form improves results. The entry-aware form differs from a mere departure-age shrinkage; prove that difference in tests. Prefer parsimonious, interpretable models rather than adding deep learning with too few independent draws. Report exact equations and hyperparameters.

### C2. Energy estimators (mandatory)

- E-D: old distance-only engineering rate, connector-inclusive; compare separately with external-only geometry.
- E-HT: strong historical energy model using training battery traces or training-fitted physics surrogate, not just E-D. Use legal route geometry, distance, time-dependent historical travel-time estimate, stop/junction features and route properties available before departure. Route-ID historical statistics may be used only for seen routes; provide a geometry-based fallback for new origins.
- E-dyn: low-dimensional nonnegative physical or regularized residual model using predicted duration, speed/traffic features, connector geometry, stops or dwell proxies only if causally available. Predict peak cumulative energy demand, not solely mean net endpoint energy. Separate energy calibration from traffic information. Train using simulated battery labels from S7-A and compare on development groups. No realized acceleration, speed, queue or stop count of the evaluated probe at decision time.

Start with transparent physically sensible features: distance, predicted motion time, nominal/supported speed summaries, intersection/turn counts, supported current-vs-history anomalies. Compare distance-only vs duration-aware vs fuller model using grouped development. Feature complexity must match sample size. If direct trace-based physics simulation is not validated for future hypothetical routes, do not call it physical truth; it is a predictor. Report bias, MAE, tails and critical-SOC error in percentage points.

### C3. Primary decision policy and common loss

For a route p and departure SOC x, define available budget `b=B*(x-r)` in kWh, `r=0.05`. Reference physical outcome is `(T_req, E_peak, status)`. Let h=1800 s (same horizon as P4, or predeclare a different common horizon with a defensible operational rationale before evaluation). Define a common loss:

`L(p,x)=min(T_req,h)` if physical arrival by h is verified and the reserve is never breached; otherwise `L(p,x)=h` for verified unsafe or censored/failure outcomes. A deliberate no-route recommendation (abstention) also has loss h. Missing/invalid observations are unknown, not confirmed unsafe and not zero. Treat them with bounds. Preserve uncapped safe travel-time diagnostics and report reserve breaches separately; h is a modeling penalty/time horizon, not a measured cost of stranding.

A same-menu hindsight oracle chooses the minimum realized L including abstention. Regret = selected loss minus oracle loss. Primary paired differences can use selected losses because the common oracle cancels. Every method selects from the same candidates, with deterministic ties, and may abstain only under the same registered rules. Evaluate all origin–SOC menus even when a method recommends no route or the oracle has no feasible arrival. Also report an oracle-feasible conditional diagnostic using identical cases for all methods, never as the sole denominator.

Implement an uncertainty-aware policy using paired time/peak-energy residuals from training predictions generated out of group (not fitted residuals). For each route build an empirical set of `(T,E_peak)` scenarios from matched residual pairs or another explicitly calibrated joint model; retain time-energy dependence. Avoid independence assumptions and avoid unsupported distribution-free coverage claims. Stratify by limited prespecified observable features/support only when sample size is adequate; pool fallback otherwise. For each route estimate the expected capped loss above and reserve-risk `P(E_peak > b)` under the model. Choose the lowest expected loss among routes meeting a predeclared risk guard (nominal 10% as an experimental operating point, not a guarantee). If none qualify, abstain; report abstention rate and all-case loss. The same guard can be applied to historical and simple hybrid models. Evaluate guard values 5%, 10%, 20% descriptively; do not select the best test guard. If sample size makes extreme quantiles indefensible, use the empirical operating-point label and report calibration uncertainty. Risk forecast calibration is assessed on the held-out panel, including conditional coverage and abstentions; no false safety guarantees.

**Mandatory policy comparison matrix** (implement at least these, not just individual forecast MAEs):

1. Fastest nominal/FF with E-D (sanity).
2. HT with E-D point-feasibility (legacy strongest traffic baseline with old energy).
3. CT with E-D point-feasibility.
4. H-TD with E-HT and common risk policy (strong historical-only baseline).
5. H+C-fixed with E-dyn and common risk policy (strong fusion baseline).
6. H+C-entry with E-dyn point estimates (uncertainty ablation).
7. H+C-entry with E-D or E-HT (energy contribution ablation).
8. H+C-entry + E-dyn + risk policy (proposed full method).
9. Where feasible, a simple history-only empirical route-level time/energy distribution method for seen routes and a training-supported fallback for new ones; include as a credible alternative to complex modeling.
10. Risk-neutral expected capped-loss selector using the same joint forecasts without hard guard; distinguishes guard from forecasting benefit.

Run HA/CA in forecast benchmark and include their decision outputs if useful. Use a common risk-selector comparison for historical, fixed fusion and proposed model; do not give only the proposed policy uncertainty information. Add an independent shuffled-pair residual sensitivity (destroys time-energy dependence while preserving marginals) as a diagnostic of dependence, not another tuned competitor. Show absolute results for all methods. Choose one strongest non-proposed credible baseline on validation loss only, using a fixed tie rule; lock its identity and the full method before evaluation. If the proposed model loses during development, diagnose and allow at most two documented development-only revisions within the predeclared model family, including ablations. Do not conceal discarded variants. If no plausible decision value remains, still evaluate the locked qualified method (if budget/physical integrity permit) and publish a negative result. Never choose a test winner and report its naive comparison as primary.

### C4. Secondary two-site decision (continuity with P4)

Reuse the same physical outcomes, no extra simulation solely for this. For distinct sites evaluate both-route access within the common time/reserve bound (max of capped losses), one-site access and the feasible site count. The two-site objective can be calculated by enumerating pairs or the second site order statistic; test both, including ties. Report shared directed-edge length, Jaccard/weighted overlap, common corridor exposure and co-failure observed in matched simulated draw counterfactuals. If predicting pair risk, preserve within-draw residual vectors for comparable route menus; otherwise label pair dependence unmodeled and do not multiply marginal probabilities. Distinct sites are not proof of independence. Do not imply the driver actually traversed both routes, switched en route, or that either charger was operational. Treat pair and overlap analysis as secondary, not a new primary hypothesis.

## 7. S7-D — preflight, lock, simulation, integrity and statistics

### D1. Before evaluation exposure

Complete engineering pilot and development experiments. Verify the intervention changes actual traffic in plausible ways (speed, entry/exits, queues, passage delay and recovery) without invalid route permissions; use matched controls. Record failed pilots, criteria, design amendments and dates. Check EV energy headroom and route-rank reversals by physical trajectories on development, but do not choose sites by the proposed policy's gain. Demonstrate the causal observation extraction and low-SOC trajectory equivalence, with a blocked/censored fixture and expected reserve-breach fixture. Validate candidate path legality and endpoints. Preflight should include holdout guard unit tests intentionally trying to read labels or future bins, wrong seed/identity joins, duplicate executions, a swapped method record, missing and invalid outcomes, tie-breaks and energy sign errors.

Freeze the following in a local commit before evaluation: code commit and configs, input hashes, complete seed and draw plan, candidate and SOC grids, held-out origin/family assignments, horizon, selected methods/baseline, calibration, feature schema, hyperparameters, inference code, resource cap, expected execution ledger, criteria and figure/table definitions. Record hashes in `results/stage7/lock.json`; report UTC times. Forecasts for each test draw/arm may use only the stopped cutoff record and frozen training artifacts. Hash all issued predictions before launching that draw's evaluation probes. Prefer issue all predictions before any evaluation probe starts. Do not tune after observing predictions or outcomes. Isolate access to test labels until all predictions and execution plan are sealed.

### D2. Execution

Each candidate route is a separate replay from zero with identical demand/behavior state to the matched no-probe control, injection at frozen request and no other experimental probes. Audit predecision state and event hashes, route/endpoints, actual seed, simulator binary, clocks, battery trace, absence of unplanned charging, teleport and output identity. Retain every planned run in the ledger: valid, verified censored/failure, invalid, missing. Legitimate technical rerun rules: exact same plan/seeds if execution fault, preserve failed attempt and reason, never replace physical congestion outcomes. Keep all valid draws even if intervention is weak or reverse. Resume from verified atomic manifests; use resource watchdog, no infinite retries, maximum two technical reruns per run unless a predeclared systemic fix and full affected cohort rerun is warranted. If an implementation fault is found after exposure, preserve results, record discrepancy and fix; classify as a corrected analysis only when deterministic/independently verifiable and not a protocol redesign. Any new scientific design requires a new untouched evaluation cohort and separate authorization.

### D3. Primary estimand and statistical evaluation

For each draw d in held-out U2, average `(L_baseline - L_proposed)` equally over the locked origin and primary SOC menus (and any locked request strata). Positive means proposed policy improves experienced safe-access loss. Estimate mean and 95% paired draw-level t interval; bootstrap 10,000 resamples of **whole independent draws** retaining duplicates. If draws share seeds across arms, keep the complete block together; use actual independence unit. Report per-draw effects, n, SD, interval, median, win/tie/loss and practical magnitude. Assess conditional on fixed origins, event geometry, synthetic demand generator and training set, not a population of cities. Primary comparison is one prespecified contrast; others are secondary. Use Holm adjustment for any registered family of formal secondary superiority tests, or label intervals descriptive/unadjusted. Never treat route/SOC repetitions as independent. Compare loss to a 30 s interpretation scale and reserve-violation differences to a proposed 5 percentage-point scale as interpretive anchors, not invented stakeholder thresholds or stopping targets. Publish uncertainty whether positive or null. No claim of equivalence based on nonsignificance.

Mandatory secondary diagnostics: all-case safe-arrival fraction, reserve violations (per all requests and per chosen routes), abstention, verified censored failures, selected-route safe travel time (conditioning clearly labeled), energy prediction bias/MAE/p90, critical SOC error, false-feasible/false-infeasible classification, calibration by SOC/support and achieved operating point, selected regret and loss ECDF, oracle reachability, route-ranking error, choice changes, shared pair route overlap, paired R/U2 interaction, U1 test if run, held-out origins, per-origin contributions and leave-one-origin-out descriptive effects, energy-vs-time forecast residual dependence, low-SOC vs 30% control, energy-profile sensitivity, fallback/coverage and computational runtime. Plot route-level trade-offs without treating rows as independent. Do not claim the risk guard provides a guarantee.

Report coverage per draw/arm/origin/SOC/method. A method abstention is a known outcome and cannot be dropped. For missing candidate outcomes propagate [0,h] loss bounds and use common complete menus only as a secondary complete-case summary; calculate worst/best bounds for primary effects over all planned cases. Predefine >=95% valid/verified-censored planned runs and >=90% complete oracle coverage overall and per arm; require every planned draw to support primary inference. If missingness can change direction or practical interpretation, mark limited evidence. Verified physical failure is not missing data. Provide both draw CI and missing-data bounds rather than silently mixing them.

### D4. Independent reconstruction (not just running the same analysis twice)

Implement a separate audit reader without importing decision/energy/statistical functions from the primary implementation. Independently reconstruct battery trace peaks, physical status and clocks for a frozen sample (first/last draw each arm, every failed or invalid run, near-boundary witnesses, extreme residuals and a deterministic random sample; all compact rows). Verify issued forecasts on sampled causal inputs; verify no outcome labels were accessible to model fitting. Rebuild selected decisions, regret, all-case loss, origin aggregation and draw-level statistics independently from frozen rows for the whole panel. Verify hashes, exact membership, split disjointness, no leakage, no silent mutation of P4/P5, primary interval and all figure/table data. Cross-check battery outcomes against actual low-SOC reruns, not just offline arithmetic. Report discrepancy severity; correct material errors before acceptance, preserve original evidence and ledger. Record what cannot be verified. Run clean-checkout numerical reproduction and toy SUMO integration fixture, with exact commands. Add automated tests for new code; do not claim a test was executed if it was not.

## 8. S7-E — required researcher-ready results (NO paper writing)

Use project conventions; suggested isolated paths:

```
configs/stage7.yaml
src/dart_ev/stage7/
scripts/stage7_run.py
scripts/stage7_verify.py
scripts/stage7_figures.py
scripts/stage7_tables.py
tests/test_stage7_*.py
reports/stage7/
results/stage7/
results/stage7/figures/
results/stage7/tables/
```

Provide CLI or equivalent documented commands for preflight, design, fit, lock, issue forecasts, run/resume, analyze, audit, figures, tables and verify. No expensive operation should run silently on import. Provide a single orchestrating command that resumes from verified checkpoints and refuses a changed lock. Do not implement an unattended push or upload.

### Required PNG figures

All figures generated from frozen machine-readable source tables by scripts, using consistent colorblind-safe palette, readable fonts, units, explicit sample sizes and uncertainty, meaningful panel labels, no 3D, no arbitrary axis truncation or decorative clutter. Export **PNG at >=300 dpi** and **PDF or SVG vector companion**. Inspect rendered PNGs at normal size and verify all values/legends; no overlapping text. Show unfavorable comparisons and nulls as clearly as favorable results. Use common axes when appropriate. Do not use fabricated demo data in final figures. Provide source CSV per figure and a short technical caption in `FIGURE_INDEX.md` (not a manuscript paragraph).

| File stem | Required content |
|---|---|
| `fig01_design_map` | New origins, site proxies, route menu, disruptions and comparison geometry; training/test distinctions, attribution, scale, legend. |
| `fig02_energy_truth` | Matched example trace of actual simulated gross/regen/net/prefix drawdown and reserve threshold; across-draw energy vs distance/time, direct low-SOC validation; never select only favorable trace examples. |
| `fig03_energy_criticality` | SOC vs oracle-feasible sites/routes, mixed-feasibility share, same-route R/U energy boundary shifts; include 30% control and denominators. |
| `fig04_forecast_quality` | Time and peak-energy error per strong baseline, by family/support where practical; prediction-vs-observed or calibration panels; show bias and errors. |
| `fig05_primary_decision` | Primary mean paired loss difference with interval plus all draw effects; all policies' absolute loss and regret, clearly identify validation-locked comparator. |
| `fig06_safety_tradeoff` | Reserve breach, safe arrival, abstention vs loss/time across risk operating points/SOC; distinguish conditional vs all-request denominators. |
| `fig07_mechanism_ablation` | Entry-aware vs static fusion, energy dynamic vs historical/distance, uncertainty/guard ablations; causal-entry horizon/support diagnostic and joint residual dependence. |
| `fig08_robustness` | Held-out family/origins, per-origin influence, matched R/U effect, SOC sensitivity, demand/cutoff strata as supported. Show uncertainty and limits. |
| `fig09_two_site_access` | Secondary two-site access, single-site control, overlap and co-failure diagnostics; no charger reliability claim. |

Additional useful plots may be generated, but do not substitute quantity for quality. Label unsupported panels explicitly; if a required figure cannot be produced because evidence is missing, create no fake figure and list the exact reason.

### Required Markdown tables

Generate `.md` files with Markdown tables, plus equivalent CSV/JSON directly from analysis; do not manually type numerical cells. Include units, denominators, effect sign convention, missingness and CI method. Report precision justified by measurements; never turn tiny numerical differences into substantive effects.

| File | Contents |
|---|---|
| `T01_design_and_accounting.md` | Split, geometry, demand, intervention, seeds, planned/attempted/valid/censored/invalid/missing runs, independent n. |
| `T02_physical_validation.md` | Battery balance, low-SOC witness agreement, clocks, permissions, state matching, manipulation and failures. |
| `T03_energy_feasibility.md` | SOC grid, route/site/origin feasibility, mixed menus, dynamic boundary flips and distance-only misclassifications. |
| `T04_forecast_benchmark.md` | Every mandatory method: time/energy MAE, bias, tails, support/fallback, calibration, runtime. |
| `T05_primary_decision.md` | Full policy comparison, validation-selected baseline, paired loss difference/CI, regret, safe arrivals, risk violations, abstention and oracle coverage. |
| `T06_ablations.md` | Each component's contribution and honest negative/null results, including historical and simple fusion baselines. |
| `T07_robustness.md` | By family, origin, SOC, demand/cutoff, leave-one-origin-out, missing bounds, sensitivity assumptions. |
| `T08_two_site.md` | Site-count and two-site results, route overlap, correlation/co-failure diagnostics, limitations. |
| `T09_reproducibility.md` | Test outcomes, independent audit discrepancies, hashes, clean rebuild, compute time/storage, raw access scope. |

### Required technical reports and machine-readable evidence

- `PROTOCOL.md`, `LITERATURE_AND_DESIGN.md`, `PHYSICAL_ENERGY_AUDIT.md`, `PILOT_AND_DEVELOPMENT.md`, `HOLDOUT_LOCK.md`, `EXECUTION_AND_STATISTICS.md`, `INDEPENDENT_AUDIT.md`, `REPRODUCIBILITY.md`, `FIGURE_INDEX.md`, `RESULTS_INDEX.md`, `FINAL_DECISION.md`, `PROGRESS.md` under `reports/stage7/`.
- `FINAL_DECISION.md` is a technical decision memo only: result status, exact effect sizes/intervals, what evidence supports or contradicts each question, limitations, whether a new method is justified, unresolved issues and links to plots/tables. **No paper abstract, draft, discussion or publication-ready narrative.** Use plain factual notes and tables for the researcher.
- Machine-readable split/lock, feature schemas, configs, predictions, execution manifest with attempts, battery/route labels, decision rows for all methods/SOCs, draw effects, coverage, bootstrap statistics, ablation and robustness data, evidence index, figure source data and file hashes. Preserve full raw required evidence in local archives with paths, checksums, restoration instructions and precise disclosure of any public witness subset. No giant raw archive commits; obtain approval before external hosting.
- Provide an index for the researcher mapping each scientific question to the actual figure, table, machine data, assumptions and whether confirmatory/secondary/exploratory. Do not decide what the author must write. Root README update is optional, only to link the new technical evidence and clarify current stage, with legacy P6 retained and clearly labeled.

## 9. Acceptance gates and persistence rules

| Gate | Required evidence | Action on failure |
|---|---|---|
| G0: preservation | Old locks/accepted P5 results unchanged; verified dependencies and source hashes | Repair environment, never overwrite old campaign. |
| G1: physical truth | Battery units, prefix accounting, safe/unsafe low-SOC witness, valid route and clocks, no hidden charging; reference-to-low-SOC equivalence or explicit reruns | Fix and rerun engineering fixtures/pilot. No scientific claim from bad labels. |
| G2: design informativeness | Development mixed energy feasibility and plausible new disruption; strong baseline and independent split | Revise design once before evaluation, record previous failure. If still no headroom, report design failure rather than cherry-pick. |
| G3: policy qualification | All mandatory baselines, ablations, causal features, development results, leakage tests, precision/budget plan | Fix implementation, at most two documented development-only model revisions. Do not require positive test gain. |
| G4: sealed execution | Committed lock, immutable forecasts, all planned run accounting, matching predecision state, valid evidence and no test-tuning | Repair technical faults within locked rules; stop if evidence irreparable, mark limited/invalid. |
| G5: scientific audit | Independent reconstruction, all-case metrics, draw-level intervals, missing bounds, scope and honest comparison | Investigate discrepancies and resolve; no publication-strength claim with unresolved material discrepancy. |
| G6: output package | Actual data-derived PNGs + vectors + MD tables + CSVs, reproducible commands, complete evidence index and final decision | Finish missing deliverables, inspect figures, rerun regeneration. |

Final scientific verdict (do not manipulate thresholds to achieve it):

- `SUPPORTED_INCREMENTAL_METHOD`: primary interval excludes zero in favorable direction, operational magnitude and safety/abstention trade-offs are reported and substantively credible, no material integrity issue; strongest baseline comparison and ablations support the stated contribution. A positive but sub-30-second effect should be labeled modest. Do not automatically claim operational relevance from statistical significance. If safety outcomes worsen, explicitly qualify the benefit.
- `SUPPORTED_MECHANISM_ONLY`: high-quality physical evidence of dynamic energy feasibility changes or decision/risk/measurement trade-offs, but no convincing incremental policy gain. Deliver strong diagnostic evidence and candid failure analysis, not a false algorithm win.
- `NO_INCREMENTAL_BENEFIT`: robust evaluation finds no compelling improvement or a credible baseline dominates; report exact estimates/uncertainty, cases and explanations supported by data.
- `LIMITED_EVIDENCE` / `BLOCKED_INVALID`: insufficient precision, physical validity, resources, coverage, leakage or irreparable mismatch. Explain what was done, exact blocker and next required input; do not substitute simulated/fake illustrative results.

**The desired outcome is substantive scientific understanding, not an obligatory superiority verdict.** Results must support their scope. Never turn the final test into another development set or attempt a new confirmatory cohort to rescue a negative result without the researcher's separate authorization.

## 10. Final execution instruction

Start now: inspect the actual workspace; establish new branch and progress log; verify prior evidence; implement and execute S7-A through S7-E with the gates above. Persist state so that interrupted sessions resume safely. Use actual available compute, make resource decisions before exposure and record them. Keep working through routine corrections; do not end with a proposal, skeleton code, TODO list, example charts or a claim that the work will be done later.

When the campaign concludes, return to the researcher:

1. New commit(s), branch, lock/result hashes, commands, execution counts and actual tests.
2. Exact primary result, CI, strongest baseline, safe-arrival/violation/abstention comparison, what did and did not work, and final verdict.
3. Links/paths to every actual PNG, companion vector, generated Markdown table and the complete index, with any unavailable item explicitly identified.
4. Audit findings, data/evidence access, compute/storage, blockers and deviations.
5. Confirmation that the accepted prior campaign and existing manuscript were not modified, no new paper was written, and no conference submission was made.

The researcher, not the coding agent, is the author of the paper and decides how to use the evidence.
