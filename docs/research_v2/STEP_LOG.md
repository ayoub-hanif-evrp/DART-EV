# Step log

## 2026-12-14 — STEP 15B + STEP 16 (complete remaining track)

**Status:** 15B `BLOCKED`; 16 `PASS` (conditional submission readiness)

User authorized complete remaining steps. 15B marked blocked: locks forbid tuning on Step 8 / Package 3; no sealed development-only residual calibration. Preserved historical 56-trip / Step 8 records without safety claims. STEP 16A locked certification-service scope (`PAPER_SCOPE_v2.md`) under G5 `COMPLETE_NO_GO_CLAIM`. Rewrote `paper/MANUSCRIPT.tex` to current figures + v2 macros; removed stale figure paths and invalidated speedup macros. Deposited `REPLICATION_v2.md` and `FINAL_AUDIT.md` (self-audit disclosed). Archive members 146/146 hash-match after CRLF repair; live compare FAIL only on evolved originals (manuscript, bib, prompt, gitattributes). `pdflatex` not on PATH — PDF compilation not performed. Sole branch `main`. No DOI/license chosen.

---

## 2026-12-13 — STEP 15A (outage-resilient accessibility)

**Status:** `PASS` (15B DEFERRED)

User `next` after G5 STOP interpreted as authorize STEP 15A only. Implemented `R_outage(k,f)=R_(k+f)` and `ΔR` with explicit ∞ / undefined premium rules; certified premium intervals from `L_j`/`U_j`. Validated by enumerating outage sets on demo, `synthetic_external_v1`, and an 8-site fixture (all cases match identity). Application distributions on synthetic + fixture; Casablanca primary inventory (4 snapped sites) recorded without city-scale Index campaign. Figures deposited. **No physical safety / correlated-outage claims. No STEP 15B. No STEP 16.**

---

## 2026-12-13 — STEP 14R-H2 (conditional confirmatory execution)

**Status:** `COMPLETE` (campaign); gates `ITERATE` / `ITERATE` / `COMPLETE_NO_GO_CLAIM`

Phase-1 preflight PASS (hard worker limits, full panel dispatch, checkpoint safety). Froze amendment-02 (matched services; seed separation). Executed confirmatory holdouts: **1138** rows, **0** validity failures, 15 capped RESOURCE_LIMIT probes. Exact service slower than demand (paired median ratio ≈0.026). Dynamic > static cert only. Casablanca neighborhoods depth 1–2 only. Scientific report deposited. **No STEP 15/16.** No top-tier performance claim.

---

## 2026-12-13 — STEP 14R-H1

**Status:** `PASS` (execution readiness; confirmatory not launched)

Deferred confirmatory-v2 execution. Confirmed 5/5 accounting audit findings; repaired oracle recorded-output validation, dynamic cert service timing split, early-vs-matched counters, bound-table disclosure. Implemented executable `confirmatory_runner.py` (dry-run/checkpoint/auth/smoke). Amendment-01 enumerates **4334** method invocations. Scalability bands + Casablanca neighborhood proposals prepared. Dev-seed smoke only (1600x). Original v2 checksum preserved. G2/G3/G4 remain ITERATE. No STEP 15.

---

## 2026-12-13 — STEP 14R-H

**Status:** `PASS` (protocol freeze only)

Froze `confirmatory-v2` aligned with 14R-A–G methodology and ITERATE gates: `CAMPAIGN_PROTOCOL_v2.md`, `configs/confirmatory_campaign_v2.yaml`, `CAMPAIGN_APPROVAL_v2.md`, runner design + refuse-gated `confirmatory_v2.py`, protocol SHA-256 deposit. Disjoint 15xxx holdout seeds; equal-service timing; neighborhood Casablanca only. **confirmatory-v1 unchanged (DEFERRED).** No execution. G5 remains `NOT_STARTED`.

---

## 2026-12-13 — STEP 14R-G

**Status:** `PASS` (pilot executed; scientific gates reevaluated honestly)

Froze `PILOT_PROTOCOL_v2` + `configs/cert_revised_pilot_v2.yaml`. Implemented equal-service revised harness (`revised_pilot.py`) with 14R-A–F methods, matched baselines, origin diversification, graph-build outside timers, evidence checker inside cert service totals, oracle outside. Ran panels A–E (685 rows): tiny/medium synthetics, dynamic lifecycle, `synthetic_external_v1`, local Casablanca neighborhood. **G2_DECISION_v2 = ITERATE**; **G3G4_DECISION_v2 = ITERATE**. Historical static/dynamic pilot deposits preserved. No confirmatory-v1. No 14R-H.

---

## 2026-12-13 — STEP 14R-F

**Status:** `PASS` (implementation gate only)

Resolved machine-local Casablanca `network.json` via release-archive path (no download). Campaign env gate left unchanged. Bounded charging-edge neighborhood implicit smoke EXACT (3/6268 roads). Site identity: 4 physical sites. External InTAS/MoST/BNetzA acquisition documented only. **G2/G3/G4 remain ITERATE.** No 14R-G. No confirmatory-v1.

---

## 2026-12-13 — STEP 14R-E

**Status:** `PASS` (implementation gate only)

Genuine reuse: classify worsening/improving/mixed before `Graph.apply`; revalidate witnesses; continue refinement from previous expanded states (`seed_expanded`). Analytic Inverse dominance replaces battery-domain envelope scans. Cold `reuse=False` ablation retained. Limited demo lifecycle ranks match static solve. **G2/G3/G4 remain ITERATE.** No confirmatory-v1. No 14R-F.

---

## 2026-12-13 — STEP 14R-D1

**Status:** `PASS` (implementation gate only)

Independent review of `77327e8` accepted the evidence/oracle split but required soundness repairs.

All D1.1–D1.8 findings **CONFIRMED** and repaired (see `results/v2/step_14rd1/`). 14R-D receipts preserved. No 14R-E. No confirmatory-v1. G2/G3/G4 remain `ITERATE`.

---

## 2026-12-13 — STEP 14R-D

**Status:** `PASS` (implementation gate only)

### Delivered

1. Separated **evidence** certificate verification from **oracle** `full_direct` sandwich.
2. Default `check_certificate` uses evidence mode (identity, coverage, L/U rebuild, witnesses, status semantics) without unconditional `full_direct`.
3. `oracle_crosscheck_certificate` / `verification="oracle"` retained for tractable development corpora.
4. Props V1–V2 drafted (`proofs/scalable_verification.md`); checker proof updated.
5. Tests: `tests/test_14rd.py` + existing checker/audit suites green.
6. Limited cost-separation smoke: `results/v2/step_14rd/`.

### Non-claims

- Sublinear checking.
- G2/G3/G4 PASS.
- 14R-E+ / confirmatory-v1.

---

## 2026-12-13 — STEP 14R-C

**Status:** `PASS` (implementation gate only)

### C0 findings

1. **site_time + implicit `n_states()`:** CONFIRMED unsound — disabled unless `site_terminal_layer_index()` provided.
2. **Digest:** CONFIRMED incomplete — now hashes roads/vehicle/hist/motion/semantics; mutation invalidates.
3. **Integer IDs:** CONFIRMED non-portable — physical keys documented; expansion-order test.
4. **Witness Graph rebuild:** CONFIRMED overhead — `replay_materialized` avoids discovered-graph builds.
5. **KC + ∞ ranks:** CONFIRMED — missing rank (L=U=∞) → `CERTIFIED_INSUFFICIENT`.

### C1–C5

- Incremental DP (Prop. I1) with full recompute ablation; verified after every expansion.
- Top-k compression documented; **not** default.
- Certificate-directed frontier + starvation prevention (Prop. P1).
- `spatial` bound via `grid_geometry` lower.
- Limited fixture smoke: all methods EXACT; complete query discovers 43/43 (disclosed).

### Not started

14R-D+; confirmatory-v1.

---

## 2026-12-13 — STEP 14R-B

**Status:** `PASS`

### Actions

1. Implemented `ImplicitFineGridModel` over `CostView.row` (topology + forecast movements).
2. Stable physical keys `(location, layer)`; Inverse compiled lazily; terminals from `site:*`.
3. Kept `GraphReferenceModel` as explicit adapter; added `solve_model` for either model.
4. Equivalence vs `build_graph_only` on realism fixture; avoidance smoke (3 vs 43 states after root expand).
5. Receipt `results/v2/implicit_model/`; ledger; no 14R-C+; no confirmatory.

### Not started

14R-C through 14R-H (await authorization).

---

## 2026-12-13 — STEP 14R-A

**Status:** `PASS`

### Actions

1. Independent adjudication of certificate identity, checker, and pilot timing concerns.
2. Shipped identity schema v2 (topology + full request digests); hardened checker + adversarial tests.
3. Equal-service timing contract; pilot runners updated (deposited G2/G3 summaries marked `REQUIRES_RERUN`).
4. `DynamicCertifiedSession.on_graph_revision` for fair dynamic invalidation path.
5. Receipt `results/v2/audit_14ra/receipt.json`; ledger updates; no confirmatory launch.

### Not started

14R-B through 14R-H (await authorization).

---

## 2026-12-13 — STEP 14A

**Status:** `PASS` (protocol freeze only)

### Actions

1. Pre-registered RQ1–RQ5 (RQ6 deferred to STEP 15) under G2/G3/G4 `ITERATE`.
2. Froze `configs/confirmatory_campaign_v1.yaml` + `CAMPAIGN_PROTOCOL_v1.md` with staged panels A–F, seeds, metrics, failure treatment.
3. Estimated budget ~1695 synthetic jobs / ≤1 h wall (≤4 h if Casablanca env); no downloads.
4. Wrote `CAMPAIGN_APPROVAL.md` with explicit launch phrases; no confirmatory runner executed.
5. Protocol load tests green; ledger; commit.

### Findings

- Under ITERATE gates, campaign success = validity + honest characterization, not mandatory certified speedups.
- Execution and Gate G5 remain blocked pending user approval.

### Not started

STEP 14B–D (execution/analysis); STEP 15–16.

---

## 2026-12-13 — STEP 13

**Status:** `PASS`

### Actions

1. Inventoried local Casablanca geometry/sites + empty OCM manifest; no unauthorized downloads.
2. Wrote `NETWORK_DATASET_MANIFEST.md` (licenses, blockers, InTAS GPL-3.0 recheck).
3. Implemented site-identity grouping (`site_identity.py` + `SITE_IDENTITY.md`); connectors ≠ sites.
4. Integrated author-owned second network `synthetic_external_v1` (`SYNTHETIC_STRESS`) with oracle smoke.
5. Selected MoST as third-network candidate; status `PENDING_USER_DOWNLOAD_AUTH` (grade caveat).
6. Narrowed geographic claims to Casablanca-only city panel; results under `results/v2/network_integration/`.

### Findings

- Primary CSV already has 4 physical sites; exploded EVSE rows regroup to the same `canonical_id` set.
- Historical v1 “second network blocked” remains true for sealed deposits; research path unblocked via synthetic.

### Not started

STEP 14 (campaign — needs explicit plan/budget auth). InTAS/MoST downloads unauthorized.

---

## 2026-12-13 — STEP 12

**Status:** `PASS`

### Actions

1. Profiled component timings; implemented one representation change: interned `Inverse.compile` via `lru_cache`.
2. Isolated per-method fresh-process memory eval (`memory_eval.py`); Windows peak RSS + tracemalloc; label counts separate from RAM.
3. Did **not** implement inactive-state GC (proof required).
4. Results in `results/v2/memory_eval/`; oracle regressions green; ledger; commit.

### Findings

- Inverse cache hits observed (28 across runs) — representation sharing, not algorithmic novelty.
- RSS deltas vs graph-only recorded per method; no language rewrite.

### Not started

STEP 13 (networks / site inventories).

---

## 2026-12-13 — STEP 11

**Status:** `PASS` — Gates G3/G4 = `ITERATE`

### Actions

1. Froze `configs/cert_dynamic_pilot_v1.yaml` (non-repeating + repeating; 11B not authorized).
2. Implemented `dynamic_pilot.py` + runner; compared index/demand/selective/snapshot/cert-static/cert-dynamic.
3. Ran pilot: 106 rows; validity PASS; Casablanca SKIPPED.
4. Median T_ms: dyn≈3.70 < static≈6.51 but > selective≈0.29 / demand≈0.25.
5. Wrote `G3G4_DECISION.md` + `results/v2/dynamic_pilot/*`; ledger; commit.

### Not started

STEP 12; optional 11B still unauthorized.

---

## 2026-12-13 — STEP 10

**Status:** `PASS` (G3a) — narrowed under G2 `ITERATE`

### Actions

1. User `next` after G2 interpreted as authorize narrowed dynamic maintenance (correctness, not speedup).
2. Implemented `DynamicCertifiedSession`: versioned cache, noop keep, nonempty → invalidate + witness salvage, envelope membership probe, static ablation, UNSUPPORTED grid semantics.
3. Wrote `proofs/dynamic_repair.md`; adversarial suite `tests/test_dynamic_repair.py` (17 tests) covering mandatory 10D cases.
4. Archive verify; ledger; commit. No performance claims.

### Not started

STEP 11 (dynamic pilot) — still no certified speedup claims without redesign evidence.

---

## 2026-12-13 — STEP 09

**Status:** `PASS` — Gate G2 = `ITERATE`

### Actions

1. Froze `configs/cert_static_pilot_v1.yaml` (predeclared cells).
2. Implemented `static_pilot.py` + `scripts/run_cert_static_pilot.py`.
3. Ran synthetic panel: 528 rows; validity 0 failures; Casablanca `SKIPPED` (no `DART_EV_TEST_NETWORK_JSON`, no download).
4. Wrote `results/v2/static_pilot/{rows,summary,REPORT}` and `docs/research_v2/G2_DECISION.md`.
5. Archive verify; ledger; commit.

### Headline measurements (exact, uncapped cert)

- Median materialized fraction cert/index: 0.375 / 1.0
- Median states cert/demand: 4 / 4
- Median total ms cert(+checker)/index/demand: ~2.45 / ~0.16 / ~0.10
- Known-charge certified: 24; tolerance-met: 72; capped early decisions: 123

### Not started

Step 10 blocked pending user G2 choice.

---

## 2026-12-12 — STEP 08

**Status:** `PASS`

### Actions

1. Defined `dart-ev-cert-v1` serialization (`certificate_format.py`) with materialization IDs, digests, ranks, witnesses, proof refs.
2. Implemented independent `certificate_checker.py`: live digest/revision, H rebuild + coverage, witness replay/minimality, `full_direct` / `reachable_forward` claim checks.
3. Documented TCB + non-sublinear limitation in `proofs/certificate_checker.md`.
4. Mutation suite + adversarial seed `808` (30 graphs); honest certs accepted; false EXACT/known-charge rejected.
5. Checker overhead measured separately (`results/v2/checker_smoke/summary.json`).
6. Archive verify; ledger; commit.

### Not started

STEP 09 (static scalability pilot / G2).

---

## 2026-12-12 — STEP 07

**Status:** `PASS`

### Actions

1. Implemented `resource_envelopes.py`: compact optimistic Inverse envelope (07A), pointwise-min comparator, `site_time` frontier filter (07B).
2. Wired `CertifiedRequest.bound_policy` (`baseline` | `site_time`); default remains `baseline`.
3. Wrote `proofs/resource_envelopes.md` (Prop. E1–E2); property/exhaustive tiny-domain tests; paired ablation smoke (25 random graphs).
4. No coarse quotients; no net-energy heuristic; archive verify; ledger; commit.

### Findings

- Envelope library sound under property tests; weaker than pointwise min (expected).
- `site_time` sound vs oracles; kept **opt-in** (not promoted to default solely for sounding tighter).

### Not started

STEP 08 (independent certificate checker).

---

## 2026-12-12 — STEP 06

**Status:** `PASS`

### Actions

1. Implemented `src/dart_ev/certified/`: contracts, GraphReferenceModel, MaterializedSubgraph, frontier lowers, witness uppers, rank certificates, refinement loop, `solve` API.
2. Modes: exact / tolerance / known_charge with expansion and time budgets; honest `RESOURCE_LIMIT` / `UNRESOLVED`.
3. Tests vs `full_direct` / forward / path oracles; intermediate `L≤R*≤U` sandwiches; monotonic fresh bounds; C2/C8 guards; 40 random tiny DAGs.
4. No empty placeholders for Steps 07/08/10; no coarse quotients; archive verify; ledger; commit.

### Not started

STEP 07 (resource envelopes / tighter abstractions).

---

## 2026-12-12 — STEP 05

**Status:** `PASS` (Gate G1)

### Actions

1. Wrote `proofs/certification_static.md` (`dart-ev-cert-static-proof-v1`): assumptions A1–A8/W1; order-statistic sandwich O1–O2; Services A/B/C criteria; frontier lower/upper F1; optional `grid_geometry` exclusion F2; refinement/termination R1–R2; truncation theorem T1; counterexamples C1–C9 with expected values; proof→test plan; G1 checklist.
2. Design narrowing: certify via **lazy fine-grid materialization** only; coarse-time quotients explicitly out of v1 (C1/C9).
3. Linked site-set separation from `PROBLEM_CONTRACT.md` to the proof §1.3.
4. No solver code in this step; archive verify; ledger; local commit.

### Not started

STEP 06 (minimal certified lazy fine-grid solver).

---

## 2026-12-12 — STEP 04

**Status:** `PASS`

### Actions

1. Implemented `SelectiveDemandCache` (`src/dart_ev/comparators/selective_demand.py`): dependency-tracked demand rows; observe_apply invalidation; conservative clear on unobserved revision / state-list growth; no Index rows.
2. Implemented `BoundedSnapshotCache` (`snapshot_cache.py`): full semantic digest + LRU entry budget; no future-revision prefill.
3. Implemented smoke harness (`harness.py`) with methods: index-topk/rebuild/allsite, demand-driven, forward, selective-demand, snapshot-cache; shared `graph.apply`; Index repair without double mutation; validation vs `full_direct` outside timers; seeded method shuffle.
4. Documented A* scope in `docs/research_v2/BASELINE_HARNESS.md`: `ForwardModel` is the matched label-setting comparator.
5. Tests: `test_selective_demand.py`, `test_snapshot_cache.py`, `test_baseline_harness.py` (16 passed).
6. Archive verify; ledger update; local commit.

### Not started

STEP 05 (static certification proofs). No large campaign.

---

## 2026-12-12 — STEP 03

**Status:** `PASS`

### Actions

1. Closed Step 02 with commit `044957f` (user: finish steps completely).
2. Verified seed literature via DOI/publisher/arXiv/ICDE accepted list; inspected open full texts/preprints where available.
3. Rewrote `docs/research_v2/LITERATURE_MATRIX.md` with access tags and explicit non-novelty statements.
4. Wrote `docs/research_v2/PROBLEM_CONTRACT.md` (`dart-ev-cert-problem-v1`): finite DAG model, three services (exact / tolerance / known-charge), statuses, non-goals.
5. Updated ledger (STATE, DECISIONS, RISKS, ARTIFACT, CLAIM matrix).
6. Archive verify PASS; no algorithm/campaign changes.

### Access highlights

- FULL_TEXT / AUTHOR_PREPRINT: He et al. (opt-online), Pottel & Goel (arXiv), Baum et al. (DROPS), Rajan et al. (DROPS), Ahmadi & Jalili (arXiv+AAAI record), Lifelong-GLS, Adapton.
- ABSTRACT_ONLY: Zhang et al. ICDE 2026 (DOI verified; IEEE full text not obtained).

### Not started

Steps 04–05 (fair harness / static certification proofs).

---

## 2026-12-12 — STEP 02

**Status:** `PASS`

### Preflight

- Archive verify PASS; manifest SHA unchanged.
- Branch `research/v2-step01-reporting-corrections` @ parent `743b5de`.

### Inventory

Existing oracles/tests: `forward_oracle`, `reference.full_direct`, `verification.exhaustive/randomized`, `tests/test_exactness_adversarial.py` (14), `test_forward_search.py`, historical `correctness_receipt.json` (0 mismatches).

### Actions

1. Full local pytest: **124 passed, 1 skipped** (`test_benchmark_design` geographic sampling without `DART_EV_TEST_NETWORK_JSON`).
2. Wrote `docs/research_v2/SERVICE_CONTRACT.md` (`dart-ev-reference-service-v1`).
3. Added independent `path_oracle.path_enumeration_thresholds` (did **not** modify release-locked `forward_oracle.py`).
4. Added `tests/test_independent_oracle.py` (triple-oracle agreement, adversarial cases, frozen seeds).
5. Froze `results/v2/baseline_oracle/{corpus,environment}.json`; exhaustive receipt 95200 inverse comparisons / 13824 graphs / 85938 witnesses.
6. Regenerated v2 baseline_corrected + v2 manifest; archive re-verify PASS.

### Development / holdout seeds

- Development: `42000–42039` (40 graphs)
- Holdout: `43000–43019` (20 graphs), disjoint

### Not started

STEP 03 (literature / problem contract). No adaptive discretization / certificates.

---

## 2026-12-12 — STEP 01

**Status:** `PASS` (origin-scaling demand timings: `REQUIRES_RERUN`)

### Preflight

- `python scripts/verify_dart_ev_v1_archive.py` → PASS; manifest SHA-256 unchanged `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164`
- Git: created branch `research/v2-step01-reporting-corrections` from `main` @ `8ab156a`
- `tmp/` non-destructive inventory: decisive_fresh (120), fair_campaign (108), final-release (1), menu-diagnostic (128), package2_campaign (114), package3-physical (767, ~170 MB), step8-physical (519, ~119 MB). Not deleted. Unique raw may exist here; durable copies also in external archives / compact deposits.

### 01A — Mixed-horizon compression

Confirmed defect: `compression_stats` / `package2_campaign.analyze` aggregated by `S` without filtering `budget_s`. Sealed summary had n=9 for S=3 and S=25.

Independently recomputed from `results/source/package2_campaign/rows.json`:

| Panel | Finding |
|---|---|
| 300 s | 6 rows each for S∈{3,10,25,50,100} |
| 600 s | 3 rows each for S∈{3,25} |
| 300 s S=25 median reduction | 0.3797185 ≈ 37.97% |
| 600 s S=25 median reduction | 0.786986 ≈ 78.70% |
| 300 s S=100 median reduction | 0.7876315 ≈ 78.76% |
| 600 s S=3 median reduction | 0.000135 ≈ 0.0135% |

Corrected outputs under `results/v2/baseline_corrected/`. Historical sealed summary and live historical T01/F03 generators kept on `compression_stats_legacy_mixed` for reproduce compatibility.

### 01B — Origin-scaling timing

Confirmed defect in `origin_scaling_job`: `demand_ms = _ms(started) + demand._prep_ms` double-counts `ExactAdapter` preparation (prep already inside the wall interval / `_prep_ms`).

Harness fixed for future runs: separate `demand_prep_ms` / `demand_query_ms`, plus threshold comparisons. Historical deposited demand timings marked `REQUIRES_RERUN` (no component split in deposit). Index-topk timings remain usable. No experimental rerun launched.

Wording: all 114 jobs completed; zero mismatches in executed comparisons on compression/lifecycle/long-revision; origin-scaling historically did not record equality comparisons.

### 01C — Multi-k

Available k in deposits: 1, 2, 3, 5, 10, 25 (not every k at every S/horizon). Analysis in `multi_k_analysis.json`. Per-state `L_k` identity not verifiable from compact deposits; row-level `reduction == 1 - Lk/La` verified.

### Manuscript quarantine

`manuscript_correction_register.json` lists obsolete figure paths (`F01_method.png`, `F02_study_area.png`, …) and stale macros. Manuscript not rewritten.

### Commands / tests actually executed

```text
python scripts/verify_dart_ev_v1_archive.py
git checkout -b research/v2-step01-reporting-corrections
python -m dart_ev.baseline_corrected
python -m pytest tests/test_baseline_corrected.py -q
python -m pytest tests/test_release_integrity.py tests/test_timing_contract.py tests/test_service_adapters.py tests/test_baseline_corrected.py -q
python scripts/build_v2_manifest.py
python scripts/verify_v2_manifest.py
# sealed summary equality via check_against_summary + legacy mixed helper: PASS
python scripts/verify_dart_ev_v1_archive.py   # again after edits: PASS
```

`dart-ev reproduce` / full pytest suite / CI: **NOT RUN** as a complete gate in this step (targeted tests run).

### Not started

STEP 02, adaptive discretization, certificate maintenance.

---

## 2026-12-12 — STEP 00

**Status:** `PASS`

### Intended change

Protect scientific history before algorithmic changes: inspect the real checkout, create a noncolliding verified `archive/dart-ev-v1/<commit>/` freeze, inventory machine-local archives without claiming copies that were not made, establish `docs/research_v2/` ledger, and create empty `results/v2/` namespace. No algorithm edits.

### Commands and tests actually executed

```text
git rev-parse HEAD / --short HEAD
git branch --show-current
git status --short / --porcelain=v1
git tag -l
git remote -v
git submodule status
git lfs ls-files / git lfs env
python --version
sumo --version
python -c "import dart_ev, sumolib"
python scripts/restore_local_archives.py list
python scripts/freeze_dart_ev_v1_archive.py
python scripts/verify_dart_ev_v1_archive.py
```

Acceptance verification observed:

```json
{
  "archive": "archive/dart-ev-v1/8ab156a",
  "manifest_sha256": "f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164",
  "members_checked": 146,
  "members_declared": 146,
  "matched_live_originals": 142,
  "missing_live_originals": 0,
  "errors": [],
  "status": "PASS"
}
```

### Changed / created files

- `archive/dart-ev-v1/8ab156a/**`
- `scripts/freeze_dart_ev_v1_archive.py`
- `scripts/verify_dart_ev_v1_archive.py`
- `docs/research_v2/*` (initial ledger)
- `results/v2/**` placeholders

### Outstanding risks carried forward

- Machine-local raw ZIPs external only
- `tmp/` not archived
- `freeze_receipt.json` outside manifest (operator receipt)
