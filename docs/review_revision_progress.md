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
