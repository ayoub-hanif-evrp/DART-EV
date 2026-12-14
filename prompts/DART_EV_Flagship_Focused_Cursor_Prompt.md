# DART-EV — Focused flagship-paper completion plan for Cursor

**Purpose:** turn the existing DART-EV research into the strongest defensible journal submission with the least additional research risk and unnecessary development. Target a rigorous computational optimization paper, with transportation relevance. Primary aspirational venue: *INFORMS Journal on Computing*; consider *Transportation Science*, *European Journal of Operational Research*, or another suitable venue according to the actual final contribution. No acceptance guarantee.

**This is a narrowing of scope, not DART-EV 3.0 and not a request to build a new research platform.** The author does not want another long cycle of speculative redesigns. Reuse the original algorithm, the existing experiments, the v2 verification infrastructure, and the stronger comparators. Spend the remaining effort on the few gaps that a demanding referee is most likely to challenge.

## 0. Strategic decision — do not change this without evidence

### Flagship contribution

**Exact incremental indexing of distinct charging-site resource accessibility on finite time-dependent road networks.** The core research question is:

> Under what network, query, and revision conditions can a compressed exact resource-accessibility index maintain ranked charging-site thresholds more efficiently than strong exact demand-driven or rebuild alternatives, and what transportation insights does that enable?

The intended contributions are:

1. An exact scalar-resource formulation that respects ordered signed energy samples, battery saturation, reserve, and a fixed deadline; a compact inverse representation; a distinct-terminal top-k compression theorem and an exact incremental repair algorithm.
2. A rigorous characterization of the work, storage, correctness, and workload-dependent break-even behavior of the **existing** index, including strong demand-driven selective invalidation and bounded snapshot reuse. Explain when the index wins and when it does not.
3. A realistic multi-origin accessibility and station-deletion resilience application using the existing index, preferably on Casablanca and one independent road network. Explain the actual transportation insight, rather than presenting another software demonstration.

Use DART-EV-Cert as a supporting/secondary research extension. Preserve its negative results. Do not make it the flagship unless a small, controlled diagnostic establishes a compelling computational advantage *and* the author explicitly agrees to change scope. Do not implement new cardinality certificates, persistent certificate systems, adaptive discretization, rolling-horizon optimization, stochastic routing, or a new architecture in this plan. They are separate future projects.

A well-supported conditional advance is better than an unsupported universal speedup. The research must be allowed to find a negative result. Never redefine the experiment or suppress a strong baseline to obtain a favorable paper.

### Evidence already in the repository — reuse, do not rerun indiscriminately

Review the repository at the current checkout and verify the following reference points against the source deposits. These numbers are historical/deposited facts to check, not values to hard-code into new results.

| Evidence | Current interpretation |
|---|---|
| `8ab156a` original research checkpoint; `archive/dart-ev-v1/8ab156a/` | Historical authority; 146 sealed archive members according to final audit |
| `6371292f782e319803ca3f09e1e6757e076b83b6` | Latest independently inspected main commit, STEP 16; check whether HEAD has advanced |
| Original cold + 100 revisions, 4 origins, 404 threshold queries, 300 s horizon, 5 s grid, k=2 | Four workload designs, three timing repeats each; paired median speedups over maintained demand 9.70x, 10.40x, 8.16x, 1.49x; over rebuild 3.91x, 4.14x, 3.26x, 1.29x |
| Short workloads | 0.955x median design ratio versus maintained demand, 6/16 wins; negative finding must be visible |
| Corrected 300 s compression (k=2) | S=3/10/25/50/100: 0/14.76/37.97/63.56/78.76% median label reduction; S>3 uses hypothetical added sites; not measured RAM reduction |
| Historical 600 s sensitivity | Separate panel; never pool with 300 s for main inference |
| `confirmatory-v2-amendment-02` | 1,138 unique records, 0 recorded validity failures under implemented checks, 15 valid but unresolved capped queries; G5 `COMPLETE_NO_GO_CLAIM`; not a certified-performance success |
| Certified exact performance | Approx. 0.026 demand/cert service ratio, 0/16 wins; baseline vs cert outputs differ in proof object, so distinguish solver-only vs checked-service costs |
| Certified S50k top-2 | 5 expanded vs 6,977 demand-processed states; 6,237 vs 244 ms service; already-prebuilt graph; one seed/repeat, not proof of graph construction avoidance |
| Certified dynamics | 9/18 matched per-repeat wins against static cert; median matched ratio ~1.014x; no robust advantage over ordinary exact baselines; bound tables not retained |
| Historical simulated physical panel | 56 designed SUMO trips, 22 TP / 28 TN / 2 FP / 4 FN; not fleet-level or field safety; STEP 15B blocked |
| Outage identity | R_outage(k,f)=R_(k+f), known site deletions before route choice, unchanged roads/resource costs; 19/19 enumeration cases; useful application, not a major standalone theorem |

The repository already has independent path/forward/direct oracles, exact comparators, corrected reporting, and reproducibility ledgers. Do not redo the entire previous master prompt. The existing certified proof/test suites remain useful regression checks.

## 1. Workflow and resource limits

Work in **four sequential phases**. The initial user instruction is to carry out Phase 0 and Phase 1 only, then STOP for the scientific decision. Do not start a holdout campaign until the author approves the frozen protocol. Once approved, execute Phase 2 without unnecessary intermediate approval requests; then STOP for the results review. Phase 3 is manuscript/artifact completion after the author selects the evidence-supported scope.

Suggested upper bounds for the *additional* computation, subject to the author's authorization and actual machine availability:

- Phase 0–1: **2 hours total** of new computational experiments, of which optional certified diagnostic at most 30 minutes. Shorter is preferable. Routine reading/code preparation is not a reason to launch extra runs.
- Phase 2: **6 hours total** including synthetic and local Casablanca plus any already prepared independent network; single worker by default, 2 GiB worker RAM target where enforceable, 60 s synthetic job timeout, up to 180 s for a pre-authorized city lifecycle job, 500 MB new compact outputs. Report feasibility of these limits before freeze; do not silently extend them.
- Phase 3: compact analysis, tests, manuscript compilation and artifact checks, not another major experimental campaign.
- No paid resources, cloud computation, large downloads, new simulation data collection, or additional cities beyond the one approved independent network without explicit author approval. A dataset acquisition plan is not permission to download. Do not use inaccessible local paths as if data were publicly reproducible.
- No pressure to spend the whole budget. If a well-powered bounded design cannot fit, present a smaller fixed design and its limitations for approval. Do not reduce a design after observing holdout outcomes.

Each phase ends with an evidence-based status (`PASS`, `PARTIAL`, `BLOCKED`, `NO_GO`) and a concise decision. An implementation PASS is not a scientific GO. Do not invent tests or evidence. Never turn a resource cap into an infeasible route claim.

### Repository safety and working layout

- Read the latest Git status, branch, SHA and existing ledgers. If the checkout has advanced, record the delta; do not revert it blindly. Create a dedicated branch, e.g. `research/dart-ev-flagship`. Do not rewrite main, force-push, merge, or modify historical tags.
- Preserve `archive/dart-ev-v1/8ab156a/`, all original and v2 results, failed/negative experiments, all protocol freezes, raw records, proof drafts, and the current certification-service manuscript. Do not duplicate giant raw archives. Record their actual locations, availability, and hashes where appropriate; never commit secrets or restricted datasets.
- Treat `6371292...` as a reference checkpoint, not as permission to overwrite newer work. Preserve the v2 manuscript by its immutable commit and a documented archive link; use a separate manuscript folder for the flagship draft.
- New namespace: `docs/flagship/`, `configs/flagship/`, `results/flagship/{diagnostics,pilot,confirmatory,application,verification,tables,figures}/`, `paper/flagship/`. Reuse existing implementation/test modules; do not duplicate the codebase.
- Maintain lightweight `docs/flagship/STATE.md`, `DECISIONS.md`, `CLAIM_EVIDENCE_MATRIX.md`, `PROTOCOL.md`, and `ARTIFACT_MANIFEST.md`. No elaborate new governance system. Record command lines, actual git revision, machine environment, seeds, stage budget, failures, file hashes, and result provenance.
- Distinguish integrity of archive bytes from live-vs-archive comparison. The final v2 self-audit reports 146/146 archived hashes matching but a live-compare FAIL on deliberately evolved files. Add a versioned verification mode or wrapper that reports `ARCHIVE_INTEGRITY` and `LIVE_DIVERGENCE` independently; do not alter the sealed archive or hide actual mismatches.
- Commit changes after review and push the research branch only if authorized by the author's established workflow. Report full SHA; never silently merge/publish. Existing results must remain inspectable at their original paths/commits.

---

# PHASE 0 — Establish the exact contribution and make comparators fair

**Goal:** no new flagship algorithm; verify the mathematical core, reuse existing code, and eliminate the most obvious reviewer objections before running any new benchmark.

## 0.1 Read only the relevant sources first

- `README.md`, `docs/theory.md`, `docs/benchmark_contract.md`, `docs/literature_and_novelty.md`, `docs/research_v2/{STATE,FINAL_AUDIT,PAPER_SCOPE_v2,CLAIM_EVIDENCE_MATRIX,LITERATURE_MATRIX,REPLICATION_v2}.md`.
- `src/dart_ev/incremental/{energy,graph,index,adaptive,path_oracle,reference,forward_oracle}.py` (actual filenames may vary; resolve, don't invent).
- `src/dart_ev/realism/{online,service_adapters,package2_campaign}.py`, original `long_revision_job`, `configs/package2_corrected_campaign.yaml`, `configs/long_revision_demand_maintained_amendment_01.json`.
- `src/dart_ev/comparators/{selective_demand,snapshot_cache}.py`, existing harness and relevant tests.
- `results/source/package2_campaign/rows.json`, `results/v2/baseline_corrected/REPORT.md`, `results/tables/main/T02_repeated_revision_performance.md`, `T03_short_workload_comparison.md`, `T04_physical_validation.md`.
- `src/dart_ev/certified/outage_resilience.py`, `results/v2/step_15a_outage/`, v2 confirmatory summary, raw records and verifier.

Inspect actual files rather than trusting previous agent summaries. If a path was renamed, record the real path. Avoid reading/downloading large datasets unnecessarily.

## 0.2 Tighten theory using existing algorithm (not a speculative new theorem project)

Produce a paper-ready proof note `docs/flagship/THEORY.md` with precise hypotheses and explicit failure boundaries:

1. Define finite time-increasing graph, physical site identity, terminal eligibility, origin state, absolute deadline, allowed initial energy domain [r,C], and ordered signed samples. Clarify that no charging actions, queues, fleet EVRP, continuous-time exactness, or live station operation are implied.
2. Derive the one-sample inverse `R_d(q)=max(r,q+d)` on its feasible domain and infinity otherwise; prove the compact shift/floor/cutoff form under composition in the actual integer tick convention. Confirm the implementation's unit scale (original model 10 ticks/Wh); don't silently treat legacy `_wh` names as physical Wh.
3. Prove the backward site-specific recurrence, exact distinct-terminal top-k truncation, rank-threshold exactness and exact retained-site values. Explicitly address equal-threshold ties and why omitted site IDs are not certified unreachable. Distinguish site ID from connector, and numerical ranks from identity-set uniqueness.
4. Prove exact incremental repair for legal batch edits: old/new movement sources, terminal changes, predecessor dependencies, reverse-time processing, signature stopping, and witness reconstruction against current children. Include newly reachable states, no-op, removals, and topology/temporal rewiring assumptions. No unsafe inference that a traffic slowdown is monotone worsening.
5. State time and memory complexity of **the actual implementation**, separately for graph generation, index construction, query, update discovery, affected rows, witness replay and stored labels. Define R (recomputed rows), A_R (outgoing movement work of those rows), k and data-structure costs. Derive a work bound based on inspected candidate processing/sorting and queue operations; do not claim output-sensitive/sublinear end-to-end repair if update discovery still scans the full model. Worst case may equal a full rebuild. Label storage O(Nk) excludes graph and other metadata.
6. Explain the exact label-count identity `L_k=Σ_x min(k,S_x)` when full rows store exactly all finite distinct-site thresholds. If old compact deposits lack per-state counts, verify on small new cases and state that historical aggregate data cannot independently verify every state's identity. Separate observed label counts from RSS.
7. Include elementary outage rank reduction and finite premium `R_(k+f)-R_(k)`; prove distinct-site count interpretation. Missing computed ranks, resource limits and mathematical infinity must have different statuses. For `f=0`, preserve the ordinary case; avoid infinity subtraction.

Only prove claims supported by the model and code. If a proof assumption is not satisfied, fix the claim or implement the smallest necessary repair with tests; do not announce a novel theorem based on rephrasing known results. Preserve all prior proof documents.

## 0.3 Comparator audit — critical, not optional

The historical long-revision speedup remains vulnerable to a stronger cache comparator. Reuse existing comparators rather than writing new unrelated search algorithms. Verify, on randomized/adversarial and original tractable cases, that the following produce the same **rank-threshold service**:

- Original maintained top-k index (`Index`, repair).
- Full compressed top-k rebuilding after every revision (same graph and k).
- Maintained graph demand-driven exact backward search (existing baseline, complete memo invalidation when appropriate).
- Selectively invalidated demand cache (`SelectiveDemandCache.observe_apply` after actual graph edits).
- Bounded snapshot cache, preferably a strong demand backend; same request and model semantics.
- Optionally forward rank reference as a smaller-instance check, not a deliberately expensive strawman in the primary large lifecycle comparison.

**Specific defect to check:** the inspected `snapshot_cache.py` uses `graph.revision` in `semantic_graph_digest()`. A monotonically increasing revision counter prevents matching two semantically identical graph snapshots that occur in different revisions. Reproduce repeated A→B→A content with changed revision. Fix if confirmed, by separating semantic content identity (all inputs that affect answers, including terminals, arcs, samples, grid, source mapping, model versions; no incidental revision counter) from revision/provenance identity. Use safe canonical IDs/physical keys; reject stale data; count digest computation and actual cache storage, hits, misses, evictions. Memoize a digest only for an immutable revision with proved invalidation. Never give the cache free knowledge of future forecasts or uncharged preprocessing. Include bounded capacity sensitivity (e.g., fixed 2/8/32 snapshots or a predeclared memory cap) on development cases; select a fair primary bound before holdout. Verify cache hits against fresh exact computation. Do not treat digest equality as proof of physical safety.

Audit `selective_demand.py` for dirty propagation, newly added/removed arcs or terminals, graph growth, no-op, witness semantics and cache memory. Use its actual supported public API. If a comparator is structurally disadvantaged by an avoidable implementation issue, fix it for **all** relevant experiments before freezing. Do not cripple the baseline to recover a speedup. Compare both cold and reused work, use equal service and fair graph reuse.

Build a small shared lifecycle adapter around existing Package2 and comparator code. It must accept the same causal revisions, source batches, and fixed deadline for every method. Generate a trace once (without future-dependent method initialization) and replay the same trace independently in every method/process. Validate the **recorded output**, not a second call that warms the measured cache. Track actual executed checks and skipped checks.

Required tests: independent oracle agreement for tiny DAGs; repeated/reverted edits; no-op; site ties; regeneration/saturation; topology changes; new reachability; resource cap; identity collision-by-omission/mutation cases. Run targeted regression suites first. A critical correctness mismatch is BLOCKED until repaired; do not proceed to timing.

## 0.4 Fix only essential artifact issues

- Separate archive integrity from live divergence; preserve SHA checks.
- Correct stale entries in the new claim matrix without rewriting historical matrices. Current v2 ledger still has historical NOT_EVALUATED rows that coexist with executed evidence; distinguish superseded claims.
- Audit `outage_resilience.py`: too few supplied rank intervals must be `NOT_COMPUTED`/unresolved, not `INSUFFICIENT_SITES`; restore only recorded original terminal eligibility, not every absent site at every state. Test both finite and missing ranks and f=0. Enumeration currently restores eligibility separately; don't assert that old results were wrong without reproducing.
- Fix only confirmed high-impact code defects. Keep any new outputs versioned. Avoid refactoring unrelated modules, new GUIs, or large architectural changes.

### Phase 0 gate

Required: correct proofs with explicit assumptions, comparator equivalence, non-repeating/repeating cache test, and traceable timing contract. Record actual tests and results. If blocked, STOP; otherwise proceed directly to Phase 1 within the combined budget.

---

# PHASE 1 — Small decisive pilot, not another broad redesign

**Goal:** determine whether original DART-EV remains compelling against strong comparators and whether the certified extension deserves any more work. All runs in this phase are development diagnostics/pilots, including repetitions of previously published cases. Do not call them new independent holdouts.

## 1.1 Reproduce the key original long-workload finding

Reuse local existing Casablanca inputs and the original long-revision contract. Run a bounded subset covering:

- One original favorable localized workload (e.g. U2 restriction, 100 revisions, 4 origins, threshold-only).
- One original mixed local/broad workload.
- At least one genuinely non-repeating localized revision sequence and one short-workload case, using development seeds, with legal topology/traffic edits and no deliberately selected easy outcomes.

Compare original index, compressed rebuild, maintained demand, selective demand and corrected bounded snapshot cache. Use identical graph snapshot/input trace and queries. Run in fresh processes with reproducible interleaved/randomized method order, at least two timing repetitions if practical; primary pilot conclusions descriptive only. Preserve original configuration and physical units. Confirm original values are reproducible within ordinary hardware/timing variation; do not insist on exact historical milliseconds. If local archives unavailable, document the blocker, use compact evidence plus a bounded structured/geometry-based pilot, and do not claim a reproduced Casablanca run.

Record full lifecycle `T = G + B + Q0 + Σ (D_i + U_i + Q_i)`, defining G = initial graph build, B = method-specific preprocessing, D = discovery/field/graph application cost, U = method-specific repair/invalidation, Q = actual query batch. Shared operations may be measured separately and reported both common-inclusive and method-only; never charge them twice or omit them from an end-to-end claim. Exclude independent research-oracle validation from algorithm time, but measure and report it. Ensure every method's output is identical or report mismatch.

Record per revision (not just total): changed arcs/terminals, discovered states, dirty sources, repaired rows, cache hits/misses/evictions, retained labels, query diversity, update and query wall times, cumulative time, and caps/failures. Capture break-even curves at common prefixes 1/5/10/25/50/100 where available. Define whether a crossing is first or sustained to the last observed prefix. Do not extrapolate observed break-even from totals alone.

## 1.2 Optional certified diagnostic: strict time box, no new direction

Only if enough Phase 1 budget remains, allocate **at most 30 minutes** to a development profiling experiment of S1k/S10k/S50k or a representative subset from `confirmatory-v2-amendment-02`. Reuse existing S50k case; historical 5 expansions versus 6,977 work visits and 6.24 s versus 0.244 s is a diagnostic, not a matched proof of avoided graph construction.

Measure uninstrumented timing separately from profiling and Python allocation tracing. Profile whole-model digest calls (including redundant calls in `refinement.py`), physical-key lookup fallback in `certificate_checker.py`, certificate construction, bound propagation and verification. Check that global work is accounted for. Only implement trivial safe changes if they fit the time box: revision-bound digest caching, lookup dictionary, redundant serialization removal. Verify stale-certificate and mutation behavior. Include digest preprocessing and updates. Preserve the existing implementation and negative confirmatory deposits.

Do **not** develop Merkle trees, cardinality-based frontier certificates, new compressed bound algebra, or persistent certificate maintenance. A big speedup against the old certified prototype alone does not establish competitiveness. If the diagnostic does not quickly show an independently validated, useful advantage over a matched ordinary exact baseline, mark certification as a secondary/future contribution and STOP its optimization. If a promising result appears, report it separately and request a scope decision; do not automatically make it the flagship.

## 1.3 Prepare one realistic independent network, not multiple new projects

Use Casablanca as the established primary network. Check what is locally available and reproducible. If the author has authorized one external dataset, prefer InTAS (Ingolstadt) and a licensed public charging-station registry. Otherwise prepare only an acquisition plan for author approval; do not download.

Inspect pinned source/version, licenses, expected disk/network size, traffic validation status, SUMO compatibility and whether the same causal movement/energy model can be transferred without an extensive refit. Links to verify before use: `https://github.com/silaslobo/InTAS` and the Bundesnetzagentur charging registry. Do not claim historical simulated traffic is live measured traffic; verify the exact dataset and citation. Group co-located charging connectors into physical sites; use legal direction/access snapping, and document inventory date, exclusions and any hypothetical placements. Do not use a synthetic network as geographic generalization. Do not integrate Monaco or additional cities in this plan.

A usable external road geometry plus transparent synthetic/forecast scenarios is acceptable for algorithmic generalization, but does not establish physical validation. If transferring calibrated traffic semantics would require a new major project, freeze the scope as a second-network algorithmic test rather than claiming calibrated external traffic.

## 1.4 Review closest literature — short, targeted

Use existing `LITERATURE_MATRIX.md` and verify metadata. Seek the full text of Zhang et al. ICDE 2026 dynamic top-k nearest neighbors (DOI `10.1109/ICDE65706.2026.00146`), the most direct comparator. Compare objectives, resource assumptions, data structures and updates, and explain which result is new relative to that work. Also cite the established ancestry: Baum et al. SEA 2017 (DOI `10.4230/LIPIcs.SEA.2017.19`), Rajan et al. ATMOS 2021 (`10.4230/OASIcs.ATMOS.2021.11`), Ramalingam & Reps incremental shortest paths, He et al. IJOC (`10.1287/ijoc.2021.1084`), Pottel & Goel EJOR (`10.1016/j.ejor.2021.11.032`) and related resource/time-dependent accessibility literature. Review modern resource-constrained heuristic search for whether a truly equivalent practical comparator exists. If objectives differ, explain the mismatch rather than substituting a weak baseline or claiming superiority.

Do not spend days implementing unrelated full EVRP or shortest-path solvers. No claim of first-ever novelty without substantiation; note abstract-only access and missing full texts. Correct the manuscript's misleading citation of the Casablanca-SUMO dataset for the DART-EV algorithm itself.

## 1.5 Scientific decision and frozen confirmatory proposal

Deposit a compact pilot table and answer:

- Does the original index beat selective demand and corrected snapshot caching in a practically meaningful **non-repeating** workload regime? Is the difference materially larger than run-to-run timing noise? Does it remain useful under a common-inclusive lifecycle? Are wins limited to repeated forecast patterns? Where does demand win?
- Is the core contribution distinguishable from the closest prior work? Are all strong comparators correct and reasonably efficient?
- Can we explain workload sensitivity using repaired rows, changed fraction, reachable-site density, query-origin diversity and amortization?
- Is a second independent network available without a major engineering project?
- Is the bounded certified diagnostic worth mentioning as future work, or does it justify a separately authorized investigation?

Propose a **small, stratified, deterministic** Phase 2 design. Suggested design is below; adjust **before** accessing holdout results and give reasons. No artificial journal acceptance thresholds. The scientific GO criterion is a credible, repeatable, useful advantage in an identified regime with sound theory and honest costs, not an arbitrarily mandated 10x speedup or 100% winning cells. A marginal median or one favorable seed alone is insufficient. If the strongest baselines remove the original advantage, report `NO_GO_PERFORMANCE` and recommend a narrower theory/characterization/transportation paper; do not launch a giant tuning campaign.

### STOP after Phase 1 (combined Phase 0–1 budget)

Return: actual SHA/branch, verified repository state, proof changes, comparator corrections and tests, pilot raw data + paired results, any profile findings, second-network plan, nearest-literature differences, remaining blockers, and a proposed Phase 2 frozen design with exact job counts and resource estimate. State `GO_TO_CONFIRMATORY`, `ITERATE_SMALL_FIX`, or `NO_GO_PERFORMANCE`, explaining why. Await explicit author authorization for holdouts and any dataset acquisition. No Phase 2 execution yet.

---

# PHASE 2 — One final, focused evidence campaign (NOT YET AUTHORIZED)

**Prerequisite:** Phase 1 accepted and explicit authorization for a frozen protocol. No new algorithm development or tuning on holdouts. Freeze implementation and protocol checksums, deterministic manifest, seeds, exact budgets, environment, metrics, inclusion rules, and stopping conditions. Do not reuse prior pilot/confirmatory graphs as purported new holdouts. Any previously used workload is historical reproduction, not independent evidence. Use a separate seed namespace and track actual forecast/graph realizations, not merely integer seed labels.

## 2.1 Primary lifecycle panel — prioritize this over tiny correctness grids

The paper's primary claim is about exact ranked threshold maintenance across revisions. Use real graph geometry/forecast-derived time expansion where feasible, with original resource units and fixed deadlines. Suggested compact design (not a full product):

- Two network settings if authorized/available: Casablanca and one independent realistic network. Use the same service semantics and transparently document any model differences.
- Three or four predeclared workload strata: local non-repeating updates; mixed local/broad non-repeating updates; repetitive forecast/reopening/no-op workload; short/few-query or broad-change contrast. At least several independently generated traces per main stratum (aim 6–8 if budget permits); independently choose origins and perturbation sequences using fixed holdout rules. Timing repeats do not increase independent sample size. If the budget permits fewer traces, report the limited inference explicitly.
- Use one common primary k (e.g. 2), primary horizon/grid (e.g. 300 s / 5 s, matching historical model), and 100 revisions for the main long workloads; measure prefix curves rather than multiplying jobs over revision counts. Use a predeclared sensitivity subset for k=1/5, query batches e.g. 1/4/16 distinct origins, longer horizon and denser site inventory. Keep contrasts identifiable; avoid confounding every parameter. Do not force k larger than actual site availability and interpret missing ranks properly.
- Compare the five core exact methods from Phase 0.3. Use identical traces, matched threshold-only output, no future knowledge, equivalent graph ownership and cold-start accounting. Witness services, if evaluated, form a separate matched experiment; verify site IDs at ties according to contract. Do not call threshold-only versus proof-producing services identical.
- Use preferably three fresh-process timing repeats per design/method, randomized/interleaved execution order; record cold initialization and cache warm-up consistently. If expensive, preregister two repeats and acknowledge limits. Set cap for each job and global budget; do not silently discard failures.

A possible compact design is 2 networks × 3 main strata × 6 independent traces = 36 workload cells, each with 5 methods × 2 repeats = 360 lifecycle executions, plus small separately enumerated sensitivity/application cases. This is an example, **not a required job count** or an assurance it fits the budget. Use Phase 1 measured job costs to freeze the actual affordable design. Distinguish repeated traces, same network with different forecasts, and independent external network evidence. The single-network fallback must not claim geographic generalization.

## 2.2 Measure the right things

For each completed or capped job record:

- Complete graph preparation, revision discovery and application, method-specific cold prep, updates, queries, and total end-to-end timing. Count field generation, movement evaluation, and semantic hashing; separate common components. No full oracle embedded only for one timed method. Use recorded results for validation. Timing and memory instrumentation should be separate runs with equivalent methods.
- Changed/total arcs, states, site inventory, reachable-site distribution, actual changed label signatures, repaired rows, cache invalidation/recompute visits, cache hits, distinct queries, labels and witness costs. Explicitly define every denominator. Resource-limited outcomes are unresolved, not unreachable.
- Per-prefix cumulative lifecycle and actual sustained break-even; report `not reached` when appropriate. Separate short/local/broad/repetitive/non-repeating cases. Include upper and lower costs with/without common graph work if useful.
- Fresh-process peak RSS including graph plus method, and graph-only baseline measured separately on a matched instance. Report absolute peaks and clearly qualified differences. `tracemalloc` is allocation tracing, not a process RSS cap or full RAM measurement. Do not use it as the primary runtime measurement. Avoid same-process cross-method high-water contamination.
- Exact correctness via all applicable cross-method comparisons on all completed query batches; independent path/forward/direct oracle checks on a predeclared tractable subset and adversarial cases. Mark large cases without independent oracle as cross-method agreement only. Preserve finite/missing ranks and equality tolerances in integer ticks; no accidental unit conversions.

Use worker timeout enforcement and OS-supported memory measurement/caps where feasible. If only a soft memory check exists, explicitly say so; do not claim hard memory enforcement. Validate the executing Git commit/clean tree rather than trusting a command-line SHA string. Verify a preregistered checksum against the actual protocol; do not generate the purported freeze checksum for the first time at launch. Check resume IDs and completed row counts; avoid duplicate rows. On any actual correctness mismatch, fail closed and preserve partial results; do not continue performance claims. No silent partial-budget success.

## 2.3 Compression and scale — reuse existing data, add only missing evidence

Use the corrected historical 300 s panel and separate 600 s sensitivity, not another large S×k sweep. Add a small new matched panel only if it materially improves the paper: e.g. one or two dense-site inventories with exact top-k versus all-site rows and separate RSS, plus k sensitivity; choose multiple placements if feasible, distinguish hypothetical additions from actual registered sites. Test scalability on real reachable component sizes rather than registered states alone. Show graph overhead separately. If physical-city cases remain only tiny neighborhoods, label them as such. Do not claim the original index avoids constructing the reference graph, or the certified extension avoids full graph generation based on an explicit graph benchmark.

## 2.4 Transportation application — use original DART-EV, not a new solver

Compute meaningful multi-origin accessibility and modeled redundancy on the existing Casablanca network and, if available, the independent network. Reuse `Index` and the validated outage identity. Use actual legal access proxies, multiple origins representing different parts of the study footprint, a consistent horizon, battery model and fixed deadline. Compare predeclared normal/congested/local-restriction scenarios and available site-deletion resilience (e.g. k=1/f=1 and k=2/f=1 where inventory supports it). Select origins and scenarios by deterministic coverage or sampling before looking at results, not by cherry-picking a strong map. Distinguish origins sampled versus population exposure; do not infer inequity without population data and design.

Deliver a small set of substantive figures/tables: coverage of at least one/two alternatives by energy, distribution/map of resilience premium, origins that lose accessibility under a modeled change, and which site deletions matter. If only three or four site proxies exist, disclose the narrow inventory and limit inference. A hypothetical expanded inventory is a separate sensitivity scenario, not real charging infrastructure. Report absolute Wh/kWh using validated conversion; avoid confusing battery capacity and departure charge. State the outage assumptions (known deletions before selection, unchanged road transitions and energy, distinct physical sites); no route-disjointness, failure correlation, queue/capacity, en-route uncertainty or operational safety claims. Do not start STEP 15B physical calibration or collect new field data in this plan. Historical 56 trips are designed SUMO predictor-error evidence; disclose the two false feasible and four false infeasible cases, and why the second-alternative same-SOC all-negative cohort is not evidence of positive backup reliability.

## 2.5 Analysis, not a speedup shopping exercise

Compute paired ratios `baseline_time / DART_EV_time` on matched completed equal-service jobs; show numerator/denominator, count and missing/capped cases separately. Aggregate timing repeats per independent workload before inference; medians of paired ratios, IQR/dispersion, win counts and paired plots; do not infer from ratios of pooled medians. Where enough independent traces, report scenario-level paired bootstrap intervals (cluster/stratify by trace or network as appropriate); two cities do not establish population-level geographic inference. When small, report exact descriptive distributions and avoid overconfident significance claims.

Make a workload-regime plot based on **measured** query diversity, affected fraction and lifecycle time. Include both wins and losses. Quantify how much label compression versus incremental maintenance contributes, using matched ablations already available (compressed rebuild, all-site sensitivity). Do not confuse 100 revisions on one graph with 100 independent scenarios. Explain deviations and the strong comparator's behavior; do not reinterpret a negative finding as positive.

Preserve original and v2 campaigns separately. The previous 1138 rows were not 1138 independent proofs or 100% resolved queries. If mentioned, describe the certified extension's actual scope and negative runtime findings; never combine its validity counts with the original algorithm as if they were one new experiment.

### Phase 2 gate / STOP

Deposit all raw rows, deterministic analysis scripts, tables/figures, verification receipts, exact implementation and protocol hashes, and actual counts/budget. Report correctness mismatches, incomplete cases, fair paired results, memory, repeatability, application limitations and all negative results.

Recommend one scope:

- `GO_FLAGSHIP`: theory and new strong-baseline evidence support a meaningful, reproducible workload-dependent computational contribution; transportation application makes the importance clear. Proceed to Phase 3 for a serious journal draft.
- `GO_NARROW`: correct method and useful characterization/application, but insufficient compelling comparative advance; narrow claims and discuss venue fit with author. Do not imply top-tier performance acceptance.
- `NO_GO_PERFORMANCE`: core advantage not established against strong baselines; do not launch further speculative rounds merely to improve metrics. Preserve all evidence, propose a concise theory/application/negative-result paper if justified, or pause.

These are scientific decisions, not arbitrary timing thresholds. STOP after results; ask author to authorize Phase 3 and choose the evidence-supported target. Do not automatically label the paper accepted or submission-ready.

---

# PHASE 3 — Produce a complete journal-quality paper and independent-review package

**Not yet authorized.** No new major experiments. Fix only targeted issues revealed by analysis. Draft a full paper rather than a status report. The original `paper/MANUSCRIPT.tex` at `6371292` remains preserved; write `paper/flagship/MANUSCRIPT.tex`, references, supplement and compiled PDF if tooling is available.

## 3.1 Manuscript narrative

Provisional title: **Exact Incremental Indexing of Energy-Feasible Charging Accessibility in Time-Dependent Road Networks**. If the empirical application is especially strong, consider a precise resilience-oriented subtitle. Do not title it as a universally faster or certified adaptive algorithm without new supporting evidence.

Suggested journal structure:

1. **Introduction:** practical need for distinct accessible charging alternatives under a fixed deadline and evolving traffic; why repeated queries/revisions matter; precise gap and contributions. Include only established quantitative findings. No roadmap step numbers/gate codes in the abstract.
2. **Related work:** accurate distinctions from energy profiles, starting-charge maps, time-dependent/resource accessibility, dynamic top-k and incremental algorithms. Full-text/abstract limitations documented in supplement. Verify every reference and DOI; do not cite Casablanca-SUMO as the DART-EV method or claim literature-first priority without support.
3. **Problem definition:** network, units, deadline, terminal/site IDs, signed samples, finite model assumptions, ranked threshold service and exactness semantics. Define infinity, reserve and saturation. Explain difference from fleet EVRP and continuous-time routing.
4. **Mathematical method:** compact inverse derivation, top-k theorem, incremental repair and witness invariants, precise algorithm pseudocode, theorem proofs and complexity including graph cost, affected work and memory. Put long proof details in supplement if necessary; main text must be self-contained enough for review.
5. **Experimental methodology:** input provenance, legal turns, site inventory and hypothetical additions, model/forecast assumptions, matched baselines, actual timing boundaries, stratified held-out design, repeated timing vs independent scenarios, failure policies and validation scope. Explain what data are public and what are local.
6. **Computational results:** primary strong-baseline lifecycle analysis, workload regime map, amortization curves, compression and memory, ablations, broad/short failure regimes, uncertainty. Quantify positive and negative cases equally. Keep old historical and new confirmatory results separate; no invalidated unequal-service speedups or mixed-horizon figure captions.
7. **Transportation application:** meaningful multi-origin accessibility and modeled deletion resilience findings with assumptions and concrete insights, not invented spatial/operational claims.
8. **Limitations and discussion:** model exactness vs physical accuracy, calibration blocked, reference-grid resource costs, site proxies, external generalization limitations, stronger comparator results and certification extension limitations. Discuss why/when each method is preferred.
9. **Conclusion:** concise actual findings, no promised speedup or future claims framed as results.

Make v2 certification an honest compact discussion/supplement or separate future paper. Do not split into two near-duplicate papers just to increase publication count. The primary theorem/application should tell one coherent story. If the new campaign contradicts a historical performance result, report both with exact workload/baseline differences and update claims accordingly.

## 3.2 Figures and tables

Generate only evidence-traceable figures from verified deposited data using deterministic scripts. Main set: method diagram, matched lifecycle/amortization plots, workload-regime results, label compression and separate RSS, realistic accessibility/resilience map, and key paired performance table. Use journal-readable typography, vector PDF/SVG where practical, consistent units and colors, legible grayscale, captions describing actual data scope. Do not reuse historical `F03_compression.png` with a caption claiming corrected horizon separation unless regenerated from correct data. Preserve old figures and avoid stale paths. Use a limited supplement for full tables, negative outcomes, seed/config details, oracle counts and sensitivity plots.

## 3.3 Reproducibility and external-review readiness

- Supply a single documented compact regeneration command plus separate full-run instructions. Pin dependencies and exact executing commit; include checksums for new results, input manifests and scripts. Disclose local raw archives, data restrictions and how an external researcher can access or recreate inputs. Do not falsely claim raw archives are redistributable or an artifact is independently reproduced.
- Run actual targeted/full pytest and artifact verification where feasible; report test counts, failures/skips and environment. Use separate archive-integrity check; intentional live divergence is informational. Do not regenerate or rewrite historical deposited numbers.
- Compile TeX, inspect figure references, citation resolution, tables and PDF layout. If TeX unavailable, report `PDF_NOT_COMPILED`, do not mark complete. Author names, affiliations, license, archival DOI/Zenodo release and submission are author decisions. Prepare recommendations, don't publish/mint a DOI or choose license without authorization.
- Write a skeptical referee-style checklist: novelty vs closest algorithms; matched service; strong cache baselines; graph-generation and digest costs; no leakage; independent scenarios; unit correctness; actual physical validation; limits of outage model; data/licenses; replicability. Trace every abstract/main numerical claim to a raw result, analysis script and table. This is author-side audit, not independent external replication. Recommend one actual external review before submission.

### Final deliverables

A complete draft (and compiled PDF if possible), supplement, reproducible compact result package, independent-review checklist, final claim-evidence matrix, and a candid venue-fit recommendation. No further roadmap unless a specific referee or evidence-based blocker demands one. Report unresolved blockers and stop. Do not submit a paper on the author's behalf.

---

# Immediate instruction to Cursor

Read this entire prompt and the existing repository ledgers. **Execute Phase 0, then Phase 1 only if the Phase 0 correctness gate passes.** The author chose to prioritize the proven original DART-EV method and a short, bounded publication-strengthening path. Do not launch a new flagship architecture. Limit the combined new pilot/diagnostic computation to the proposed 2-hour cap if the author authorizes that budget; otherwise report a smaller plan and perform only lightweight code/test/analysis work. No reserved holdouts, expensive external downloads, or new physical calibration. Preserve the existing v1 and v2 research; report actual progress, results, blockers, and the exact proposed confirmatory manifest. STOP at the Phase 1 gate. The next authorization, if justified, is the single focused Phase 2 evidence campaign, not another redesign.
