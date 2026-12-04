# DART-EV — Final consolidation and scientific release instructions for Cursor

**Purpose:** finish the existing project, not start another research campaign.  
**Reviewed reference:** `ee46d65ebf8a3f81e63f367010e4c8e45fc63b05` (December 4, 2026).  
**Basis:** latest independent review (`the latest version of DART-EV REVIEW.txt`), previous audits and the completed Package 2/3 evidence.  
**Scope:** code, tests, one bounded missing comparison, scientific results, figures, tables, documentation, cleanup and reproducibility. **Do not write or revise the manuscript.** The researcher will do that.

## 0. Read this before modifying anything

This supersedes the earlier broad implementation prompts for remaining work. Do not repeat their completed experiments merely because they are listed there. Inspect the actual current HEAD first; if a requirement is already demonstrably satisfied, record the evidence and do not redo it. If HEAD differs from the reviewed revision, compare the changes before making assumptions.

The proposed method must remain one simple algorithm: a deterministic finite time-expanded road network with signed battery samples; an exact backward top-k distinct-site threshold index; and incremental maintenance under fixed-request forecast revisions. Keep the proven energy inverse, compression recurrence, witness semantics and repair invariants. An engineering refactor of the shared graph-maintenance infrastructure for benchmarking is not a new method.

Do not add stochastic routing, uncertainty-aware optimization, reinforcement learning, a new prediction framework, rolling horizons, station queues, another full city/network campaign or a general EVRP solver. Do not add layers merely to claim novelty. No fresh SUMO campaign is required by this specification. Near-reserve prediction is a known limitation, not an algorithmic correctness bug. If code inspection reveals an actual reproducible defect, fix it transparently; do not tune on held-out data to manufacture good results.

### Evidence to preserve and verify

The following are reviewed reference values, not targets to force. Use the deposited raw/compact records to verify them before reporting. If a discrepancy exists, report it and trace the cause.

| Existing result | Reviewed evidence and interpretation |
|---|---|
| Exactness | Package 2: 114 completed jobs, no reported threshold mismatches. Existing exhaustive/random/adversarial evidence remains valid under its own scope; do not inflate independent sample counts. |
| Compression at k=2 | 0%, 14.8%, 38.0%, 63.6%, 78.8% median label reduction for nominal S=3,10,25,50,100. Only three actual street-approach proxies; the others are hypothetical geometry-based candidates. |
| S=100 | All-site median 1,139,494 labels / 2,482.8 ms label build; top-k 241,993 labels / 993.2 ms. Ratio of reported medians ~2.50; not a measured paired speedup until independently calculated from matched records. Label count is not RAM. |
| Long update sequences | Four designs, 100 revisions, 3 repeats each; median paired rebuild/repair ratios 5.06, 4.27, 3.56, 1.04 for sparse local, larger local, reopen/no-op, mixed local/broad. Update-only; do not call these whole lifecycle speedups. |
| Existing standalone lifecycle | 48 runs = 16 scenario designs × 3 repetitions. Run-level median baseline/index ratios 1.763 demand, 3.271 forward, 0.860 rebuild, 0.812 all-site. Demand/forward build a new graph at every revision, so this does not isolate index value from graph reuse. |
| Design-level recalculation | Prior independent audit: approximate medians 1.650 demand (15/16 wins), 3.161 forward (16/16), 0.859 rebuild (3/16), 0.837 all-site (1/16). Recompute from raw rows; these are not independent measured traffic draws. |
| Physical model | Historical matched 144 fixed routes: arrival MedAE 248.5→30 s, reserve-margin MedAE 815→51.6 Wh; two false-feasible outcomes in one paired draw. Improvement is attributable to forecast modeling, not the index. |
| New physical panel | 56 valid SUMO probes, eight paired draws. Same-SOC rank 1: 23 s arrival MedAE; rank 2: 63 s, all 16 rank-2 cases true negatives. Ordinary common-SOC: 4+4 all TP. Near-reserve rank 2: 2/4 cases false feasible. Step 8 rank 2 previously had 4/8 predicted-feasible false-feasible. |
| Known limits | Earlier 1.5× local end-to-end target missed (1.02 [0.85,94.80]); 20/30-minute grids hit caps; one network; simulator, not local on-road validation; actual charger availability unmeasured. |
| CI | At reviewed HEAD all four unit-test jobs passed but reproduction failed because `src/dart_ev/realism/online.py` changed relative to a frozen release lock. Public pipeline is not green. |

Historical invalid 1.239×/2.119× Step 7 ratios and older 0.32 ms vs 1,371 ms headlines remain invalid as equal-service speed evidence. Preserve the records, do not present them as active results. The previous unit error was corrected: 10 ticks/Wh; all active public energy outputs use physical Wh, with internal tick fields explicitly named.

### Work discipline

Perform the three work packages in order. After each package, stop and report: files changed, concrete tests/commands, numerical evidence, failures and limitations, and completion status. Wait for researcher instruction to proceed. Do not declare a package complete from a prose report alone. Use commits to checkpoint each package. Do not push to a remote unless the researcher has authorized it; if authorized, verify the public workflow for the actual pushed SHA. Do not modify manuscript `.tex`, `.bib`, `.pdf` or write manuscript prose. Archive the old manuscript as stale only if necessary to keep it out of the active results, without deleting the researcher's work.

## Package 1 — Close the remaining scientific comparison and integrity defect

### 1.1 Protect historical evidence and fix reproduction

- Record HEAD, branch, dirty state, relevant tool versions, current CI run and exact error. Run the available tests, demo, reproduce and independent verifier and record real exits. Check if a newer commit already solves this. Do not claim green CI based on local tests.
- Before editing, preserve an immutable baseline commit/tag or archive with the reviewed source, protocols/locks, raw/compact evidence and invalidated results. Keep a SHA-256 manifest and restoration instructions; verify an actual restoration of representative files. Never overwrite the only copy of research evidence.
- Investigate `configs/release.lock.json` and all frozen input checks, including `online.py`. Identify precisely which locked source changes arose from Package 1 and what the lock is supposed to guarantee. Preserve original lock bytes and hashes as historical evidence. Create a versioned amendment / active release manifest with parent lock identity, approved changed paths, old/new hashes, rationale, unchanged experimental inputs and explicit historical-versus-current reproduction semantics. If historical numerical regeneration requires historical code, use that immutable revision or archive, not a silently rewritten lock.
- Current compact reproduction must work on the active code and existing deposited evidence. Historical reproduction must be distinguishable from active reproduction. Do not disable hash checks, broadly whitelist files, blindly refresh hashes, or falsely claim that the old SUMO experiment was rerun. Preserve existing numerical data and evidence, and independently verify changes in derived reports.
- Keep deterministic portable tests, canonical JSON bytes and platform-neutral paths. Tests/reproduction from a clean clone must not require `LOCALAPPDATA`, unpublished archives or live network downloads. Optional full geographic integration tests can explicitly declare required data; a skipped optional test is not a passed experiment.
- Run the full workflow on Linux and Windows, Python 3.11 and 3.12 where available. Public CI goal is 4/4 jobs green, including test, demo, reproduce, independent verifier, not just pytest. If push permission is unavailable, leave public CI explicitly pending; give the exact command and evidence needed to finish. Preserve the prior red run in the audit history.

### 1.2 Implement one strongest missing baseline: demand-driven search on a maintained graph

The latest review correctly identifies this as the only important missing computational comparator. The existing fresh-graph demand-driven search rebuilds time states each revision. A graph-maintaining demand-driven baseline removes that confounder and separates the benefits of graph reuse from threshold indexing. Implement it as an **experimental baseline only**, not an extra production layer.

Inspect `src/dart_ev/realism/online.py`, `fair_campaign.py`, `package2_campaign.py`, `service_adapters.py` and `src/dart_ev/incremental/forward_search.py`. Reuse the exact same causal graph construction and update rules: field change detection, admissible footprint, state registration, arc/terminal mutation and inactive-state handling. Factor a small graph-only update primitive or use an existing graph-only operation; both the maintained index and baseline must receive equivalent graph revisions. Avoid duplicating algorithms or maintaining a hidden index just to generate the baseline graph. Do not change the mathematical core unless a necessary correctness fix is documented.

For the baseline, run the existing demand-driven backward solver on the current graph, with memoization shared across origins in a query batch. Preserve memoization across truly empty graph/terminal changes; invalidate cached rows when dependencies change, using the existing revision invalidation or a documented conservative whole-cache invalidation. This is an exact lazy DP baseline, not a new proposal. Do not intentionally discard reusable memo entries on a no-op. A sophisticated selectively repaired lazy cache is out of scope. State this policy precisely.

Test maintained-graph output against full fresh graph construction and independent reference thresholds. Compare sorted rank values, finite counts, each retained site's own exact threshold and witness feasibility, allowing legitimate ties. Include a genuine local change, reopening, broad change, no-op, terminal eligibility change, and newly reached/inactive states. Assert no hidden `Index` construction in graph-only baseline and no fresh index construction in DART-EV query adapter. Verify graph signatures with semantic state keys rather than assuming identical ID allocations.

### 1.3 One bounded benchmark amendment — no endless reruns

Freeze a small versioned protocol and job list before timing. Reuse the 16 Package 2 short scenario designs and three timing repeats, plus the four already defined 100-revision designs with three repeats if feasible under declared caps. Use the exact original topology, origins, clock grid, horizon, k, revision sequence and fields where possible. Label them repeated scenario designs on a shared historical model, not independent traffic draws. Do not add more networks or scan parameter combinations for favorable results.

Core methods: maintained top-k, full compressed label rebuild on the same maintained graph, demand-driven on that maintained graph. The old fresh-graph demand/forward and all-site results remain separately labeled; they do not need rerunning unless a specific defect invalidates them. Primary output: identical threshold-only batch at each revision for all three methods. Include a small threshold-plus-witness cross-check/panel for all methods, with matching witness-generation costs and no forced identical route for tied valid witnesses. For the 100-revision workload report update-only and actual update+query lifecycle as distinct endpoints; if querying after every revision, explicitly include every batch and do not compare to the historical update-only result as though identical. Start cold once. A one-query or no-op control is legitimate and must stay in the denominator.

**Timing rules:**

- Measure independent standalone method lifecycles from equivalent inputs, with graph construction once per method, actual graph-maintenance costs, solver preparation, query costs, and repair/rebuild costs only when actually performed. Alternatively, measure the common graph boundary once and use identical shared costs for all, and label it as shared infrastructure. Never mix boundaries or invent shared costs from average full index updates.
- Use monotonic wall time and non-overlapping components. Record enclosing wall time and residual; exclude the same loading, integrity checking and output I/O for everyone. No hidden fresh index in queries, no discarded forward witnesses. Report preprocessing, graph generation/update, solver service, and total separately. Track actual queried origin counts, changed arcs/terminals, recomputed labels and completion status. Record peak RSS only with a meaningful per-method measurement, preferably separate workers; if unavailable do not claim method-specific memory savings. Label counts are separate.
- Use fresh serial worker processes with balanced/rotated method order where feasible. Do not run timings concurrently. Seal job identity (code, input/protocol hash, parameters, method, repetition), validate checkpoints, and retain failures/timeouts. Record exact outputs and compare after measurement. Any unavoidable deviation gets a named amendment, not a silent change to the frozen plan.
- Compute paired baseline/DART-EV ratios (greater than one favors DART-EV). Report medians within each design and then across designs, design-level wins/losses, run-level descriptive statistics separately, raw absolute times and workload strata. Process repeats do not increase the number of scenario designs. Empirical p90 is not a confidence interval. If using bootstrap, resample designs and qualify the scenario-panel inference. Show no-op and exposed changes separately without dropping any from the primary population. Do not call a final total below a baseline an exact query-count break-even unless actual cumulative crossings have been measured.

**Accept every honest outcome.** If graph-maintaining demand-driven beats DART-EV on short/low-query workloads, report that. If repair still wins on long localized revisions, identify the regime using measured times. If no advantage remains for a regime, say so. Do not invent a new policy or extend experiments to rescue a speedup target. The existing compression theorem and its measured label reduction are valuable regardless of timing outcomes.

Package 1 deliverables: versioned lock correction, reproducible verification, minimal graph-maintained demand baseline, regression tests, frozen amendment, compact matched rows and independent summary. Report exact public CI status. Stop.

## Package 2 — Make one authoritative scientific results package

No manuscript edits. No new method. No new calibration. Consolidate the reviewed and new evidence, with independently computed numbers and clear figures.

### 2.1 Numerical audit and report

Create or update one authoritative `results/RESULTS.md` and one machine-readable claim/evidence registry. Update root `FINAL_REPORT.md` to a concise current verdict and link to this evidence; remove obsolete claims about pending commits and stale ratios. Clearly distinguish manuscript status (researcher-owned and not updated). Do not maintain multiple competing final reports. Include source artifact, protocol/version, cohort, units, statistic, numerator/denominator, aggregation level and limitations for every headline value. Update independent verification to recompute active claims from deposited records, not merely compare summary hashes or hard-code expected values. Test that deliberately altered counts, units or ratios fail verification.

- Recompute compression reduction as `1 - L_topk/L_allsite` on matched graphs; retain S=3 zero result, effective reachable-site distribution and both hypothetical layouts. Calculate paired label-build ratios if raw records permit. Otherwise report ratio of medians clearly. Do not claim 78.8% less total RAM.
- Keep the long-revision update-only results and new matched lifecycle evidence distinct. Report short-rebuild losses, all-site near parity or advantage at S=3, and original missed 1.5× endpoint. Keep invalidated Step 7 ratios in historical audit, not active speed plots or abstract-like summary.
- Group the 48 older lifecycle records into 16 designs. Use design-level numbers in main results and record repeat-level numbers separately. No independence overclaim. All ratios same direction.
- Use MedAE for median absolute error and MAE only for mean absolute error. Verify physical Wh exports, unit metadata, battery capacity and reserve. Confirm false-feasible definitions: FP/(TP+FP) conditional on predicted feasible; FP/(FP+TN) conventional FPR; FP/n fraction of all valid cases. If TP+FP=0, report undefined, not zero risk. Keep observed counts, paired draws and actual late arrivals explicit.
- Rank-2 same-SOC 16/16 TN is **no positive second-site feasibility evidence**. Ordinary common-SOC 4/4 positive successes are small and not a guarantee; near-reserve rank-2 2/4 false feasible and old 4/8 predicted-positive failures remain visible. No new reserve buffer, no post-hoc calibration, no claim of physical improvement from unchanged predictor. Explicitly distinguish nominal exact thresholds from realized SUMO feasibility. Say both alternatives start at the same origin/time, and only the same-SOC cohorts use the same initial charge.
- Scope: fixed departure/deadline and origin set, discrete graph, single Casablanca road network, simulated traffic/battery, three street approaches, no actual station operation measurements, no field-safety claims. 20/30-minute resource cap failures are failures to complete, not unreachable sites. No first-ever or state-of-the-art claims.

### 2.2 Produce clear, professional result figures

Use **PNG only**, at least 300 dpi (prefer 450 dpi), consistent accessible palette, readable fonts and axes, clear units, neutral parity line at 1 for speed ratios, no gratuitous decorations, no overloaded multipanel dashboards. Prefer actual points/distributions and direct labels over huge tables or vague plots. Avoid unexplained acronyms (`k` = number of distinct alternatives; `S` = number of modeled candidate sites; `S_x` = reachable sites at a state). Use color and markers/line styles so plots work in grayscale. Never imply statistical intervals where only medians/percentiles are measured. Use fixed stable figure names; no duplicate versions in active folders. Generate captions from the same source definitions as plots. Do not invent data, interpolate cap failures, or hide zero/negative values. Plot historical and current protocols separately if needed.

**Maximum six main figures, three supplementary figures.** Reuse valid existing graphics where they still match the active evidence; replace redundant ones. Suggested final main set:

| Figure | Content | What it must communicate |
|---|---|---|
| F01 Method | Small intuitive network before/after one traffic edit, with threshold labels and repair | One algorithm, not a long processing pipeline. Exact distinct destinations and changed ancestor states. |
| F02 Study area | Clean Casablanca footprint, three real approach proxies, origins and two corridors; one map | Geometry vs simulated traffic. Hypothetical site placements not shown as actual chargers. |
| F03 Compression | Label reduction vs S, paired build times or label counts at k=2 | S=3 zero; S=100 measured reduction; effective reachability and synthetic sites clearly marked. |
| F04 Revisions | Four 100-revision designs, matched update times and ratios | Local speed advantage and mixed/broad near parity. Historical update-only vs new full service clearly separated. |
| F05 Matched lifecycle | New graph-maintaining baseline comparison, absolute totals and per-design paired ratios, parity | Strongest same-output comparator; short and long regimes distinguished; no invalid old timing headlines. |
| F06 Simulation validity | Rank-specific arrival/reserve errors plus clear decision counts across ordinary and boundary stress | Show rank-2 failures and all-TN cohort; do not let averages obscure them. |

Supplementary (at most three): discretization/resource caps and origin scaling; paired historical forecast correction/energy error; menu/physical stress details where informative. If existing charging-access threshold plot is more useful than a proposed figure, keep it as a supplementary panel or replace a redundant graphic, respecting the count. No additional overview charts unless they replace one of these.

### 2.3 Concise tables and reproducible presentation

Exactly one active set, at most four main Markdown tables and three supplementary Markdown tables, no separate CSV/PNG copies of tables. Machine-readable JSON/CSV raw sources are necessary evidence, not redundant table copies.

Main: T01 study/model/verification (distinct test corpora), T02 physical forecast and decisions (rank, stress and positive denominators), T03 paired computational performance (equal boundaries, design counts, absolute times and ratios), T04 compression/scalability (S/k, label counts, memory only if measured, state caps). Supplementary: detailed timing/design strata; physical validation and discretization/ablation; source/verification details if needed. Use concise plain-language column names, meaningful rounding, and clear units. Every main table and figure must be referenced in `RESULTS.md` and have its source in the registry.

Inspect generated PNGs at actual size and in grayscale; check cropped labels, legends, whitespace, visual hierarchy and figure/caption agreement. Record visual review with filename, dimensions/dpi and check status. Run generation twice; confirm deterministic numeric/text outputs and appropriate image reproducibility (pixel identity on pinned environment or documented rendering differences). Package 2 deliverables: one current results report, claim registry, updated final report, active figures/tables, independent verification output. Stop.

## Package 3 — Clean the repository and close the release

The researcher explicitly requests deletion/cleanup of useless files, folders, obsolete code and old results. Do this decisively but preserve auditability. A clean active tree is not the same as destroying scientific history.

### 3.1 Audit then archive/remove

- Produce a before inventory of tracked/untracked files, directories, sizes and role. Classify each as active runtime, active evidence, documentation, optional replication input, historical, or disposable. Inspect imports, dynamic CLI dispatch, test fixtures, release generators, manifest references, docs links and actual dependency graph. Do not assume old filename means unused.
- Preserve the historical snapshots (source and data, including invalid timings, missed targets, old predictor results, locks, scripts needed to reproduce them) in a verifiable immutable Git revision/tag and/or portable checksummed archive. Verify restoration and write an archive index mapping old paths to storage, reason and reproduction command. Archive location should be accessible to the researcher; do not rely on one untracked local directory as sole copy. Do not redistribute third-party data without permission. Git history is useful but confirm the snapshot/tag is actually available to reviewers before calling it public.
- Remove active duplicate result folders, superseded report variants, old plots/tables, obsolete prompt files, scratch exports, checkpoints, caches, logs, virtual environments, bytecode and temporary simulations that are already safely archived or are disposable. Consolidate code with duplicated obsolete experimental entrypoints only after demonstrating they are not required by active commands/tests and historical reproduction remains possible at archived revisions. Remove dead imports and orphan references. Do not delete essential raw/compact evidence or historical negative results that active claims depend on. If an old script remains required by compact reproduction, retain/refactor it; document why instead of forcing removal.
- Keep the manuscript files intact; do not revise or delete the researcher's draft. Label stale and not part of the active validated release. Avoid publishing it as the current evidence package.
- Use a simple active structure: `src/dart_ev/`, `tests/`, `configs/` (active configs/locks and necessary referenced historical locks), `datasets/` (lawful compact inputs/manifests), `scripts/` (required verification/generation/retrieval), `docs/` (short model, provenance, reproduction, archive index), `results/` (one active report, main/supp figures/tables, compact evidence and verification), root README/FINAL_REPORT/package metadata. Keep necessary examples and workflow. Historical data may live in an indexed archive or tagged snapshot, not scattered through active result folders. This is a target layout, not a mandate to break working paths. Minimize renaming if it creates churn.
- Make a cleanup receipt: removed/moved/retained paths, bytes reclaimed, archive SHA, proof of restored files and justification for any old dependency retained. Update `.gitignore` appropriately. Do not rewrite Git history, force push, delete private research assets, or purge archives. Do not remove user edits without preserving them.

### 3.2 Final clean-clone gates

After cleanup, rerun all actual checks using a clean checkout with no private archive access for compact reproduction. Build one release manifest covering active evidence, active generated files and versioned integrity contracts; detect missing/unexpected active artifacts and mismatched hashes. Run exactness regressions, all tests, demo, active numerical reproduction and independent verifier. Document optional full simulation replay requirements separately with data source/licensing and exact commands; report any inaccessible raw archives honestly. Provide a portable compact replication bundle and lawful raw archive access/reconstruction instructions. Do not assign a license or publish restricted data without researcher/institution approval. If licensing/raw public deposit remains a blocker, state it plainly.

README should explain the method in a few sentences, installation, quick demo, compact reproduce/verify commands, active results links, scientific scope and limitations. Retain the one clear method description and citation metadata. Check all internal links, archive paths, CLI commands, manifests and figure captions. Confirm the requested figure/table counts. If authorized, push the final commit and inspect all four actual CI jobs; repair failures rather than claim success from local runs. If not authorized, report final local SHA, exact pending push/CI action and do not claim fully verified public release.

## Final stop rule and required handoff

This is the end of algorithm development. Completion means the scientific evidence is accurate, the missing comparator is measured fairly, the active package is clean and the verification gates pass or are explicitly blocked by external permissions. No numerical speedup or feasibility rate is a condition for declaring honest experiments complete. A negative comparator result is an acceptable scientific outcome. Do not change the predictor or tune tests after seeing outcomes. Do not initiate another campaign merely to get better results.

Return a short final report with (1) actual HEAD and public CI link/status, (2) final method unchanged or precisely documented corrective change, (3) measured compression, repair and matched graph-maintaining lifecycle results, (4) physical decision counts and limitations, (5) reproducibility checks and any blocked access/licensing, (6) deleted/archived paths and proof of evidence retention, (7) links to the active results and final figure/table set. Mark each package `PASS`, `FAIL`, or `BLOCKED` with concrete evidence. Never use `PASS` for unexecuted experiments, absent raw evidence or failed CI. Manuscript remains the researcher's task.

### Reviewed source anchors

- [Reviewed commit](https://github.com/ayoub-hanif-evrp/DART-EV/tree/ee46d65ebf8a3f81e63f367010e4c8e45fc63b05)
- [Package 2 corrected results](https://github.com/ayoub-hanif-evrp/DART-EV/blob/ee46d65ebf8a3f81e63f367010e4c8e45fc63b05/results/source/package2_campaign/scientific_conclusion.md)
- [Package 3 physical evidence](https://github.com/ayoub-hanif-evrp/DART-EV/blob/ee46d65ebf8a3f81e63f367010e4c8e45fc63b05/results/source/package3_physical/scientific_conclusion.md)
- [Reviewed failed workflow](https://github.com/ayoub-hanif-evrp/DART-EV/actions/runs/47434216446)

Use these as evidence anchors, not an instruction to repeat old work.
