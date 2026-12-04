# Review revision progress ledger

Append-only. One entry per step of `prompts/DART_EV_REVIEW_REVISION_PLAN.md`.
Status is PASS, PARTIAL, BLOCKED or FAIL. Earlier entries are never edited;
corrections are recorded in the entry of the step that discovers them.

---

## Step 1 — Baseline inventory, protection and review traceability

- **Date:** 2026-12-03 (Africa/Casablanca)
- **Baseline:** `f28118d35643f9d2740cbdd4378b3708af930102` (HEAD == review baseline exactly; `main`, pushed to origin in the previous session at the researcher's instruction)
- **Status:** PASS
- **Resulting change:** docs-only checkpoint commit (this ledger plus `docs/review_action_matrix.md`); no core code, no numerical results, no manuscript files touched.

### Repository state recorded

- `git status --short`: clean except the researcher's own untracked instruction file `prompts/DART_EV_REVIEW_REVISION_PLAN.md` (left in place, untouched).
- 149 tracked files; `.git` 832.5 MB; working tree 139.6 MB excluding `.git`, `.venv`, `tmp`.
- Local branches: `main`, `dart-ev-incremental-routing`, `research/stage8-targeted-validation`. Tags: `archive/baseline-b0569f3`, `archive/pre-final-release`, `archive/pre-incremental-routing`, `archive/pre-realism-correction`, plus the new checkpoint tag below.
- Protection created this step: annotated local tag `archive/review-baseline-f28118d` at the baseline SHA (not pushed; no history rewritten; nothing deleted).
- The independent review document itself (`DART-EV_Independent_Research_Review(1).md`) is **not present locally**; the revision plan is the authoritative incorporation of its findings R1–R8/P0–P2. Findings were mapped from the plan text (see the action matrix).

### Environment recorded

- Windows NT 10.0.26200, AMD64; Intel Core i7-13700; 15.7 GB RAM.
- Python 3.12.10. SUMO 1.28.0 (`C:\Program Files (x86)\SUMO\bin\sumo.exe`, SHA-256 `35D45C1166CEB5B72CCE37676216F79124FCFE05920A496B14DAEE19ACDAF9F3`).
- `gh` CLI not installed; public CI read through the unauthenticated GitHub API.

### Baseline commands executed (local, this machine)

| Command | Result |
|---|---|
| `python -m pytest tests -q` | PASS — 41 tests |
| `.venv\Scripts\dart-ev.exe demo` | PASS — demo JSON emitted (console script exists in `.venv`, not on the system PATH) |
| `.venv\Scripts\dart-ev.exe reproduce` | PASS — 59 deposit checksums verified, 22 artifacts regenerated |
| `python scripts/verify_final_release.py` | PASS — 59 files, 22 manuscript values, 144 fixed routes, 16 new routes, 9 figures, 7 tables, 100 timed workers |

### Public CI status at the baseline (actual, from the GitHub API)

Run [47214365819](https://github.com/ayoub-hanif-evrp/DART-EV/actions/runs/47214365819) for `f28118d`, workflow "Verify exact routing": **failure**.

- ubuntu-latest / Python 3.12: pytest PASS, demo PASS, `dart-ev reproduce` **FAILURE**, verify skipped.
- ubuntu-latest / Python 3.11: pytest PASS, demo PASS, reproduce cancelled mid-step by fail-fast, verify skipped.
- windows-latest / 3.11 and 3.12: cancelled during `pip install` by fail-fast; all test steps skipped.

This matches the review's record (Ubuntu 3.12 reproduction `ValueError: package checksum mismatch: results/source/comparator_verification.json`). Documented local fact for Step 3 (not fixed here): `.gitattributes` pins `/results/**/*.json` to `eol=lf`; the committed blob of `results/source/comparator_verification.json` is LF (305 bytes) while the Windows working-tree file is CRLF (320 bytes) and the deposit manifest was refreshed over Windows CRLF bytes, so an LF checkout hashes differently. Local Windows reproduction passes; the failure is platform-dependent. Root-cause and canonicalization belong to Step 3.

### Evidence and archives inventoried and verified

- `results/verification/release_manifest.json`: 59 deposited files; all checksums verify locally (reproduce + independent verifier above).
- Local archives under `%LOCALAPPDATA%\DART-EV-archives` rehashed against `results/verification/archives.json`: `pre-final-release-bd3f78e/baseline-tree.zip` (9,661,546 B, `a1df5c54…`), `final-release-raw.zip` (93,826,278 B, `9433e01a…`), `local-prior-raw-and-prompt.zip` (129,654,288 B, `8b006702…`) — all byte-identical to their receipts.
- Runtime archive `realism-correction-31218479fe16/raw` present with 4 `tune/control` movement sets (input to `release_study.inputs()`); `pre-incremental-25cd85d` and `incremental-evidence-7a18489a5cf3` directories present (contents not re-audited this step).
- Sealed protocol records present: `configs/release.lock.json`, `configs/decisive_manifest.json`, `configs/decisive_amendment_01.json`, `results/verification/{archives,exactness,physical_readback,visual_review}.json`.
- Unique untracked scratch evidence (git-ignored, accounted for, **not** deleted): `tmp/menu-diagnostic` (128 files, 25 MB — the only raw SUMO trees of the §6 diagnostic; archival is mandatory before any cleanup, Step 9), `tmp/decisive_fresh` (120 worker checkpoint files, 0.6 MB), `tmp/final-release` restored caches, `tmp/release-reproduction` regenerated scratch, `tmp/push_final_release.py` local push helper from the earlier consolidation.

### Historical evidence preserved (pre-revision labels)

Matched 144 routes: arrival MAE 248.5 → 30 s, margin 815 → 51.6 Wh, joint 80/2/62/0. Fresh selected paths: 16 drives, 26 s / 51.0 Wh, 8/0/8/0. Local full-pipeline ratio 1.02 [0.85, 94.80] (frozen 1.5× goal **missed**). Decisive fresh-process solver-service ratio 1.04 [0.99, 1.16]. 600 s/5 s build: 368,584 states, 845 MiB, 7.90 s; 20/30-minute attempts hit caps. **Caution carried into Step 2:** decisive-panel quantities labeled Wh are internal 0.1 Wh ticks pending correction; the SUMO physical cohorts above are already physical Wh.

### Failures and limitations of this step

- Public CI is red at the baseline (documented above); green status is a Step 3/Step 10 gate, not claimed here.
- The source review document is not in the repository; if the researcher wants finding-level traceability beyond the plan's incorporation, it should be added to the repo.
- No software license exists in the repository (no `LICENSE`, none declared in `pyproject.toml`); data-license provenance is partial (Step 9). Recorded as a release decision required.

### Next

Step 2 — Fix energy units and independently reconcile historical claims. STOPPED; awaiting researcher instruction.

---

## Step 2 — Fix energy units and independently reconcile historical claims (R1)

- **Date:** 2026-12-03 (Africa/Casablanca)
- **Status:** PASS
- **Flag:** no frozen protocol file rewritten. `configs/release.lock.json` (38 files) untouched — verified: `git status` shows no change under `configs/` and no change to the locked modules; the legacy unit-prefixed integer fields in frozen schema/APIs remain a documented integer-abstract API.

### Implemented

- **Boundary helper** `src/dart_ev/incremental/units.py` (schema 1): `ticks_to_wh`, `wh_to_ticks` (raises when a Wh value is not representable on the tick grid), `soc_fraction` (validated), `require_threshold_wh`, `energy_schema`, `require_energy_schema` (fail-fast on missing/unitless metadata).
- **Migration** `scripts/migrate_decisive_units.py` (run once; originals immutable): **883 fields converted** (decisive_rows 301, decisive_summary 4, decisive_extensions 296, decisive_menu3 279, decisive_fresh_rows 0, menu_diagnostic 3) into `results/source/*_wh.json` (6 corrected exports, each stamped `{"schema": 1, "energy": "Wh", "solver_ticks_per_wh": 10, "capacity_wh": 26800, "reserve_wh": 1340}`), receipt `results/verification/unit_correction.json` (scale 10; capacity 268,000 ticks = 26,800 Wh; reserve 13,400 = 1,340 Wh; before/after headline statistics; per-file conversion counts; explicit not-converted list; raw checks unavailable locally). Row digests are opaque hashes and are untouched; previously physical datasets (SUMO cohorts, e.g. `release_forecasts.json`) were deliberately **not** rescaled.
- **Independent audit** `src/dart_ev/realism/unit_audit.py` + `scripts/verify_unit_correction.py`: own field specification, structural pair comparison (recursive, only declared energy fields may differ, each exactly original/10), and full statistic recomputation from the original row payloads. **PASS, zero errors.**
- **Publication rewiring**: `release_analysis.analyze()` loads only the corrected `*_wh.json` exports, validates the units schema on load (fail-fast), and attaches recomputed gap counts (15 positive / 6 zero). Formatting fixed: menu gaps now print at 0.1 Wh precision (`:.1f`, macros `DecisiveMenuGap`/`DecisiveMenuMax` with `places=1`) and the note states "21 comparable cells, 15 positive and 6 zero" (was "21 positive"). Deposit manifest extended with the 6 corrected exports + receipt (66 checksummed files).
- **Code/comment discipline**: `menu_diagnostic.py` now derives SOC from the real grid capacity instead of the hard-coded `16080/268000` and exports physical Wh with a units block (no SUMO rerun; the deposited output was migrated, and its SOC fraction 0.06 was already correct). Ticks-boundary notes added to `decisive.py` / `decisive_extensions.py`; `docs/model_contract.md` now distinguishes the three layers (schema-1 abstract integer units; geographic 0.1 Wh solver ticks; Wh only at the export boundary) and the tested 1/2/5 s grids; `docs/unit_correction.md` documents the correction of record.

### Corrected deployed statistics (independently recomputed from the deposited originals)

21 comparable first-site cells: **15 positive, 6 zero**; median first gap 46 ticks = **4.6 Wh**, maximum 268 ticks = **26.8 Wh**; second-site gap 456 ticks = **45.6 Wh** (4 cells); 160 coverage cells; 5 static misses, all in the single group `1499531393|restriction|static`; 0 refreshed misses; SUMO diagnostic exact-route threshold 14,984 ticks = **1,498.4 Wh**. Every user-facing artifact now agrees: `\DecisiveMenuGap` = 4.6, `\DecisiveMenuMax` = 26.8, T03 note and RESULTS.md print "median of 4.6 Wh (largest 26.8 Wh; 21 comparable cells, 15 positive and 6 zero)".

### Commands and tests

| Command | Result |
|---|---|
| `python scripts/migrate_decisive_units.py` | 883 fields converted; receipt written; originals untouched |
| `python scripts/verify_unit_correction.py` | PASS — zero errors (structure + recomputed statistics) |
| `python -m pytest tests -q` | 54 passed (41 baseline + 13 new in `tests/test_energy_units.py`: scale round-trips at 1/10/100, fractional Wh, `None` passthrough, unrepresentable-Wh failure, SOC validation failures, threshold/schema metadata rejection, audit recomputation incl. the 15/6 split and factor-of-ten tamper rejection) |
| `python -m dart_ev.release_publication build` | OK (known harmless matplotlib font warning) |
| `python scripts/build_release_manifest.py` | 66 files in the deposit manifest |
| `python scripts/verify_final_release.py` | PASS — 66 files, 22 manuscript values |
| `python -m dart_ev.release_publication reproduce` | Verified 66 deposit checksums, 22 artifacts regenerated |

Raw checks recorded as unavailable in the receipt (not recomputed this step): SUMO trace-energy magnitudes and a direct recomputation of base full-graph thresholds outside the decisive summary — deferred to Steps 3/8 evidence. If `menu_diagnostic.py` is ever rerun it now writes Wh directly; the migration + audit must be rerun before publication (recorded in `docs/unit_correction.md`).

### Limitations

- The sealed manuscript PDF still prints the old tenfold numbers; flagged here per campaign rules (manuscript frozen; regenerated `manuscript_values.*` make the PDF stale). No recompile performed.
- The 0.1 Wh tick grid in frozen code is unchanged; only exported decision quantities cross the unit boundary.

### Repository state

Local commit on `main` (this checkpoint); **not pushed** (public CI green remains a researcher-authorized-push gate, Step 3/10). Working tree clean except the researcher's untracked `prompts/DART_EV_REVIEW_REVISION_PLAN.md` (left untouched).

### Next

Step 3 — Reproducibility and public CI repair. STOPPED; awaiting researcher instruction.

---

## Step 3 — Reproducibility and public CI repair (R2/R6)

- **Date:** 2026-12-03 (Africa/Casablanca)
- **Status:** PASS (public CI green explicitly pending a researcher-authorized push; see Limitations)
- **Resulting commits (local, not pushed):** `8e78542` (canonical integrity, portable fresh workers, CI matrix), `75fb5b6` (canonical prior-evidence receipt check), plus this docs checkpoint. No frozen protocol file touched (`configs/release.lock.json` inputs unchanged; no `configs/` change).

### Root cause of the public CI failure (byte-proven, not assumed)

The Step 1 suspicion is confirmed with git plumbing. `git ls-files --eol` at the step-2 tree: `i/lf w/crlf attr/text eol=lf` for the deposited JSON. Committed blobs are pure LF (`results/source/comparator_verification.json`: blob 305 B, SHA-256 `25fbab49…`, 0 CRLF), while the Windows working tree held CRLF bytes (320 B, `6447cf52…`, 15 CRLF) rewritten after checkout by Python `write_text` generators (`decisive_fresh` run/analyze, the unit-migration script). `scripts/build_release_manifest.py` hashed raw working-tree bytes, so the manifest stored the Windows CRLF hash (`6447cf52…` = the disk hash). A fresh Ubuntu checkout materializes LF blob bytes, so `release_publication.reproduce()` raised `ValueError: package checksum mismatch: results/source/comparator_verification.json` — the exact run-47214365819 failure. Locally on Windows the same command passed only because disk bytes happened to match the CRLF-hashed manifest. Not a stale manifest (it had just been refreshed in Step 2, over the same CRLF bytes) and not a content change: LF-normalized disk bytes equal the committed blob for every deposited text file probed. `.gitattributes` already pinned `eol=lf`; generators defeated it after checkout, and this machine additionally has `core.autocrlf=true`.

### Implemented

- **Canonical byte policy** `src/dart_ev/release_integrity.py`: text payloads (`.json/.md/.tex/.csv/.bib/.txt/.yaml/.yml`) are UTF-8-decoded and LF-normalized before SHA-256; binary payloads (PNG/PDF/gzip) hashed raw; `bytes` = canonical byte count. One implementation shared by the manifest builder, `release_publication.reproduce` (regenerated-vs-deposited comparison is canonical too) and `scripts/verify_final_release.py`. The prior-evidence receipt check in `release_analysis.prior_rows` is canonical as well (its receipts record LF bytes — proven by the passing LF clone). The two raw `checksum` uses guarding machine-local SUMO archive manifests were deliberately left raw.
- **Manifest builder hardened**: verifies every expected file exists, rejects deposited-category files it does not cover (scan over `results/source/**`, figures, tables, verification JSON), never hashes itself, writes LF. Working tree normalized to canonical LF bytes (9 files; all byte-identical to their committed blobs afterwards — no content change). Manifest refreshed: 66 files, canonical hashes (e.g. comparator_verification now `25fbab49…`, the blob hash).
- **Verifier strengthened** (`scripts/verify_final_release.py`): canonical manifest verification plus independent recomputation — manuscript values (22, as before), the tick→Wh unit audit over all corrected exports, part-3 Wh statistics recomputed from corrected rows (pins 21 cells = 15 positive / 6 zero, 160 coverage cells, 5 misses in `1499531393|restriction|static`, 0 refreshed misses), and the fresh-process product (120 workers = 8×5×3 unique keys, signature mismatches recounted, peak RSS recounted). Witness replays are now reported in three disjoint classes — **executed_ok 420, failed 0, not_applicable 60** (of 480 rows); the old summary boolean counted nulls as passing, and the verifier no longer does.
- **`decisive_fresh.py` portability**: peak RSS is platform-dispatched (Windows peak working set via `GetProcessMemoryInfo`; POSIX `ru_maxrss`, KiB on Linux / bytes on macOS; MiB, process-lifetime peak, null only if the counter is unavailable) — previously it called `ctypes.windll` unconditionally and would crash on Linux. Every checkpoint now carries the SHA-256 of the sealed protocol files; resume reuses only checkpoints whose (sequence, repeat, method, protocol hash) verify, stale ones are recomputed and reported; assembly requires the exact Cartesian product and aborts on stale/extra scratch files; worker failures and timeouts (600 s cap; deposited maximum worker wall ≈ 1 s) abort with an explicit job list and assemble nothing. `_analyze` reports witness counts in the three classes. All its writers emit LF.
- **Rerun-order safety**: `decisive.analyze` writes its summary through `_write_summary`, which carries over the `part1_fresh_process` block owned by `decisive_fresh.analyze` — running the original analysis after the fresh analysis no longer erases amendment evidence. Migration-script writers emit LF bytes.
- **CI matrix**: `.github/workflows/verify.yml` gains `fail-fast: false` (matrix was already Ubuntu/Windows × Python 3.11/3.12 with identical commands; the baseline cancellation-by-fail-fast can no longer hide sibling results).
- **Docs**: `docs/reproducibility.md` documents the integrity policy, the root cause, what compact regeneration is and is not (no SUMO rerun, no manuscript build required), the fresh-worker identity/resume rules, and the licensing state (no license chosen; MIT/BSD-3-Clause/Apache-2.0 recorded as suggestions only; **release decision required** — none applied).

### Evidence (all local, this machine)

| Command | Result |
|---|---|
| `python -m pytest tests -q` | **64 passed** (54 + 10 new `tests/test_release_integrity.py`: canonicalization incl. binary-raw, CRLF/LF digest equality, tamper/missing/self-hash rejection, builder missing/uncovered/self-hash rejection, fresh-product duplicate/gap/failed-replay rejection, null-separate witness counts, factor-of-ten tamper rejection in Wh recomputation, rerun-order preservation, stale-checkpoint rejection, portable RSS > 0) |
| `.venv\Scripts\dart-ev.exe demo` | PASS |
| `.venv\Scripts\dart-ev.exe reproduce` | Verified 66 deposit checksums, 22 artifacts regenerated |
| `python scripts/verify_final_release.py` | PASS — 66 files, 22 values, 144 routes, 120 fresh workers, witness 420/0/60, gaps [4.6, 26.8] Wh |
| `python scripts/verify_unit_correction.py` | PASS — zero errors |
| Fresh clone at `75fb5b6` (`%TEMP%\dart-ev-fresh-clone`, LF checkout) | pytest 64, reproduce 66, verify, unit audit — all PASS |
| CRLF-stressed copy (55 deposited text files rewritten CRLF) | reproduce + verify + unit audit — all PASS (the byte state that failed under raw-byte hashing) |

### Limitations

- **Public CI is not green and is not claimed**: the matrix fix is committed locally; no push was authorized. To obtain the public verdict, push the step-2/3 commits (`git push origin main`, carrying `99192f3`, `8e78542`, `75fb5b6` and this checkpoint) and read the actual run. Step 10's gate still requires that green run.
- Python 3.11 and Linux were not executable on this machine (Python 3.12.10/Windows only); the POSIX RSS branch and 3.11 are covered by the matrix but only locally reviewed, not locally run. The old evidence manifest remains intact in git history (`f28118d`/`5da85f9`); the refreshed manifest supersedes it going forward.
- `dart-ev reproduce` remains a compact regeneration, not an experiment rerun; SUMO-dependent paths were untouched this step.

### Next

Step 4 — Strengthen exactness and online-update robustness. STOPPED; awaiting researcher instruction.

---

## Step 4 — Strengthen exactness and online-update robustness (R7, §3)

- **Date:** 2026-12-03 (Africa/Casablanca)
- **Status:** PASS
- **Resulting commits (local, not pushed):** implementation commit (forward-comparator fix, adversarial catalogue, stress harness, receipt, verifier/manifest wiring, model-contract note) plus this docs checkpoint. No frozen protocol file touched.

### Genuine defect found and fixed (narrowly scoped, editable code only)

The adversarial catalogue's extreme-legal-integers scenario exposed a real bug in `src/dart_ev/incremental/forward_search.py::forward_transform` (editable; not protocol-locked): the clipping bound was seeded with `_BIG = 1 << 62`, so a legal arc sample near the integer limit (`LIMIT = 2^63−1`) drove the bound negative (`min(capacity, 2^62 − (2^63−2)) < 0`) and `ForwardModel.propagate` silently destroyed a reachable label — it returned no sites where the independent direct inverse proves threshold `LIMIT−1` (capacity `LIMIT`, reserve 0, single sample `LIMIT−1`). The frozen Index/reference were correct; only the forward comparator was wrong. Fix: the bound recurrence now starts from a symbolic unbounded value (`None`) instead of a finite constant; the dead `_BIG` constant was removed. Regression evidence: the scenario is a permanent test; the retained 1,100-graph / 2,200-batch comparator corpus re-ran with **zero mismatches** (20,895 rank + 47,121 known-charge + 20,895 demand + 20,895 menu checks), so ordinary-scale behavior is unchanged. Three further initial test failures were defects of the new tests' hand-computed expectations (tie arithmetic across the reserve floor, k>S query semantics, a duplicate terminal *pair* the Batch contract rightly rejects), each verified against the direct inverse before correction — recorded here so the fix/test distinction is auditable.

### Implemented

- **Adversarial catalogue** `tests/test_exactness_adversarial.py` (14 tests): ordered positive/negative samples, saturation clipping, intermediate reserve violation (net-zero path infeasible below 14), empty domains, site-at-origin (empty witness), extreme legal integers (2^62-scale capacities, `LIMIT−1` samples), zero reserve, reserve == capacity, duplicate terminal states for one site, k > S, tie plateau from regeneration (equal thresholds, both sites minimal at −1 tick), simultaneous arc+terminal batch, close/reopen/reversal, newly reachable regions, local-vs-broad equivalence, nine invalid-batch forms each proven atomic (labels/revision/arc set untouched), revision-guard staleness, `ResourceLimit` vs `unreachable` semantics, forward-model stale-revision refusal vs demand-cache invalidation, demand/index witness replay + `path_threshold` agreement, shared-index multi-origin consistency. Every scenario cross-checks compressed Index, all-site Index, ForwardModel and DemandDrivenBackward against `reference.full_direct`; witnesses are replayed sample-by-sample and proven minimal one tick below threshold (forward `sites_at`).
- **Long-sequence stress** `scripts/stress_exactness.py` → receipt `results/verification/correctness_receipt.json` (now deposited; verifier asserts it): Part A — 60 seeded graphs × 12 revisions (random edits, no-ops, exact snapshot-reversal batches); after **every** revision, repair Index and a revision-spanning DemandDrivenBackward equal a fresh rebuild on every state (4,308 + 4,308 checks), 1,751 witness replays executed, 285 no-site states skipped (counted separately), demand cache ≤ 16 rows, apply latency p50 0.013 ms / p95 0.064 / max 0.2 (tiny fixtures, indicative). Part B — 40 online forecast revisions on the synthetic footprint (restrictions, reopenings, recent/free traffic changes): rebuild equivalence after every update, independent loose-bound + direct-inverse reconciliation 8 times, ID stability throughout; registered states grew 24 → 66 and saturated (max == last), arcs ≤ 42, update latency p50 0.216 / max 1.054 ms. **Zero mismatches in both parts.**
- **Wiring**: receipt added to the deposit manifest (67 files) and asserted by `scripts/verify_final_release.py` (mismatch_total == 0, executed replays > 0). `docs/model_contract.md` now states the verified update semantics, atomicity, resource-limit distinction and the measured (not claimed-bounded) registration growth.

### Evidence

| Command | Result |
|---|---|
| `python -m pytest tests -q` | **78 passed** (64 + 14 adversarial) |
| `python scripts/verify_comparators.py` | zero mismatches — 1,100 graphs, 2,200 batches, 3,300 revisions (retained corpus preserved) |
| `python scripts/stress_exactness.py` | zero mismatches; receipt written (counters above) |
| `.venv\Scripts\dart-ev.exe reproduce` | Verified 67 deposit checksums, 22 artifacts regenerated |
| `python scripts/verify_final_release.py` | PASS — incl. `correctness_mismatches: 0`, `stress_threshold_checks: 4308`, `stress_witness_replays: 1751` |
| `python scripts/verify_unit_correction.py` | PASS |

### Limitations

- The forward-comparator defect means any *previously deposited* result that relied on `ForwardModel` at extreme integer scales would have been wrong; no deposited artifact uses such scales (geographic ticks ≤ 268,000, tiny-fixture samples ≤ capacity ≤ 8 in the retained corpus, which re-verified identically), so no historical number changes. The 0.32 ms/1,371 ms-style unequal-service figures are untouched (Step 6/7 territory).
- Growth evidence is one cyclic synthetic footprint: registration is monotonic by design and bounded only by the finite discoverable state space under the predeclared caps; no eviction was warranted on this evidence and none was implemented.
- Menu repricing semantics (Step 5), equal-service adapters (Step 6) and the benchmark campaign (Step 7) remain open; R7 is therefore only partially addressed.

### Next

Step 5 — Repair route-menu comparator and quantify modeled completeness fairly. STOPPED; awaiting researcher instruction.

---

## Step 5 — Repair route-menu comparator and quantify modeled completeness fairly (R3/R7, §6)

- **Date:** 2026-12-03 (Africa/Casablanca)
- **Status:** PASS
- **Resulting commits (local, not pushed):** implementation commit (menu comparator, fixtures, diagnostic, protocol freeze, verifier/manifest wiring) plus this docs checkpoint. No frozen protocol file touched; `decisive.py` changed only by a docstring label (behavior unchanged).

### Implemented

- **Corrected comparator** `src/dart_ev/realism/menu_replay.py`: menus are ordered physical movement sequences (footprint move IDs + node sequence, origin start node, station ID); pricing replays the same physical sequence from the original departure through `CostView.row` under the pricing field — entry times, turn/connector delays, clock snapping, event timing, recent cutoff and insertion are recomputed by the same machinery that builds the graph, never rerouted. Rejection only for modeled causes (`movement-unavailable`, `deadline`, `energy`, representation guards). Pricing is the exact fixed-sequence inverse fold in ticks (Wh only at export). Candidates are earliest-arrival paths diversified by physical-move banning at 2/3/5/10 per site with deterministic dedup; exact-solver witnesses are not candidates; menu size and generation/pricing costs are recorded. The flawed keyed functions in `decisive.py` are labeled HISTORICAL in place and retained solely to reproduce the archived deposit.
- **Protocol frozen** before the diagnostic: `configs/menu_protocol.yaml` (schema 1) + `docs/menu_protocol.md`. Step 6 locks against it.
- **Regression fixtures** `tests/test_menu_replay.py` (9 tests): same-grid replay == expanded-witness pricing; travel-time revision that rewires timed identities (old rule discards ≥1 legal path) leaves routes legal and exactly repriced; true closure, deadline crossing and station removal each reject with the correct reason and step; menu limits monotone, deduplicated, never undercutting exact; empty menu is not an error; saturation/tie folds; terminal-mismatch and capture guards.

### Development diagnostic on the archived case (`scripts/menu_repricing_diagnostic.py` → `results/verification/menu_repricing.json`)

Reconstruction of the single archived miss group (origin `1499531393`, restriction, static menu) **validates exactly against the deposit**: exact thresholds, flawed keyed menu thresholds and coverage all reproduce (3/3). Findings, with explicit denominators (1 origin × 1 forecast revision × 5 battery cells at 1,608–5,360 Wh — correlated cells, not independent failures):

- Exact thresholds under restriction: rank 1 = 1,498.4 Wh; **rank 2 does not exist** for this origin (one reachable site), reported as null, not zero.
- Old keyed static menu priced **nothing** (empty price set): 5/5 battery cells missed — the entire archived effect for this group.
- Corrected static replay prices site 0 at exactly 1,498.4 Wh: **gap 0.0 Wh (0.0% of the 26,800 Wh capacity), 0/5 misses, no rejections**. The archived miss **does not survive** correct physical repricing.
- Refreshed menus find a single physical corridor (menu size 1 at every limit 2/3/5/10) priced 1,517.4 Wh — gap 19.0 Wh, independently matching Step 2's reconciled refreshed target (15,174 ticks); replay pricing equals expanded-graph pricing on the restricted graph. Costs: capture 34.6 ms, corrected pricing 0.44 ms, refreshed generation ≈28 ms per limit, pricing ≈0.1 ms.
- Interpretation kept honest: the static menu's zero gap is because its pre-restriction earliest paths happened to contain the optimal physical route here; the refreshed earliest menu sits 19.0 Wh above exact. Both are far below the 51 Wh typical fresh prediction error, so no physical saving is inferred. The old 5/160 figure remains visible only as a labeled historical artifact of the flawed method.

### Evidence

| Command | Result |
|---|---|
| `python -m pytest tests -q` | **87 passed** (78 + 9 menu fixtures) |
| `python scripts/menu_repricing_diagnostic.py` | validation 3/3 vs deposit; misses old 5 → corrected 0; replay==graph pricing |
| `.venv\Scripts\dart-ev.exe reproduce` | Verified 68 deposit checksums, 22 artifacts regenerated |
| `python scripts/verify_final_release.py` | PASS — incl. `menu_miss_cells {old 5, corrected 0, refreshed 0}`, `menu_corrected_gap_wh: 0` |
| `python scripts/verify_unit_correction.py` | PASS |

### Limitations

- The diagnostic is one origin/forecast group by design (the only group with archived misses); panel-wide corrected menu completeness is Step 6/7 confirmatory work under the frozen protocol, not claimed here.
- Refreshed-menu generation on this network yields one physical corridor to the reachable site; larger menus cannot be evaluated where the network offers no alternatives — recorded as menu size, not hidden.
- The manuscript still cites the old menu numbers (frozen; flagged since Step 2).

### Next

Step 6 — Implement equivalent query services and freeze a decisive benchmark protocol. STOPPED; awaiting researcher instruction.

---

## Step 6 — Equivalent query services and frozen fair-benchmark protocol (R3/R4/R7)

- **Date:** 2026-12-04 (Africa/Casablanca)
- **Status:** PASS
- **Resulting commits (local, not pushed):** implementation + this docs checkpoint. No confirmatory campaign started (Step 7 gate). No frozen release.lock inputs edited.

### Implemented

- **Equal-service adapters** `src/dart_ev/realism/service_adapters.py`: identical contracts for `rank_thresholds`, `thresholds_witnesses`, `known_battery`, `battery_sweep` across exact methods `index-topk`, `index-rebuild` (static-graph equivalent of top-k; lifecycle rebuild is OnlineIndex mode), `index-allsite` (sparse storage, service truncated to k), `demand-driven` (witness reconstruction when requested), `forward` (early-stop known-charge). Approximate `menu-physical` from Step 5 (`exact=False`). Tie rule: ordered threshold values must match the all-site frontier; alternative valid site IDs at equal thresholds accepted (`valid_topk`). Witnesses independently replayed and proven minimal one tick below where applicable.
- **Cost boundaries** `src/dart_ev/realism/benchmark_boundaries.py`: machine-readable `COMPONENTS` and `BOUNDARIES` (`shared_preconstructed_graph`, `end_to_end_lifecycle`), lifecycle formula, new ratio direction **baseline / DART-EV**, and `HISTORICAL_UNEQUAL_SERVICE` labeling the banned 0.32 vs 1371 ms / 1.7 vs 38.8 s headlines plus the archived component diagnostics and missed 1.5× goal.
- **Origin sampling** `src/dart_ev/realism/benchmark_design.py`: `optimistic_quartiles` over 6,188 legal edges; independent samples per origin count (not nested prefixes); runtime topology copy so locked Footprint registers `start:` moves for sampled origins.
- **Preflight + smoke** `scripts/benchmark_preflight.py` → `results/verification/benchmark_smoke.json`: synthetic fixture cross-check **zero mismatches** across all exact methods; Casablanca development field cold builds — **11 ok / 3 resource_limit** (600 s/2 s, 1200 s/5 s, 1800 s/5 s). Notably 1–64 origins at 300 s/5 s all complete; 16 origins at 600 s/5 s completes (381,697 states).
- **Protocol frozen**: `configs/review_benchmark_protocol.yaml` (24-cluster design, services, boundaries, principal cells, expected caps) + immutable lock `configs/review_benchmark.lock.json` (SHA-256 of protocol/adapters/smoke). Docs: `docs/benchmark_contract.md`. Second network **blocked** (no licensed matched network) — recorded, Casablanca sensitivity substitutes.

### Evidence

| Command | Result |
|---|---|
| `python -m pytest tests/test_service_adapters.py tests/test_benchmark_design.py -q` | 9 passed |
| `python scripts/benchmark_preflight.py` | smoke 0 mismatches; 11 ok / 3 caps; 6,188 legal origins |
| `python scripts/freeze_benchmark_protocol.py` | lock written |
| Full suite / reproduce / verifiers | run at checkpoint |

### Limitations

- Full confirmatory campaign is **not** started (awaits Step 7 authorization).
- `index-rebuild` on a static preconstructed graph is answer-equivalent to top-k; its distinct cost appears only under the lifecycle boundary with OnlineIndex `rebuild=True`.
- Hypothetical 10/25/50 sites and k=5/10 cells are designed in the protocol but not preflight-executed beyond k=2 cold builds.
- Second network remains blocked.

### Next

Step 7 — Execute the fair computational campaign and diagnose practical value. STOPPED; awaiting researcher instruction.

---

## Step 7 — Execute the fair computational campaign and diagnose practical value (R3/R4/R7, P1)

- **Date:** 2026-12-04 (Africa/Casablanca)
- **Status:** PASS
- **Resulting commits (local, not pushed):** fair-campaign runner + sealed results + this docs checkpoint. No manuscript edits. No push. Protocol/lock bytes unchanged during the run.

### Executed

- Lock verified at run start (`configs/review_benchmark.lock.json`, sealed 2026-12-04T15:54:07Z). Job enumeration: **108** sealed jobs (3 resource_limit, 75 cold_scaling, 24 lifecycle_cluster, 5 long_sequence, 1 menu).
- Runner: `src/dart_ev/realism/fair_campaign.py` — one worker sequence, per-job scratch checkpoints under `tmp/fair_campaign/` (108 JSON; retained for Step 9 archive), assembled deposit `results/source/fair_campaign/{rows,summary}.json`.
- Lifecycle accounting (fixed before confirmatory run): equal cold-build charge; revision discovery shared to on-demand as mean(repair, rebuild); service-only totals separate. Traffic label on every lifecycle row: `scenario_on_shared_historical_model`.
- Independent analysis: `python -m dart_ev.realism.fair_campaign analyze` → `results/verification/fair_campaign_receipt.json` + `scientific_conclusion.md`.

### Headline results (ratio = baseline / DART-EV)

| Endpoint | Result |
|---|---|
| Jobs | 105 ok / 3 resource_limit / 0 mismatches |
| Lifecycle vs demand-driven | median **1.239**, p90 **1.360**, wins **24/24** |
| Lifecycle vs forward | median **2.119**, p90 **2.709**, wins **24/24** |
| Lifecycle vs rebuild | median **1.000**, 13 wins / 11 losses (near parity) |
| Service-only vs demand (secondary) | median ≈ **2753** (not a lifecycle claim) |
| Long sequence repair vs rebuild | median ratio ≈ **3.36**; 0 threshold spot mismatches |
| Menus | refreshed L2–L10: **0** miss cells; static: **8** miss cells/limit; gap-first median 4.9 Wh |
| Caps | 600 s/2 s, 1200 s/5 s, 1800 s/5 s → `resource_limit` (states ≈ 600k) |
| Verdict | `EXACT_METHOD_CONDITIONAL_BENEFIT` — conditional on this panel/boundary; not a general real-time claim |
| Historical 1.5× goal | still missed; retained |

### Evidence

| Artifact | Role |
|---|---|
| `results/source/fair_campaign/rows.json` | All 108 job records |
| `results/source/fair_campaign/summary.json` | Compact analysis twin of receipt |
| `results/source/fair_campaign/scientific_conclusion.md` | Honest help / no-help scope |
| `results/verification/fair_campaign_receipt.json` | Machine-readable receipt |
| `tmp/fair_campaign/*.json` | Per-job scratch (git-ignored; archive in Step 9) |

### Limitations

- Break-even is observed at cluster lifecycle totals only; denser per-query cumulative curves were not in the sealed cadence.
- Second network remains blocked.
- Manuscript not updated (stale performance headlines may remain — flagged, not edited).
- No algorithm retuning after seeing results; analysis verdict text refined only to avoid overclaiming rebuild superiority.

### Next

Step 8 — Independent physical validation of both site ranks and near-deadline decisions. STOPPED; awaiting researcher instruction.

---

## Step 8 — Independent physical validation of both site ranks and near-deadline decisions (R5, P1)

- **Date:** 2026-12-04 (Africa/Casablanca)
- **Status:** PASS (reserve-buffer comparator deferred by design)
- **Resulting commits (local, not pushed):** Step 8 runner + sealed SUMO panel deposits + this docs checkpoint. Prior 144-route / 32-probe deposits untouched. No manuscript edits. No push.

### Sealed plan (before outcomes)

- Protocol `configs/physical_validation_step8.yaml` + lock `configs/physical_validation_step8.lock.json` (sealed `2026-12-04T17:44:26Z`).
- Seeds **290001…290011** (6 paired draws), disjoint from fit/tune/holdout/release/diagnostic/fair-benchmark.
- Scopes kept scientifically distinct: `rank1` (selected-witness timely prediction), `rank2` (same-initial-state alternative + exogenous first-site-removed), `rank1_deadline` (fixed-route deadline stress).
- Preflight: one development control (`test-01-R`, seed 290001) before freeze.
- Fit/motion: archived corrected fit (`tmp/final-release/fitted.json`); not refit.

### Panel execution

| Item | Result |
|---|---|
| Controls / probes | 12 matched controls; **36/36** sealed probes **valid** |
| Rank site distinctness | **12/12** pairs distinct |
| Rank1 arrival / margin MedAE | **29.5 s** / **31.1 Wh**; joint **8/0/4/0**; FP/(TP+FP)=**0** |
| Rank2 arrival / margin MedAE | **63.0 s** / **53.4 Wh**; joint **4/4/4/0**; FP/(TP+FP)=**0.5** (reported) |
| Deadline stress | predicted late **8/12**, actual late **6/12** (late class supported only under this stress) |
| Raw readbacks | **36/36** independent |
| Ablations | 216 predictor-only rows on sealed routes (no extra SUMO) |
| Reserve buffer | **deferred** (no separate development calibration; test set not used to tune) |
| Prior 2 false-feasible | retained / visible |

### Evidence

| Artifact | Role |
|---|---|
| `results/source/step8_physical/{forecasts,outcomes,cases,traces,ablations,raw_readback,summary,scientific_conclusion}.*` | Sealed plan, outcomes, metrics |
| `results/verification/step8_physical_receipt.json` | Machine-readable receipt |
| `tmp/step8-physical/` | Raw SUMO trees (git-ignored; archive in Step 9) |
| `docs/physical_validation_step8.md` | Human protocol |

### Limitations

- Reserve-buffer advisory comparator not evaluated (deferred).
- Rank-2 false-feasible rate is material on this small panel — a result, not permission to hide.
- Zero network-wide safety claim; operational charger status unobserved.
- Manuscript not updated.

### Next

Step 9 — Strengthen evidence accessibility, realism scope and reproducibility. STOPPED; awaiting researcher instruction.

---

## Step 9 — Strengthen evidence accessibility, realism scope and reproducibility (R6, P1/P2)

- **Date:** 2026-12-04 (Africa/Casablanca)
- **Status:** PASS (public raw deposit / Zenodo / LICENSE remain researcher actions)
- **Resulting commits (local, not pushed):** archive/restore tooling, local raw ZIPs + receipts, replication-bundle index, provenance/repro/model/archives docs, this ledger. No manuscript edits. No Zenodo upload. No LICENSE invented.

### Archived unique evidence (before cleanup)

| ZIP (under `%LOCALAPPDATA%/DART-EV-archives/review-revision-step9/`) | Members | Verified |
|---|---:|---|
| menu-diagnostic-raw.zip | 128 | member SHA-256 round-trip |
| step8-physical-raw.zip | 519 | member SHA-256 round-trip |
| fair-campaign-scratch.zip | 108 | member SHA-256 round-trip |
| decisive-fresh-scratch.zip | 120 | member SHA-256 round-trip |

`scripts/restore_local_archives.py verify` PASS for pre-final-release ZIPs **and** the four review ZIPs. Receipt: `results/verification/archives.json` (`review_revision_step9` block). Public availability explicitly **local-only**.

### Redistributable minimal package

- Compact path: git checkout + `dart-ev reproduce` / `verify_final_release.py` (relative paths; no LOCALAPPDATA required).
- Index: `results/verification/replication_bundle.json` (commands, deps, compact deposit count, raw archive index, license decision-required, field-scope flags).
- Restore helper: `scripts/restore_local_archives.py` with `$DART_EV_ARCHIVES` override; `scripts/archive_review_raw.py` for recreating review ZIPs.
- Casablanca scenario fetch remains `scripts/fetch_casablanca.py`.

### Field / license audit

- Documented: no local field calibration; SUMO ≠ measured traffic; VED ≠ local trajectories; charger operating status unobserved; charging-listing redistribution unverified; fixed reserve not a certified safety limit.
- Software **LICENSE** still absent — release decision required (not applied here).
- No private GPS redistributed. No DOI/tag suggested as published.

### Docs updated

`docs/archives.md`, `docs/reproducibility.md`, `docs/data_provenance.md`, `docs/model_contract.md` (Steps 4/7/8 scope), `docs/claim_evidence_matrix.md`, action matrix R6/P1/P2.

### Limitations

- Raw archives are not publicly downloadable until the researcher authorizes an external deposit.
- Immutable public release tag / DOI deferred to post-verification authorization (Step 10 gate / researcher).
- Literature comparison notes: no separate new file; provenance + model contract carry the scope limits.

### Next

Step 10 — Consolidate results, clean visual presentation, remove obsolete material and perform final release audit. STOPPED; awaiting researcher instruction.

---

## Step 10 — Consolidate results, clean visuals, cleanup and final release audit

- **Date:** 2026-12-04 (Africa/Casablanca)
- **Status:** PASS (public CI / LICENSE / Zenodo remain researcher permission blockers)
- **Verdict:** `EXACT_METHOD_CONDITIONAL_BENEFIT`
- **Resulting commits (local, not pushed):** consolidated RESULTS/FINAL_REPORT/validated_claims; F05/F06 rewired to fair campaign; T02/T03 updated; verifier extended; visual archive; this ledger. **No manuscript edits. No push.**

### 10.1 Authoritative package

- `results/RESULTS.md` — rewritten narrative (stale-manuscript warning; fair campaign + Step 8; missed 1.5× retained)
- `FINAL_REPORT.md` — method / historical / fair / physical / accessibility / negatives / R-map
- `results/source/validated_claims.json` — 9 machine-readable claims with sources/hashes/scope

### 10.2 Figures and tables

- Pre-rebuild visuals archived to `%LOCALAPPDATA%/DART-EV-archives/review-revision-step10/pre-rebuild-visuals`
- Active set unchanged in count: **6** main PNG + **3** supp PNG + **4** main MD + **3** supp MD (PNG/MD only)
- F05/F06 now plot sealed fair-campaign lifecycle and cold scaling (not unequal-service decisive headlines)
- T02 adds Step 8 rank1/rank2/deadline rows; T03 footnotes fair-campaign lifecycle ratios
- Visual review receipt: `results/verification/visual_review_step10.json`

### 10.3 Cleanup

- Retained: paper/, protocol locks, solvers used as baselines, unique deposits, `.gitignore`
- Archived (not deleted from git history): prior active visuals to local Step 10 archive before regenerate
- No force-push; no history rewrite; scratch SUMO trees already archived in Step 9

### 10.4 Verification

| Check | Result |
|---|---|
| `pytest` | PASS (full suite) |
| `python -m dart_ev.release_publication reproduce` | PASS — 91 checksums, 22 regen artifacts |
| `python scripts/verify_final_release.py` | PASS — fair + step8 + validated_claims included |
| `python scripts/verify_unit_correction.py` | PASS |
| Public CI | **Pending** researcher-authorized push |
| Lock status | `configs/review_benchmark.lock.json` → `executed-step-7` |

### Final decision

Exact finite-model method with conditional lifecycle benefit vs strong on-demand baselines on the sealed scenario panel; rebuild near parity; physical ranks/deadlines validated with transparent false-feasible and late-class counts; evidence locally recoverable. Simulation ≠ field safety. Publication acceptance out of scope.

### Next

Campaign complete at Step 10 checkpoint. Researcher may authorize push/CI, LICENSE, and any external deposit separately.
