# Cursor master implementation prompt — DART-EV-Cert research upgrade

**Project:** DART-EV (`ayoub-hanif-evrp/DART-EV`)  
**Objective:** develop a rigorous, scalable, certified adaptive dynamic resource-accessibility algorithm, while preserving the original scientific release and its complete experimental history.  
**Execution mode:** incremental research engineering; one numbered step per authorized Cursor session.  
**Status:** research specification, not a statement of achieved DART-EV-Cert capabilities.

---

## 0. Instructions to Cursor (read before doing anything)

Act as a senior operations-research scientist, mathematical algorithm designer, research software engineer, and reproducibility auditor. Work inside the existing DART-EV repository. Do not replace the current implementation with an unrelated project. Inspect the actual checkout and adapt file names to its current structure; the paths in this document are starting points, not permission to assume that they still exist.

The research goal is NOT to manufacture impressive speedups or claim that a paper will be accepted by a leading journal. The goal is to discover, prove, implement, and fairly evaluate a capability that current DART-EV does not establish:

> Compute and dynamically maintain certified exact or bounded-error minimum starting-resource thresholds for multiple distinct charging destinations, without necessarily constructing the entire fine-resolution reference graph.

The flagship direction is **certified adaptive fine-grid expansion plus certificate-preserving incremental repair**. General monotone resource theory supports this direction; stronger caching baselines, external networks, and an outage-resilience application provide evidence. Stochastic routing, full rolling horizons, and full hierarchical contraction are deferred research, not mandatory features of this iteration.

### 0.1 Non-negotiable execution contract

1. Read this entire document before editing. Start with **Step 00 only** on the first invocation. Read `docs/research_v2/STATE.md` on subsequent invocations if it exists.
2. Execute **exactly one numbered step** per explicit instruction. If the user says `Continue`, select the next unfinished step whose dependencies are satisfied. Never proceed automatically into another step, even if the next step looks easy. A step that is too large must be divided into numbered substeps in the state file; execute only the next substep and stop.
3. Before each step, inspect `git status`, the relevant files and existing tests; state the intended change and acceptance gate. Make narrowly scoped changes, run appropriate tests, examine the diff, document actual outcomes, then **STOP**. Do not start the next numbered step until the user explicitly authorizes it.
4. Do not delete, overwrite, silently relabel, fabricate, or cherry-pick experimental evidence. Preserve all failed jobs, resource limits, negative results, invalidated timing panels, old manuscripts, raw data manifests, and historical verification receipts. Never modify a sealed historical artifact in place.
5. Do not use destructive Git commands (`reset --hard`, `clean -fd`, force push), rewrite history, overwrite dirty user files, push to remote, publish data, or commit changes without explicit user permission. If an unrelated working-tree change exists, preserve it and report it. Use a separate branch or worktree only after confirming it is safe and within the user's authorization.
6. Do not run a full expensive simulation campaign, download large datasets, install heavy dependencies, or consume paid resources without an explicit user instruction. Use lightweight smoke tests and tiny deterministic fixtures first. Estimate run counts, resource limits and required disk space before any large campaign. Never promise completion times.
7. Use actual measured outputs. Do not invent tables, figures, performance numbers, citations, dataset licenses, test passes, or proofs. Report tests not run as `NOT RUN`; report failed tests as `FAIL`; report blocked tasks with evidence. Planned outcomes must be labeled `PROPOSED`.
8. Maintain an independent exact oracle and an independently checkable certificate mechanism. Do not use the same optimized implementation as its sole correctness reference. Preserve the existing reference semantics, including ties, integer units, reserve checks, regeneration, capacity, and resource-limit statuses.
9. If a step fails its acceptance gate, do not mark it complete. Investigate the cause within that step; if blocked, document the blocker, alternatives, and next smallest action, then stop. A negative performance result is not an implementation bug and must not be hidden.
10. Avoid speculative feature creep. No reinforcement learning, GNNs, genetic algorithms, blockchain, LLM-based routing, or digital-twin claims merely to sound innovative. No continuous-time exactness, universal runtime improvement, operational safety or worldwide priority claim without appropriate evidence.

### 0.2 Required persistent research ledger

Create and maintain these files in `docs/research_v2/` (use existing equivalent files if present, rather than duplicating them):

| File | Purpose |
|---|---|
| `STATE.md` | Step status, last completed step, next eligible step, branch/commit provenance, blockers, user decisions |
| `STEP_LOG.md` | Chronological record: commands, changed files, actual test outputs, measured observations, outstanding risks |
| `DECISIONS.md` | Design decisions, alternatives considered, rationale, reversibility |
| `CLAIM_EVIDENCE_MATRIX.md` | Proposed claims vs theorem, code, experiment, reference and limitations |
| `LITERATURE_MATRIX.md` | Verified sources, exact problem contracts, similarities, differences, full-text access status |
| `ARTIFACT_MANIFEST.md` | Archive locations, inputs/outputs, scripts, licenses, hashes and reproduction boundaries |
| `RISKS_AND_GATES.md` | Mathematical, implementation, scalability, dataset and publication risks; gate status |

Use the states `NOT_STARTED`, `IN_PROGRESS`, `PASS`, `FAIL`, `BLOCKED`, and `DEFERRED`. Do not treat a passing unit test as proof of novelty or a successful run as a correctness check unless the check was actually executed.

At the end of each step, respond to the user using this format:

```text
STEP [ID] — [name]
Status: PASS / FAIL / BLOCKED / IN_PROGRESS
What changed:
Files changed:
Commands and tests actually executed:
Observed results (not expectations):
Acceptance gate and evidence:
Remaining risks / limitations:
Archive and provenance status:
Next eligible step (not started):
STOP — awaiting explicit instruction to continue.
```

---

## 1. Scientific context and known evidence to preserve

The following is historical evidence from the reviewed repository snapshot. Re-check its provenance against the actual checkout; these are not targets to force later experiments to match.

- Original DART-EV solves a deterministic finite time-expanded DAG problem: minimum starting battery thresholds for up to `k` distinct charging sites within a fixed absolute deadline, with signed ordered energy samples, intermediate reserve, battery saturation, and valid route witnesses.
- The existing compressed inverse energy map uses `shift`, `floor`, and `cutoff`. Its distinct-site top-k compression relies on monotone scalar requirement transformations. Tied destination identities may differ, while exact ranked threshold values and retained-site witnesses must remain valid.
- The corrected Package 2 campaign has 114 completed jobs (36 compression, 48 short lifecycle, 12 long revision, 18 origin scaling). Zero mismatches were recorded in executed comparisons; not every completed job necessarily performs an explicit equality comparison. Do not call 114 jobs independent exactness tests.
- Long panel: 100 revisions, 101 four-origin threshold-only query batches, 300 s horizon, 5 s grid, three charging approaches, `k=2`; median paired speedups about 9.03× against maintained-graph demand search and 3.57× against full compressed rebuilding. Workload medians against maintained search: 9.70× U1, 10.40× U2, 8.16× reopen/no-op, 1.49× mixed local/broad. Only four workload designs with three timing repeats each; many forecast configurations repeat and issue time is fixed. Do not claim general dynamic superiority.
- Short panel: 0.955× median of design-level ratios vs maintained demand search; 6/16 design wins. Preserve this negative result. Older unfair 1.239× and 2.119× comparisons were invalidated and remain historical only.
- Top-2 label reduction at 100 nominal sites: approximately 78.8%; added sites are hypothetical. No implication of 78.8% total RAM reduction. At three sites and 300 s, reduction is zero. The main aggregation mixed 300 s and 600 s cases (see Step 01).
- Physical validation: 56 SUMO trips, 22 TP, 28 TN, 2 FP, 4 FN; 89.29% observed agreement, not population/deployment accuracy. Two false-feasible second alternatives in four near-reserve rank-2 stress probes. Four deadline-stress false negatives. Same-charge rank-2 cohort contains 16 true negatives, not evidence of 16 successful backup routes. These are small, paired, stratified simulated cohorts, not on-road validation.
- Eight origins at 300 s: 501,324 states / 1,035 MiB at 1 s, 207,963 / 477 MiB at 2 s, 44,711 / 153 MiB at 5 s. Development-path median numerical rounding delays 20, 40, 95.5 s respectively. A 600,000-state cap was reached for many 10–30 min configurations. Caps are resource limits, never proof of unreachability.
- Casablanca study: 6,268 road links, 16,203 legal turns, three street-access charger proxies, 26.8 kWh capacity and 1.34 kWh reserve. Site eligibility is not live charger availability. Actual application integer resolution is 0.1 Wh (10 ticks/Wh); some legacy field names contain `_wh` but store ticks. Never silently reinterpret them.

Starting files to inspect (verify paths in the current checkout):

- `README.md`, `FINAL_REPORT.md`, `results/RESULTS.md`, `docs/theory.md`, `docs/model_contract.md`, `docs/benchmark_contract.md`, `docs/claim_evidence_matrix.md`, `docs/timing_contract_correction.md`, `docs/reproducibility.md`, `docs/archives.md`, `docs/literature_and_novelty.md`, `docs/clean_checkout_receipt.json`.
- `src/dart_ev/incremental/{energy,index,graph,adaptive,forward_search}.py`, `src/dart_ev/realism/{online,service_adapters,package2_campaign}.py`, `src/dart_ev/{release_figures,release_publication}.py`.
- `results/source/package2_campaign/{rows,summary}.json`, `results/source/package3_physical/`, `results/source/comparator_verification.json`, `results/verification/`, `results/tables/`, `configs/`, `tests/`, `paper/MANUSCRIPT.tex`.

If uploaded agent reviews are available locally, read them too: `REVIEW1.txt`, `REVIEW2.txt`, `REVIEW1(1).txt`, `REVIEW2(1).txt`. Their suggestions are hypotheses, not authorizations to bypass mathematical or experimental verification. This prompt is self-contained if they are not in the checkout.

---

## 2. Sequential execution map

| Step | Scope | Depends on | Exit gate |
|---|---|---|---|
| 00 | Audit, freeze and archive the original release | None | Archive integrity and provenance |
| 01 | Correct historical reporting and timing issues in a new version | 00 | Reproducible corrected outputs |
| 02 | Re-establish exact baseline and service contracts | 01 | Independent oracle and regression suite |
| 03 | Literature audit and formal problem definition | 02 | Precise reference contract and novelty questions |
| 04 | Stronger exact comparators and benchmark harness | 03 | Matched service and fair timings |
| 05 | Prove static certification and refinement invariants | 03 | Formal proof review and counterexamples |
| 06 | Implement minimal lazy fine-grid certified solver | 04, 05 | Valid bounds, witnesses, convergence on small cases |
| 07 | Develop tighter admissible resource envelopes | 06 | Soundness and measurable usefulness |
| 08 | Independent certificate checker and adversarial verification | 06, 07 | No unsound accepted certificates |
| 09 | Static scalability pilot and go/no-go | 08 | Nontrivial savings or documented redesign decision |
| 10 | Dynamic certificate preservation and invalidation | 09 | Revision-safe correctness with explicit coverage |
| 11 | Dynamic pilot and workload-adaptive comparison | 10 | Matched comparative evidence, costs fully counted |
| 12 | Compact representation and isolated memory study | 11 | Semantics unchanged, measured memory |
| 13 | External networks and site inventories | 12 | Licensed, versioned, validated integration |
| 14 | Frozen confirmatory computational campaign | 13 | Reproducible results and limitations |
| 15 | Transportation resilience and optional reliability validation | 14 | Explicitly scoped application claims |
| 16 | Manuscript, replication artifact and independent audit | 15 | Claims tied to evidence, no stale results |

Steps 05 and 04 may be separately authorized in either order after Step 03. Do not skip their dependencies. If an early research gate fails, pause later development and agree on a redesign or a narrower paper with the user. Steps 13–16 may be subdivided by network, campaign or deliverable; this is deliberate.

---

# STEP 00 — Audit, freeze, and archive all original results

**Objective:** protect the scientific history before making algorithmic changes.

### Actions

1. Inspect repository root, current branch, commit ID, `git status --short`, tags, tracked/untracked experimental artifacts, Git LFS, symlinks, submodules, current Python/SUMO versions, and existing archive conventions. Record facts; never assume the previous reviewed commit is still HEAD.
2. Inventory historical `results/` (raw/compact records, generated figures, tables, receipts, logs, failed runs, invalidated comparisons), `configs/` (sealed protocols and amendments), relevant `docs/`, paper source and existing rendered manuscript, and reproduction commands/scripts. Identify machine-local archives referenced by the repository. Do not pretend that unavailable raw archives were copied.
3. Create a **root-level `archive/` directory** using a noncolliding versioned subdirectory, e.g. `archive/dart-ev-v1/<short-commit>/`. Reuse an existing compatible archive if one already exists; never overwrite it. Do not recursively archive `archive/` itself.
4. Copy historical results and their metadata into the archive with original relative paths. Keep the archived source state recoverable by exact Git commit, and record its dirty-tree status. If permitted and needed, preserve a patch or explicit file snapshot for scientific files not present in the commit. Do not accidentally include secrets, credentials, personal data, caches or redistributability-restricted files in a publishable bundle. Local-only archives can be documented separately.
5. Generate `ARCHIVE_README.md`, `manifest.json` (relative path, byte count, SHA-256, original path, status and origin), and a verification utility or documented checksum command. Check file counts and verify hashes against original files. Use streaming hashing for large files. Never rely solely on filename matching.
6. Prefer a full local copy of existing results where feasible. For very large machine-local archives, record exact known path, size/hash if accessible, reason not copied and retrieval instructions; mark missing data `MISSING/UNVERIFIED`. If disk space is insufficient, stop before destructive changes. Do not use symlinks as the only archive copy of mutable evidence.
7. Preserve the existing reproducibility entrypoints and file layout until archive verification passes. The archived release must be recoverable at its original relative paths using the documented commit and archive contents. Make the archive the historical authority; keep legacy active copies only as needed for reproducibility. Place all new/corrected work in a distinct versioned namespace, such as `results/v2/`. Do **not** move or remove original paths until dependencies are mapped and a safe migration has been explicitly authorized. No old results may be overwritten by v2 runners.
8. Add the archive policy to `docs/research_v2/ARTIFACT_MANIFEST.md`. If the repository uses Git LFS or large local archives, document what is tracked, what is external, and what may be publicly redistributed. Do not automatically add large files to Git.
9. Create the research ledger from Section 0.2 and record `STEP 00` evidence.

Suggested layout (adapt to actual files):

```text
archive/
  dart-ev-v1/
    <commit>/
      ARCHIVE_README.md
      manifest.json
      results/          # exact historical paths, including negative results
      configs/          # frozen protocols/amendments
      docs/             # model, evidence and provenance documents
      paper/            # historical manuscript and available figures/PDF
      reproduction/     # entrypoint inventory, environment, source commit
results/
  v2/                   # new versioned outputs only
    baseline_corrected/
    pilot/
    confirmatory/
    verification/
    tables/
    figures/
docs/research_v2/
```

### Acceptance gate

- Archive exists on disk and verified hashes match the original accessible artifacts.
- Archived commit and any dirty/untracked scientific material are documented.
- Known missing raw data and restrictions are disclosed.
- Historical invalidated and failed records are preserved.
- No original evidence was destroyed; old reproduction paths remain usable or a verified restore procedure exists.
- `STATE.md` names Step 01 as next, but does not start it.

**STOP.**

---

# STEP 01 — Repair reporting, aggregation and timing defects

**Objective:** fix known defects without altering sealed historical evidence.

### 01A. Mixed-horizon compression aggregation

Inspect `release_figures.compression_stats()`, `package2_campaign.py` aggregation and `release_publication.py` consistency checks (and other downstream consumers). The reviewed versions aggregated by `S` without filtering `budget_s`, while the main table described a 300 s horizon.

- Make the primary aggregation explicitly parameterized by horizon, time step, `k`, status, site-placement identity and any other relevant profile dimension. Default to the intended 300 s panel only if documented. Apply the same selection to label counts, reductions, timings, reachable-site statistics, hypothetical counts, and denominators.
- Report 600 s sensitivity separately. Correct counts expected from reviewed raw records: 300 s has six rows per S in {3,10,25,50,100}; 600 s has three rows each at S=3 and S=25. Verify the checkout instead of hard-coding these counts.
- Historical reference check: at 25 sites, 300 s median reduction ≈37.97%; 600 s ≈78.70% (one placement, three timing repeats). At 3 sites, 300 s 0%, 600 s ≈0.0135%. The 100-site 78.76% headline is unaffected. Label-count medians and median paired ratios must not be conflated with ratios of medians. Distinguish placement diversity from repeated timing.
- Update all new-version summary, table, figure, caption, and consistency-check generators. Generate outputs under `results/v2/baseline_corrected/`; preserve the old raw records and old summary unchanged in the archive. Add a documented correction note with old/new values and hashes.
- Add regression fixtures where two horizons have different reductions, ensuring the primary panel cannot mix them. Test that summary and publication generator select identical records and match expected counts.

### 01B. Origin-scaling service and timer audit

Inspect `origin_scaling_job()` and `ExactAdapter` preparation timing. The reviewed code times adapter construction within `_ms(started)` and then adds `demand._prep_ms`; verify whether this duplicates preparation. Fix only if confirmed; document the actual boundary. Collect outputs from both methods and explicitly compare equivalent ranked thresholds (and site/witness semantics when the service calls for them). Add a failing-mismatch test and a timer-accounting test with injected or controlled clock where practical.

- Do not fabricate a corrected timing from insufficient raw data. Reuse raw component measurements only when they identify the relevant costs exactly. Otherwise mark affected origin-scaling timings `REQUIRES_RERUN` and request a small rerun after the harness is verified.
- Distinguish completed jobs from explicit comparisons. Use “all 114 jobs completed, with zero mismatches in the executed comparisons” only if that wording remains true in the checked release.

### 01C. Existing multi-k analysis and manuscript quarantine

Extract already deposited k values (reviewed: 1,2,3,5,10,25 where applicable). Compute per-profile `L_k = Σ_x min(k,S_x)`, `L_all = Σ_x S_x`, and `ρ_k = 1 − L_k/L_all` when denominator > 0, with explicit conventions for empty graphs. Test observed counts against this identity where full per-state counts exist; do not infer a distribution from summary medians. Separate horizon and placement. Do not rerun merely to obtain already available metrics.

Mark the old manuscript as historical/stale in the v2 ledger. Identify obsolete claims and figure paths. Do not rewrite the final v2 paper yet; create a correction register. Preserve old manuscript as an archive artifact. In particular, never carry forward invalidated unequal-service speedups or old figure references as current evidence.

### Acceptance gate

- Mixed horizons demonstrably separated in all corrected consumers.
- Original raw data and historical manifests unchanged; v2 manifests regenerated and verified separately.
- Origin-scaling timing issue confirmed/fixed or rejected with evidence; comparison assertions added; rerun needs clearly marked.
- Existing multi-k evidence analyzed with transparent denominators and limitations.
- Targeted regression tests pass; report any unrelated failing tests.

**STOP.**

---

# STEP 02 — Re-establish exact baseline and independent correctness oracle

**Objective:** make original DART-EV a trustworthy reference for the new algorithm.

1. Inventory existing tests, exactness scripts, correctness receipts, reproduction commands and environment locks. Run the feasible baseline test suite; distinguish existing failures from new failures. Verify clean regeneration of corrected compact evidence if feasible, and log the exact command/environment.
2. Write a versioned service contract covering ranked values, retained-site identities, tie policy, exact per-site requirements for retained sites, known-charge feasibility, witnesses, empty results and resource limits. State which comparators offer which service.
3. Build or strengthen an **independent tiny-instance oracle**: exhaustive DAG path enumeration and/or direct forward simulation over every integer starting SOC in small capacities; apply `b' = min(C, b-d)` and check reserve after each ordered sample. Do not call the compiled inverse or optimized index inside the oracle. For larger tractable graphs, retain independent direct-inverse all-site DP and forward/demand references.
4. Compare existing compressed and all-site results, direct inverse and forward oracle. Include adversarial positive/negative demands, saturation, reserve boundaries, very large integer demands where applicable, no-op revisions, deletions/insertions, terminal edits, alternative paths to the same site, ties, unreachable sites, invalid input and caps. Assert witness replay and exact retained-site thresholds when supported.
5. Freeze a reference test corpus and stable seeds (development vs holdout). Record actual test counts and any skips. Preserve the exact original DART-EV source semantics. If a baseline bug is found, add a minimal reproducer and a separately documented correction; do not change archive contents.

### Acceptance gate

Independent oracle agreement on the chosen small-case corpus; reference service contract and environment documented; no new unexplained regressions; old test and receipt history preserved.

**STOP.**

---

# STEP 03 — Literature audit and formal problem contract

**Objective:** define a precise problem and research gap before implementation. Do not claim the invention of adaptive discretization, dynamic top-k indexing, resource profiles or lazy incremental search.

### Literature to investigate

Use official publisher pages, DOI records, author preprints and full texts where available. Verify titles, authors, dates, DOI and accessible source before citing. Mark `ABSTRACT_ONLY` or `FULL_TEXT_UNAVAILABLE` if appropriate. Do not infer detailed theorem statements from abstracts.

| Starting point | Why it matters |
|---|---|
| He, Boland, Nemhauser & Savelsbergh, *Dynamic Discretization Discovery Algorithms for Time-Dependent Shortest Path Problems*, DOI `10.1287/ijoc.2021.1084` | Certified partial time expansion and convergence |
| Pottel & Goel, *Scheduling activities with time-dependent durations and resource consumptions*, DOI `10.1016/j.ejor.2021.11.032` | Time-dependent resource use and EV route evaluation; compare fixed activity sequences vs alternative routing |
| Baum et al., *Consumption Profiles for Electric Vehicle Route Planning*, DOI `10.4230/LIPIcs.SEA.2017.19` | Battery-dependent consumption profiles and resource algebra |
| Rajan et al., starting-charge/buffer maps, DOI `10.4230/OASIcs.ATMOS.2021.11` | Minimum initial-charge accessibility |
| *Efficient Top-k Nearest Neighbors Search in Dynamic Road Networks*, ICDE 2026, candidate DOI `10.1109/ICDE65706.2026.00146` | Closest dynamic distinct-object indexing comparator; obtain full text before asserting a difference |
| Ahmadi & Jalili, energy-optimal profile routing (AAAI 2026; verify final record; preprint `arXiv:2512.01331`) | Modern energy-profile / A* search and dominance |
| Lifelong-GLS and Adapton | Lazy edge evaluation, incremental planning, dependency tracking |
| EV robust/stochastic routing and conformal risk control | Distinguish deterministic certificate from statistical reliability |

Create a table of each paper's actual objective, model assumptions, dynamic update type, state representation, resource semantics, output (one route vs distinct-site thresholds), proof guarantees, complexity, evaluation and exact distinction from DART-EV-Cert. Search for more recent or closer work if internet access is available; otherwise explicitly log the literature-access blocker and do not invent a first-ever claim. A gap remains a hypothesis until the comparison is substantiated.

### Formal reference model (initial scope)

- Finite causal DAG `G*(θ,D)` under deterministic forecast revision `θ`, fixed absolute departure/issue grid and deadline `D`, fixed capacity `C`, reserve `r` and fixed energy quantization. Initial target: 1 s reference time and 0.1 Wh integer ticks; confirm current model contract. Restrict to the same legal transitions and terminal semantics as original DART-EV.
- State includes every component necessary to define future transitions and resource costs; do not merge states with incompatible velocity/location/forecast context. No added waiting or charging unless separately modeled and proved. Time advances strictly in the fine reference graph.
- Site IDs are distinct physical destinations, not connector counts or terminal-state IDs. A site may occur at multiple states. At a valid terminal, threshold is `r`; unavailable sites are ineligible. Unreachable threshold is mathematical `+∞`, represented by the existing explicit sentinel or a well-defined typed representation.
- Each movement has ordered signed energy samples. For downstream `q` in `[r,C]`, a single sample `d` induces `F_d(q)=max(r,q+d)` if `q+d<=C`, else `∞`. `F_d(∞)=∞`. Compose in reverse traversal order; preserve intermediate reserve and saturation. The current compiled `(shift,floor,cutoff)` form may be reused.
- Recurrence for destination `s`: `R_s(v) = min(T_s(v), min_{(v,w)} F_(v,w)(R_s(w)))` on the reference DAG. Rank **distinct site** thresholds; ties handled deterministically or by the documented equivalence policy.
- The general top-k theorem assumes a finite DAG, totally ordered scalar domain with infinity, monotone arc requirement maps, infinity preservation, and actual witness-realizability assumptions. Generalizing notation alone is not sufficient novelty; no vector-resource or scenario-wise truncation guarantee follows automatically.

Specify three query services in `docs/research_v2/PROBLEM_CONTRACT.md`:

1. Exact top-k ranked thresholds plus valid witnesses for finite returned ranks; distinguish exact retained-site values from mere feasible witness costs.
2. Certified approximate rank thresholds (intervals, tolerance in ticks and explicit witnesses for finite upper bounds). Do not claim a site identity or per-site approximation guarantee solely from rank intervals.
3. Known-charge decision: at least j distinct modeled alternatives, certified insufficient, or unresolved.

Separate all three guarantees from continuous-time/real-world feasibility. Preserve explicit `RESOURCE_LIMIT`, `UNRESOLVED`, and `CERTIFIED_UNREACHABLE` or equivalent statuses. Exact means exact relative to the specified finite reference model.

### Acceptance gate

Problem contract versioned and independently reviewable; literature matrix has verified sources or explicit blockers; no unsupported novelty claim; mathematical units, ties, terminals, deadline, witnesses and status semantics fixed.

**STOP.**

---

# STEP 04 — Build strong equivalent-service baselines and a fair harness

**Objective:** ensure that any later performance gain is scientifically interpretable.

### 04A. Selectively invalidated demand cache

Start from existing `DemandDrivenBackward` and inspect its revision-wide cache clear. Implement a separate comparator with memoized exact top-k rows computed on demand. Track dependencies on all evaluated outgoing choices, terminal eligibility and recursively relevant child rows, including alternatives that did not win. Support arc/terminal insertion, deletion, rewiring, and newly reachable states. A cached row is valid only if its complete dependency assumptions remain valid. Use conservative invalidation and recompute on query; do not give it free access to DART-EV's maintained rows.

- Track cost of dependency storage, dirty marking, invalidation, lazy recomputation and memory.
- A cached parent must become dirty when a dependency may change, even if a child was not previously in the winning route. For unsupported changes, explicitly invalidate more broadly or rebuild; never return stale answers.
- Test mixed revisions and compare every requested result with full rebuild/independent oracle. Verify no-op semantics.

### 04B. Bounded snapshot cache

Implement a fair baseline for repeating forecasts: cache exact query results or reusable state under a complete semantic graph/forecast/terminal/origin/deadline/units digest, with a declared memory or entry budget and eviction policy. Count digest generation, lookup, graph maintenance/recreation, miss computation, eviction and storage. Identical-looking forecast events are not identical snapshots unless their complete semantic inputs match. No future revisions may be precomputed.

### 04C. Benchmark harness

Keep original uniform-grid incremental DART-EV, full compressed rebuild, sparse all-site index, existing maintained demand, forward/demand reference, selective cache and bounded snapshot cache. Introduce a strong exact query-oriented A*/label-setting comparator if its service can be matched; if not feasible, document why and scope the claims.

- Every timed method receives equivalent legal inputs, requests, distinct origins, forecast sequence, threshold tolerance and witness service. Do not compare a threshold-only method against full witness reconstruction without a separate panel.
- Count cold initialization, graph/forecast preparation, query, update, certificate validation, reconstruction, switching costs and total lifecycle. If forecast generation is common and intentionally excluded, report its cost separately and apply the same boundary to all methods. No imputed timings or double-counted prep. Report preprocessing shared vs per-method explicitly.
- Use randomized or counterbalanced method order and fresh processes for isolated memory. Log versions, seed, machine, CPU/memory, thread count, timeout and resource cap. Measure wall clock with a suitable monotonic timer.
- Independently compare outputs outside timed regions, with a declared validation boundary. Keep mismatches and failures. Report paired per-run ratios, medians by workload, scenario-level variation and counts; timing repeats are not independent traffic scenarios.
- Start with tiny fixtures and one smoke lifecycle. No large campaign in this step.

### Acceptance gate

Selective and snapshot caches match reference results across adversarial revisions; no hidden future knowledge or free reuse; timer-accounting tests and equivalent service checks pass; benchmark schema includes all relevant costs and failure statuses.

**STOP.**

---

# STEP 05 — Prove the static certification method before coding the solver

**Objective:** construct sound bounds on the reference model and a refinement mechanism with a precise correctness argument. Start with lazy fine-grid generation, not speculative arbitrary time coarsening.

### 05A. Formalize the two-sided bounds

For each site `s` and request state `x`, maintain `L_s(x) <= R*_s(x) <= U_s(x)` in the extended ordered resource domain. `R*` is the true finite-reference threshold. A lower bound must represent every potentially feasible reference route. A finite upper bound must have an actual legal fine-reference witness with an independently evaluated minimum starting resource (or a validated feasible resource upper bound with that distinction stated).

Sort distinct-site bounds to obtain `L_(j) <= R*_(j) <= U_(j)`. Include infinity for missing ranks. Establish the proof of monotonicity of order statistics, not an assumption about identity correspondence between the lower and upper rankings.

Service criteria:

- **Known-charge decision for j alternatives:** if `b < L_(j)`, certify insufficient modeled charge; if `b >= U_(j)` and `U_(j)` is finite, certify at least j distinct feasible witnessed sites. Otherwise unresolved. Validate `b` in `[r,C]`.
- **Exact ranked vector:** for each requested rank, equal finite lower/upper bounds, or a proof that the lower bound is infinity for missing ranks. Equality only at rank k certifies that rank, not all earlier ranks.
- **Tolerance vector:** each required finite rank has a finite interval of width at most `epsilon` ticks; missing ranks must be separately certified. Do not subtract infinity. Return unresolved when a finite lower bound and infinite upper bound cannot be resolved under budget.
- **Site-set certificate:** a sufficient strict separation condition for set K is `max_{s in K} U_s < min_{s not in K} L_s`. Allow valid ties under the reference policy; never claim unique site identities from rank equality alone. For exact top-k with k finite witnessed distinct upper-bound sites, prove that rank-wise equality for all k forces each selected site's witnessed threshold to be exact (their true requirements are individually <= witnessed values, and the sum of the k smallest true requirements cannot exceed the sum for any selected k sites). Address the case of fewer than k reachable sites separately. Approximate ranks do not automatically give per-site epsilon guarantees; expose those separately if required.

### 05B. Lazy frontier relaxation

Let `H` be a materialized subgraph of the fine reference graph, with some states expanded and others unexplored. An expanded state must include every legal fine outgoing transition and all terminal eligibility, or explicitly account for every omitted transition in the relaxation. Merely sampling its outgoing edges does not establish a lower bound.

- Use exact inverse maps on fully evaluated movements.
- For every unexplored frontier state `v`, add optimistic terminal possibilities for every site that might be reachable from v before D. For the minimal safe version, include every eligible site and a lower requirement of `r`. A conservative site-specific reverse travel-time bound can exclude a site only after proving its admissibility under the exact fine clock and terminal rules. Inspect existing `OnlineFootprint.grid_geometry()` for safe reuse.
- Do not count synthetic frontier placeholders as new site identities. Repeated virtual labels belonging to the same site must merge by site before top-k selection. Consider bitsets or lazy sets to avoid enumerating many sites, but prove that this representation does not omit relevant identities or invalidate ranked bounds.
- The upper-bound graph consists only of real evaluated states, legal edges and valid terminals; no virtual frontier edges may be used as witnesses. A coarse-grid route may seed an upper witness only after replaying its exact fine-reference movements and clock; if replay fails it provides no bound.
- Every fine-reference path either remains inside the materialized graph or first reaches an unresolved frontier. Replacing its true remaining suffix by an optimistic requirement cannot increase the required resource along the exact prefix, by monotonicity. Conversely, restricting to real materialized paths cannot lower the optimum. Write the full argument, including distinct-site ranks and unreachable cases.

### 05C. Refinement and termination

Choose a deterministic frontier-selection rule that expands at least one unresolved state or otherwise resolves one pending transition whenever the certificate is not yet complete. Start with a simple priority rule based on optimistic relevant candidates, but ensure progress even if the chosen relaxed top-k witnesses do not identify an unresolved site directly. Avoid repeatedly evaluating the same immutable fine state for one revision. Preserve coverage for alternatives not currently winning. A global fallback can expand any remaining reachable frontier if the heuristic fails to make progress.

Prove that finite unrestricted refinement reaches the fine reference model or stops earlier with a valid certificate. In the worst case, full expansion may be necessary. Resource caps yield unresolved/resource-limit outcomes; they do not establish infeasibility. Prove or test that refinement can be implemented to make lower bounds nondecreasing and upper bounds nonincreasing for a fixed forecast; if the chosen bound generator is not nested, retain only previously valid bounds and handle versioned dependencies explicitly.

### 05D. Generalized resource theorem

Write a proof of exact distinct-terminal top-k truncation under monotone scalar requirement maps that preserve infinity, with a finite causal DAG. Explain why k distinct competitors remain no worse after a common monotone prefix, and why ties may change selected identities. State witness-realizability assumptions separately. Do not claim arbitrary multidimensional dominance, stochastic top-k exactness, or a new general dynamic-programming paradigm.

### 05E. Counterexample catalogue

Write explicit minimal counterexamples (with expected values) for:

- coarse time rounding changing future forecast bins so a coarse graph can be better or worse than the fine graph;
- net energy sum hiding a reserve breach before regeneration;
- battery saturation discarding regenerated energy;
- lower-bound frontier that accidentally omits a site or counts the same site twice;
- equal kth bounds but unresolved earlier rank;
- invalid upper witness with an imaginary optimistic transition;
- ties with different valid site IDs;
- a resource-limited run misclassified as unreachable;
- an abstract temporal block creating a cycle despite the fine reference being a DAG.

Write `proofs/certification_static.md` (or a matching repository documentation path), including assumptions, propositions, proof arguments, counterexamples, unresolved questions, and proof-to-test traceability. A proof draft is not a verified theorem just because it was generated. Review each argument explicitly before accepting the implementation design.

### Acceptance gate G1

A coherent proof draft with all key assumptions, no known counterexample to its stated guarantees, explicit status/tie/witness semantics and a concrete oracle test plan. If coverage or termination remains unproved, stop and narrow the design. Do not implement an unproved coarse-graph relaxation as certified.

**STOP.**

---

# STEP 06 — Implement a minimal certified lazy fine-grid solver

**Objective:** build the smallest working implementation of Step 05, reusing the verified energy algebra and exact reference semantics.

Suggested package layout (adapt rather than reorganizing the existing code unnecessarily):

```text
src/dart_ev/
  incremental/              # preserved original exact reference
  certified/
    contracts.py            # request, units, status and certificate types
    reference_model.py      # pure fine successor/terminal interface
    frontier_bounds.py      # optimistic unknown suffixes
    witness_bounds.py       # real witness evaluation
    lazy_expansion.py       # materialization and expansion bookkeeping
    rank_certificates.py    # rank and known-charge decisions
    refinement.py           # deterministic refinement policy
    resource_envelopes.py   # Step 07, not implemented prematurely
    certificate_checker.py  # Step 08
    dynamic_repair.py       # Step 10
  comparators/              # matched-service baselines (or existing location)
```

Implement only the modules needed for this step. Do not create empty placeholder packages for speculative later features merely to inflate the architecture.

### Implementation order within this step

1. Define typed reference interfaces: initial state(s), stable state ID, time layer, revision identity, eligible sites, exact successor and terminal generator, arc/sample IDs, resource domain and deadline. Ensure successor evaluation is lazy rather than covertly building the whole fine graph in an adapter. Test against the existing full fine expansion on small cases.
2. Define result/certificate structures with request digest, model/revision digest, rank intervals, site IDs and witness IDs, status, number of materialized/expanded states, generated movements, frontier assumptions, iteration count, and timings. Separate unknown, infinity, and finite values explicitly; preserve units.
3. Create an exact materialized subgraph and frontier bookkeeping. Track complete expanded-row coverage; an expansion moves frontier state to expanded, adds all legal successors and their required metadata, and handles terminal availability.
4. Compute lower-ranked bounds with virtual site terminals at unexpanded frontier states. Compute upper-ranked bounds with only real legal paths. Reuse existing exact DP where suitable, but do not mutate the original solver's meaning or allow virtual arcs to leak into witnesses. Start with rebuilding bound indices after each refinement if that keeps the proof simple. Later incremental reuse is a separate ablation.
5. Implement a deterministic refinement loop with exact, tolerance and known-charge modes; honor time/state/movement/memory budgets. Return an explicit unresolved interval when stopped; never fabricate a finite upper bound. Track why refinement stopped.
6. Implement upper witness reconstruction and replay against the reference successor generator. Validate distinct site identities and legal time transitions. A route replay must check every energy sample at the claimed initial charge and deadline.
7. Unit-test individual components, then run exhaustive tiny-DAG and random signed-energy comparisons with Step 02 oracle. At each refinement iteration assert lower <= exact <= upper for every applicable rank, finite bound monotonicity if promised, no incorrect known-charge decision, and exact witness validity. Log reproducible seeds and minimized counterexamples.
8. Smoke-test one small real-model request if the reference graph is tractable; no large campaign.

### Required public API semantics (illustrative, adapt names)

```python
solve(request, *, mode, epsilon_ticks=0, starting_charge=None,
      max_expansions=None, max_seconds=None) -> CertifiedResult
```

`CertifiedResult` must be honest even when it cannot finish. It should include status, lower/upper bounds, valid distinct witness routes where available, units, reference revision and diagnostic counters. Report `exact` only when the complete requested service is certified. A correct known-charge decision does not imply exact numerical thresholds.

### Acceptance gate

Static minimal solver passes independent oracle comparisons including every intermediate bound; full refinement reproduces the reference results on tractable inputs; capped queries remain valid unresolved results; no implicit full graph build or hidden unsupported assumptions.

**STOP.**

---

# STEP 07 — Develop stronger admissible resource and temporal envelopes

**Objective:** improve weak reserve-only frontier bounds without compromising certification or precomputing the full fine graph.

This is the key research hypothesis, not a predetermined successful optimization. Keep the minimal Step 06 solver as an ablation and fallback.

### 07A. Compact optimistic inverse envelope

For a finite family of fine movement variants with inverse map

```text
F_a(q) = max(f_a, q + h_a)  if q <= c_a
         infinity          otherwise
```

consider

```text
f_lower = min_a f_a
h_lower = min_a h_a
c_upper = max_a c_a
F_lower(q) = max(f_lower, q + h_lower)  if q <= c_upper
             infinity                 otherwise
```

for downstream resource in `[r,C]`, with infinity preserved. Exclude all-infeasible variants from parameter reduction (or use an explicitly proved representation); if every variant is infeasible, the envelope is infeasible. Prove `F_lower(q) <= F_a(q)` for every represented variant: when `F_a(q)` is finite the relaxed floor/shift are no larger and relaxed cutoff is no smaller; otherwise the inequality is automatic. Verify finite outputs lie in the valid domain or explicitly normalize only in a proved safe way. Preserve integer arithmetic and signed energy semantics. Use property tests over every small-domain q, including saturation, very large shifts, infeasible cutoffs, and tied variants.

This envelope may combine favorable parameters that never coexist. That is acceptable for an optimistic **lower** bound, never for a real witness. It is a candidate mathematical construction, not proof of a novel or efficient algorithm. If useful, compare with a tighter pointwise minimum of monotone variant maps, but account for representation and evaluation complexity.

### 07B. Temporal and reachability coverage

A valid energy envelope does not automatically create a valid temporal relaxation.

- Represent every possible concrete fine successor (including newly reachable states and deadline/terminal transitions) by an admissible abstract transition or explicit frontier alternative. If grouping states into time intervals, prove a mapping from every fine path into a relaxed path and that relaxed costs are optimistic. Do not assume that 5 s rounding is a lower or upper bound on 1 s.
- Maintain time order. A merged temporal block can create intra-block edges/cycles; either use an independently proved solver for that abstraction or avoid merging until a valid causal construction is available. The safe initial approach uses fine DAG states plus summarized frontier suffixes, not a cyclic coarse quotient.
- Safe travel-time lower bounds may exclude a site if even the optimistic fastest legal travel time exceeds the remaining fine-reference time. Treat time and energy coupling conservatively. Explicitly handle terminal approach lengths and clock rounding conventions.
- Investigate deriving interval envelopes from forecast bin structure, analytic extrema, known physical parameter ranges or cached repeated movement variants. If finding an envelope requires evaluating all fine movements, count that work; do not claim materialization savings while moving the same work into preprocessing.
- Do not use an unproved nonnegative shortest-energy heuristic with negative signed energy/regeneration. A net-energy sum is not a substitute for the reserve-preserving transformation. Any stronger bound needs a written admissibility argument and oracle testing.

### 07C. Compare candidates

Implement the simplest safe improvement first (e.g. site-specific optimistic reachability), then one resource-aware envelope. Each candidate must have a documented proof, exhaustive tiny-domain tests, property tests and a paired smoke comparison. Measure lower-bound tightness, materialized states, evaluated movements, preprocessing time, memory and total time. If an envelope is sound but weak/expensive, preserve the negative result and retain the baseline relaxation.

### Acceptance gate

No bound violations under independent oracle tests; coverage proof for actual used abstraction; measured cost and gap improvements or a clearly documented negative finding. Do not promote a candidate to default merely because it sounds more advanced. If tighter bounds fail, use the safe minimal solver and revisit the research scope before major experiments.

**STOP.**

---

# STEP 08 — Independent certificate checker and adversarial verification

**Objective:** verify certificates without trusting the solver's internal optimized state or status flags.

1. Define a versioned certificate serialization format with model digest, revision, request, reference step, units, k, tolerance, claimed status, expanded row coverage, lower-bound derivation/assumptions, frontier site coverage, upper witnesses and relevant transformation parameters or proof references.
2. Implement an independent checker that regenerates/validates legal expanded successors and terminals, verifies sound frontier/abstract coverage and admissible envelope membership, independently evaluates signed-energy upper witnesses, checks distinct identities, recomputes or verifies ranked bound derivations, and validates the exact/tolerance/known-charge claim. Reject stale revision/model digests. Do not merely compare solver-generated numbers to solver-generated hashes.
3. Identify the trusted computing base: forecast model, successor generator, input data, bound construction lemmas and checker. Where code is shared, state what is not independent. Use the exhaustive direct-forward oracle on tiny instances to catch shared-model errors.
4. Measure checker overhead separately and include it in any certified end-to-end service comparison. Do not promise a sublinear checker before demonstrating it. If verifying frontier coverage requires full enumeration, document that limitation and investigate a checkable structural bound; do not claim independently certified large instances based only on a self-issued receipt.
5. Mutation tests: alter a witness sample, time, site ID, rank, bound, cutoff, terminal status, model digest, revision, frontier coverage, distinctness, tolerance, or resource-limit status. Ensure corrupted certificates are rejected. Include a syntactically valid but false optimality claim.
6. Adversarial corpus: random causal graphs, all tiny SOCs, random graph revisions, worst-case dense reachable sites, many tied thresholds, missing ranks, saturation, newly reachable paths, and unknown suffixes. Use seeded property-based tests and minimize failures. Verify the checker cannot accept a false exact or known-charge claim. Distinguish false rejection from false acceptance.
7. Report actual coverage and test counts. Archive fixture seeds and minimized failing examples. A theorem is not empirically proven; tests complement the proof.

### Acceptance gate

All honest small-instance certificates validate and agree with independent reference; no known false accepted certificates; malformed/stale/tampered certificates are rejected; checker limitations and measured overhead documented. Any false acceptance blocks further certified performance claims.

**STOP.**

---

# STEP 09 — Static scalability pilot and research go/no-go

**Objective:** determine whether certified refinement solves a real computational bottleneck before implementing dynamic repair.

Create a small predeclared pilot manifest in `configs/` or the existing protocol system. Start with tractable reference instances: tiny synthetic graphs and a small set of Casablanca requests with 300 s/600 s horizons and 1 s reference where feasible. Select a few distinct origin counts, site sets and k values; do not run a huge Cartesian product.

Compare:

- full fine-grid exact reference / full compressed build;
- exact maintained or on-demand fine-grid search (where appropriate);
- minimal lazy frontier solver;
- resource-aware envelope solver;
- optional coarse-grid DART-EV as an **approximate model comparison**, not an exact-reference baseline unless its outputs are verified against the same model.

Measure exact mode, known-charge mode and tolerance modes (e.g. 0, 10, 25, 50, 100 Wh, converted explicitly to ticks). Record cold preprocessing, graph and movement evaluation, refinement, witness generation, certificate checking, total runtime, memory, state count, frontier count, evaluated movement count, initial/final gap, fraction unresolved, and failures. Compare materialized-state fraction only when the reference state-count denominator is actually known; otherwise report absolute counts and reference failure.

Use fresh processes for memory measurements, identical resource limits and fixed service definitions. Compare within the same fine-reference semantics. Preserve all instances, even when adaptive search expands the full graph or is slower.

### Acceptance gate G2 (research decision, not a forced result)

- Mathematical validity remains mandatory.
- Review the pilot to see whether there is meaningful reduction in graph/movement work or useful early decision certification under realistic inputs, after preprocessing and checker costs.
- If savings are not meaningful, do not hide them and do not move directly to a major campaign. Document the failure mode (weak frontier bounds, site explosion, expensive envelope creation, repeated DP, checker cost, etc.) and propose one focused redesign. The user decides whether to iterate Step 07/09, pivot, or retain a narrower exact algorithm paper.
- Record the gate decision and supporting measurements in the ledger. No predetermined requirement to achieve a particular speedup.

**STOP.**

---

# STEP 10 — Certificate-preserving dynamic maintenance

**Objective:** retain valid bounds and witnesses across forecast/terminal revisions without blindly rebuilding all fine states.

Keep the fixed absolute reference grid, capacity, reserve and deadline in this first dynamic version. Do not conflate fixed-request forecast revisions with advancing physical time. Unsupported changes (new grid/deadline/capacity/position semantics) must trigger an explicit reset/rebuild or return unsupported status.

### 10A. Define revision semantics and proof obligations

For mathematically comparable revisions on a common reference state domain:

- Worsening-only: no new routes/eligible terminals, and retained transformations are pointwise no less demanding. Then new exact thresholds cannot decrease, so old lower bounds remain valid. Old upper witnesses must be revalidated; if they retain the old feasible resource costs, their bounds survive.
- Improving-only: old feasible paths/terminal opportunities are preserved and their transformations are pointwise no more demanding. Then old verified upper bounds remain valid under the stated path-preservation conditions; lower bounds may become invalid.
- Mixed edits, changed durations or rewired successor layers: do not infer monotonicity from “slower traffic”, “reopening”, or event labels. Revalidate/invalidate according to actual transition and resource changes. A speed restriction can reduce one energy component while increasing another.

Track dependencies for both upper witnesses and lower-bound certificates. A previous winning route remaining feasible is not proof of continued optimality: a previously inferior site/path may improve. Edits may change outgoing rows at unmaterialized states, create new successor states, enable terminals, or expose paths not in the old graph. Your invalidation scheme must cover those effects, not only current witnesses or materialized edges.

### 10B. Minimal safe dynamic implementation

1. Version every graph row, bound, envelope, witness and query result with its semantic dependencies and revision. Track stable state/arc/site IDs and exact request/model digest. No stale result may be returned after a revision.
2. Classify actual edit effects with a conservative, auditable method. Use old/new affected source rows, terminal edits and verified forecast-region metadata. If coverage cannot be proved, invalidate the relevant entire bound or reset to the minimal safe relaxation.
3. Revalidate affected real witnesses on the new fine model and repair upper-bound information. Keep legal unchanged witnesses only when dependencies prove validity. Handle arc deletion, rewiring, time changes and site ineligibility.
4. Revalidate or conservatively replace invalid lower bounds. For improving/mixed changes, ensure newly possible alternatives are represented. Use reverse dependency propagation or lazy dirty flags; include dependency discovery and validation costs.
5. After a revision, certify a query immediately if the surviving/new bounds already settle the requested service; otherwise refine only as needed. On resource limits return valid unresolved state. Never reuse an outdated exactness status.
6. Compare after each revision with fresh certified solver and full fine reference wherever tractable. Keep a static certified-without-reuse variant to isolate the benefit of dynamic maintenance.

### 10C. Revision-stable envelopes — central research hypothesis

Investigate an optimistic envelope defined over a documented family of forecast values, not just one snapshot. It may remain a valid lower bound across revisions that stay within the family, provided **both** resource transform and temporal successor/terminal coverage remain valid. Design a membership check that can be evaluated using interval/bin/event metadata or another proved safe summary. If membership is unknown, invalidate rather than assume.

Questions to answer:

- Can a revised forecast be proved to remain inside the envelope without evaluating every represented fine movement?
- How broad can the envelope be before it becomes too optimistic to certify useful queries?
- How many lower certificates survive genuinely non-repeating revisions?
- How much total work is spent on membership, discovery, dependency invalidation, witness revalidation and repair?

Prove the sufficient conditions for reuse. Prove rank-wise certification under the revised reference model. Do not claim that a generic update complexity proportional to the invalidated certificate count is sufficient: include cost of finding those certificates, affected arcs, new states, dependency edges and bound computation. A worst-case global rebuild may still be necessary.

### 10D. Mandatory dynamic adversarial tests

- Unchanged winning witness but previously omitted route becomes superior.
- Closure destroys an upper witness; opening creates a new best site.
- Newly reachable frontier/state absent in old materialization.
- Rewired successor times after duration change; mixed energy effects.
- Site enable/disable with same ID appearing at multiple states.
- All sites unreachable; fewer than k reachable; ties switch identities.
- No-op revision and returning to a prior snapshot without future knowledge.
- Revision inside an envelope and outside an envelope, including changed terminal coverage.
- Resource-limit interruption and stale certificate rejection.
- Multiple consecutive non-repeating revisions, followed by exact fresh comparison.

### Acceptance gate G3a

All dynamic certificates valid against the revised reference model; no stale certificate accepted; conservative fallback explicitly tested; invalidation coverage proof and dependency costs documented. A failure blocks Step 11.

**STOP.**

---

# STEP 11 — Dynamic pilot and optional workload-adaptive maintenance

**Objective:** establish whether dynamic certification adds value beyond static lazy refinement and stronger exact baselines.

Pre-register a small dynamic pilot. Include repeating restrictions/reopenings as historical continuity, but emphasize independently seeded **non-repeating** forecast revisions: vary affected road segments, incident durations, speed profiles, local/intermediate/broad scope, terminal eligibility and mixed conditions. Record actual changed arc fraction and affected-state fraction; these are not interchangeable. Keep forecast issue/deadline fixed for this version.

Use revision counts such as 1, 5, 10, 25, 50, 100 and query batches after the cold build and after each revision. Vary distinct queried origins and repeated queries within each revision; demand search may cache repeated queries, so do not assume every query is independent. Use matched exact and approximate services in separate panels. Report paired cumulative runtimes by prefix, not just total or maximum speedup. Compare all relevant Step 04 baselines, original DART-EV, static certified refinement, and dynamic certificate reuse. Include a bounded snapshot cache in repeating workloads. Count certificate validation and update discovery work.

### Workload cost model

For method M:

```text
T_M = B_M + Q_M,0 + sum_{j=1..m}(U_M,j + Q_M,j)
```

where `B` is cold cost, `Q_0` initial batch cost, `U_j` update cost and `Q_j` actual aggregate query/witness/checker service cost for revision j. Fit or summarize observed costs only on development workloads. Report empirical break-even under variable locality and query diversity. Avoid interpreting a constant-cost illustrative formula as a validated predictor.

### Optional substep 11B (only if user separately authorizes after pilot)

Develop an interpretable demand-adaptive policy between lazy/partial/eager maintenance or repair/rebuild. Maintain one exact service contract, count switching, tracking, eviction, memory and prediction overhead. Preserve the original adaptive repair/rebuild variant as a baseline if present. Do not assert universal dominance or competitive ratio without a fully specified online decision problem, assumptions and proof. The primary paper does not require this controller; selective invalidation and measured break-even are more important.

### Acceptance gate G3/G4

- Dynamic correctness and strong comparator fairness mandatory.
- Compare actual savings over static certified refinement and selective cache. Report certificate survival, new expansions, checking and invalidation overhead.
- If dynamic maintenance costs more than fresh refinement, document the result; investigate one focused correction or reconsider whether the paper should center on static certification. Do not force a favorable workload or quietly remove a comparator.
- Any adaptive controller is optional and must show its own costs and benefits under held-out workloads.

**STOP.**

---

# STEP 12 — Graph engineering and isolated memory evaluation

**Objective:** separate algorithmic savings from Python representation overhead.

Profile graph construction, state/arc dictionaries, samples, compiled inverse maps, adjacency, labels, frontier/site representations, certificate dependencies, and historical inactive-state accumulation. Identify the actual bottleneck with measured profiles rather than speculative rewrites.

Implement one representation improvement at a time (e.g. compact integer arrays/CSR for immutable topology, interned resource transforms, fewer duplicated samples, stable-ID tables or compact frontier site sets). Keep the readable Python reference. Preserve exact semantics and run oracle/regression tests after each change. If using Rust/C++/Numba or other compiled kernels later, apply comparable improvements to fair baselines or report separate language-level ablations. Do not present a language rewrite as mathematical novelty.

Safe removal of inactive states requires a proof that no live reference, dependency or witness remains invalidated and that future revisions can restore correct reachability. Prefer retaining correctness over aggressive garbage collection.

Run top-k, all-site, full graph-only, lazy/certified and baseline methods in **separate fresh processes** on identical reference inputs. Report peak RSS, retained storage, graph-only baseline, label/certificate bytes where measurable, memory after revisions and state accumulation. Distinguish label count from total RAM. Never attribute a process-wide high-water mark from a mixed-method process to a single method.

### Acceptance gate

Correctness unchanged; isolated memory methodology and actual measurements recorded; separate algorithmic, representation and language effects. If optimization fails to help, retain the negative result and simpler implementation.

**STOP.**

---

# STEP 13 — Integrate independent networks and credible site inventories

**Objective:** remove the single-network limitation without inventing field validation or ignoring licenses.

Start with one external network, preferably Ingolstadt (InTAS), then choose a third network only after verifying suitability. Candidate sources from the reviews (recheck current availability, versions and licenses before use):

| Source | Intended use | Starting URL / caveat |
|---|---|---|
| Existing Casablanca | Historical reference and regression | Existing repository; preserve provenance |
| InTAS Ingolstadt | External traffic/network scenario | `https://github.com/silaslobo/InTAS`, `https://zenodo.org/records/5176025`; SUMO version compatibility and license |
| German Federal Network Agency charger registry | Real registered locations | `https://bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/E-Mobilitaet/Ladesaeulenkarte/start.html`; check snapshot date and license |
| Monaco MoST | Different topology and possible elevation study | `https://github.com/lcodeca/MoSTScenario`; verify grade semantics, do not claim existing model handles grade |
| Luxembourg LuST | Additional synthetic mobility network | `https://vehicularlab.uni.lu/software/lust/`; SUMO upgrades may invalidate original validation |
| TAPASCologne | Larger computational stress test | `https://sumo.dlr.de/docs/Data/Scenarios/TAPASCologne.html`; quality and redistribution limitations |
| DIMACS road graphs | Clearly synthetic temporal/energy stress tests | `https://diag.uniroma1.it/~challenge9/download.shtml`; no native dynamic EV energy/charger data |
| VED / extended VED | Supporting vehicle-energy plausibility | `https://github.com/gsoh/VED`; verify actual EV subset, units and coverage |

Do not download/integrate a large source without the user's authorization. First prepare a dataset manifest containing exact source/version, date, license, permitted redistribution, file sizes, checksums, citation, preprocessing commands and known limitations. If access or license is blocked, log it and propose a permitted alternative, not fabricated data.

### Integration requirements

- Use the same documented legal-turn, road approach, duration, energy, terminal and time-grid semantics unless separately versioned. Validate graph topology, legal turn connectivity, origin edge constraints, terminal approach lengths, missing fields, disconnected components and units.
- Define a site-identity grouping rule: multiple charging connectors/EVSE at the same physical destination are not distinct independent sites. Document location grouping, snapping radius, access direction, route compatibility and unmatched/ambiguous entries. Report inclusion/exclusion counts. Registry location does not establish live operation, availability or capacity.
- Align network and charger snapshot dates where possible; disclose mismatch. If actual site inventory is small, use it as-is and separately label synthetic placement stress tests. Do not require 100 real sites by fabricating sites or treating connectors as independent.
- Generate independent traffic sequences without future information. Separate development, calibration and held-out evaluation. Document SUMO version conversion and validation changes; an open simulation is not automatically a physically calibrated EV dataset.
- Validate small reference queries against the independent oracle and full solver on each network. Verify route witnesses and data transformations. Retain all preprocessing scripts and metadata.

### Acceptance gate

At least one additional network integrated with documented permission, provenance, semantic compatibility and small-instance verification; third network selected or blocker documented. If external validation remains impossible, narrow geographic generalization claims. Do not claim real-world physical validation from simulation alone.

**STOP.**

---

# STEP 14 — Freeze and execute the confirmatory computational campaign

**Objective:** generate rigorous final evidence once development choices are fixed. This step requires explicit approval of the campaign plan and compute budget; subdivide into protocol approval, execution batches, and final analysis.

### 14A. Pre-register research questions

- RQ1: Are certified bounds and exact/known-charge decisions valid on a broad independent oracle corpus?
- RQ2: How much materialization, movement evaluation, time and memory are saved at equal exact/tolerance service?
- RQ3: How much work can be reused under diverse non-repeating revisions?
- RQ4: Where does certified/incremental indexing beat or lose to strong lazy and eager exact strategies?
- RQ5: Do the results generalize across networks and effective reachable-site distributions?
- RQ6 (application, Step 15): what charging redundancy/resilience analysis becomes computationally practical?

Pre-register seeds, scenario generation, held-out networks/scenarios, request sampling, model version, tolerances, baselines, inclusion criteria, resource caps, primary/secondary metrics, analysis and failure treatment before confirmatory runs. Do not adjust thresholds or discard unfavorable cases after seeing final results. Changes require documented protocol amendments and separate versioned campaigns.

### 14B. Candidate design space (not full Cartesian product)

| Factor | Candidate levels; select staged subset |
|---|---|
| Networks | Casablanca, one verified external network, optional third |
| Sites | Actual inventories; synthetic 3, 10, 25, 50, 100, 250+ where tractable |
| k | 1, 2, 3, 5, 10, possibly larger for outage analysis |
| Reference horizon | 5, 10, 15, 20, 30, 60 min subject to caps |
| Reference clock | 1 s initial target; additional grids separate reference models |
| Origins | 1, 4, 8, 16, 32, 64, 128+ where tractable |
| Revisions | 1, 5, 10, 25, 50, 100, optional 250/500 |
| Update locality | Local, medium, broad; actual changed fraction measured |
| Workloads | Repeating, non-repeating, no-op, terminal edits, mixed updates |
| Query services | Exact threshold-only; exact with witnesses; tolerance; known charge |
| Tolerance | 0, 10, 25, 50, 100 Wh converted to ticks |
| Traffic scenarios | Independent seeds and conditions; development vs test split |

Use a staged, stratified or fractional factorial design: small correctness panel, static scalability panel, dynamic lifecycle panel, dense-site compression panel, external-network panel. Avoid selecting combinations solely because they favor DART-EV. Use independently seeded traffic designs, and randomized/counterbalanced solver order within paired runs. Choose repeats based on pilot variance and feasible budget; label repeated timings separately from independent scenarios. Report raw records and all failures. Do not overstate P95/P99 estimates with tiny sample sizes; report sample counts and uncertainty.

### 14C. Required metrics and comparisons

- Correctness: per-rank bound violations, exact mismatches, retained-site exactness, witness replays, false accepted certificates, unresolved decisions and reference availability.
- Complexity: reference states when known, materialized and expanded states, evaluated movements, labels, site-reachability distribution, frontier size, dependencies, invalidated certificates, certificate survival, iteration counts.
- Timing: cold graph/preprocessing, update discovery, invalidation, recomputation, queries, witness reconstruction, checker, switching, total lifecycle and separate shared forecast generation.
- Memory: isolated peak RSS and retained storage; no label-count-to-RAM substitution.
- Scale: timeouts, resource-limit failures, completed jobs, numerical-reference-unavailable jobs. Compare methods under equal budgets; do not exclude failures from denominator without reporting them. Ratios only for matched completed pairs; completion rates reported separately.
- Statistics: paired per-scenario ratios and absolute times, medians/IQR, scenario-level bootstrap confidence intervals where adequate, cumulative prefix costs, sensitivity to site placement and update scope. Avoid treating correlated queries/repeats as independent observations.

Required ablations: full fine reference; original uniform-grid DART-EV; exact full rebuild; all-site DP; maintained demand; selective cache; snapshot cache where relevant; basic static lazy certification; tighter bounds; dynamic certificate reuse; optional controller; representation optimizations separately. Compare exact outputs to exact outputs. When oracle cannot construct a large graph, distinguish checkable certificate evidence from direct numerical comparison; do not count unavailable reference comparisons as successful equality checks.

### 14D. Required evidence artifacts

Versioned protocol and amendments, raw JSON/CSV records (including failures), data/seed manifests, code commit, machine/environment receipt, per-case comparison checks, analysis scripts, generated tables/figures and SHA-256 manifests. Record wall-clock boundaries and how shared data preparation is treated. Save only to a new noncolliding campaign ID under `results/v2/confirmatory/`. Do not rewrite old results or cherry-pick the best run.

Recommended figures: (1) bound gap vs materialized/evaluated reference fraction; (2) state/RSS/runtime vs horizon; (3) cumulative lifecycle and measured break-even across query/update regimes; (4) certificate survival and update cost vs locality; (5) compression vs reachable-site density and k; (6) paired external-network comparisons with resource-limit/completion rates. Label proposed/hypothetical visualizations separately from actual data.

### Acceptance gate G5

Campaign results reproducible from deposited records, all claims supported by actual matched comparisons, no known certificate violations, uncertainty and failures visible, external validity scoped to measured networks. If speedups or scalability targets are not achieved, present the actual findings and revisit paper scope. No universal target such as 10× speedup or 60 min horizon is a mandatory fabricated success condition.

**STOP.**

---

# STEP 15 — Charging-resilience application and optional reliability study

**Objective:** demonstrate transportation value from certified indexing without confusing deterministic mathematical guarantees with physical safety.

### 15A. Outage-resilient charging accessibility

Under the strictly defined model in which up to f distinct physical charging sites may be disabled, outages are known before route selection, and road transitions, travel times and energy costs are unaffected, the minimum starting resource to retain at least k reachable sites is

```text
R_outage(k,f,x,D) = R_(k+f)(x,D).
Delta_R(k,f,x,D) = R_(k+f)(x,D) - R_(k)(x,D).
```

Prove the elementary order-statistic result; handle insufficient sites, infinity and undefined premiums explicitly. Retain up to k+f distinct labels or query the corresponding certified rank. With certified rank intervals, derive safe premium intervals `[L_(k+f)-U_(k), U_(k+f)-L_(k)]` intersected with nonnegative values when both ranks are finite. Distinguish interval estimates from exact premiums. If the baseline requirement is infinite, do not subtract infinities.

- Validate on tiny scenarios by enumerating permitted outage sets and independently recomputing accessibility.
- Use actual site inventories and representative origin/departure samples to produce maps or distributions of modeled redundancy, critical starting SOC, resilience premiums and inaccessible regions. Explain which insights become feasible because of the scalable solver. Separate site geometry from live availability.
- Do not imply that distinct destinations have disjoint routes or independent power supplies. No guarantees for correlated road/charger outages, en-route discovery of failure, queues, charging capacity, multi-stop charging or adaptive policies. These are separate problems.

### 15B. Optional independently calibrated physical reliability experiment

Only if the user authorizes and suitable independent data exist: analyze reserve breaches, arrival-time errors and false-feasible decisions by rank and stress cohort. Preserve prior 56-trip and earlier validation records. Distinguish false feasibility from false infeasibility and evaluate positive backup-site cases.

Consider a separately versioned reserve buffer or a higher modeled reserve `r_eff = r + delta_E`; raising the reserve changes the reference problem and must be recomputed. A fixed extra departure charge does not automatically enforce an increased intermediate reserve under saturation. A deadline buffer is not automatically justified: the existing deadline-stress errors were false negatives. Investigate calibration before using it.

Use separate calibration and held-out test sets, frozen margin selection, paired/cluster-aware uncertainty and transparent sample sizes. Report joint deadline-and-reserve outcomes, risk/conservatism trade-offs and limitations. Do not call a confidence interval, expected-risk control, or deterministic numerical certificate a per-driver operational safety guarantee. Do not tune and test on the same observed failures. No field reliability claims based on SUMO alone.

### Acceptance gate

Outage metric implemented and verified for its explicit assumptions; application findings based on real measured/model outputs; physical reliability work completed honestly or marked deferred/blocked; no unsupported operational claims.

**STOP.**

---

# STEP 16 — Manuscript, reproducibility package and independent audit

**Objective:** produce a focused paper supported by the final verified evidence, not a manuscript that promises unimplemented features.

### 16A. Select the paper's scope based on actual results

Provisional title if the certified dynamic method succeeds:

> Certified Adaptive Top-k Resource Accessibility in Dynamic Networks: Theory, Incremental Algorithms, and Electric Vehicle Applications

Core question: how can minimum resource thresholds for distinct destinations be computed and maintained under deterministic network revisions with exact or bounded-error certificates, without necessarily constructing the full fine reference state space?

Candidate contribution structure (include only contributions actually established):

1. General monotone scalar distinct-terminal compression and compact signed-resource transformations, building on original DART-EV and prior literature.
2. Admissible resource relaxation and certified fine-reference refinement with valid witnesses, explicit error/status guarantees and finite convergence under sufficient resources.
3. Revision-safe certificate reuse with proof of invalidation coverage, measured maintenance effort and complexity accounting.
4. Fair multi-network comparison and a transportation accessibility/resilience application, including negative results and limits.

If dynamic reuse does not establish a meaningful gain, narrow to static certification or the original exact incremental contribution rather than inventing a success. If adaptive lower bounds fail to yield useful savings, reconsider the flagship before writing a top-tier claim. The original research remains valuable as an archived reference.

### 16B. Manuscript structure and claim audit

Introduction; precise research gap; model and assumptions; related work; existing resource algebra and compression; certified relaxation and refinement; dynamic certificate repair; correctness and complexity; experimental protocol; results including failures; transportation application; limitations; conclusions; reproducibility statement.

Update the paper using only new-version generated tables/figures. Maintain a clear relationship to historical DART-EV. Remove invalidated timing claims, mixed-horizon summaries and missing/obsolete figure paths from the current manuscript. Use scoped language such as “exact in the finite reference model”, “under tested workload designs”, “label reduction”, and “simulated/registered access proxy”. Do not promote archive results to new confirmatory evidence without qualification.

Every numerical claim must trace to campaign ID, script, raw records, exact aggregation and displayed figure/table. Every theorem must trace to a reviewed proof and corresponding implementation/test coverage. Every literature claim must trace to a verified source. Distinguish verified results from hypotheses. Check citations, units, tie semantics, figure labels, sample sizes, protocol amendments, benchmark comparability and resource-limit status. If compiling TeX, actually build and inspect the log and output when tools are available; report compilation not performed otherwise.

Candidate journal fit, conditional on demonstrated contribution: INFORMS Journal on Computing (certified computational methodology); Transportation Science / Transportation Research Part B (strong transportation methodology and insights); EJOR / Computers & Operations Research (generalizable algorithms and comparative evidence); Networks or algorithmic transportation venues for narrower contribution. Verify current editorial scopes before submission. No journal ranking, acceptance probability or novelty claim based on reviewer scores.

### 16C. Replication artifact

Create a documented clean-checkout path to regenerate v2 results from deposited compact records and a separate full rerun path where inputs and compute permit. Supply pinned environment, CLI commands, dataset download instructions and licensing restrictions, versioned raw records, checksums, expected outputs with tolerances, tests and certificate checker. Distinguish table regeneration from independent experimental replication. Verify old archive hashes again. Preserve license decisions for the user; do not choose a repository license or publish a DOI/Zenodo deposit without authorization. Report machine-local or nonredistributable artifacts and how an authorized researcher can obtain them.

### 16D. Independent final audit

Review the repository as a skeptical independent referee. Ask whether the strongest claim holds against the closest prior work and strongest equivalent-service comparator; whether any result depends on repetitive forecasts, unequal timing, weak baselines, hypothetical sites or a single network; whether bounds have independently checked coverage; whether resource failures remain visible; and whether the manuscript reflects the exact artifact version. Create a final claim/evidence matrix and explicit unresolved issues list. Have a separate reviewer or independently authored oracle check the key proofs and code where feasible. A self-audit is not independent replication.

### Acceptance gate

Manuscript claims match proved and measured evidence, generated tables and figures are reproducible, archive preserved, replication instructions verified as far as available, limitations disclosed, no stale or fabricated claims. If a gate remains blocked, mark it explicitly rather than declaring the project ready for submission.

**STOP.**

---

## 3. Deferred research (do not implement automatically)

| Research extension | Why deferred | Required future prerequisite |
|---|---|---|
| Full rolling horizon with moving vehicle | Advancing departure/deadline and position changes future opportunities and invalidates earlier assumptions | Absolute time keys, safe expiration, new origin/terminal propagation, proof of reuse and matched dynamic model |
| Stochastic/robust top-k indexing | Scalar top-k pruning does not directly extend to scenario vectors; independently optimized scenario paths need not be a common robust path | Explicit information/policy model, dominance or safe compression theorem, independent uncertainty data |
| Correlated charger/road disruptions | Site deletion guarantee does not cover shared corridors or power networks | Group or joint failure model, route-policy semantics, risk-aware proof |
| Full resource-aware hierarchical contraction | Time-dependent shortcuts may need many nondominated resource/arrival profiles | Exact composition and dominance, internal terminal handling, dynamic shortcut update proofs |
| Continuous-time certificate | Finite 1 s reference exactness does not prove continuous-time exactness | Valid time/energy continuity or interval assumptions, bounds on discretization error and new convergence proof |
| Online competitive maintenance guarantee | Future demand and switching costs are unknown | Formal online decision problem, explicit comparator/oracle and proof |

Do not implement these merely to increase scope. Revisit only after the flagship certified deterministic contribution is validated and the user authorizes a separate research plan.

## 4. Final scientific red lines

- Never sacrifice correct signed-energy reserve and capacity semantics for speed.
- Never confuse fine-reference exactness, numerical approximation error, forecast calibration and on-road reliability.
- Never conclude `unreachable` from a state cap, timeout or incomplete lower-bound exploration.
- Never compare different reference models or query outputs as if they solve the same service.
- Never infer total memory savings from label counts, statistical significance from timing repeats, real availability from registered charger positions or global novelty from a limited literature search.
- Never treat the proposed research targets as already achieved or required numerical outcomes.
- Never overwrite original results; retain historical and corrected evidence with explicit version/provenance.
- Never mark a research gate passed without its actual evidence.

## 5. User commands for sequential Cursor sessions

Place this Markdown file at the repository root (or attach it to Cursor's context). Keep it available throughout development. Suggested initial message:

```text
Read @DART_EV_Cursor_Master_Implementation_Prompt.md in full.
Execute STEP 00 only. Inspect the real repository and preserve all old results
in a verified root-level archive/ directory. Do not modify the algorithm or
start STEP 01. Update the research ledger, report evidence and STOP.
```

For subsequent sessions:

```text
Read the master prompt and docs/research_v2/STATE.md plus the relevant log.
Execute only the next eligible unfinished step (or substep).
Run its acceptance checks, record actual results, and STOP.
Do not advance automatically or overwrite archived evidence.
```

If a gate fails:

```text
Read the latest failure/blocker in STATE.md and STEP_LOG.md.
Work only on resolving that gate. Reproduce the failure, minimize it,
propose and implement one justified correction, retest, update the ledger,
and STOP. Do not skip the gate or start later phases.
```

For a potentially expensive campaign:

```text
Prepare only the campaign protocol, estimated run count and resource budget.
Do not launch the full experiment until I explicitly approve it.
```

**First action now: STEP 00 only.**
