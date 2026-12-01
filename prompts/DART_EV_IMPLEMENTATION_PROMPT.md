# DART-EV — Final algorithm implementation and DTA 2027 research campaign

**Instruction to the coding agent:** Execute this specification in the existing DART-EV repository. This is an implementation, verification, benchmarking, cleanup and publication-artifact task, not a request for a plan or another exploratory stage. Work through all deliverables and completion gates. Preserve scientific integrity even if the proposed algorithm has limited novelty or no speed advantage.

- Repository: https://github.com/ayoub-hanif-evrp/DART-EV
- Target: 11th International Symposium on Dynamic Traffic Assignment (DTA 2027), 9–11 June 2027, Université Gustave Eiffel, France.
- Official short-paper deadline: 31 January 2027, as checked 1 December 2026. Detailed length/template instructions were not yet published. Recheck before formatting: https://dta2027.org/submissions/ and https://dta2027.org/about/.
- Working title: **Incremental Multi-Destination Energy-Constrained Routing in Time-Dependent Urban Networks**.
- Method name: **DART-EV**. Do not invent an expansion of the acronym or claim a new brand of DTA equilibrium solver.
- Reviewed repository tree: `25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04` (tree identifier, not a verified HEAD commit). Resolve actual current HEAD locally; the local worktree may differ.

## 1. Objective and scientific contract

Deliver one focused computational method: an exact backward index that computes minimum initial battery energy to reach the best k distinct charging destinations by a fixed absolute deadline on a finite time-expanded directed network, and repairs that index after a batch of travel-time, energy-transition or station-availability changes. The core contributions to investigate are distinct-site compression and incremental repair of battery feasibility thresholds. Benchmark their separate and combined effects against fair exact alternatives.

The paper is an algorithm paper. Existing Stage 5.1 comparative results may motivate it, but are not its primary contribution. Stage 3 is a frozen-snapshot RCSP baseline; Stage 7 provides simulator and battery accounting infrastructure; Stage 8 supplies the critical-SOC concept. Reuse verified components selectively, without importing old scientific conclusions into new results. Avoid another numbered stage architecture. Do not introduce RL, metaheuristics, a new traffic predictor, charging queues, fleet assignment or other scope creep.

**Exactness is model-relative.** The proposed solver is exact for a specified deterministic discretized network with monotone, SOC-independent signed energy increments and strictly increasing time. It is not a continuous-time exact solver, a real-world safety guarantee, a stochastic chance-constrained algorithm or a dynamic user equilibrium model. Multiple charging routes are independent alternatives from the same initial state; they do not establish reliability under shared disruptions or a feasible sequence of charging stops. En-route charging is excluded. Traffic is exogenous to the routing algorithm; explicitly discuss limitations of isolated SUMO probe deployment.

## 2. First actions: repository protection and novelty review

### 2.1 Preserve existing research before cleanup

1. Inspect `git status --short --branch`, actual HEAD, branches, tags, submodules, Git LFS, untracked and ignored research data. Inventory file counts and sizes. Do not overwrite existing user edits. Create a dedicated implementation branch such as `dart-ev-incremental-routing` (use an unused name if necessary).
2. Record HEAD and tree IDs. Create a local annotated archival tag or branch pointing at the pre-change commit. Verify it resolves to the original object. If the working tree has changes, preserve a patch and protected local copy of untracked research material before touching anything; do not commit secrets or unrelated changes. Never force-push, delete Git history, delete `.git`, or rewrite remote branches.
3. Existing reports and raw archives are scientific records, not garbage. Identify all locally stored SUMO outputs, source networks, raw input datasets, seed locks, manuscript drafts, checksums and reproducibility records. Do not rely on Git to recover ignored or untracked files. Where relocation is appropriate, create a lossless backup outside the active repository, with a SHA-256 and size manifest; verify extraction/readability and compare source and backup digests before removing any original. Do not create a second huge archive if an existing verified backup already suffices. Keep credentials out of the inventory, archives and public outputs. If no safe backup destination or capacity exists, leave the data untouched, record the blocker and proceed with code cleanup.
4. Produce `docs/repository_inventory.md` and `docs/legacy_archive.md` describing exact revisions, retained dependencies, archived paths, recovery commands and unavailable evidence. Record what was removed and why in a machine-readable manifest. Do not publish private data or upload archives without authorization.

### 2.2 Mandatory focused novelty search

Before committing to the proposed claim, read primary sources, including the following verified starting points. Search references and citing work for equivalent methods (including 2026 publications). Record actual queries, dates, DOI/URL, full-text vs abstract access, algorithms, assumptions, complexity, treatment of multiple distinct terminals, deadline, capacity/recuperation, exactness, and update semantics. Do not claim novelty based on an abstract alone. Search explicitly for resource-dependent accessibility / hyper-prisms; multi-source top-k nearest facilities on time-expanded or time-dependent graphs; dynamic k-nearest facility updates; dynamic resource-constrained paths; incremental DAG DP; EV consumption profiles and starting-charge maps.

| Starting source | Why it matters |
|---|---|
| Baum, Sauer, Wagner & Zündorf (2017), *Consumption Profiles in Route Planning for Electric Vehicles: Theory and Applications*, https://doi.org/10.4230/LIPIcs.SEA.2017.19 | Battery-dependent profile algebra and energy routing |
| Rajan et al. (2021), *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles*, https://doi.org/10.4230/OASIcs.ATMOS.2021.11 | Starting-charge maps and minimum-SOC robustness; closely overlapping problem |
| *Accessibility with time and resource constraints: Computing hyper-prisms for sustainable transportation planning*, https://www.sciencedirect.com/science/article/pii/S0198971518302710 | Forward/backward resource-dependent time-dependent DP; particularly close accessibility literature |
| *Implementation of a three-stage approach for the dynamic resource-constrained shortest-path sub-problem in branch-and-price*, https://www.sciencedirect.com/science/article/abs/pii/S0305054812001529 | RCSP reoptimization following arc changes |
| Ramalingam & Reps (1996), *An Incremental Algorithm for a Generalization of the Shortest-Path Problem*, https://research.cs.wisc.edu/wpis/abstracts/jalg96.abs.html | General dynamic graph updates; do not claim incremental search is new |
| *Efficient kNN query for moving objects on time-dependent road networks*, https://doi.org/10.1007/s00778-022-00758-w | Multiple destination queries and time-dependent indexing |
| *A Novel Index Method for K Nearest Object Query over Time-Dependent Road Networks*, https://doi.org/10.1155/2019/4829164 | Time-dependent top-k destination search |
| *Charging station location problem for maximizing the space-time-electricity accessibility: A Lagrangian relaxation-based decomposition scheme*, https://www.sciencedirect.com/science/article/pii/S0957417423003020 | Closely related space-time-electricity accessibility DP |
| Graf, Harks & Palkar (2022), *Dynamic Traffic Assignment for Electric Vehicles*, https://doi.org/10.4230/OASIcs.ATMOS.2022.6; journal version (2025), https://www.sciencedirect.com/science/article/pii/S0191261525000566 | Distinguish the proposed network query from equilibrium assignment |
| *A Fast and Simple Algorithm for the Resource Constrained Shortest Path Problem*, ESA 2025, https://drops.dagstuhl.de/storage/00lipics/lipics-vol351-esa2025/html/LIPIcs.ESA.2025.97/LIPIcs.ESA.2025.97.html | Modern strong RCSP baseline and algorithm engineering |
| SUMO battery and tripinfo docs, https://sumo.dlr.de/docs/Models/Electric.html and https://sumo.dlr.de/docs/Simulation/Output/TripInfo.html | Physical units and simulator verification |

Deliver `docs/literature_and_novelty.md` and a verified BibTeX file. Identify the closest algorithm(s) by mathematical equivalence, not title. If the proposed compression or repair is a direct consequence of known results, explicitly attribute it and position the work as a specialized integration or algorithm-engineering contribution. If an equivalent combined method already exists, do not manufacture novelty: implement the core, benchmark the published-equivalent baseline where possible, document the overlap and restrict the paper claim. No automatic pivot to another research project. If no defensible contribution remains, mark the scientific outcome `NOVELTY_NOT_ESTABLISHED`, but complete the implementation and honest evidence package.

## 3. Formal problem definition (non-negotiable)

### 3.1 State graph and deadline

Let the physical directed graph represent legal road movements including turn restrictions and internal connectors. Define a fixed absolute time grid with step Δ and deadline D on the grid. State x=(v,i) means location v at time t_i. Use stable state and transition identifiers. Every road transition x→y has j>i; durations strictly positive. Parallel arcs are permitted. States may correspond to road-edge endpoints or turn-expanded states; specify exactly where a vehicle is located and how first/last partial edges are handled. Do not silently double-count the origin edge, omit junction energy or allow illegal turns.

At each eligible station location/time, a terminal option for that station is available if arrival is no later than D, with required battery equal to reserve r. A station may map to multiple terminal states but must have a single stable site ID. Allow passing a station without charging and continuing to another. No en-route charging, no forced stop, no waiting by default; if optional waiting is implemented, explicitly model positive time and idle energy and benchmark separately. No transitions after D. Non-FIFO forecasts are permitted by the finite time-expanded model; do not apply a FIFO-specific algorithm unless that assumption is verified.

Choose and justify a duration discretization rule, e.g. ceil(τ/Δ), at least one step. Define precisely how extra rounding time and associated energy are treated (e.g. explicit modeled idle auxiliary consumption or a documented abstract time rounding model). Record model error separately; ceiling alone does not guarantee conservative real-world arrival under time-varying downstream conditions. Define a fixed D per index; do not claim the same index supports arbitrary relative deadlines. For a new deadline build a new index or explicitly implement a separate deadline-extension algorithm outside the primary benchmark. For given initial energy and fastest reachable site(s), the minimum grid deadline can be found by monotone search across separately computed deadline indexes on an identical forecast; count the full cost if evaluated. Do not imply the top-k minimum-energy labels also return the fastest routes at a fixed battery level.

### 3.2 Battery model and inverse transitions

Use integer energy quanta (Wh or a declared finer unit) and a consistent rounding rule for signed increments. Capacity C and reserve r are energy amounts, with 0≤r≤C. For each road transition, store a finite sequence of signed energy demands d_1,...,d_m (positive consumption, negative regeneration), independent of the incoming SOC. This sequence includes intermediate movement and relevant auxiliary energy and connectors. At each sample:

```
raw = b - d
if raw < r: infeasible
b_next = min(C, raw)
```

Never floor a negative battery to zero and call it feasible; never use only final net consumption. The allowed domain is [r,C]. For downstream requirement q in [r,C], the exact one-step inverse is:

```
if q == INF: return INF
p = max(r, q + d)
return p if p <= C else INF
```

Apply inverse steps in reverse order to obtain Φ_a(q). Derive this from the forward condition and prove that admissible starting batteries form an upper interval. Treat INF as an absorbing unreachable sentinel. Provide integer overflow guards and sentinel tests. For production, derive/cache an equivalent compact transform if possible, e.g. composition of max-with-floor and shifted input with an upper domain cutoff; prove equivalence to the direct reverse sequence and test clipping, regeneration, and infeasible suffixes. Do not replace the sequence with gross/net energy without a correct equivalence proof. A capacity or reserve change invalidates the index unless separately handled and proven.

This is an exact model only when travel time and energy increments do not depend on SOC or path history beyond the state. Realistic SOC-dependent recuperation/power limits require an expanded state or a different proven monotone inverse; explicitly exclude them from the main method. Record assumptions about battery parameters and vehicle class. SUMO forecasts are not safety certificates.

### 3.3 Destination thresholds

Define R_s(x;D) as the minimum initial battery required at state x to reach eligible station s before D. It is INF if impossible. With terminal value b_s(x)=r if the station is eligible at x, otherwise INF:

```
R_s(x) = min( b_s(x), min_{a=(x,y)} Φ_a(R_s(y)) )
```

The graph is a DAG in time, so process states in descending time. Define sorted finite site thresholds and their k-th order statistic R_(k), padded with INF if fewer than k sites are reachable. Critical SOC is R_(k)/C (when C>0). A query for initial battery b answers whether at least k distinct sites are individually reachable by checking b≥R_(k), and returns up to k feasible witness routes. Distinct site IDs, not chargers/plugs, terminal vertices or different routes to the same site, determine multiplicity. An index truncated at k cannot answer exact counts above k, arbitrary named-station queries, fastest-at-budget queries, or path-disjoint redundancy. Document this API restriction.

## 4. Algorithm to implement and prove

### 4.1 Baselines and compression

Implement the full all-destination backward DP first. At every state keep one minimum threshold for each station, plus enough information to reconstruct a valid route. This defines a reference for the exact same problem. Then implement the proposed compressed backward DP:

```
for x in descending_time:
    candidates = terminal options at x
    for a=(x,y) in outgoing[x]:
        for (site, q) in topk[y]:
            p = inverse(a,q)
            if finite(p): candidates.add(site,p,a,y)
    deduplicate by site using minimum required energy
    topk[x] = best k finite distinct sites from candidates
```

Use deterministic local tie handling and stable transition IDs. **Critical subtlety:** Φ can be non-strictly monotone (e.g. regenerative saturation or reserve floor). A site discarded at a child may tie at the parent; therefore the basic theorem guarantees the exact k smallest *threshold values* and valid distinct witnesses, not globally canonical site identities under arbitrary ties. Do not compare site IDs to full DP on ties unless canonical identity is proved. Define a tie policy that is deterministic for the compressed recurrence, and compare exact compressed full rebuild vs incremental results including retained site identities. For full-reference comparisons verify the threshold multiset and each reported site's exact full-reference threshold, not arbitrary tie IDs. Show that if the compressed recursion can select a tied site at a cost that exceeds its true minimum, it must not be among the retained k (prove the strict-improvement contradiction). If this stronger witness property fails in any counterexample, narrow the API or repair the compression rather than concealing it.

Prove by reverse-time induction and monotonicity: if an omitted site contributes a finite candidate, at least k distinct retained sites through the same transition have requirements no greater, so no omitted candidate can improve the k-th threshold. Address deduplication across arcs, terminal options, INF and ties. Distinct-site deduplication must occur before truncation. Validate with exhaustive tests before accepting the theorem.

Provide exact space/time analysis in terms of N time states, M time arcs, S unique sites, k, maximum out-degree, cost of Φ, and terminal options. For example compressed label storage O(Nk) vs dense full O(NS), excluding graph, indexing and witness overhead; with O(1) inverse and a straightforward sort per state, candidate work is O(sum_x (k deg(x)+terminal_count(x)) log(1+k deg(x)+terminal_count(x))). Claim only complexities justified by the actual data structures. Report total memory including predecessor adjacency, transforms, temporary candidates and index overhead; do not equate asymptotic label storage to measured RSS savings.

### 4.2 Exact incremental repair

Implement batched updates to a fixed set of states and fixed deadline. Support travel-duration increases/decreases (successor-state rewiring), energy-transform changes, arc insertion/deletion including closure/reopening, and eligible terminal additions/removals. Update metadata and reverse adjacency atomically. A changed transition dirties its source, even if it was not previously selected; a terminal change dirties its state. Use stable old/new identities and ensure deleted edges' sources are not lost. Initial dirty set includes all modified sources and terminals. Reject a change that creates a non-forward edge or invalid state. Retain all outgoing arcs and their successor top-k lists; no dependence solely on the previous winning path. Recompute each dirty state's complete compressed recurrence. Process dirty states in descending time using a deduplicated max-time queue or bucket structure. When the retained signature `(site_id, exact_threshold)` changes, enqueue all current predecessors. Propagate equal-valued changes in site membership: comparing only the k-th threshold is unsafe. Also update local witness pointers even if the signature is unchanged. Witnesses must be stable references to the current child state and site (not stale copied route lists); reconstruct paths lazily and validate through current arcs. If a different witness policy requires propagation, include all necessary dependency fields and prove it. For the fixed DAG, a predecessor at an earlier time is processed only after all dirty successors, so it need not be repeatedly recomputed if the scheduler is correct. Handle batch additions/deletions, no-op updates, simultaneous rewires and stations, full-network changes and empty indexes. Reject invalid batches without partially changing the index; a verified full rebuild is an acceptable documented fallback for unsupported structural changes.

```
apply_validated_batch_and_update_reverse_adjacency()
queue = changed_sources_and_terminals
while queue:
    x = pop_latest_time()
    old = signature(topk[x])
    topk[x] = recompute_from_all_current_successors(x)
    if signature(topk[x]) != old:
        enqueue_current_predecessors(x)
```

Prove equivalence to a full compressed rebuild by reverse topological induction, including changes in arcs that were not winning, propagation stopping, ties and witness validity. Define affected state set A as actual recomputations (not merely changed outputs). Derive update work from changed arcs, dirty-state outgoing degrees, changed signatures, traversed predecessor entries, and queue operations; worst case may approach or exceed a full rebuild. Count patch construction/diff generation separately and include end-to-end timings; avoid a claim of sublinear time in all cases.

### 4.3 Software design and interfaces

Use a small typed, documented module such as `src/dart_ev/incremental/` with separate graph, energy, full_reference, compressed, repair, query, fixtures and benchmark components. Prefer compact arrays/CSR or equivalent indexed representation for large instances; first make the simplest correct implementation, then profile and optimize. Avoid duplicating graphs per method unless required; benchmark common representations fairly. Use versioned schemas, input checks, stable IDs, deterministic ordering, transactional updates, explicit status codes and reproducible seeds. Return `unreachable` vs `invalid_input` vs `resource_limit` distinctly; never label interrupted computations exact.

Provide CLI commands (names may be adapted if documented): `dart-ev validate`, `dart-ev build-index`, `dart-ev query`, `dart-ev apply-updates`, `dart-ev benchmark`, `dart-ev simulate`, `dart-ev report`, `dart-ev reproduce`. Provide a tiny self-contained demo runnable without SUMO or network downloads; provide machine-readable inputs and outputs. Serialize index metadata, horizon, grid, C/r, k, graph hash, model hash, station inventory hash and forecast issue timestamp; reject mismatched loads. Document Python version and SUMO compatibility. Add Linux and Windows command examples. Use a pinned dependency/environment definition and platform-aware tooling.

## 5. Verification before any performance claims

Implement two independent references, not copies of the compressed recurrence: (i) the full per-site backward DP using the direct signed-step inverse; (ii) an explicit forward search of the tiny time × location × integer-battery state graph, with direct step-by-step energy simulation, trying all initial battery quanta, or exhaustive time-respecting path enumeration with forward battery feasibility. The forward oracle must not import the production inverse, label pruning, repair scheduler or shared scoring implementation. Both references solve the same discretized semantics. Keep the old Stage 3 RCSP only as a labeled static sanity check, never as the sole exact baseline for the new problem.

Required tests:

- Empty graph, no stations, one station, k=1, k>S, shared station identifiers, multiple terminal times, duplicate paths to one site, station at origin, deadline equality, unreachable nodes, reserve equality, zero capacity rejection or explicitly defined behavior, exact capacity, one quantum over budget, invalid values, no-op updates and unsupported configurations.
- Positive consumption, negative regeneration, upper clipping, temporary reserve violation followed by recovery, gross/net ambiguity, battery threshold exactly r/C, infeasible suffix, inverse monotonicity and compact-transform equivalence. Include a crafted path where a net-consumption check would falsely declare it safe.
- Time-dependent successor changes, non-FIFO examples, parallel arcs, cyclic physical networks expanded into an acyclic time graph, terminal availability changes, changed arcs not previously optimal, deleted winners, ties created by the reserve floor, identity changes with unchanged threshold, equal-cost witness changes, simultaneous edits in different layers and repeated alternating closures/reopenings.
- For every state on small instances, compare full and compressed threshold vectors, reported station costs and valid reconstructed routes. Compare incremental repair and full compressed rebuild after **every** update batch, not just the final batch. Validate forward feasibility at the reported threshold and (when above reserve) failure to reach the reported site with one quantum less using the independent oracle.
- Exhaustively enumerate small transitions/graphs within documented bounds; run at least 1,000 seeded randomized tiny instances and at least 1,000 random valid update batches across multiple topologies, k values, capacities and deadlines. Include shrinkable counterexamples and permanent regression fixtures. Budget resources sensibly; if a larger target is infeasible, document exact achieved counts and reason, do not silently skip. A single unexplained correctness mismatch blocks all exactness and speedup claims.
- Check update atomicity on malformed batches, serialized reload equivalence, stale witness rejection, reproducibility across hash seeds, and overflow/INF handling. Test the public CLI and no-network demo from a fresh environment. Keep tests needed by retained legacy functions and their bug fixes.

Publish `docs/theory.md` with problem assumptions, theorem statements, proofs, counterexamples to unsafe shortcuts, complexity, and exactness boundaries. Save all test counts and seed manifests in `results/final/verification/`. Prove correctness separately from passing tests. Add CI running the self-contained unit/property tests on Linux; include Windows smoke tests when available. Never falsify or modify tests solely to get a passing result.

## 6. Traffic and energy data — Casablanca application

### 6.1 Data audit and legal geometry

Start with the existing Casablanca-SUMO network, source manifests, demand patterns, charging inventory, vehicle profiles and provenance. Recover needed inputs through documented download/verification scripts if local paths are absent. Audit licenses, dataset versions, coordinates, legal directed edge connections, terminal snapping and site deduplication. Preserve original data and derive a versioned routing graph with stable IDs. For the primary application, use actual compatible charging-site proxies supported by the inventory; document uncertainty and exclude invalid/unverified placements by a prespecified rule. Do not describe a street endpoint as verified operational charger service. If the inventory remains very small, evaluate every valid site and separately create clearly labeled synthetic destination sets for scalability. Never present synthetic sites as real locations.

Use an audited EV model (the existing representative 26.8 kWh pack and 5% reserve are reasonable defaults, not universal parameters). Reuse vetted Stage 7 battery parsing, unit tests and trace reconciliation where practical. Explicitly audit dependencies and licenses before migration. Record actual SUMO version and executable hash; the old campaign used 1.28.0. Prefer pinned versions, but distinguish platform-specific hashes from reproducibility requirements; do not require a Windows binary on Linux.

### 6.2 Causally available time-dependent forecasts

Build a deterministic future cost field at each issue time from historical link/turn profiles trained on disjoint demand draws and optional current observations completed before the issue cutoff. An existing historical time-dependent estimator or a fixed simple fusion rule is sufficient; this paper is not about winning forecast accuracy. Forecasts must cover the entire modeled time horizon and include support/fallback flags. Current information is not a synonym for future measured outcomes. Never use the same evaluated future route trajectory to create the online prediction. Save issue time, cutoff, source identifiers, fitted parameters, generated transition costs and hashes before evaluating corresponding probes. Distinguish absolute forecast time from grid indices. If using future realized traffic as a controlled offline scenario, label it `offline_oracle_cost_field` and never use it as evidence of online predictive performance.

Generate a defensible link/turn energy sequence using a documented physical model based on forecast travel time and speed/acceleration/grade/auxiliary assumptions; use measured training traces to calibrate if supported. Route-level peak-energy regressions from Stage 7 cannot simply be treated as additive per-edge values. Establish units and energy accounting for junctions, stopping, regeneration, and any padding. A simpler nonnegative model may be a transparent secondary baseline; it cannot validate signed regenerative physics. If link-grade or within-edge acceleration is unavailable, explicitly identify approximations and avoid inventing measurements. Demonstrate that the forward and inverse models use identical quantized transition sequences.

### 6.3 Physical validation

Verify model arithmetic on toy routes with acceleration, braking, a stationary period, regeneration near capacity, and a reserve-crossing case. For the Casablanca demonstration, use matched SUMO replays from identical background states with explicit demand/behavior seeds, no charging or hidden rerouting during access, exact vehicle identity, physical route validation and separate terminal timestamps. Reconcile the final battery tick against tripinfo, account for actual origin/destination positions and internal connectors, and detect teleport, failed insertion, censoring, invalid records and missing samples. Validate selected predicted routes with actual signed energy traces across different traffic conditions, origins and SOCs, including near-threshold cases. Use a disjoint validation cohort from the traffic/energy fitting cohort. Include a prespecified subset of borderline feasible and infeasible routes; if infeasible routes are simulated at higher reference SOC, demonstrate trajectory-invariance assumptions or simulate directly at target SOC where meaningful. Do not relabel unobserved counterfactuals as safe.

Report predicted versus experienced arrival times, minimum battery/reserve margins, critical SOC where identifiable, false-feasible and false-infeasible outcomes, coverage and uncertainty. Reserve failure under SUMO is distinct from a physical stranding accident. Unknown/censored outcomes need explicit denominators and bounds. Do not infer operational safety from a small synthetic sample. Traffic inputs are exogenous to the algorithm, and the simulator's post-insertion effects may differ from forecasts.

The algorithmic correctness benchmark is separate from physical prediction accuracy. If the physical model is poorly calibrated, keep the algorithm result but label the application accordingly. If SUMO or data access is blocked, complete synthetic correctness/performance experiments, provide actionable setup steps and report application validation as incomplete; do not fabricate results.

## 7. Experimental protocol and fair benchmarks

Create `configs/experiment.yaml` and `docs/protocol.md` before opening held-out performance/application results. Record environment, seeds, graph sizes, station sets, k values, time grid, horizon, update generator, warmup/repetition rules, measurement metrics, resource ceilings, and exclusions. Commit/checksum the protocol and inputs before the final benchmark campaign. Exploratory tuning may use a separate development panel; never retroactively relabel it confirmatory. Choose workload sizes according to an initial memory/runtime preflight, not according to observed speedup. Preserve all planned cases and execution statuses.

### 7.1 Required algorithms

| ID | Algorithm | Purpose |
|---|---|---|
| REF-FWD | Independent forward battery-state search on tiny graphs | Exact reference without production inverse |
| FULL-S | All-station backward DP, with one best label per reachable station, using efficient sparse or dense storage as justified | Strong full reference for the same deadline/network |
| FULL-K | Full compressed top-k backward rebuild | Isolates compression; primary full-recompute comparison |
| REPAIR-S | Incremental all-station DP using the same update semantics | Isolates the compression benefit during repair |
| DART-EV | Incremental compressed top-k DP | Proposed complete algorithm |

If a closest published algorithm is applicable, implement or integrate an additional faithful baseline, or explain the exact mathematical mismatch, license or implementation blocker. Where useful include a well-engineered query-specific solver for low-query workloads (not just a naive per-origin × per-SOC × per-site repetition). Do not handicap baselines by using avoidable Python overhead, graph rebuilding, inconsistent optimizations, stale cache behavior or different hardware. For full rebuilds, reuse the updated graph and transforms; for repair, include graph patch and dirty-queue work. A per-site DP may compute more outputs than the truncated method: explicitly discuss output differences and compare only the common query task. REPAIR-S and FULL-S may use sparse labels; do not force wasteful dense arrays to inflate savings. Share common transition representation, implementation language, equivalent correctness and optimization effort. Include memory costs of all supporting structures.

### 7.2 Workload design

Use seeded synthetic grid/road-like and irregular directed topologies plus Casablanca subgraphs and the largest feasible network configuration. Vary states, arcs, time bins, k (e.g. 1, 2, 4, 8), site counts (e.g. 3, 10, 25, 50, 100 synthetic sites when meaningful), horizon and resolution (e.g. 10/30/60 s and 15/30 min). Never treat a huge time-expanded graph as automatically affordable: estimate N and M, preflight peak memory, use implicit or compact adjacency if justified, and avoid unnecessary copies. Freeze a balanced, tractable one-factor-at-a-time or blocked design rather than a gigantic full factorial. Cover small and large affected regions, and mixed traffic changes. Include exact no-op, localized updates, corridor disruptions, reopening, widespread/random perturbations and near-global changes (e.g. 0.1%, 1%, 5%, 20%, 100% of time arcs where feasible). Report both modified physical links and modified time arcs; updates to one physical link may affect many time states. Include station availability updates and duration changes, not just energy changes. Use identical ordered patches across methods, measuring repeated updates of both signs and not just one favorable snapshot. A fixed horizon is the primary benchmark; changing D requires an explicitly labeled rebuild unless new semantics are proven.

For traffic application, define a recurring and disruption/recovery sequence based on auditable scenario rules and simulator outputs. Use multiple update times, a range of origins, and reproducible disjoint draws. Do not choose corridors by favorable speedups or safety outcomes. Show query maps/thresholds for k=1 and k=2 (or more if meaningful). If few stations or near-zero binding energy constraints make the real case uninformative, report it; synthetic scaling experiments remain separate.

### 7.3 Timing, resource use and inference

Primary performance endpoint: matched end-to-end update latency of DART-EV vs FULL-K on prespecified localized update workloads. Report preprocessing/build, patch generation, update, query and amortized build+updates+queries separately, as well as total memory, label counts, recomputed states, changed signatures, predecessor touches and maximum queue size. Measure median and p90/p95 where sample size supports them. Use `perf_counter_ns` or equivalent; record process peak RSS with a consistent platform-aware method, and report any measurement limitations. Distinguish peak working memory from serialized bytes and label counts. Record CPU/threads, RAM, OS, dependency versions, warmups, repetitions, run ordering and process isolation; avoid background load and uncontrolled parallelism. Compare paired workloads, not unrelated means. Calculate speedup as a documented ratio and report latency distributions, including slowdowns. Treat independent instances/update sequences as the unit of uncertainty; repeated timings of the same workload are not independent scenarios. Provide paired bootstrap or other appropriate intervals if enough independent workloads exist; retain raw timing data. Report timeout/OOM outcomes, including which algorithm failed; do not report success-only averages without coverage. Never extrapolate beyond measured scale.

Use a reasonable budget informed by the machine. Before running the main panel, estimate peak memory, free disk, simulation wall time and file outputs. Prefer streamed/compact logs, gzip raw traces when lossless, atomic manifests and resumable jobs. Set documented per-run timeout and memory safeguards, and use bounded retries only for technical failures. If feasibility requires a reduced panel, freeze that revision before its outcomes; explain the change. No arbitrary speedup target is required for correctness. A performance claim needs a meaningful measured gain with honest coverage and no correctness regressions. Report worst-case limitations and crossover workloads. Keep fixed inputs and hashes for every run; a clean clone must regenerate compact tables without rerunning long simulations.

## 8. Clean the repository — remove obsolete files from the active project

This is an explicit cleanup deliverable. The goal is a coherent standalone project focused on the new method, not a repository filled with abandoned research stages. Remove obsolete files from the active implementation branch once they are proven unused and recoverable from the archival revision or verified local backup. **Deleting from the active branch is not permission to permanently destroy unique evidence.**

The inspected tree contains 619 tracked result files, 118 reports, 42 paper assets, 52 scripts, 127 source files, 26 test files, 13 configs and eight historical prompts. Actual local state may differ. In particular, the raw Stage 5.1/7/8 archives may exist only outside Git. Audit before cleanup. Do not blanket-delete these directories:

| Existing area | Required treatment |
|---|---|
| `src/dart_ev/stage4/`, `stage5/`, `stage5_1/`, `stage7/`, `stage8/`, `pilot/`, `accessibility/` | Retain/migrate verified reusable functions and their dependency closure (not entire legacy campaigns by default); archive remaining experimental modules. Keep frozen RCSP only if used as secondary baseline. |
| `src/dart_ev/data/`, `network/`, `traffic/`, `energy/`, `routing/`, `util/` | Review imports, correctness fixes, licenses, fixtures and actual use; retain only needed components. |
| `configs/stage*.yaml`, old execution scripts, legacy prompt files | Archive/remove from active branch after new config and entrypoints replace them. Retain any indispensable data configuration or reproducibility instruction in the correct new location. |
| `reports/stage*/`, `results/stage*/` and other old evidence | Preserve in archival Git ref / verified external backup, remove from active tree unless needed for a retained input or exact citation. Maintain a recovery index. Do not remove local raw archives until verified elsewhere. |
| `paper/stage5_1/`, old draft/figures | Preserve archival versions; replace active manuscript with the new paper. Keep relevant verified references and provenance. |
| `datasets/` | Do not delete original network, raw data, manifests, license/attribution, charging inventory or vehicle specs indiscriminately. Retain necessary inputs and provenance; archive only clearly redundant or unused data with verified recovery. |
| `tests/` | Migrate or retain tests covering retained code and historical scientific fixes; retire only tests exclusively associated with removed functionality. Do not remove failing tests to conceal defects. |
| Caches, build products, temp logs, generated plots, virtual environments | Remove reproducible clutter only after checking that it contains no unique evidence or user files. Never delete a running environment or unrelated directory. Update `.gitignore`. |

Suggested final tree (adapt names if necessary, but keep a single clear workflow):

```
DART-EV/
  README.md
  pyproject.toml
  .gitignore
  CITATION.cff                    # factual metadata; no invented authors
  configs/experiment.yaml
  datasets/                      # required inputs, provenance and manifests
  docs/                          # theory, literature, protocol, model, audit, archive and reproduction
  src/dart_ev/                   # focused implementation and reusable data/traffic/energy code
  tests/                         # current unit/property/integration/CLI tests
  scripts/                       # necessary experiment, verification and packaging entrypoints
  results/final/                 # compact machine-readable evidence, tables and figures
  paper/                         # new editable short-paper manuscript, references and generated assets
  .github/workflows/              # CI
```

Do not select a software license without authorization if existing rights are unclear; document the missing license and recommend choices. Preserve dataset attributions and original code notices. Use an import/dependency audit, `git grep`, full tests, fresh editable install, CLI help, demo, build/reproduce smoke tests and check for dangling references before deleting tracked files. Use explicit path lists / `git rm` on audited paths, not `git clean -xfd`, broad `rm -rf`, repository history rewriting, or deletion of parent directories outside the project. After cleanup, document before/after file counts and sizes, exact retained/migrated/deleted paths and proof of archival recovery. Do not push destructive changes to main or any remote without authorization. The final implementation must be usable without accessing obsolete experimental directories.

## 9. Deliver publication-ready evidence

Create a final research report and a draft conference paper under `paper/` in Markdown and/or LaTeX with references, equations, pseudocode, proof sketches, figures and tables generated from actual results. A compiled PDF is desirable if a LaTeX toolchain is present; do not invent a template or fabricate author affiliations. The official short-paper format must be rechecked. Include only claims supported by the final evidence. Suggested structure:

1. Problem and closest literature; distinguish from dynamic traffic assignment equilibrium.
2. Formal time-expanded battery feasibility model.
3. Backward top-k labels, incremental repair, theoretical properties and limitations.
4. Exact reference and fair computational benchmark methodology.
5. Correctness, memory and update latency results, including failure/crossover cases.
6. Casablanca application and separate simulator validation; limitations and conclusion.

Generate at least these evidence-driven figures/tables (combine them if space is limited): algorithm schematic, exactness/test summary, update speedup/latency vs changed workload with uncertainty and raw counts, memory/scalability vs k and S, recomputed vs changed state counts, and charging-access map/critical-SOC changes with forecast-versus-realized validation if available. Export publication-quality vector figures plus PNG previews and source data; visually inspect generated plots. Never hand-type favorable numbers into manuscript tables; generate them from final machine-readable results. Include configuration, seeds, hashes, hardware, planned/executed counts and missing-run explanations. Keep benchmark code and raw compact timings publicly reproducible; archive large raw traces locally with manifest, and recommend deposition through a research repository subject to authorization and licensing.

Deliver at minimum:

- Working source, CLI, tests, CI, example, pinned environment and input schema.
- `docs/theory.md`, `docs/literature_and_novelty.md`, `docs/model_contract.md`, `docs/protocol.md`, `docs/reproducibility.md`, `docs/repository_inventory.md`, `docs/legacy_archive.md`, `docs/claim_evidence_matrix.md`.
- Final immutable protocol/config, input/output manifests and audit receipts; `results/final/` with verification, raw compact timings, benchmark summaries, application outcomes, figures and tables.
- `paper/MANUSCRIPT.md` (or equivalent `.tex` source with readable draft), verified bibliography, generated publication figures/tables, and abstract. Include a provisional formatting note if official template is unavailable.
- `README.md` rewritten around the method, scope, exact assumptions, installation, one-command demo/test/reproduction, data acquisition and current verdict; no obsolete stage handoffs in the main instructions.
- `FINAL_REPORT.md` with exact commit, actual work completed, changes, deleted/migrated files, backup verification, tests/run counts, benchmark results, unsupported claims, novelty limitations, remaining blockers, and exact reproduction commands.

## 10. Completion gates — do not stop at a plan or prototype

Track the following as an actionable checklist in `docs/implementation_status.md`. Work autonomously through the checklist in the current execution environment; make small auditable commits on the dedicated branch. Do not ask for routine approvals, pause after intermediate deliverables, or replace execution with suggestions. Use safe defaults and document decisions. If genuine blockers require credentials, user permission, inaccessible datasets, unavailable simulator, resource limits or unavailable external sources, record them precisely, complete every independent task still possible, and mark the affected gate blocked rather than claiming success. Do not bypass tool permissions or destructive-action safeguards. Do not fabricate citations, execution results, tests, data, timing, proofs or acceptance probability.

- [ ] G0: Worktree, archive ref and unique local evidence protected; inventory verified.
- [ ] G1: Literature comparison, closest-method overlap and exact scope documented.
- [ ] G2: Formal battery inverse, compression and repair theorems written with assumptions and tie semantics; no unresolved counterexample.
- [ ] G3: Full reference, independent forward oracle, full compressed and incremental solvers implemented and tested; no unexplained mismatch; witnesses validated.
- [ ] G4: Robust API/CLI, input validation, serialized index, demos and CI available.
- [ ] G5: Frozen benchmark design, fair baselines, full recorded performance panel and reproducibility metrics.
- [ ] G6: Causal Casablanca traffic/energy cost field, simulator validation and separate scope/limitations; missing evidence explicitly marked.
- [ ] G7: Cleanup completed on active branch, archive recoverability verified, old imports and stale commands removed, fresh install and all retained tests passing (or explicitly report blockers).
- [ ] G8: Independent compact-result audit, clean-checkout reproduction, generated tables/figures and claim-evidence matrix.
- [ ] G9: Conference manuscript, bibliography, README and final report with actual numerical evidence and scientific verdict.

Define a final verdict from the evidence, not from the desired narrative:

- `SUPPORTED_METHOD`: correctness established under stated model, contribution distinguishable from closest prior work, and measured useful performance or other clearly demonstrated computational contribution; state application limitations.
- `CORRECT_BUT_LIMITED_BENEFIT`: algorithm correct but no convincing practical gain or clear crossover; publish only a supported limited claim.
- `NOVELTY_NOT_ESTABLISHED`: equivalent prior method or insufficient verification of distinct contribution; avoid first-ever claims, report implementation faithfully.
- `INCOMPLETE_VALIDATION`: important correctness, data, simulator or reproduction gate remains blocked. No exactness claim if G2/G3 fails.

**The task ends only when all feasible deliverables and checks are completed, and any impossible gates are explicitly documented with reproducible evidence of the blocker.** A negative scientific result is a valid outcome; unfinished work disguised as a success is not. Do not start an unrelated new research stage. Do not submit the paper or push to the remote without separate researcher authorization.
