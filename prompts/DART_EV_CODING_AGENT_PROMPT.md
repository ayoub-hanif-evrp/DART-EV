# Coding-agent mission: DART-EV correctness, experimental strength, and reproducibility

## 1. Your role and assignment

You are the senior research software engineer and experimental-methodology lead for **DART-EV: Exact Dynamic Indexing for Minimum-Charge Accessibility in Electric Vehicle Networks**.

Repository: <https://github.com/ayoub-hanif-evrp/DART-EV/tree/research/dart-ev-flagship>

Target branch: `research/dart-ev-flagship`

Manuscript under review: `DART_EV_Manuscript_Revised(1).docx` (ask the researcher to make it available if it is not in this checkout).

**Your mission is to make the research software, correctness evidence, experimental evaluation, and reproducibility package strong enough to support a serious peer-reviewed algorithmic/transportation research submission.** Improve the actual evidence, not its appearance. Do not optimize for obtaining a desired speedup or acceptance outcome.

A separate writing agent is responsible for revising the manuscript. **Do not rewrite the article, abstract, introduction, related work, or proofs as prose.** Instead, deliver traceable results, technical notes, limitations, figure-ready data, and a precise list of claim changes for that agent. You may update technical repository documentation, tests, benchmark scripts, manifests, and reproducibility instructions.

This prompt is based on a manuscript review, not a verified inspection of the repository tree. Discover the actual code structure before modifying anything; names of proposed outputs below are suggestions, not claims about existing files.

## 2. Non-negotiable research integrity and scope

- Do not fabricate, estimate, backfill, cherry-pick, or silently discard experimental data. Show unfavorable, null, failed, and timed-out results.
- Preserve original frozen schedules, results, data, and revision history. Never overwrite historical timing files or relabel old data as fresh experiments.
- Do not tune workloads, site placements, graph edits, test cases, or stopping rules after seeing comparative runtime results. Freeze and hash a protocol before the primary runs.
- Do not weaken the scientific query, remove difficult cases, relax the reserve constraint, or change graph semantics merely to get faster results.
- Never compare methods that answer different queries, operate on different graph revisions, or benefit from unequal cache opportunities as if they were directly comparable.
- Do not claim field safety, real-time guarantees, continuous-time optimality, actual station availability, universal superiority, or novelty over published algorithms unless the evidence supports the precise claim.
- Do not silently substitute a newer or different archive for the original simulation inputs. Report missing data, licensing restrictions, unavailable full text, or source-tree discrepancies explicitly.
- Work from the specified branch. Keep the user's existing work intact; do not reset, force-push, delete branches, or publish private/proprietary datasets. Make coherent, reviewable commits on an appropriate research work branch according to repository conventions. Ask before destructive edits or any action requiring permissions.
- If a critical data dependency, baseline, or contract is ambiguous, inspect existing documentation and tests first. Ask the researcher for the missing decision or access when necessary. Mark blocked items honestly; keep working on independent tasks.
- Do not introduce intermediate charging, adaptive rerouting, waiting, continuous-time refinement, or stochastic control into the primary model. If you explore such variants, isolate and label them clearly.

## 3. Why this work matters: review findings to address

The manuscript's core theory is promising. The review identified the following key remaining risks.

| Priority | Problem | Required response |
|---|---|---|
| P0 | Exactness is conditional on complete graph edits, correct compiled maps, and cache-key sufficiency. Current evidence is selected rather than exhaustive. | Build independent correctness oracles, adversarial tests, edit-discovery differential checks and reproducible test evidence. |
| P0 | Exact timed source tree, modified checkout, dataset correspondence, and experiment provenance are not yet established. | Resolve provenance, freeze inputs and code, provide transparent executable reproduction. |
| P1 | Primary study has only three sites, k=2, a 300-second deadline, and eight matched blocks; rank 2 is finite at only 6.25% of later positions. | Establish scalability, higher-rank accessibility, realistic variation, and full-resource performance. |
| P1 | Three-site historical compression experiment reports zero median label reduction at k=2. Current speedups largely measure repair and cache reuse, not compression. | Add a full per-site DP baseline, separate compression/repair/cache effects, measure label counts and actual memory/time on growing inventories and k. |
| P1 | Reuse effect is measured with engineered mixed traces and 74 exact post-cold hits; local traces have zero hits. | Study a controlled range of recurrence rates and cache capacities with measured hit rates and identical opportunity across cached implementations. |
| P1 | Novelty risk from prior dynamic road-network top-k indexes and EV starting-charge methods. | Supply technical evidence and a problem-contract comparison; distinguish the genuinely different algorithmic conditions, without claiming novelty from absence of access. |
| P2 | Weak transport applicability due to sparse second-site accessibility, short horizon and simulated rather than field-validated costs. | Run separate, labeled sensitivity analyses and quantify coverage, horizon, inventory and model limitations. |

## 4. Audit first: establish the exact existing implementation and evidence

Before editing code, inspect the checkout, repository instructions, README, dependency manifests, tests, experiment scripts, results, and supplements.

Record:

1. Git branch, HEAD SHA, working-tree status, untracked files, relevant submodules and dependency/environment versions. Do not overwrite pre-existing changes. Record how you obtained the checkout.
2. Actual entry points and modules for graph construction, movement/connector eligibility, sample generation and energy quantization, inverse compilation, per-site/top-k recurrence, eager rebuild, repair, demand and selective demand, scenario keys, source LRU, workload generation, independent validation, plots and result export.
3. All existing correctness tests and benchmark methods, including what they share and what they do independently.
4. Historical experiment artifacts with checksums, their code revision/configuration, and whether they can be reproduced from the present tree.
5. Availability and correctness of the supplement-related artifacts (the manuscript references Supplements A–D).
6. Dataset files and licenses, inputs transformed from them, network/connector definitions, site coordinates/IDs and placement rules, traffic model and forecast issue dates, units/time zone, random seeds and vehicle parameters.

The manuscript identifies writing-snapshot commit `996ed1d9c5260f0dfdb06d11bb45b73f21bea732` and a timing run from a modified checkout at base commit `947af3811734c51cfcfc0e61d1a9e9d565cdd29e`. Check whether these exist and what changes distinguish them. A base SHA is not sufficient provenance for a dirty working tree. Locate the exact timed source or patch if it is available. If not, explicitly say the old result cannot yet be tied byte-for-byte to executable code; create a new clean, identified study rather than implying that it reproduces unavailable historical evidence.

The Casablanca-SUMO v2.2 citation is DOI `10.5281/zenodo.21794792` (<https://zenodo.org/records/21794792>). Verify the precise relationship between the public deposit and your actual input files, including the transformed archive, exact hashes, versions and redistribution rights. The deposit's existence does not establish that the current experiments used those exact bytes. Use official sources and respect their licenses.

**First milestone:** an audit report and an executable baseline/smoke-test command using real paths in this repository; include blockers and the plan for remaining work. Run the existing tests before substantial changes and record any original failures.

## 5. Scientific contract that all implementations must preserve

Use the manuscript's discrete problem contract unless an explicit, separately labeled experiment changes it:

- Finite time-expanded directed acyclic graph; all transitions strictly advance time. A state includes every future-relevant variable such as location/time and boundary speed if necessary.
- Fixed deadline, deterministic ordered signed energy demands, integer charge ticks, capacity C and reserve r.
- For demand d, reject the transition if b-d < r; otherwise update to min(C,b-d). Positive d consumes energy; negative d recuperates. Respect every individual sample and clipping, not merely net consumption.
- Immediate eligible states can terminate a path; they may also have outgoing arcs. A physical charging site can have several connectors/states but counts once by its stable site ID.
- No intermediate charging or explicit waiting in the primary problem.
- The per-site value L_s(x) is the minimum initial charge for reaching that site before the deadline, else infinity. The kth value is the kth-smallest threshold among distinct physical sites, padded with infinity. Each destination may use a different path; this is not a multi-stop tour.
- For any admissible integer starting charge b, rank j is feasible iff at least j distinct sites are feasible at b.
- Retained-site values must be exact for the retained IDs, and ranked values must be exact even when non-strict monotone maps create ties. Do **not** require globally lexicographically smallest tied site IDs unless the algorithm is extended and separately proven. An output vector is not a path, and a cache hit need not provide a live witness.
- Repairs must process complete atomic, current graph edits and maintain current predecessor/terminal relations. The cache must distinguish last requested from last materialized absolute forecast.
- Keep a single internal charge unit, with conversion only at documented output boundaries. The manuscript reports 10 ticks per Wh, capacity 268,000 ticks (26,800 Wh), reserve 13,400 ticks (1,340 Wh). Confirm production configuration rather than hard-coding these outside the historical study.

## 6. P0 — Independent correctness suite and repair/cache audit

### 6.1 Raw-sample and inverse-map tests

Build a deliberately simple step-by-step evaluator that does not use the optimized inverse compiler. For small capacities and reserves, enumerate all admissible start charges and downstream requirements, compute the actual smallest feasible start, and compare it exactly with the compiled inverse.

Cover empty sequences, reserve equal to capacity, zero demands, positive and negative extremes, impossible moves, reserve at an intermediate sample, clipping after recuperation, ordering effects, ties/plateaus, upper infeasible domains, and infinity. Include randomized reproducible sequences and exhaustive enumeration on small integer domains. Ensure the compiled inverse agrees at all admissible boundaries and is nondecreasing with infinity above every finite value. Check the manuscript's +5/-5 versus -5/+5 example with C=10 and r=2.

Test numerical quantization, negative energy, capacity/reserve boundaries and conversion separately. Do not compare floating-point thresholds with arbitrary tolerances when the model specifies exact integer answers. Distinguish discrete correctness from model/quantization accuracy.

### 6.2 Independent graph and threshold oracles

Implement or improve **two complementary correctness references**:

1. **Full per-site backward DP**: retains every reachable physical site and its exact minimum; no top-k pruning. It is a mathematical oracle and also a computational baseline. Use the same graph and compiled map as the optimized algorithm for the fair benchmark, while recognizing that this shares possible map/discovery defects.
2. **Independent raw-sample forward feasibility oracle**: fresh graph expansion (without incremental graph discovery), raw ordered samples, forward maximum feasible charge per state, distinct eligible sites and continuing through eligible states. Do not import the backward recurrence or optimized inverse. For tiny graphs, additionally enumerate all increasing-time paths and admissible charges as a cross-check against the forward dominance assumption.

At a finite rank j with reported threshold q, certify at least j distinct sites reachable at q and fewer than j reachable at q-1 when q-1 is admissible. For q=r, minimality is automatic within the admissible domain. For a missing rank, certify fewer than j reachable even at C. Check full vectors and retained per-site minima (the latter explicitly by ID). Never treat infinity as zero.

Use deterministic adversarial fixtures and property-based/generated DAG tests with locked seeds. Include:

- No reachable sites, exactly one, fewer than k, k equal to or exceeding the inventory; zero/inapplicable k rejected or explicitly documented.
- Duplicate physical-site IDs through multiple paths, connectors and immediate states.
- An eligible state with outgoing arcs, disconnected states, multiple sinks.
- Equal thresholds for distinct sites; ties caused by reserve/clipping; child truncation that changes tied IDs without changing ordered numbers.
- Candidate value for a retained ID that could otherwise be overestimated; verify the retained site's true minimum.
- Paths with energy recuperation, clipping, intermediate reserve failure, and deadlines.
- Physical-road cycles represented by increasing-time states, and attempts to insert invalid non-increasing-time arcs.
- Origin/site changes, changed terminal membership, connector duplicates, and large k relative to actual reachable sites.

Validate any stored witness on a materialized graph: arc exists, time increases, site ID stays constant, raw samples are feasible starting from its threshold, and chain terminates at an eligible state. A witness-only change should be safe when signatures are unchanged. Do not try to extract a live witness on a threshold-only cache hit unless separately designed for that service.

Run checks automatically in the normal test suite. Report number of fixtures/cases, seeds, assertion counts, failures and exact coverage boundaries (tiny exhaustive, randomized, sampled large graph, full graph where possible). A passing digest comparison is useful but is not independent proof.

### 6.3 Differential repair and graph-discovery certification

Audit graph mutation and online registration code against the requirement of complete edits. Every relevant change must be reflected in current arcs, ordered sample tuples, costs, terminal flags and predecessor sets. Check old sources of deletions/replacements, new sources of insertions/replacements, new states, state retirement/isolated registered rows, affected dependencies and any changes to eligibility.

For isolated synthetic graphs and recorded real-model revisions, compare after each phase:

- Canonical current graph obtained by incremental discovery/mutation versus fresh expansion from the same absolute field.
- Canonical terminal/site membership and live reachable-state mapping, with justified handling of dormant/isolated registered states.
- Arc endpoints, semantic arc identifiers, sample sequences, inverse-map meaning and predecessor relationships.
- Repaired ranked results at origins and, where tractable, all current states versus fresh rebuild/full per-site DP.
- Retained site-specific minima and legal tie equivalence. Different tie IDs may be valid; do not require invalid global identity equality.
- Current witness validity where materialized.
- Invariants on heap order, dirty seeds, seen set, and at most one recomputation per scheduled row per complete batch.

Exercise insertion, deletion, arc replacement, terminal/site removal and addition, no-op revisions, simultaneous changes, reachability losses/gains, old/new road dependencies, revisiting a previously seen absolute field, broad condition changes, and local events near occupancy/time-bin boundaries. Include a same-rank signature-change example (child changes B@5 to A@5 when parent already offers A) where ID-sensitive propagation is essential.

For the frozen main traces, target graph-discovery equivalence at **every revision phase** in a separate validation job, not inside timed runs. If resources prevent it, document the exact subset and reason, increase coverage in stages, and do not describe it as complete validation. Fresh expansion still shares model inputs; distinguish a common model defect from incremental-only defects.

On a discrepancy, retain a minimal reproduction fixture, classify root cause (model, graph discovery, inverse, pruning, repair, cache, or harness), fix regression tests before rerunning main results. Never simply disable the failed assertion.

### 6.4 Cache correctness

Audit canonical serialization and key sufficiency. Define the complete answer-relevant static identity and absolute forecast field, including topology/turns/connectors, site inventory, origins/batch, vehicle/model/fit, reserve/capacity, cutoff/horizon/step, traffic mode, k, issue time, event, values and units as actually applicable. Confirm immutable identity or include versioned invalidation.

Test:

- Repeated identical canonical field -> identical vector and complete hit when all source entries present.
- A changed answer-relevant field never incorrectly reuses an old answer; same graph/no-op and unchanged answers are not evidence of cache equality.
- Partial batch hit and eviction under small cache; all-or-nothing policy behaves as documented and does no unauthorized partial reuse.
- Hit leaves materialized graph/m unchanged; next miss reconciles from last **materialized** absolute field, not last requested field.
- Sequences such as cold A, miss B, hit A, miss C, eviction/reappearance; direct jumps between fields with local and broad changes.
- Capacity expressed in source entries vs complete origin snapshots; empty or changed batches, ordering/duplicate origin policy, changed k/model/site set and units.
- Uncached and both cached backends return identical ranked vectors for every request; validate hit/miss counts and graph-update counters.
- Cache entry vectors are copied or immutable so callers cannot mutate cached answers. Scope out malicious hash collisions unless required; document assumed collision-free encountered keys.

Run forward certificates/graph verification on independently materialized absolute snapshots for cache-hit answers, without confusing cached state with requested state.

**P0 acceptance gate:** no unexplained correctness mismatch in completed checks; all fixed defects have regression tests; unresolved or untested coverage is labeled. No headline speedup runs until this gate and provenance checks pass, or the researcher explicitly accepts a documented blocker for exploratory (non-primary) results.

## 7. P1 — Benchmark implementations and fair ablation

Keep and verify the existing six matching-query implementations reported in the manuscript:

1. Repair: eager maintained top-k rows, propagate changed site/charge signatures.
2. Rebuild: eager top-k, full row reconstruction after nonempty graph edits; no unnecessary rebuild on true no-op if that is current behavior.
3. Demand: lazy top-k, discard memo on effective edits.
4. Selective demand: dependency-aware lazy invalidation, documented conservative clears.
5. Cached demand: same demand backend plus source LRU.
6. Cached repair: same repair backend plus identical source LRU.

Add a **full per-site DP rebuild baseline** without top-k truncation. Return the same k ranked values at query time, not a different service output. It must use the same compiled graph, inverse representation, input traces and output semantics. Use sparse finite site dictionaries or a similarly reasonable implementation; do not make an intentionally inefficient comparator. Where feasible, add full per-site incremental repair as a supplementary ablation to isolate pruning in an otherwise comparable maintenance mechanism. A cache-wrapped full DP can be studied separately if a matched cache comparison is relevant and affordable.

Attribute speedups to the correct contrast:

| Mechanism | Primary matched contrast |
|---|---|
| Top-k label compression | Full per-site DP rebuild vs top-k rebuild; optional full-label repair vs top-k repair |
| Incremental repair | Uncached top-k rebuild vs uncached top-k repair under identical edits |
| Caching | Demand vs cached demand; repair vs cached repair, same backend and workload |
| Backend choice with equal repeated-answer opportunities | Cached demand vs cached repair, identical cache policy and measured hits |
| Lazy selective reuse | Selective demand vs demand and repair, same outputs/graph |

Record graph preparation and inverse compilation separately from index materialization when possible. If an old implementation exploits graph no-ops or cached no-change outputs, retain fair documented behavior in all appropriate variants. Test output parity before counting the measurement.

Do not replace a meaningful baseline with a deliberately naive algorithm or compare a full simulation stack against only a graph-index inner loop. Separate solver lifecycle and any broader end-to-end workflow cost. If comparing against a published technique, implement an exactly supported problem contract and independently confirm correctness; otherwise provide only conceptual/technical comparison, not a misleading runtime ranking.

## 8. P1 — Experimental protocol and scalability

### 8.1 Preserve and reproduce the historical primary study first

The manuscript reports: eight matched blocks (four roads, four origins per block; B03 and B06 share unordered origin set and road), three curated site proxies; k=2; 300 s horizon; 5 s step; 100 post-cold revisions per trace; three schedule families; six methods; three isolated repeats -> 432 historical jobs. Local low targeted 10–25 effective changes (achieved 15–18); high targeted 70–90 (achieved 40–92). Mixed cycles local, normal, rush, normal at fixed issue time, with 74 hits and 26 misses after cold. Local families have zero complete hits. Historical 32-entry source cache holds up to eight four-origin snapshots.

- Reuse the frozen schedules without resampling or dropping B04/B00/B05 or shared-origin blocks.
- Recompute actual edit counts, answer changes, cache hits and workload deviations; report any mismatch.
- Check all output digests with explicit canonical integer and infinity encoding, plus independent validation beyond digest agreement.
- Re-run if possible with a clean commit and matching inputs. Treat historic numbers as baseline expectations, not pass/fail performance thresholds: paired median ratios 2.04 (cached demand/cached repair mixed), 2.01/6.24 (rebuild/repair local low/high); caching previously hurt zero-hit local workloads. Explain changes with evidence. Do not promise or hard-code those ratios.
- Recalculate old figures from raw evidence where available. Keep old study separate from new runs and state any non-comparability (changed hardware, source, archive, protocol or bug fixes).

### 8.2 New scalability experiment — make bounded-label advantages testable

Plan a staged, affordable, **pre-specified** experiment using many site inventories and ranks. Suggested factor levels (modify only based on documented feasibility before observing performance):

| Factor | Suggested levels |
|---|---|
| Physical sites | 3, 10, 25, 50, 100; optionally 200+ if feasible |
| Query rank k | 1, 2, 3, 5, 10, plus selected ranks approaching inventory size |
| Deadline horizon | 300, 600, 900, 1800 s |
| Time step | 5 s baseline; 2.5/10 s only if supported and as discrete-model sensitivity, not an exact cross-grid equivalence claim |
| Origin batch size | 1, 4, 16, optionally 32+ |
| Change extent | no-op, low, high, structural/broad, varied direction/gain/loss |
| Network scale | record genuine expanded-graph n, m, samples, live versus registered states; vary subnetwork/coverage if possible |

Do **not** mechanically run the full Cartesian product if it exceeds resources. A defensible staged design is:

1. Pilot resource budget on small fixed cases, test correctness, estimate RAM and time per job, and establish timeout caps without using relative performance to cherry-pick.
2. Core matched inventory × k panel at a fixed feasible horizon and common origins/traces, including all sites listed above where possible, with full versus bounded-label baselines. Include k=2 at every size and multiple ranks especially when >k sites are reachable.
3. Matched horizon × inventory sensitivity at representative k values; add exact graph size and density plots.
4. Vary origin batch and local/broad edit intensity on representative fixed cases; analyze repair and demand tradeoffs.
5. Validate a selected larger subset with independent forward certificates and exact full reference when feasible; report inability of any comparator to finish as timeout/OOM, not zero or infinite speedup without a justified bound.
6. Add additional geographically diverse matched origin/road blocks beyond eight if inputs allow. Choose them using pre-defined, performance-blind criteria, with independent placement/trajectory seeds. Report dependency and avoid treating overlapping origins or successive revisions as distinct independent replications.

Inventory construction: retain the existing curated three site proxies when valid. Generate nested additional hypothetical placements using a documented deterministic spatial/road-eligible rule with locked seeds and multiple placements where affordable. Avoid placing sites only to maximize apparent compression. For every site, retain stable physical ID, snapping, access rule and inventory provenance. Label hypothetical sites separately from verified operational sites; do not claim these additions are real stations. Record reachability and candidate counts since raw inventory size is not the same as reachable destinations.

Measure the effect of k when k changes and label count saturates. An important result may be that top-k provides little benefit under sparse accessibility; report this too.

### 8.3 Recurrence and cache experiments

The old mixed schedule has an engineered recurrence pattern, not a measured frequency in a live service. Keep it as a historical controlled case. Create pre-frozen absolute-field traces with target complete-hit fractions roughly 0%, 25%, 50%, 75% and 100% (post-cold; account for compulsory misses and graph no-ops). Use repeated absolute fields without modifying their identity on repeat. Control and log the local/broad edit mix on misses; distinguish repeated fields from semantically equivalent or unchanged answers.

Vary source-entry LRU capacity (including off/zero, below one batch if supported, one complete batch, and several complete snapshots) and origin batch size. Report actual achieved full hits, partials, misses, evictions, uncacheable or oversize batches, reconciliations, cold setup and key overhead. Keep both cached backends on the exact same trace and cache budget. The same nominal hit rate can produce different graph jumps; log actual skipped and materialized transitions.

Study the crossover at which caching is beneficial, including absent recurrence, cheap graph no-ops and heavy misses. Report from measured data, not from interpolated or fabricated points. Explore broad changes separately: incremental repair may touch the whole graph and lose its advantage.

### 8.4 Charging-site resilience/coverage sensitivity

For each relevant scenario, report the fraction of positions with at least j distinct reachable sites and the distribution of ranks, including infinity in denominators. Report conditional gaps R_(k+f)-R_k only when both ranks are finite; separately count baseline infeasibility and insufficient surviving alternatives.

Verify worst-case known-deletion rule by brute-force enumerating deletion sets on small inventories: original rank k+f should equal the worst-case surviving kth threshold with **known** deletions before route choice. Compare with fresh graph/site eligibility recomputation. Do not infer path disjointness, adaptive en-route switching, outage independence, field safety or outage probability.

Where feasible, test changes in reserve/capacity, energy rounding and horizon as discrete-model sensitivities, with documented model parameters. Preserve the original setting for timing comparison. If additional input is unavailable, label untested model limitations (grade, acceleration, weather/load, queues, field validity, omitted explicit waiting) instead of claiming physical validation.

## 9. Measurement, statistical reporting, and analysis requirements

Freeze a clear run protocol with the following elements:

- Exact input/config/trace hashes, common method workload, seed, backend ID, cache policy, executable commit, Python and dependencies, OS, CPU exact model, core count, RAM, run start/end time and host resource restrictions. Record thread count and any isolation/affinity policy; do not silently mix heterogeneous hardware.
- Separate cold build (including cached-method setup), update/reconciliation, query/answer materialization; total solver lifecycle includes all of these. Separate context/forecast generation, independent validation, digesting and expensive memory sampling from timed sections if excluded, consistently across methods. Also report a separately labeled end-to-end elapsed measurement including shared preprocessing when relevant.
- Use a monotonic high-resolution wall clock. Prefer fresh isolated worker processes; randomize or rotate method/run order deterministically to reduce systematic order effects. Capture failures, timeouts, crashes, OOMs with thresholds and logs. Do not omit failed jobs or replace them with best successful runs.
- At least three independent process runs per feasible matched cell, preferably five or more on small/cheap cells. Prespecify stopping and resource caps. Cold state, garbage collection and warming policy must be consistent. No unrecorded manual intervention.
- Measure memory in dedicated matched runs if profiler overhead affects timings: peak process RSS/working set and optional language allocator peak; distinguish total process memory, graph structure, temporary candidate allocation, retained index labels and source cache. Record measurement method/limitations. Do not present label counts as full-memory measurements.
- Log per-phase graph state/arc counts, sample counts, registered and live states, effective edits, dirty seed count, recomputed rows, changed signatures, predecessor inspections, broad scans, retained candidates/labels, reachable-site count (from full reference on applicable cases), complete cache hits/misses/evictions, reconciliations and answer changes.
- Log per-request latency distributions (median, p95 and max; p99 only with adequate observations and a stated aggregation method), separating cold, hits and misses. Lifecycle seconds are aggregate trace times, not per-request latency or an end-to-end real-time guarantee.
- Retain individual repetitions and per-revision raw measurements. Summaries must be generated from raw data by scripts, not hand-edited. Use machine-readable `null`/status for missing measurement and a documented infinity encoding for unreachable rank; keep them distinct.
- For method comparisons, first compute each block/method median across repeats; then calculate named paired ratios within matched blocks and aggregate those ratios (e.g., median, range, IQR, wins). Do not substitute ratio of marginal median times for median paired ratios. Show absolute times alongside ratios. State direction of ratio in every table/plot and include units.
- Report variation and leave-one-block/road-out sensitivity as descriptive. Keep B03/B06 shared origin/road dependence visible. Do not treat 432 jobs, 100 revisions, repeated positions or timing repeats as independent experimental blocks. If inferential intervals are justified by the revised sampling design, specify clustering and assumptions; otherwise stay descriptive.
- Check whether high-change schedules actually produce larger graph/row changes, not merely more effective edit batches. A greater relative repair advantage under high change does not imply repair itself is faster with more edits.
- Run summaries must include both planned and completed configurations, target deviations, missing comparisons, exact sample sizes, timeouts/censored values and negative findings. Never select only the best placement, seed, CPU run or workload.

## 10. Novelty support — for the writing agent, not manuscript editing

The literature risk requires technical clarity, not invented superiority. Investigate available legitimate sources and provide a concise, traceable comparison table with citations/DOIs and exact problem assumptions:

- Zhang et al. (2026), *Efficient Top-k Nearest Neighbors Search in Dynamic Road Networks*, DOI `10.1109/ICDE65706.2026.00146`: existing dynamic road-network top-k index storing k objects per vertex; full algorithm-level comparison requires reading the actual accessible paper. Do not assert that it lacks a feature merely because full text is inaccessible.
- Rajan et al. (2021), *Robustness Generalizations of the Shortest Feasible Path Problem for Electric Vehicles*, DOI `10.4230/OASIcs.ATMOS.2021.11`: Starting Charge and Buffer Maps and trip robustness tradeoffs.
- Baum et al. (2017), *Consumption Profiles in Route Planning for Electric Vehicles: Theory and Applications*, DOI `10.4230/LIPIcs.SEA.2017.19`: clipped energy/SoC function composition.
- Ramalingam and Reps (1996), generalized shortest path incremental algorithms; nearest-object/dynamic indexing and resource extension-function foundations as available.

Explain in technical notes how the implemented query and correctness tests handle **distinct physical destination identity, ordered signed energy samples, capacity clipping, non-strict monotone inverse transformations, missing ranks, tied IDs, and complete dynamic graph revisions**. Demonstrate with executable fixtures why net-energy or scalar-kth-only signatures may fail and why retained-site minima matter. If a previous algorithm can be safely generalized to this exact problem, acknowledge it and consider a matched baseline. If it cannot be verified or would answer a different query, document the boundary rather than fabricating comparison data.

Any proposed stronger theorem or generalized abstraction must state exact assumptions and be tested/proven separately. Send formal technical observations or counterexamples to the writing agent rather than editing the manuscript. Novelty remains a literature-review question, not something benchmarks alone prove.

## 11. Reproducibility package and deliverables

Use existing repository conventions. If there is no suitable structure, create a clearly named new research-study directory and keep dated/run-ID evidence immutable; example output names below are suggestions. Every deliverable should be generated from a real execution or explicitly marked pending.

### Code and verification

- Reviewable code changes (with clean commit SHAs), tests, deterministic synthetic fixtures and independent validators.
- Exact environment/dependency lock or supported setup recipe, test invocation and benchmark entry point from a clean checkout.
- Dataset manifest with source URLs, versions, file hashes, sizes, transformations, permitted redistribution, site/connector inventory and required locally supplied files. Scripted fetch/preparation only where authorized.
- Protocol/configuration files and frozen trace manifests with seeds, expected/actual fields, exact graph/answer contract and resource budget.
- Reproduction instructions: small smoke test, correctness suite, historical re-run, new primary panels, analysis/figures, and verification of raw-to-summary outputs. Discover actual CLI and document commands that were executed, including working directories. Do not leave hypothetical commands presented as known-working ones.
- Prefer resumable jobs and stable run IDs, atomic result writes, explicit failure status and append-only logs. A fresh run must never overwrite old evidence or mix partial configurations without labeling.

### Evidence package for the writing agent

Create a self-contained evidence directory or manifest (suggested filenames):

| Deliverable | Required contents |
|---|---|
| `AUDIT_REPORT.md` | Architecture/module map, existing evidence, exact provenance, original test status, blockers, changes and assumptions. |
| `CORRECTNESS_REPORT.md` | Tested contracts, oracle independence, coverage counts and seeds, graph-equivalence results, witnessed/materialized vs cache-hit validation, defects, fixes and remaining limitations. |
| `EXPERIMENT_PROTOCOL.md` | Frozen factor design, selection rules, methods, timing boundaries, validation split, resource/timeout budget, aggregation and deviations. |
| `RUN_MANIFEST.json` (or equivalent) | Exact runnable code state, configs/input hashes, host/environment, run IDs, seeds, output paths and job statuses. |
| Raw timing/phase/validation datasets (CSV/JSONL/Parquet) | Every run including failed/timeout/OOM jobs; stable joins between block, workload, method, repetition and phase; documented schemas. |
| Derived tables/plots + generation scripts | Paired speedups and absolute times, scaling/time and memory vs sites/k/horizon, label reduction, graph size, repair coverage, cache-hit sensitivity, latency, accessibility and resilience; each links back to the raw source. |
| `REPRODUCE.md` | Verified clean-checkout steps, expected smoke-test outputs, full commands, resource estimates, data rights and missing inputs. |
| `CLAIM_EVIDENCE_LEDGER.md` | Claim-by-claim table: current manuscript statement, supported/changed/unsupported/pending, exact result/config/run IDs, numeric values and units, caveats, proposed factual correction for writer. |
| `WRITING_AGENT_HANDOFF.md` | Summary of defensible findings, what changed compared with historical results, figures/tables to use, correction/limitation list, technical novelty comparison, and items requiring the researcher's judgment. No manuscript prose rewrite. |

Produce figure-ready clean CSVs and vector plots if the repository supports them. Show absolute results and paired comparisons, labels/units, missing/censored data, and consistent figure captions/metadata. Never quote hypothetical speedups as measured. Supplement A (model/graph discovery/algorithms), B (timing/variation), C (accessibility/compression/resilience), and D (inputs/source hashes) should have corresponding auditable evidence artifacts wherever feasible.

The claim ledger must explicitly address:
- Exactness of compiled inverse, truncation, repair and cached service; conditional vs empirically demonstrated statements.
- Graph discovery correctness and witness replay at materialized phases; selected vs exhaustive checks.
- Original 2.04/2.01/6.24 ratios, if reproduced, changed, or not verifiable.
- Actual contribution of label compression relative to repair and caching.
- Historical 6.25% rank-2 availability and new rank/density/horizon outcomes.
- Limits of engineered recurrence, sparse/hypothetical inventory, simulation-derived model, finite time grid and unverified field safety.
- Source tree, dataset correspondence, licensing and independent reproduction status; do not confuse an internal rerun with external replication.

## 12. Execution order and explicit acceptance criteria

Do not stop at a generic recommendation or code skeleton. Execute as much of the following as resources and authorizations allow, with checkpoints:

- [ ] **Phase 0 — Audit:** exact branch/commit, input and history verification, module map, original tests/smoke results, blockers.
- [ ] **Phase 1 — Correctness:** independent raw-sample and full per-site references, edge-case/property tests, regression fixtures, graph discovery vs fresh expansion and repair/cache differential suite; zero unresolved mismatches in completed checks.
- [ ] **Phase 2 — Benchmarks:** fair full per-site baseline, six original methods verified, instrumentation and result schema, frozen new study protocol and pilot budget.
- [ ] **Phase 3 — Historical:** reproduce existing schedules or report precise why not; fresh run manifest, validation and comparisons. No false reproduction claims.
- [ ] **Phase 4 — Scale:** run core inventory/k study then horizon, origin batch, local/broad edit and cache hit/capacity experiments; include memory, reachability, raw data, deviations and failures.
- [ ] **Phase 5 — Evidence:** generate reproducible summaries/plots, limits/coverage, technical literature comparison and claim-evidence ledger.
- [ ] **Phase 6 — Handoff:** final tests, clean source/provenance, verified instructions, writing-agent handoff. List unfinished work and the exact commands needed to resume.

Acceptance is based on **scientific correctness and honest evidence**, not a required speedup:

1. Mathematical contract preserved; independently checked test cases agree exactly at discrete precision. Every discovered defect has a regression test.
2. Graph and cache reconciliation audited; per-phase validation coverage is reported without overclaiming.
3. All benchmark methods produce equivalent answers, with equivalent opportunity and comparable timing scope.
4. Bounded-label compression measured directly against a full-per-site comparator over substantially larger inventories and ranks, or inability to run is evidenced and explained.
5. Repair and caching isolated with matched contrasts, observed hit rates, graph edit and work counters, memory, latency and absolute timings.
6. Measured results are regenerated from raw files linked to a clean source state and input manifests. No fabrication, post-hoc deletion or undocumented changes.
7. A practical reproduction path exists; any unavailable inputs or rights issues, resource caps, unresolved tests or assumptions are explicitly listed.
8. Writing agent receives a usable, evidence-backed package without the coding agent rewriting the article.

### Final response from you (coding agent)

Return a structured engineering status report:
- Implemented changes and commit IDs.
- Exact test, validation and benchmark commands run; pass/fail/timeout counts and runtime/resource use.
- Measured key findings, with matched method direction, units, run IDs and uncertainty/limitations.
- Paths to evidence, tables/plots, reproducibility package, claim ledger, and writing-agent handoff.
- Reproducibility and provenance status.
- Remaining blockers/unfinished tasks, severity, next concrete step and any researcher decisions required.

Be direct about failures. If new evidence is weaker than the old manuscript, recommend correcting the affected claim, not hiding the evidence.
