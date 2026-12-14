# Claim / evidence matrix (research v2)

Status values: `HISTORICAL`, `HISTORICAL_MIXED_HORIZON`, `CORRECTED_V2`, `PROPOSED`, `SUPPORTED`, `INVALIDATED`, `REQUIRES_RERUN`, `NOT_EVALUATED`, `NOT_VERIFIABLE_FROM_DEPOSIT`.

| Claim (abbreviated) | Status | Evidence locus | Limitations |
|---|---|---|---|
| Exact distinct-site thresholds; 114/114 jobs completed; 0 mismatches in executed comparisons | `HISTORICAL` / clarified | package2 rows/summary; Step 01 wording note | Origin-scaling completed without recorded equality comparisons |
| Top-2 label reduction ≈78.8% at S=100 | `CORRECTED_V2` (unchanged numerically) | `results/v2/baseline_corrected/compression_300s.json` | 300 s panel; hypothetical sites; not RAM |
| Top-2 reduction at S=25 ≈38.0% (historical T01/F03) | `HISTORICAL_MIXED_HORIZON` | sealed summary n=9, reduction 0.379991 | Mixed 300+600 rows; **do not use for new claims** |
| Top-2 reduction at S=25, 300 s ≈37.97% | `CORRECTED_V2` | v2 compression_300s | 6 rows / 2 placements × 3 repeats |
| Top-2 reduction at S=25, 600 s ≈78.70% | `CORRECTED_V2` | v2 compression_600s | Sensitivity; 3 timing repeats / 1 placement |
| Top-2 reduction at S=3, 300 s = 0% | `CORRECTED_V2` | v2 compression_300s | — |
| Top-2 reduction at S=3, 600 s ≈0.0135% | `CORRECTED_V2` | v2 compression_600s | — |
| Long revision paired speedups ≈9.70×/10.40×/8.16×/1.49× | `HISTORICAL` | package2 long-revision; F04/T02 | Unchanged in Step 01 |
| Short workloads design-median 0.955× (6/16) | `HISTORICAL` | package2 lifecycle; T03 | Negative result preserved |
| Invalidated unequal-service 1.239× / 2.119× | `INVALIDATED` | historical only | Must not enter v2 claims |
| Origin-scaling demand / standalone timings | `REQUIRES_RERUN` | `origin_scaling_audit.json` | Prep double-count in historical harness |
| Origin-scaling index-topk timings | `HISTORICAL` / usable | same deposit | Not on the double-count path |
| Multi-k label reductions for k∈{1,2,3,5,10,25} | `CORRECTED_V2` (extracted) | `multi_k_analysis.json` | Sparse coverage by S/horizon; not a new experiment |
| `L_k = Σ_x min(k,S_x)` identity | `NOT_VERIFIABLE_FROM_DEPOSIT` | label_stats summaries only | Row-level `1-Lk/La` identity verified |
| Physical validation 56 trips; 2 FP / 4 FN | `HISTORICAL` | package3; T04/F05 | Unchanged |
| DART-EV-Cert certified adaptive expansion | `PROPOSED` | master prompt | Not implemented |
| Manuscript figure paths F01_method / F02_study_area / … | `HISTORICAL` / stale | `manuscript_correction_register.json` | Quarantined; not rewritten |
| Independent tiny-instance oracle agreement (path ≡ forward ≡ direct ≡ Index ranks) | `SUPPORTED` | `path_oracle`, `test_independent_oracle.py`, `baseline_oracle/corpus.json` | Finite DAG model only; corpus seeds 42000–42039 / holdout 43000–43019 |
| Reference service contract v1 | `SUPPORTED` | `docs/research_v2/SERVICE_CONTRACT.md` | Baseline for later certified services; not continuous-time |
| Formal problem contract v1 (Services A/B/C on finite `G*`) | `SUPPORTED` (specification) | `docs/research_v2/PROBLEM_CONTRACT.md` | Spec only; certified solver not implemented |
| Literature-substantiated novelty / first-ever claim | `NOT_EVALUATED` / rejected as claim | `LITERATURE_MATRIX.md` | Gap is **hypothesis**; ICDE 2026 ABSTRACT_ONLY |
| Selective demand + snapshot baselines match exact reference on smoke fixtures | `SUPPORTED` (smoke) | `comparators/`, `test_selective_demand.py`, `test_snapshot_cache.py`, `test_baseline_harness.py` | Tiny fixtures only; not a campaign speedup claim |
| Fair harness cost schema + equivalent-service method set | `SUPPORTED` (specification + smoke) | `BASELINE_HARNESS.md`, `harness.py` | Large lifecycle campaign deferred; A* not separately implemented |
| Sound fine lazy two-sided bounds + refinement (Gate G1 draft) | `SUPPORTED` (proof draft) | `proofs/certification_static.md` | Draft not machine-checked; coarse quotients explicitly unsupported in v1 |
| Certified coarse-time relaxation of fine `G*` | `NOT_EVALUATED` / out of v1 | C1, C9 in proof catalogue | Blocked pending separate coverage proof |
| Minimal lazy certified solver matches fine reference on tiny DAGs | `SUPPORTED` (unit/random) | `src/dart_ev/certified/`, `tests/test_certified_solver.py` | Graph-backed `G*`; not a network campaign |
| Capped certified queries never claim unreachability | `SUPPORTED` | `test_certified_solver` / `test_cert_counterexamples` C8 | — |
| Compact Inverse envelope dominates each variant (E1) | `SUPPORTED` (property tests) | `resource_envelopes.py`, `test_resource_envelopes.py` | Lower-bound only; may be weaker than pointwise min |
| Site-time frontier filter sound on fine DAG | `SUPPORTED` (unit/random) | E2 + solver tests with `bound_policy=site_time` | Opt-in; baseline remains default |
| Envelope/site_time promoted as production default | `NOT_EVALUATED` | D07-1 | Awaiting Step 09 pilot evidence |
| Independent checker accepts honest tiny certificates | `SUPPORTED` | `test_certificate_checker.py`, `checker_smoke/summary.json` | Shared energy TCB; oracle cross-check |
| Tampered / false EXACT / false known-charge certificates rejected | `SUPPORTED` | mutation + adversarial corpus seed 808 | — |
| Sublinear independent checking of large certificates | `NOT_EVALUATED` / not claimed | `proofs/certificate_checker.md`, 14R-D | Enumerative coverage of H retained |
| Evidence verification without unconditional `full_direct` | `SUPPORTED` | `certificate_checker.py`, `test_14rd.py`, `results/v2/step_14rd/` | Oracle mode still available; 14R-D1 repaired false INSUFFICIENT_SITES |
| INSUFFICIENT_SITES from missing uppers only | `INVALIDATED` | `test_14rd1.py` D1.1 | Requires certified missing kth rank |
| Distinct-site witness multiplicity | `SUPPORTED` | `test_14rd1.py` D1.2 | `any()` matching removed |
| Feasible_upper global minimality | `INVALIDATED` | `test_14rd1.py` D1.3 | Replay-only; no evidence-mode `reachable_forward` |
| Implicit evidence verification (no pre-built G*) | `SUPPORTED` (fixture) | `check_certificate_model`, `test_14rd1.py` D1.5 | Physical keys; independent model init |
| Signature-stopping incremental DP | `SUPPORTED` | `incremental_bounds.py` I1', `test_14rd1.py` D1.7 | Closure ablation retained |
| Exact/KC status from independent L/U evidence (Prop. V1–V2) | `SUPPORTED` (draft) | `proofs/scalable_verification.md` | Shared energy TCB still needs oracle corpora |
| Certified lazy exact mode faster/leaner than demand-driven on pilot | `NOT_EVALUATED` / negative on median states | `results/v2/static_pilot/summary.json` | Median states 4=4; cert+checker slower on tiny DAGs |
| Certified exact equal-service advance vs demand (14R-G) | `NOT_EVALUATED` / negative on service median | `results/v2/revised_pilot/`; `G2_DECISION_v2.md` | Some state savings; service slower after checker; ITERATE |
| Useful early known-charge / tolerance / capped certificates | `SUPPORTED` (pilot) | static pilot KC=24, tol=72, capped=123; revised pilot KC/tol/capped | Synthetic + neighborhood; not city campaign |
| Gate G2 go for major certified performance campaign | `ITERATE` | `G2_DECISION.md` (hist) / `G2_DECISION_v2.md` | Still ITERATE after 14R repairs |
| Dynamic certificates remain valid after revisions; no stale accept | `SUPPORTED` | `test_dynamic_repair.py`, `dynamic_repair.py`, `test_14re.py` | Seeded refine; not a reuse speedup claim |
| Genuine cross-revision H/witness reuse (not cache-clear+solve) | `SUPPORTED` (unit) | `test_14re.py`, `results/v2/step_14re/` | Demo graphs; G3/G4 ITERATE |
| Analytic Inverse dominance (no [r,C] scan) | `SUPPORTED` | `inverse_requirement_le`, `test_14re.py` | Breakpoint equivalence to scan |
| Revision-stable envelope reuse across non-repeating forecasts | `NOT_EVALUATED` / investigative | `ForecastFamilyEnvelope` membership | Fail-closed; no survival-rate performance claim |
| Dynamic cert lifecycle beats static cert ablation | `SUPPORTED` (synthetic pilot) | `results/v2/dynamic_pilot/`; `revised_pilot/` | Within-revision reuse; not vs selective/demand |
| Dynamic cert lifecycle beats selective/demand baselines | `NOT_EVALUATED` / negative on median | `G3G4_DECISION_v2.md` | Revised equal-service still negative |
| Gate G3/G4 go for major dynamic campaign | `ITERATE` | `G3G4_DECISION.md` (hist) / `G3G4_DECISION_v2.md` | 11B not authorized |
| Isolated per-method memory methodology | `SUPPORTED` | `results/v2/memory_eval/` | Fresh processes; RSS + tracemalloc |
| Inverse interning reduces algorithmic complexity | `NOT_EVALUATED` / rejected as claim | D12-1 | Representation sharing only |
| Safe inactive-state garbage collection | `NOT_EVALUATED` | deferred | Needs live-reference proof |
| Multi-city / geographic generalization beyond Casablanca | `NOT_EVALUATED` / narrowed | `NETWORK_DATASET_MANIFEST.md`, `results/v2/step_14rf/` | Only Casablanca city net integrated; InTAS/MoST pending download auth |
| Local Casablanca archive usable without download | `SUPPORTED` (machine-local) | `casablanca_local.py`, `test_14rf.py`, `results/v2/step_14rf/` | Neighborhood smoke only; not city campaign |
| Casablanca neighborhood implicit EXACT | `SUPPORTED` (smoke) | `results/v2/step_14rf/summary.json` | 3/6268 roads; not city-scale reduction |
| Second network semantic compatibility (oracle smoke) | `SUPPORTED` (synthetic) | `synthetic_external_v1`, `results/v2/network_integration/` | `SYNTHETIC_STRESS` only; not geographic |
| Connectors ≠ distinct physical sites | `SUPPORTED` | `SITE_IDENTITY.md`, `test_site_identity.py` | Casablanca primary CSV regroup |
| Real InTAS / MoST integration | `NOT_EVALUATED` | pending user download auth | GPL-3.0 InTAS rechecked; not fetched |
| Confirmatory campaign G5 evidence | `NOT_EVALUATED` | `CAMPAIGN_PROTOCOL_v1.md` (deferred); `CAMPAIGN_PROTOCOL_v2.md` (frozen, unexecuted) | G5 NOT_STARTED; ITERATE gates |
| confirmatory-v2 protocol freeze (14R-H) | `SUPPORTED` (protocol only) | `configs/confirmatory_campaign_v2.yaml`, `test_14rh.py`, `protocol.sha256` | No rows; refuse-gated runner |
| Oracle must not re-enter measured methods | `SUPPORTED` | `test_14rh1.py`, timing-v2-h1 | Recorded-output validation |
| Dynamic bound tables retained across revisions | `INVALIDATED` / disclosed false | `dynamic_repair.py` diagnostics | Seed-expanded fresh bounds only |
| confirmatory-v2-amendment-01 dry-run job count | `SUPPORTED` | dry_run_manifest 4334 invocations | Superseded by amendment-02 execution |
| Confirmatory-v2-amendment-02 exact service vs demand | `NOT_EVALUATED` / negative | campaign paired median ratio ≈0.026 | Cert slower; 0/16 faster |
| Confirmatory dynamic vs static cert | `SUPPORTED` (synthetic) | campaign dyn 33.7 vs static 38.1 ms | Still loses to demand/index |
| Gate G5 confirmatory complete without performance GO | `SUPPORTED` | `G5_DECISION.md`, `SCIENTIFIC_REPORT.md` | Validity PASS; no top-tier claim |
| G2 static pilot timing / medians (pre-14R-A) | `REQUIRES_RERUN` | `results/v2/static_pilot/summary.json` | Unequal oracle embedding + median definition |
| G3/G4 dynamic pilot timing | `REQUIRES_RERUN` | `results/v2/dynamic_pilot/summary.json` | Oracle-in-query + manual invalidate path |
| Certificate identity binding v2 | `SUPPORTED` | `identity.py`, `test_audit_14ra.py` | Topology digest; request caps |
| 14R-A checker hardening | `SUPPORTED` | `test_audit_14ra.py`, `test_certificate_checker.py` | Witness/rank/kc rules |
| Implicit fine-grid ≡ explicit CostView expand | `SUPPORTED` (fixture) | `implicit_model.py`, `test_implicit_model.py`, `results/v2/implicit_model/` | Small realism fixture; not Casablanca campaign |
| Certified solve without pre-built full G* | `SUPPORTED` (smoke) | `solve_model` + avoidance smoke | Exact mode may still expand most reachable states |
| Complete exact query graph reduction (implicit) | `NOT_EVALUATED` / negative on fixture | `results/v2/step_14rc/` | 43/43 states discovered on realism fixture |
| Incremental DP ≡ full recompute | `SUPPORTED` | `incremental_bounds.py`, `test_14rc.py` | Prop. I1 draft |
| Bound compression default | `NOT_EVALUATED` / disabled | `bound_compression.md` | Opt-in blocked until C2 closed |
| site_time on implicit via n_states scan | `INVALIDATED` | C0.1 | Requires discovery-independent index |
| Mandatory certified exact speedup vs demand | `NOT_EVALUATED` / rejected as gate | D14-2; G2/G3/G4 ITERATE | Characterization only |
| Outage identity `R_outage(k,f)=R_(k+f)` under known site deletions | `SUPPORTED` | `outage_resilience.py`, `test_15a_outage.py`, `step_15a_outage/validation.json` | Deterministic known-outage model only |
| Resilience premium distributions (synthetic + fixture) | `SUPPORTED` (scoped) | `step_15a_outage/` rows + figures | Not city-scale; not live availability |
| Casablanca city-scale outage maps | `NOT_EVALUATED` | inventory note only (4 primary sites) | Neighborhoods lack k+f stations |
| Physical reliability / reserve buffers (15B) | `BLOCKED` | `step_15b_physical_reliability/STATUS.md` | No sealed independent calib; Package3/Step8 preserved as historical only |
| STEP 16 manuscript matches G5 evidence | `SUPPORTED` | `paper/MANUSCRIPT.tex`, `PAPER_SCOPE_v2.md` | Self-audit; TeX PDF rebuild status in STEP_LOG |
| Ready for top-tier performance submission | `REJECTED` | `FINAL_AUDIT.md`, G5 | Certification-service paper only |
