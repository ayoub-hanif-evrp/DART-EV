# DART-EV — PROMPT 01 / 05
## Independent data acquisition, scientific model audit and numerical opportunity assessment

**Project/repository:** `DART-EV`  
**Working paper title:** Dynamic Energy-Feasible Electric Vehicle Routing under Urban Congestion and Limited Charging Infrastructure: A Casablanca Case Study  
**Target:** 11th International Symposium on Dynamic Traffic Assignment (DTA 2027), Université Gustave Eiffel, France, 9–11 June 2027. Official short-paper deadline verified on 25 November 2026: **31 January 2027**, subject to later official updates.  
**Official pages:** https://dta2027.org/submissions/ and https://dta2027.org/key-dates/  
**Stage:** 1 of 5. Read this entire document before changing anything.

---

## 0. Mission and execution requirements

You are the coding and computational research agent. Establish the entire independent foundation of DART-EV and execute a reproducible numerical pilot that determines whether the proposed scientific mechanism has enough practical headroom for a respectable DTA short paper. This is an execution task, not a planning task.

- Work only in the new DART-EV project. Do not inspect, import, copy, or depend on the researcher's previous EVRP repositories, datasets, implementations or results. Published ideas, public source data, standard scientific packages and the official SUMO tools are permitted. Do not clone another research solver as the project implementation.
- You must download and organize the datasets yourself. Do not ask the researcher to manually obtain ordinary publicly available data. Use legitimate APIs, public downloads and documented access mechanisms. Never bypass authentication, provider terms or rate limits. No secrets in code, logs or Git.
- Implement, run, debug, test, rerun, document and preserve evidence. Do not stop after writing a plan, scaffolding, or a set of commands for the researcher to run. Run the commands yourself. Do not call unfinished tasks complete.
- If a source or environment genuinely blocks one task, investigate reasonable permitted alternatives, record attempts, then complete every independent remaining task. A negative numerical finding is a valid outcome; it is not permission to skip reporting or manipulate data. A blocked prerequisite means its dependent experiments must be explicitly marked BLOCKED, not invented.
- Freeze sampling, model assumptions, primary metrics and decision criteria **before** inspecting opportunity results. Record amendments with rationale, timestamp and original evidence. No silently changing the SOC range, site set, demand, energy parameters, thresholds, seeds, routing budget or sample selection to obtain a GO result.
- At the end, produce the mandatory handoff and commit/push the completed work to the intended GitHub repository using the configured authenticated remote. Verify the pushed commit and report its URL. Do not create or push to an unintended remote, force-push, rewrite history, or commit large/restricted data or credentials. If remote access is missing, finish all local work, commit, report the exact push blocker and commands needed. Do not claim a push occurred without verification.

### Five-stage boundary

1. **This prompt:** Acquire and audit data; run the original simulations; create a small independent routing/energy feasibility pilot and evidence-based decision.
2. Mathematical modeling, strong baselines, exact small-network reference, independent validation and corrections from the Stage 1 review.
3. Original dynamic DART-EV routing method and controlled development comparisons.
4. Full matched experiments, holdouts, sensitivity, ablations and statistical analysis.
5. Independent scientific/reproducibility audit and submission-ready results and manuscript support.

Do not implement a large production routing system, full dynamic assignment solver, RL, multi-customer EVRP, charging station placement, tariff or queueing optimization, or a manuscript in Stage 1. We need evidence first. The pilot code must nevertheless be real, tested and reusable within this **new** repository.

## 1. Research scope and hypotheses

We study **single-vehicle energy-feasible route choice** on a directed, time-varying urban network, in the presence of a fixed set of verified public charging sites. The background traffic is loaded in SUMO; the small probe fleet is approximately price-taking. This is simulation-based dynamic EV route choice, not a solved dynamic user equilibrium, system-optimal DTA, fleet dispatch problem or a claim to predict current Casablanca traffic. If the probes materially alter traffic, document that interaction rather than calling the travel times exogenous.

For a trip starting at location o and time t0 and ending at v, compare path travel time and required departure battery energy. A journey is acceptable only if the vehicle has enough energy along the route and enough remaining at the destination to reach compatible charging opportunities. A separate robustness requirement is to retain access to at least k distinct physical sites (k=1 or 2). The latter protects against one known-before-departure site outage at the destination, conditional on model validity, not arbitrary outages while en route or simultaneous failures.

The working reserve concept (nonnegative additive-energy pilot) is:

```text
A_k(v,t) = kth smallest energy requirement from v at time t
           to distinct eligible compatible charging sites.
R_k(v,t) = b + A_k(v,t)
Q_k(P,t0) = E(P,t0) + R_k(v,t_arrival)
```

b is a common terminal safety margin. If fewer than k distinct eligible sites are reachable, A_k is infinity. This is an order statistic over **sites**, not plugs, duplicate map records or alternative paths to the same site. At this stage no intermediate charging is modeled in a candidate trip. `needs_charge_before_trip` means no admissible candidate was found; it is not evidence that an actual recharge is necessary in the globally optimal journey, nor an implemented charging stop. The Stage 1 metric is required SOC / admissibility, not observed charging stops avoided. Later prompts may extend the method only if warranted.

Hypotheses:

- H1: Spatial differences in genuine charging accessibility and dynamic traffic create nontrivial differences in required departure SOC.
- H2: Time-dependent and energy-efficient path choices offer measurable travel-time/required-energy trade-offs **at the same k and safety margin**.
- H3: Causal traffic updates have useful decision value beyond a competent static or time-dependent plan; retrospective perfect information alone does not prove this.

Do not claim novelty merely from adding k=2, a reserve or a Pareto frontier. Do not compare policies with different safety constraints and label the safer one algorithmically superior. No guaranteed percentage improvement is assumed.

## 2. Repository, environment and reproducibility

Create/inspect the new project and maintain an uncomplicated layout (additional small modules are allowed):

```text
DART-EV/
  README.md
  pyproject.toml
  .gitignore
  prompts/PROMPT_01_DART_EV_DATA_AND_FEASIBILITY.md
  configs/stage1.yaml
  datasets/
    casablanca_sumo/{raw,extracted}/
    casablanca_traffic/{raw,processed}/
    charging_stations/{raw,processed}/
    vehicle_specs/
    manifests/
  src/dart_ev/{data,network,traffic,energy,routing,pilot}/
  tests/
  experiments/stage1/
  results/stage1/
  reports/
```

Use a fresh virtual environment, Python 3.11 or 3.12 (choose a supported version), pinned/reproducible dependencies, pytest and an official SUMO distribution with working `sumo`, `sumolib` and TraCI or libsumo. Prefer SUMO 1.26.0 to match the source network conversion version, if available; otherwise document the exact compatible version and differences. Do not assume a pip wrapper installs the executable. Check version, executable path, a tiny running simulation and Python integration. Use standard libraries, NumPy, SciPy, pandas, NetworkX, pyproj, openpyxl and optionally matplotlib/geopandas; avoid unnecessary packages.

Provide a CLI, for example `python -m dart_ev.cli <command>`, with actual working equivalents of `data fetch`, `data audit`, `simulate`, `energy probe`, `pilot freeze`, `pilot run`, `pilot replay`, `report`. Document the precise commands, parameters, run IDs and expected outputs in README. Commands must support resume without discarding earlier evidence. Keep runs bounded, deterministic where practical, and log wall times, OS, CPU, Python, package and SUMO versions, git commit/config hashes, random seeds and input hashes. Set explicit per-task timeouts and capture stdout/stderr. Use atomic outputs or explicit failure markers. Never mistake timeout for infeasibility.

Keep raw downloads immutable. Record URL, retrieval UTC time, license/attribution, byte count, upstream checksum (if available), SHA-256, file version and transformations in manifests. Check archive path traversal, CRC and extraction integrity. Ignore large generated output/caches and private or nonredistributable source material in Git; store compact, redistributable derived results and reproducibility manifests in Git. Retain full raw evidence locally under `datasets/` and `results/` and list locations/checksums in the handoff. Do not make it impossible for another researcher to reproduce the results without your machine.

## 3. Download the actual data (mandatory)

### 3.1 Casablanca-SUMO v2.2 — primary dynamic network

- Canonical source: https://zenodo.org/records/21794792 (DOI 10.5281/zenodo.21794792; Mehdi Attioui, v2.2, 22 October 2026; CC BY 4.0).
- Release archive: `Casablanca-SUMO-v2.2.zip` (17.8 MB). Published MD5: `282af17dc67e33fbfd10e0f5dc893534`.
- Documentation: https://github.com/attiouimehdi/Casablanca-SUMO-v2/tree/v2.2 ; use the versioned release, not silently changing main.
- Discover actual file URLs via the Zenodo metadata API (`https://zenodo.org/api/records/21794792`) or record's download link. Download to `datasets/casablanca_sumo/raw/`; verify MD5, ZIP CRC and release `CHECKSUMS.sha256`; extract preserving paths. Uncompressed `casablanca_real.net.xml` SHA-256 expected: `819f3120d9f32eaa51b7e949b81511c5a638fa58105ef0fbbb96bc8e04c0e2c2`. Audit if anything differs; do not substitute silently.
- Expected scenario stems `normal`, `rush_hour`, `friday_prayer`, `ramadan_iftar`, `night`. Expected nominal departures/hour: 3600, 6000, 1125, 6546, 900 respectively. Count actual routes, flows and departures from source, distinguish intended demand from actual inserted/completed vehicles. Network documentation reports 34,841 edges, 13,336 junctions, 461 signalized intersections, approximately 10.6 × 9.9 km extent. Reconcile counts according to inclusion of internal edges, actual metadata and supported vehicle classes.
- Preserve official `.sumocfg`, `.rou.xml`, network, summaries and README. The annual 105,120-row CSV expands five archetypes; **do not** use it as year-long observed link travel times, independent repeated days, a training/test time series or measured mobility demand. Do not infer actual Ramadan prayer timing or weekday schedules from the scenario names. Source demand is synthetic, signal settings are part of the modeled network, and real geometry is not real traffic calibration.

### 3.2 Casablanca traffic observations — independent descriptive reference

- Rouky & Bousouf (2023), Dataset for Traffic Analysis in Casablanca, Morocco, v1, DOI 10.17632/8hj76bpzpv.1, CC BY 4.0: https://data.mendeley.com/datasets/8hj76bpzpv/1 . Use the official public download links or Mendeley public file metadata API. Download original workbook to `datasets/casablanca_traffic/raw/`.
- Expected scope: 440 sampled directed trajectories, 22 communes, hourly Waze-derived data over one week (73,920 trajectory-hour values if complete). Inspect every sheet/header, coordinates, OD identifiers, units, missingness, duplicate cells, TTI definition and raw travel time scales. No guessed conversions; if the labeled raw values are inconsistent, preserve them, exclude from quantitative travel-time calibration, and use only verified published TTI indices.
- Produce a tidy table with source row/sheet IDs, timestamp/day/hour, OD direction, endpoint coordinates and TTI where verified. Report distribution by day/hour, spatial sample overlap with the **actual SUMO network extent**, and which ODs can be mapped to passenger-accessible directed edges. This is not a citywide OD demand matrix or vehicle trajectories with observed routes. No claim that a sampled trajectory is a particular SUMO path.
- Compare observed broad congestion patterns with simulated archetypes descriptively, disclosing periods, coverage, differing OD sample/demand and lack of exact path matching. No numerical calibration claim unless separately justified. Do not multiply every SUMO edge by TTI and thereby double count congestion.

### 3.3 Actual charging-site inventory — acquisition and conservative eligibility

Primary: https://www.openchargemap.org/develop/api and https://www.openchargemap.org/country/morocco/networks ; public browse fallback https://openchargemap.org/poi?CountryIDs=153&CountryName=morocco .

Cross-check: https://map.chargma.com/recharge/casablanca/ (directory lists Casablanca **and surroundings**, not necessarily inside our network); https://fastvolt.net/ and verified operator pages, including Tesla official locator if appropriate. OpenStreetMap's public `amenity=charging_station` records may be a supplementary independent source (ODbL; observe public API terms and query only the relevant geography). Use the public release network's coordinate transformation for extent, with a small documented boundary buffer for diagnostic acquisition only. Do not silently add external network edges or include sites beyond the available network.

- Prefer the documented OCM endpoint `https://api.openchargemap.io/v3/poi/` with an existing `OCM_API_KEY` environment variable, open-data filter and supported geographic parameters; verify country Morocco and pagination/limits. API requires a free registered key; never invent one, expose it, or bypass it. If unavailable, use permitted public browse/operator records and OSM data with provenance. Record actual coverage, exclusions and completeness limits. Do not treat a missing API key alone as a blocker if a verifiable inventory can be constructed lawfully. Do not automate collection where a provider prohibits it; use permitted metadata or manually record a small public source-attributed inventory yourself where allowed. Do not copy restricted data into the public repository.
- Store raw records and source IDs where permitted, then create a normalized site table with physical site ID, source references/retrieval dates, latitude/longitude, provider, name/address, public/private/restricted/unknown access, hours if known, reported operational status and date, connector types, AC/DC, power kW, plugs if known, license, cross-check confidence, inclusion flag, exclusion reason. Unknown fields stay unknown. A directory listing is not proof that a charger works today or is always open.
- Deduplicate physical facilities, not connector rows: proximity alone is insufficient, inspect same-address/operator records and near matches (flag e.g. within 50 m for review); distinguish two real facilities if independently documented. Preserve mapping from source IDs to canonical IDs. A second connector at the same location does not count as a second site. Document ambiguous merges.
- Define a conservative primary set of independently documented, apparently public, compatible sites within the usable network; unknown access/status/connector cases form an explicitly labeled sensitivity set, not silently accepted. Report both the evidence for access and any time-of-day opening assumptions. Outage scenarios later remove a physical site; they are not observed outage rates.
- Transform WGS84 to the SUMO coordinate system with official sumolib methods, confirm lon/lat order and round-trip. Snap to legal passenger-car-accessible lanes/edges, recording original coordinates, snap distance, direction, alternative access candidates, lane position and uncertainty. Screen at 100 m and manually review all larger-distance or opposite-carriageway snaps; do not snap through barriers, across inaccessible divided roads or onto motorway lanes when access is implausible. Unresolved access is excluded from the primary set. Account for partial edge travel or explicitly use a consistent edge-boundary abstraction and quantify error on a sample. Map the actual sites and network, with attribution.
- Verify directed routability from representative origins and destinations; identify inbound/outbound access and boundary losses. Count distinct verified sites per vehicle connector profile and report all exclusion counts. No invented site positions, powers, openings, usage or queues. No land/grid/profitability claims. If the verified set is too small to support redundancy analysis, report it as a scientific blocker.

### 3.4 Representative EV profiles (not measured vehicles)

- Dacia Spring official Morocco specifications: https://www.dacia.ma/gamme-electrique-et-hybride/spring-city-car/compare-specifications.html . Intended small-battery example ~26.8 kWh; verify exact trim, model year, usable versus gross capacity, connectors and consumption/range from a primary source before using. CCS DC may be optional; do not assume all trims support it.
- Renault Megane E-Tech official Morocco information: https://www.renault.ma/e-tech-electric/recharge.html . Intended ~60 kWh example; find exact official trim/battery/connector specification, distinguish advertised capacity from usable capacity. If primary sources differ, document and freeze the actual supported profile rather than forcing these values.
- Record all sourced specifications, units, source date and explicit simulation assumptions in `datasets/vehicle_specs/` (machine-readable YAML/CSV plus source notes). Battery capacity alone does not specify energy consumption. Use official mass/consumption where available; choose plausible SUMO model parameters with references, and separate uncertain assumptions from verified data. Do not calibrate to obtain desired effects. Freeze a primary small-EV and secondary larger-EV profile before pilot outcomes. If a specific commercial trim cannot be verified, label a generic representative profile with sourced capacity range and explicit compatibility assumptions, not a faithful reproduction of a named car.

## 4. Directed network and SUMO execution

Read and validate the network with sumolib. Extract legal passenger-vehicle **edge-to-edge transitions** using actual connections and permitted lanes, not just node adjacency. Preserve direction, legal turns, restrictions, parallel links, coordinates, lengths, speed limits, internal connectors and lane/edge IDs. If internal junction edges are represented separately, avoid double counting or omitting turn traversal and signal delay. If using edge-level costs approximating turn-specific effects, document the approximation and validate on actual SUMO traces. Keep the source network unchanged. Reject impossible paths with an independent connectivity/permission check and actual SUMO route validation. Provide statistics for strongly/weakly connected components, reachability, unmatched sites and OD endpoints. Do not restrict to a largest component without reporting excluded cases.

Run **all five original scenario configurations** using the official demand and signals, seed pinned to source if specified (otherwise record chosen seed), isolated output directories or a documented derived config with only output options changed. Preserve the source-relative file references. Log executable, command, begin/end/step settings, exact inputs, inserted/arrived/unfinished, mean speed, duration/delay, collisions, emergency braking, teleports, invalid routes, skipped departures, runtime and comparison to published summaries. Verify no accidental change in traffic demand, signal timing, routing rules, vehicle types or teleport settings. Inspect differences rather than demand byte-identical output across SUMO versions. Never treat a teleported or incomplete trip as a physically completed energy-feasible journey.

Use development archetypes `normal`, `rush_hour`, `night`; reserve `friday_prayer`, `ramadan_iftar` for later confirmation. Stage 1 must run and structurally audit all five, but **do not compute/tune routing-policy performance on the held-out two**. Freeze data/split hashes. Multiple synthetic archetypes and seeds are not independent observations of real Casablanca days. Source-run statistics are allowed for all; do not hide simulation defects.

For the three development archetypes, export time-binned travel observations (e.g. 60 s primary, 300 s sensitivity) using edgeData or a documented TraCI equivalent. Keep `sampledSeconds`, counts, speeds, estimated travel time, occupancy and coverage flags, and quantify empty/sparse bins. Use finite, positive physically reasonable times. Official edgeData travel time is an estimate, not a measured trajectory travel time. Never interpret missing as zero. Separate free-flow fallback from measured/estimated values; distinguish low-coverage edges and report the fraction of evaluated path time spent on imputed edges. Avoid a citywide constant congestion multiplier.

A one-hour run does not give arbitrary future hours. Prespecify warm-up, pilot departure windows and drain policy (e.g. use departures 900, 1500, 2100 s, official one-hour demand followed by documented no-new-demand drainage if needed; retain original runs separately). Continue a derived run long enough to observe relevant probe completions where feasible; count out-of-horizon/unfinished outcomes. Do not repeat a one-hour pattern forever or fill unobserved future bins with claimed actual observations.

### Causality and route time

Maintain separate data products:

1. Static free-flow and development-history cost estimates.
2. Causal snapshot/forecast at t using only bins closed by t (e.g. most recent valid bin plus historical fallback); hold that forecast for a route in the simple pilot, or propagate an explicitly documented causal forecast. Do not use future bins to choose the route. Same information for compared policies.
3. Retrospective realized-bin evaluator and separate independent SUMO probe traces, used only to evaluate outcomes or calculate an explicitly labeled optimistic **within-pool hindsight reference**.

Traverse route legs sequentially, using the appropriate forecast/realized cost at each leg departure. Include destination-to-charger leg at actual destination arrival plus a declared dwell assumption (primary zero dwell; sensitivity only if within simulated horizon). Verify no temporal look-ahead in causal runs. Check whether time-dependent costs obey FIFO (arrival times nondecreasing in departure time); raw step functions can violate FIFO. Do not claim time-dependent Dijkstra exactness on non-FIFO functions. In this pilot use frozen nonnegative snapshot candidate paths plus sequential replay; report this limited approach. If implementing a FIFO repair or time-expanded reference, record method and validate on a small fixture. Future stage will address genuine online rerouting; do not claim it has been implemented here.

## 5. Energy model and independent sanity checks

Use a simple nonnegative routing surrogate for the pilot:

```text
E_edge [kWh] = alpha [kWh/km] * distance [km]
             + P_aux [kW] * travel time [hours]
```

Derive alpha and auxiliary parameters from defensible sources or training-only SUMO probes; record rationale, ranges, units, and avoid double counting auxiliaries already included in official consumption. Do not assume congestion always increases EV energy. A distance-plus-time surrogate excludes speed-dependent traction, acceleration and recuperation; it is a pilot approximation, not a calibrated physical model. A uniform slowdown may create no meaningful ranking changes.

- Set up independent SUMO electric-probe vehicle types with documented battery/energy model. Consult https://sumo.dlr.de/docs/Models/Electric.html , https://sumo.dlr.de/docs/Simulation/Output/TripInfo.html , https://sumo.dlr.de/docs/Simulation/Output/Lane-_or_Edge-based_Traffic_Measures.html and corresponding installed-version documentation. Check battery Wh versus kWh, power W versus kW, per-step energy versus cumulative values; verify against battery state differences and modeled charge=0. Include internal junction movement and idling. Test on a tiny route with controlled auxiliary load, acceleration, braking and stop. For pilot traces use enough initial energy to avoid censoring physics; reconstruct required SOC from traces, rather than deliberately stranding cars. Respect battery saturation and prefix depletion; model clipping explicitly or conservatively ignore recuperation for sufficient bounds. Never replace signed energy with absolute values and call it net consumption. A negative cumulative increment is possible with regeneration. Net route energy alone does not guarantee prefix feasibility.
- Execute matched probe trips (target at least 24 OD/departure/profile/scenario combinations, across all three development regimes, plus alternate paths for at least 12 if feasible). Use a small enough set that probe fleet disturbance is negligible; test against background-only statistics or use separately replayed route groups with common seed/demand. Log actual insertion time, delay before insertion, route, travel duration, distance, per-trip battery/energy trace, teleports and completion. Repeated route observations are simulation outcomes, not measured real EV consumption. Preserve all failed probes and explain.
- Fit or choose alpha/aux only from a declared training subset; reserve distinct OD pairs or seeds for independent surrogate validation. Report signed bias, MAE, median/90th-percentile error and path-ranking concordance; absolute kWh and percent of capacity. Check a range of plausible auxiliary loads instead of selecting the one giving the greatest contrast. A poor surrogate means Stage 2 needs a better physics-based estimator; do not hide discrepancies. If time variation is smaller than model error, treat the traffic-related energy claim as unsupported. Provide a route-level prefix-feasibility replay for probe traces and analytical tests; do not imply battery guarantees under actual uncertainty.

## 6. Frozen numerical opportunity pilot (execute, not just describe)

Write `configs/stage1.yaml` and `reports/PILOT_PROTOCOL.md`, freeze and hash before computing comparative outcomes. Default design choices below are provisional predeclared evaluation choices, not actual measured demand. Any necessary change must be recorded **before** viewing corresponding results. Use bounded workload rather than a large solver; cache edge weights, routes and per-destination/station costs safely, with keys containing network, scenario, time, profile and site-set identity.

### 6.1 Cases and candidate routes

- Aim for 100 distinct directed OD pairs, selected reproducibly with seed 20261125 independently of station accessibility or method outcomes. Prefer a stratified sample of workbook endpoints that both lie in the SUMO extent and map to valid passenger-accessible locations; if fewer than 60 usable workbook pairs, retain all eligible and supplement with separately labeled OD pairs from original SUMO demand routes (not fabricated EV requests). Use fixed selection by distance strata from source routes or free-flow distance before station/energy opportunity is calculated. Report full eligible/excluded counts, distance distribution and sample source. Do not cherry-pick the most isolated destinations. Reserve 20% of selected ODs by fixed hash for later confirmation; no optimization-outcome inspection or tuning on them now. If 100 is computationally excessive, use a documented pre-frozen smaller sample of at least 60 unique pairs with actual data coverage; report limitations.
- For development ODs, use three development scenarios and three departures (900/1500/2100 s, or verified feasible windows frozen in advance). Both vehicle profiles if verified. Reuse OD identities across regimes; mark unmappable/disconnected cases explicitly. Include a free-flow comparison. Do not equate repeated SOC thresholds or profiles with independent trips. Use site eligibility snapshot consistently.
- Build a modest common candidate pool (cap e.g. 6 unique paths per OD/scenario/departure/profile): legal static distance-shortest, free-flow fastest, causal snapshot fastest, causal minimum-surrogate-energy, and up to two alternatives with nonnegative weighted time/energy costs or deterministic bounded k-shortest generation. Include reference routes from source where endpoints match, if useful, under same declared cap. Normalize weights before combining and fix them beforehand. All policy variants receive equal admissible path-generation budgets and same information; for an isolated within-pool comparison use the identical pool. A separate retrospective pool may include future-based paths only as hindsight, not available to causal policies. Deduplicate exact edge sequences, count differing paths, verify actual turns, distance, time and energy. No exact global Pareto claims.
- For each evaluated path and each compatible distinct charging site, obtain a valid continuation path from destination with the same graph and time model. For pilot use a shared bounded continuation search (energy-shortest under the relevant snapshot plus optional alternative); take the minimum evaluated energy per site, then k-th order statistic for k=1,2. Report finite coverage and candidate limitations. A candidate continuation is a feasible witness; failure of bounded search is not proof that no continuation exists. Do not call an approximate candidate-pool minimum a certified global lower bound. Independently replay selected full journey+continuation in order. If missing sites, no network path, horizon, imputed weights or ambiguous access, carry explicit status.
- Primary safety margin b = 5% of usable battery capacity (an experimental convention, not manufacturer's or legal guidance); sensitivity b = 2%, 10% separately. SOC sweep 5,10,15,20,25,30,40,50,60,80,100%, with primary operational region 15–80%. 5/10% are stress only; no claim about actual SOC frequency without data. Evaluate continuous required SOC thresholds irrespective of the grid. Charge recommendations are modeled admissibility flags; no simulated real recharge transaction. For nonnegative energy, Q formula is sufficient when all route segments and post-destination continuation are valid; for signed traces use chronological SOC with prefix constraints and capacity saturation, not just total net energy.

### 6.2 Comparisons (not the final DART-EV algorithm)

For every matched case calculate all feasible path/continuation costs and preserve the actual path witnesses. Compare:

- **S:** static free-flow fastest route and shared k-site requirement, replayed in dynamic costs.
- **T:** causal snapshot fastest route, evaluated with the same k-site requirement.
- **E:** causal minimum-energy candidate, with the same k-site requirement. Report time cost, not assume fastest.
- **F:** best admissible route in the causal common candidate pool for each battery threshold, using the *same* k, b and station continuation policy. Primary ordering: minimum predicted travel time among predicted feasible paths; deterministic tie-breaking. Compare to T/E and a strong constrained candidate search; this is diagnostic opportunity, not a novel algorithm.
- **H:** hindsight within-pool best admissible route using retrospective costs, labeled a non-deployable reference. No future leakage into S/T/E/F. H is not a global optimum.

Optionally compare fixed 10/20% arrival reserves as **policy diagnostics**, replaying them against the same actual post-destination k-site feasibility target. Report falsely approved and unnecessarily rejected cases relative to the available reference witnesses, not absolute infeasibility. Tune no fixed threshold on validation/held-out data. Do not use a naive battery-blind shortest path as sole comparator. Compare k=1 with k=1 and k=2 with k=2; increasing k is a different service requirement, not a performance gain. At a shared departure battery level, report full travel time/reliability trade-offs and pairs where both are feasible; preserve infeasible/unknown/timeout denominators.

### 6.3 Results and interpretation

Produce tidy row-level outputs including OD, scenario, departure, profile, path ID/hash, station-set hash, site IDs, route/continuation time and energy, required SOC, safety margin, k, data-coverage and imputation flags, predicted/replayed validity, policy selection, forecast timestamp, status/reason, runtime. Store path edge sequences and selected continuations for reproducibility. Distinguish no feasible path found, proven structural disconnection, horizon, unavailable data, timeout and invalid result. Do not omit difficult cases.

Compute and visualize:

- Destination-specific A1, A2, A2-A1 distributions in kWh and percentage points of usable SOC; map coverage only within the study network and with explicit missing-data legend. Show static and traffic-dependent accessibility. Keep site-only accessibility separate from full OD journey requirements. Report distinct reachable sites and sensitivity removing one documented physical site (all single-site removals if tractable, otherwise predeclared systematic sample; no fictitious probabilities).
- Paired dynamic versus free-flow/other regime travel time and energy changes for identical routes and profiles; separate path choice from background traffic differences. Report surrogate versus independent probe variation and forecast errors. Include evidence that traffic is not simply an identical multiplier across paths.
- For fixed k, minimum required departure SOC and admissible journey fraction as a function of SOC; reliability/time frontier over common evaluated candidate paths; cases where an alternate path reduces required SOC at a bounded time cost (primary detour cap +10% versus fastest candidate), and cases where feasible path choice changes. Count actual paired benefits and harms, not just average favorable cases. Include all thresholds and no-gain cases. No invented numeric results.
- For fixed-reserve diagnostic, rate of false approval and unnecessary rejection relative to the same k requirement, not just coverage; label reference-pool limitation. Distinguish predicted and retrospective outcomes. Quantify time penalty for robustness and compare equal reliability. Report fraction of time/energy using imputed network costs and evaluate sensitivity to excluding low-coverage cases.
- For T/F/H, report same-k causal routing value, forecast errors, admissibility changes and estimated hindsight headroom. H can establish opportunity, not online superiority. Report independent SUMO probes corroborating direction of traffic/energy effects; do not count all replay rows as independent samples. Summarize at OD level (paired by scenario/time/profile); descriptive uncertainty or clustered bootstrap by OD with frozen seed, not pseudoreplicated p-values. No extrapolation to actual EV populations or whole Casablanca.

## 7. Predeclared decision gates (scientific go / revise / no-go)

These are practical screening thresholds, chosen for Stage 1, not published performance guarantees or statistical significance levels. Keep them fixed; report the full continuous evidence even if a gate fails. Record numerator, denominator, exact units and evidence path for each.

| Gate | Default rule |
|---|---|
| G1 Source integrity | All 5 official configurations and both original datasets acquired/checksummed; runnable network and demand, provenance and unit audits documented. If a mandatory source is unavailable, explain and mark dependent work blocked. |
| G2 Infrastructure | At least 3 distinct defensibly public, compatible, mapped physical sites in the primary small-EV network, with valid inbound routing and a second-site continuation for at least 80% of the mapped development destinations under baseline graph connectivity. Unknown access assumptions must be visible. If not met, redundancy is not approved. |
| G3 Model validity | Independent legal-route and prefix-energy tests pass; no silent teleports/invalid routes, at least 60 distinct sampled ODs before split and at least 80% of planned development OD-time cases per primary regime have usable replay, report low coverage and model error. No claim of physical validation from a simulator alone. |
| G4 Dynamic signal | Across identical-route matched development pairs, at least 20% of distinct ODs show a travel-time difference of >=10% across regimes, and independent probes establish non-negligible energy variation: median absolute between-regime energy difference >=0.2 kWh on comparable matched probes OR >=0.75 percentage points of primary usable SOC. Quantify error and uncertainty; if error dominates energy variation, mark energy-specific dynamic signal inconclusive even if travel time varies. |
| G5 Spatial resilience signal | Across eligible distinct development destinations, at least 20% have A2-A1 >=0.25 kWh, and report spread, geographic exclusions and the cost of the second-site requirement. This is a descriptive signal only, not algorithmic superiority. |
| G6 Actionable same-k routing headroom | For the primary profile, at fixed k=2 and b=5%, at least 10% of distinct evaluable development ODs have an independently replayed alternate candidate that reduces full required departure SOC by >=1 percentage point versus the fastest route while increasing travel time by no more than 10%, in at least one matched development departure/regime. Also report k=1, all OD-case denominators, absolute energy and actual feasibility changes at the frozen 15–80% thresholds. The benefit must not disappear when low-coverage routes are excluded or a plausible surrogate sensitivity is applied; if only hindsight or extreme 5–10% cases benefit, disclose that limitation. |

**GO for Stage 2 method development** only if G1–G3 are supported and G4–G6 provide credible joint evidence for traffic-dependent resilience and operational route choice. If spatial signal exists but dynamic/actionable signal is weak, output **REVISE** with specific evidence and a narrowly supported alternative question; do not silently substitute a different paper. If there is no meaningful route-choice headroom, inadequate sites, or irreparable data/model issues, output **NO-GO** or **BLOCKED** with justification. A GO is permission for modeling work, not a prediction of conference acceptance. Never relax a gate retrospectively. Even for NO-GO finish all independent acquisition, simulation, tests, reporting and commit/push tasks.

## 8. Literature positioning and independent review

Conduct a focused search in publisher/author sources and public proceedings. Start with DTA conference scope, Huber et al. battery-buffer research (DOI 10.1109/TITS.2020.3027625; verify bibliographic identity), robust feasible paths (DOI 10.4230/OASIcs.ATMOS.2021.11), dynamic EV shortest paths (DOI 10.1016/j.trc.2023.104411), context/risk-constrained routing (DOI 10.3390/su18199742; verify DOI/title), and resilience-oriented predictive energy management (DOI 10.3390/wevj17090457; verify). Search 2024–2026 for energy-feasible time-dependent EV routing, reachability/charging accessibility, alternative charging sites, reliability/resilience and dynamic traffic assignment with energy constraints. Search Casablanca/Morocco traffic simulation research and data provenance. These are starting leads, not pre-approved citations; if a DOI is incorrect or a source inaccessible, correct or omit it. Inspect actual mathematical formulation/method where legally accessible. Do not infer novelty from abstracts alone; label evidence limitations. Record queries/date/DOIs, prior work's model, traffic data, energy feasibility, uncertainty, charging redundancy, online decision and evaluation, what we can and cannot claim. Identify the closest comparison and likely reviewer objection. No copied paragraphs or literature padding.

## 9. Tests and validation requirements

Write automated tests (tiny synthetic fixtures for correctness, clearly separate from scientific data; integration tests for downloaded data and SUMO). Cover at minimum:

- Download/checksum mismatch, safe extraction, provenance and immutable raw paths; structural scenario/config/route parsing.
- Workbook schema/TTI parsing, missing/invalid cells, coordinates and directed OD identity; no assumed unit conversions.
- Station deduplication, connector compatibility, access exclusions, two distinct physical sites, lon/lat transform, directed legal snap and unreachable/outside sites.
- Legal turns and passenger permissions, one-way roads, parallel edges, disconnected network and invalid routes. Compare sampled path acceptance/distance with SUMO (document edge-boundary differences).
- Seconds/hours, meters/km, Wh/kWh, auxiliary energy, time bins and missing observation flags; energy consumption sign/prefix feasibility and safety margin equality.
- Sequential traversal across bins, out-of-horizon handling, no future data in causal costs, FIFO counterexample/appropriate limitation.
- k=1/2 order statistics, duplicate plugs do not increase k, single-site removal, fewer than k reachable sites, distinct continuation witnesses, SOC feasibility monotonicity for the nonnegative pilot model, shared safety target and path tie-breaking.
- Independent replay of route sequences, exact enumerated candidate choice on a tiny graph, fixed-seed reproducibility, all failed cases retained and reported. Include at least one adversarial fixture where cheapest distance path is not energy feasible at the required reserve, and one where no admissible path exists. Test both positive and negative examples, not only happy paths.

Run full tests, integration tests when data available, package integrity check and public CLI smoke commands. Record actual test counts, failures/fixes, skipped tests and reasons. Implement an independent replay routine separate from the policy's scoring function: validate legal edges, sequential times/energy, prefix battery, distinct eligible sites and selected continuation. Replay all saved selected Stage 1 schedules/witnesses within budget, preserving rejection reasons. Do not use the same cached scalar as the only validator. Record known approximation limitations (edge-level versus turn delay, snapping, incomplete candidate search, energy assumptions) prominently.

## 10. Mandatory deliverables and finish criteria

Produce actual Markdown reports, machine-readable data and plots with clear units, denominators, scenario labels and source attribution. At minimum:

| Deliverable | Content |
|---|---|
| `reports/DATA_PROVENANCE.md` + manifests | Exact versions, URLs, licenses, hashes, acquisition commands, raw/derived classification, constraints on redistribution |
| `reports/DATA_AUDIT.md` and `.json` | All three data sources, vehicle profiles, observed versus modeled distinction, workbook checks, geography and coverage |
| `reports/CHARGING_INVENTORY_AUDIT.md` | Source counts, canonical physical sites, verification/access/connectors, snapped network positions, excluded and ambiguous records |
| `reports/SUMO_REPRODUCTION.md` + compact result tables | All five executed configurations, source/output checks, teleports/unfinished, edge-time coverage, run settings and issues |
| `reports/MODEL_CONTRACT.md` | Units, mathematical definitions, scope, assumptions, causal versus hindsight semantics, prefix battery, partial edge approximation, station resilience guarantee limitations |
| `reports/ENERGY_VALIDATION.md` + machine-readable probe data | Actual independent runs, parameters, matched results/errors, failed probes, sensitivity and remaining limitations |
| `reports/PILOT_PROTOCOL.md` + frozen config/hash | Predeclared samples, paths, split, margins, thresholds, comparators, metrics, amendments and timestamps |
| `reports/OPPORTUNITY_AUDIT.md` and `.json` | All gate calculations, complete outcome table, no-gain/negative cases, paired results, OD-level denominators, cost/reliability trade-offs, explicit verdict |
| `reports/LITERATURE_POSITIONING.md` | Verified research references, precise overlap, possible distinction, conference fit and uncertainty |
| `results/stage1/` | Compact machine-readable row-level outcomes, route/continuation witnesses, plots, replay summaries, full local-output manifest; keep raw large outputs locally |
| `reports/ENVIRONMENT.txt` and `reports/TEST_RESULTS.md` | Actual dependency/environment info, commands, runtimes, test summaries, skip/failure reasons and corrections |
| `reports/PROMPT_01_HANDOFF.md` | Complete handoff described below |

The handoff is essential. It must stand alone, contain links to supporting evidence and start with **GO / REVISE / NO-GO / BLOCKED** plus a one-paragraph reason. Include:

1. Summary of executed work (not plans), input files and hashes, official and actual counts, licenses, verified compatible sites per profile, and coverage/exclusion counts.
2. Simulation results table per scenario; all problems including unfinished/teleported vehicles and differences from source summaries.
3. Concrete numerical pilot findings: planned/evaluable ODs/cases; energy validation; A1/A2 distribution; traffic variation; same-k headroom at operational SOC levels; causal versus hindsight results; imputation/sensitivity; at least two actual traceable positive or negative example cases. No fabricated numbers.
4. Every G1–G6 gate with outcome and numerator/denominator, source/evidence path, interpretation and any unmet requirement. Explain why the evidence does or does not support a DTA short paper. Discuss novelty risk and actual scope (no full DTA equilibrium).
5. Test commands and actual outputs/counts, reproducibility commands, directory inventory, exact input/config/code hashes and any Git exclusions, elapsed runtimes, remaining blockers and priorities for the reviewer before Prompt 02. List specific files/functions that need correction, not vague future work.
6. Git commit(s), branch and remote URL; after push verify remote commit contains the handoff and supporting code/results. Avoid self-referential commit hashes inside the handoff: record the implementation freeze commit in it, then report the final evidence commit in your final response.

Before finishing, review this document section by section; make a checklist with each task DONE, FAILED or BLOCKED plus evidence. Fix remaining feasible defects and rerun affected experiments. Do not stop merely because the project fails a scientific gate; finish the required evidence and handoff. Do not proceed into Stage 2 or tune the method against locked holdouts without the researcher's review. Preserve honest negative results.

Final response to researcher: concise stage summary, scientific decision, actual key numerical outcomes, all unresolved issues, verified GitHub URL/commit and exact handoff path. No invented results or promises. **Execute now.**
