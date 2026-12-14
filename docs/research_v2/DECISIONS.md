# Design decisions

## D00-1 — Archive location and ID

- **Decision:** Create root-level `archive/dart-ev-v1/8ab156a/` (short commit of HEAD).
- **Alternatives:** Reuse git tags named `archive/*` only; ZIP-only freeze; overwrite an older freeze.
- **Rationale:** Prompt requires a root `archive/` directory with a noncolliding versioned subdirectory. No prior root `archive/` existed. Git tags `archive/pre-final-release` etc. remain untouched historical pointers, not a substitute for a hashed file tree.
- **Reversibility:** High — directory can remain unused; do not delete without user authorization.

## D00-2 — What is copied vs documented external

- **Decision:** Full local copy of accessible compact scientific trees (`results/`, `configs/`, `docs/`, `paper/`, selected root docs). Machine-local `%LOCALAPPDATA%/DART-EV-archives` inventoried with path/size/hash where hashed; **not** copied into the repo archive.
- **Alternatives:** Copy all raw ZIPs (~20+ GiB) into `archive/`; symlink to local archives.
- **Rationale:** Prompt forbids pretending unavailable/huge raw archives were copied; forbids symlinks as the only archive of mutable evidence; warns about redistributability. Compact deposits already encode published numbers.
- **Reversibility:** External inventory can be rehashed anytime via `reproduction/local_archives_inventory.json` regeneration (would be a new freeze ID).

## D00-3 — Dirty-tree handling

- **Decision:** Snapshot untracked `prompts/DART_EV_Cursor_Master_Implementation_Prompt.md` under `dirty_untracked/` and record dirty porcelain status in `reproduction/provenance.json`.
- **Alternatives:** Ignore untracked files; force-add to git during freeze.
- **Rationale:** Prompt requires documenting dirty/untracked scientific material without rewriting history or forcing commits.
- **Reversibility:** High.

## D00-4 — Hash policy for this freeze

- **Decision:** SHA-256 over **raw file bytes** for archive members (streaming). Distinct from the release deposit policy in `results/verification/release_manifest.json` (canonical LF-normalized text).
- **Alternatives:** Reuse canonical release hashing for all members.
- **Rationale:** Byte-identical copy verification against live originals is the Step 00 gate; text-normalization is a publication CI concern already covered by the sealed release manifest inside the copied `results/verification/`.
- **Reversibility:** Documented; future freezes can dual-hash if needed.

## D00-5 — Do not relocate live results yet

- **Decision:** Keep live `results/` paths usable; create empty `results/v2/` for future corrected outputs; do not move/delete originals.
- **Rationale:** Explicit Step 00 requirement; migration needs later authorization after dependency mapping.
- **Reversibility:** N/A (non-action).

## D01-1 — Keep legacy mixed compression for historical reproduce

- **Decision:** Introduce `compression_stats(..., budget_s=)` as the corrected API and retain `compression_stats_legacy_mixed` for sealed-summary equality and historical T01/F03 regeneration.
- **Alternatives:** Change historical reproduce outputs in place; rewrite sealed `summary.json`.
- **Rationale:** Prompt forbids mutating sealed historical artifacts; compact reproduce must still match the immutable receipt.
- **Reversibility:** High.

## D01-2 — Origin-scaling demand timings REQUIRES_RERUN

- **Decision:** Fix the harness double-count for future runs; do **not** invent corrected historical demand timings; mark deposited demand_* fields `REQUIRES_RERUN`.
- **Alternatives:** Approximate by subtracting a guessed prep; relaunch origin-scaling without authorization.
- **Rationale:** Compact deposits lack separate prep/query components; prompt forbids fabricating timings and unauthorized campaigns.
- **Reversibility:** Rerun can replace v2 timing tables later under a new campaign ID.

## D01-3 — Research branch checkpoint

- **Decision:** Land Step 00+01 work on `research/v2-step01-reporting-corrections`; local commit as checkpoint; no push.
- **Rationale:** User-authorized checkpoint on a dedicated branch without publishing.
- **Reversibility:** Branch can be discarded or merged later by the user.

## D02-1 — Path oracle in a new module

- **Decision:** Add `path_oracle.py` instead of editing release-locked `forward_oracle.py`.
- **Alternatives:** Amend `release_active_amendment_01.json` with old/new hashes for `forward_oracle.py`.
- **Rationale:** Strengthening the independent oracle must not quietly invalidate compact-reproduction lock checks; a new module keeps the historical lock narrow.
- **Reversibility:** High.

## D02-2 — Triple independent references

- **Decision:** Require agreement of forward SOC-sweep, path enumeration, and `full_direct` on the STEP 02 corpus before trusting Index/Demand/ForwardModel outputs.
- **Rationale:** Master prompt forbids using the optimized index as its sole correctness reference.
- **Reversibility:** N/A (methodology).

## D03-1 — Problem contract before solvers

- **Decision:** Freeze `dart-ev-cert-problem-v1` with Services A/B/C and explicit status vocabulary before Steps 04–06 implementation.
- **Alternatives:** Implement lazy solver first; keep only informal notes.
- **Rationale:** Master prompt Step 03 gate; prevents silent scope creep.
- **Reversibility:** New version id required for semantic changes.

## D03-2 — Novelty is hypothesized, not claimed

- **Decision:** Record a research-gap **hypothesis** only; ICDE 2026 remains ABSTRACT_ONLY; no first-ever claim.
- **Rationale:** Incomplete full-text coverage and prompt red lines.
- **Reversibility:** Upgrade claims only after fuller audit + evidence.

## D04-1 — ForwardModel as label-setting baseline (no unmatched A*)

- **Decision:** Do not add a classic single-destination A* as an equivalent-service baseline; use `ForwardModel` for query-oriented exact label-setting.
- **Alternatives:** Force an A* wrapper that internally becomes ForwardModel/full_direct.
- **Rationale:** A* to one charger does not provide multi-site `rank_thresholds` without becoming an existing exact method.
- **Reversibility:** High if a matched multi-label A* is later designed.

## D04-2 — Shared-graph Index repair without double `apply`

- **Decision:** Smoke harness applies each `Batch` once, then mirrors Index repair from the dirty seed; `index-rebuild` reconstructs `Index`.
- **Rationale:** `Index.apply` mutates the graph; multi-method shared-graph smoke cannot call it per method.
- **Reversibility:** Per-method graph clones in later campaigns if isolation is required.

## D05-1 — Fine lazy materialization only (no certified coarse quotients in v1)

- **Decision:** Gate G1 accepts `dart-ev-cert-static-proof-v1` for lazy fine-frontier bounds; coarse-time / cyclic block abstractions are out of certified scope until a separate proof.
- **Alternatives:** Attempt coarse envelopes immediately.
- **Rationale:** Counterexamples C1/C9 show coarse graphs can be better or worse and can introduce cycles; master prompt requires narrowing if coverage unproved.
- **Reversibility:** New proof id + problem contract bump if coarse certification is later proved.

## D05-2 — Minimal safe frontier defaults to all-site optimistic `r`

- **Decision:** Default lower frontier virtual labels: every inventory site at requirement `r`, merged by site; Prop. F2 `grid_geometry` exclusions optional and must match fine clock.
- **Rationale:** Admissible and simple; avoids false unreachability from omitted sites.
- **Reversibility:** Enable F2 tightenings behind explicit tests.

## D06-1 — Graph-backed reference with lazy H (rebuild bounds each iteration)

- **Decision:** STEP 06 `GraphReferenceModel` wraps existing `Graph` as `G*`; materialize `H` by expansion; rebuild lower/upper rows each iteration with extended-order nesting.
- **Alternatives:** Online movement generation only; incremental bound repair.
- **Rationale:** Matches Gate G1 fine-lazy design on tractable fixtures; keeps proof obligations simple.
- **Reversibility:** Later adapters can generate successors without a prebuilt Graph.

## D07-1 — Keep baseline default; site_time opt-in

- **Decision:** Do not change the certified solver default away from `bound_policy=baseline`; expose `site_time` as a sound candidate.
- **Rationale:** Master prompt forbids promoting envelopes merely because they sound advanced; Step 06 remains ablation/fallback.
- **Reversibility:** Promote after pilot evidence in Step 09 if justified.

## D07-2 — Envelope is a lower-bound library, not a witness path

- **Decision:** Ship `optimistic_inverse_envelope` with Prop. E1 tests; never use it to build upper witnesses.
- **Rationale:** Parameters may not coexist; upper paths require real Inverse replay.
- **Reversibility:** N/A.

## D08-1 — Oracle-backed checker, not self-hash trust

- **Decision:** Accept certificates only after live digest recompute, materialization coverage, independent witness replay, and `full_direct` / forward claim checks.
- **Alternatives:** Trust solver digests/status alone.
- **Rationale:** Master prompt forbids self-issued receipts as sole evidence.
- **Reversibility:** Low (methodology).

## D09-1 — Gate G2 = ITERATE (no forced speedup)

- **Decision:** Record G2 as `ITERATE`: validity PASS; exact-mode state work matches demand-driven median; early known-charge/tolerance/capped decisions show research value; do not promote certified-lazy exact speedups; Casablanca panel skipped without local network env.
- **Alternatives:** GO_CONDITIONAL / NO_GO_NARROW.
- **Rationale:** Honest pilot measurements; master prompt forbids hiding negative exact-mode comparisons.
- **Reversibility:** Re-run pilot after envelope redesign or with authorized Casablanca smoke.

## D10-1 — Narrowed Step 10 after G2 via user `next`

- **Decision:** Implement dynamic maintenance for **stale-certificate safety** and conservative invalidation; treat nonempty revisions as mixed/unknown; no certified-lazy speedup claims.
- **Alternatives:** Block Step 10 entirely until envelope redesign; aggressive reuse.
- **Rationale:** User continued with `next`; G2 allows optional dynamic work under narrowed scope.
- **Reversibility:** High.

## D10-2 — Conservative invalidate default; envelope membership investigative

- **Decision:** On nonempty `dirty`, clear cached certificates; salvage witnesses only via independent replay; envelope family membership may fail closed.
- **Rationale:** G3a forbids stale acceptance; omitted improving routes must invalidate lowers.
- **Reversibility:** Tighter reuse later with stronger proofs.

## D11-1 — Gate G3/G4 = ITERATE; 11B not authorized

- **Decision:** Record G3/G4 `ITERATE` from synthetic dynamic pilot; do not authorize workload-adaptive 11B; keep G2 ban on certified exact speedup campaigns.
- **Rationale:** Dynamic beat static-cert ablation (within-revision cache) but not selective/demand baselines; master prompt forbids forcing favorable dynamic narrative.
- **Reversibility:** Re-pilot after partial-reuse redesign.

## D12-1 — Inverse interning only; no inactive GC

- **Decision:** One representation change — LRU-intern `Inverse.compile`; measure methods in isolated processes; defer inactive-state GC until a live-reference proof exists.
- **Rationale:** Master prompt: one improvement at a time; prefer correctness over aggressive collection.
- **Reversibility:** High (cache can be cleared / disabled).

## D13-1 — No unauthorized network downloads

- **Decision:** Document InTAS/MoST/etc. in the manifest with licenses and blockers; do not clone or fetch remotes without user authorization.
- **Alternatives:** Auto-download InTAS (GPL-3.0 available); skip STEP 13.
- **Rationale:** Master standing rule; acceptance allows documenting blockers and narrowing geo claims.
- **Reversibility:** High — authorize a later fetch step.

## D13-2 — Author-owned synthetic second network

- **Decision:** Integrate `synthetic_external_v1` (`SYNTHETIC_STRESS`) as the STEP 13 second network with full author permission; keep InTAS as preferred real external pending auth.
- **Alternatives:** Leave second network blocked entirely; wait indefinitely for download auth.
- **Rationale:** Acceptance requires ≥1 additional network with documented permission + oracle smoke; synthetic meets semantics without inventing city field data.
- **Reversibility:** Replace with InTAS when download authorized.

## D13-3 — MoST selected as third; geo claims narrowed

- **Decision:** Select MoST as third-network candidate (`PENDING_USER_DOWNLOAD_AUTH`); explicitly forbid multi-city geographic generalization claims until a real external city panel is integrated.
- **Rationale:** Prompt: third selected or blocker documented; grade semantics unverified.
- **Reversibility:** Swap selection after suitability recheck at download time.

## D14-1 — Protocol freeze before confirmatory launch

- **Decision:** Complete STEP 14A as a frozen `confirmatory-v1` protocol + budget only; do not launch panels until explicit user approval.
- **Alternatives:** Immediately run full confirmatory under user `next`; skip STEP 14 until gates flip to GO.
- **Rationale:** Master prompt: expensive campaigns require protocol + budget approval; G2/G3/G4 remain `ITERATE`.
- **Reversibility:** High — approval or amendment phrases documented.

## D14-2 — Characterization campaign under ITERATE (no mandatory speedup)

- **Decision:** Pre-register confirmatory objectives around RQ1 correctness and honest RQ2–RQ5 characterization; forbid treating 10× / cert-beats-demand as mandatory success.
- **Rationale:** Static/dynamic pilots already show limited exact-mode savings vs demand/selective.
- **Reversibility:** New campaign id if objectives change after envelope redesign.

## D14R-0 — Defer confirmatory-v1; preserve checkpoint

- **Decision:** User independent review defers `confirmatory-v1`; keep `b12b92c` immutable on `research/dart-ev-cert-v2`; iterate on `research/dart-ev-cert-14r`.
- **Rationale:** Substantive limitations before large campaign.
- **Reversibility:** 14R-H / confirmatory-v2 later.

## D14R-1 — Identity schema v2 without format rename

- **Decision:** Strengthen digests under `dart-ev-cert-v1` with `identity_schema: 2`; document migration (re-solve certificates).
- **Alternatives:** New format id only; silent digest change.
- **Rationale:** Explicit migration beats silent semantic drift.

## D14R-2 — Pilot timing deposits preserved, comparisons REQUIRE_RERUN

- **Decision:** Do not rewrite `results/v2/{static,dynamic}_pilot/summary.json`; mark timing comparability `REQUIRES_RERUN` after equal-service fixes.
- **Rationale:** Preserve negative historical evidence; honest accounting.

## D14R-3 — Implicit fine grid via CostView; keep Graph adapter

- **Decision:** Add `ImplicitFineGridModel` generating successors from `CostView` without eager full expand; retain `GraphReferenceModel` + `solve(graph)`; expose `solve_model`.
- **Alternatives:** Only document limitation; rewrite OnlineGraph internals.
- **Rationale:** 14R-B gate requires genuine on-demand fine-grid construction with equivalence tests.
- **Reversibility:** High — explicit path unchanged.

## D14R-4 — site_time requires discovery-independent terminal index

- **Decision:** Never scan `n_states()` for `site_time` on incomplete models; require `site_terminal_layer_index()` or refuse.
- **Rationale:** Undiscovered terminals must not be treated as absent (C0.1).

## D14R-5 — Incremental DP default; compression opt-in only

- **Decision:** Default `bound_maintenance=incremental` with full ablation; keep all-site rows; refuse enabling compression in `refine` until C2 obligations closed.
- **Rationale:** Prop. I1 + T1 truncation risks for independent L/U maps.

## D14R-6 — Disclose complete-query full reachable expand

- **Decision:** Explicitly record that exact certification on the realism fixture discovers 43/43 states; do not cite root-expand savings as complete-query reduction.
- **Rationale:** Independent audit of 14R-B.

## D14R-11 — Local Casablanca resolve without campaign launch or download

- **Decision:** Resolve existing archive/`DART_EV_TEST_NETWORK_JSON` for bounded neighborhood smokes. Keep the historical env SKIPPED gate for old pilots. Document InTAS/MoST/BNetzA acquisition without fetching.
- **Rationale:** 14R-F; standing no-download rule.

## D14R-12 — Revised pilots under equal-service; gates stay ITERATE

- **Decision:** Freeze `PILOT_PROTOCOL_v2` / `cert-revised-pilot-v2`; deposit `results/v2/revised_pilot/` and `G2_DECISION_v2` / `G3G4_DECISION_v2`. Do not rewrite historical pilot summaries. Do not force GO: both revised gates remain `ITERATE`. Do not execute confirmatory-v1 or authorize 14R-H without independent review.
- **Rationale:** 14R-G evidence — some state savings and KC/tol/capped value; equal-service cert totals still slower than demand; dyn beats static cert only.
- **Reversibility:** High — new deposits; historical untouched.

## D14R-13 — confirmatory-v2 protocol freeze; no execution under ITERATE

- **Decision:** Freeze `confirmatory-v2` as a correctness/characterization campaign under `dart-ev-timing-v2`, disjoint 15xxx seeds, refuse-gated runner. Preserve `confirmatory-v1` deferred/unchanged. Do not execute either campaign; do not treat ITERATE as GO; forbid exact-vs-demand speedup as a success condition.
- **Rationale:** 14R-H requires a protocol aligned with validated methodology; gates remain ITERATE so G5 stays NOT_STARTED until explicit approval + execution.
- **Reversibility:** High — protocol-only artifacts.

## D14R-14 — confirmatory-v2-amendment-01 without launch

- **Decision:** Preserve original confirmatory-v2 checksum; add amendment-01 with executable runner, exact 4334-job dry-run enumeration, timing-v2-h1 repairs, scalability bands, Casablanca proposals, forward-known-charge baseline. Smoke on development seeds only. Reject negated approval phrases. Do not execute confirmatory campaigns in H1.
- **Rationale:** Audit of freeze helper vs scalability hypothesis; honest budget reconciliation.
- **Reversibility:** High — amendment directory; parent freeze untouched.

## D14R-15 — Execute amendment-02; G5 complete without performance GO

- **Decision:** Under conditional authorization, freeze amendment-02 (matched services, hard workers), pass preflight, execute 1138-row campaign. Keep G2/G3/G4 as `ITERATE`. Record G5 as `COMPLETE_NO_GO_CLAIM`. Do not start STEP 15/16. Do not claim top-tier exact speedups.
- **Rationale:** Validity PASS but equal-service exact performance remains behind demand/index; dynamic helps only vs static cert.
- **Reversibility:** N/A — evidence deposited.

## D15-1 — Authorize STEP 15A only; defer 15B

- **Decision:** User `next` after G5 STOP authorizes STEP 15A (outage identity + tiny validation + scoped application). Mark 15B physical reliability `DEFERRED`. Do not start STEP 16. Do not claim operational safety or correlated outages.
- **Rationale:** RQ6 was pre-registered to STEP 15; application value does not require a performance GO; 15B needs separate data/auth.
- **Reversibility:** High — 15B can be authorized later.

## D15-2 — STEP 15B blocked despite complete-all auth

- **Decision:** With user “complete all”, still mark 15B `BLOCKED` rather than fabricate a calibrated reliability study from Step 8 / Package 3.
- **Rationale:** Master prompt forbids tune-and-test on the same failures; locks record no sealed independent residual calibration.
- **Reversibility:** High — new calib + holdout can unlock later.

## D16-1 — Certification-service manuscript; sole `main` branch

- **Decision:** Lock paper scope to certification services + honest negatives + 15A; rewrite manuscript; ship replication + self-audit. Keep license/DOI author-reserved. Remote research branches already consolidated into `main`.
- **Rationale:** G5 no performance GO; evidence supports scoped contribution only.
- **Reversibility:** Medium — manuscript can be revised; do not rewrite sealed v1 archive.

## D14R-10 — Genuine dynamic reuse is seeded continuation, not cache-clear

- **Decision:** After nonempty revisions, refresh previous expanded states and surviving witness paths, then continue `refine`. Classify batches before apply. Envelope membership uses `inverse_requirement_le`. `reuse=False` remains a cold solve. G3/G4 stay ITERATE.
- **Rationale:** 14R-E; cache-clear + `solve()` is not reuse.

## D14R-8 — INSUFFICIENT_SITES requires certified missing kth rank

- **Decision:** Exact-service `INSUFFICIENT_SITES` needs L_k=U_k=∞, exact finite prefix, and distinct-site prefix witnesses. Missing uppers with finite L are `RESOURCE_LIMIT`/`UNRESOLVED`, not unreachability.
- **Rationale:** 14R-D1 D1.1 counterexample.

## D14R-9 — Implicit certificates bind physical keys; inputs are frozen

- **Decision:** `check_certificate_model` rebuilds H from physical keys on an independently initialized implicit model. Discovery IDs are not portable. Input mutation is rejected; `bump_revision` is the only proved cache-clearing update.
- **Rationale:** 14R-D1 D1.5–D1.6.

## D14R-7 — Evidence verification default; oracle optional

- **Decision:** Default certificate checking is evidence-based (no unconditional `full_direct`). Retain oracle mode for development sandwiches. Do not claim sublinear checking.
- **Rationale:** 14R-D separation of service verification from exhaustive research oracles; Prop. V1–V2.
