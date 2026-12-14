# Risks and gates

## Gate status

| Gate | Step | Status | Evidence |
|---|---|---|---|
| Archive integrity and provenance | 00 | `PASS` | Re-verified through Step 12; manifest SHA unchanged |
| Mixed horizons separated in corrected consumers | 01A | `PASS` | v2 panels + regression tests |
| Origin-scaling timing confirmed/fixed or rejected | 01B | `PASS` (historical timings `REQUIRES_RERUN`) | Defect confirmed; harness fixed; no fabricated timings |
| Multi-k evidence with transparent denominators | 01C | `PASS` | `multi_k_analysis.json`; per-state identity not verifiable |
| Targeted regression tests | 01 | `PASS` | `tests/test_baseline_corrected.py` 7/7; related suites green |
| Reproducible corrected outputs under v2 | 01 | `PASS` | `python -m dart_ev.baseline_corrected`; v2 manifest PASS |
| Independent oracle / regression | 02 | `PASS` | Path+forward+direct agreement; 124 passed / 1 skipped locally |
| Problem contract + literature | 03 | `PASS` | `PROBLEM_CONTRACT.md` + `LITERATURE_MATRIX.md`; ICDE full text blocked |
| Fair baselines harness | 04 | `PASS` | Selective + snapshot + smoke harness; A* scoped to ForwardModel |
| G1 static certification proofs | 05 | `PASS` | `proofs/certification_static.md`; coarse quotients narrowed out |
| Minimal certified lazy solver | 06 | `PASS` | `src/dart_ev/certified/`; oracle sandwiches; capped unresolved |
| Admissible envelopes / site_time | 07 | `PASS` | Proof E1–E2; baseline default retained; site_time opt-in |
| Independent certificate checker | 08 | `PASS` | `dart-ev-cert-v1`; mutations rejected; corpus seed 808 |
| G2 static pilot go/no-go | 09 | `ITERATE` | Historical v1; see G2 v2 (14R-G) |
| G2 revised equal-service | 14R-G | `ITERATE` | `G2_DECISION_v2.md`; cert states ≤ demand median but service slower after checker |
| G3a dynamic certificates | 10 | `PASS` | Conservative invalidate; adversarial suite green; no speedup claims |
| G3/G4 dynamic pilot | 11 | `ITERATE` | Historical v1; see G3/G4 v2 (14R-G) |
| G3/G4 revised equal-service | 14R-G | `ITERATE` | `G3G4_DECISION_v2.md`; dyn beats static cert; not selective/demand |
| Isolated memory / representation | 12 | `PASS` | Inverse intern; per-process RSS; no inactive GC |
| Independent networks / site inventories | 13 | `PASS` | Manifest; site grouping; synthetic second net; InTAS/MoST pending auth |
| Confirmatory protocol freeze (14A) | 14A | `PASS` | `confirmatory-v1` frozen |
| confirmatory-v1 execution | — | `DEFERRED` | Independent review 2026-12-13 |
| STEP 14R-A audit | 14R-A | `PASS` | Identity v2 + checker + timing contract |
| STEP 14R-B implicit fine grid | 14R-B | `PASS` | On-demand; complete exact still full reachable |
| STEP 14R-C incremental + C0 | 14R-C | `PASS` | Impl gate; scientific G2/G3/G4 still ITERATE |
| G5 confirmatory campaign | 14R-H2 | `COMPLETE_NO_GO_CLAIM` | amendment-02; 1138 rows; validity PASS; no performance GO |
| STEP 14R-H confirmatory-v2 protocol | 14R-H | `PASS` | `CAMPAIGN_PROTOCOL_v2.md`; checksum; refuse-gated runner |
| STEP 14R-H1 amendment + runner | 14R-H1 | `PASS` | Amendment-01; dry-run 4334; accounting repairs; no launch |
| STEP 14R-H2 campaign execution | 14R-H2 | `PASS` | `SCIENTIFIC_REPORT.md`; G2/G3/G4 ITERATE |
| STEP 14R-D scalable checker | 14R-D | `PASS` | Qualified by 14R-D1 soundness repairs |
| STEP 14R-D1 certificate soundness | 14R-D1 | `PASS` | INSUFFICIENT_SITES, witnesses, implicit verifier |
| STEP 14R-E dynamic reuse | 14R-E | `PASS` | Seeded refine; G3/G4 still ITERATE |
| STEP 14R-F network integration | 14R-F | `PASS` | Local archive; neighborhood smoke; no download |
| STEP 14R-G revised pilots | 14R-G | `PASS` | `results/v2/revised_pilot/`; gates remain ITERATE |
| STEP 15A outage accessibility | 15A | `PASS` | `R_outage=R_(k+f)` enumerated; `results/v2/step_15a_outage/` |
| STEP 15B physical reliability | 15B | `BLOCKED` | No sealed independent calibration; historical panels preserved |
| STEP 16 manuscript / audit | 16 | `PASS` | Scope + manuscript rewrite + replication + FINAL_AUDIT |

## Risks

| Risk | Severity | Mitigation / status |
|---|---|---|
| Readers still cite historical mixed-horizon T01/F03 | Medium | v2 report + claim matrix; legacy helper explicitly named |
| Origin-scaling demand timings reused accidentally | Medium | `REQUIRES_RERUN` in audit JSON and ledger |
| Unauthorized expensive rerun | Medium | Explicit authorization required; protocol documented only |
| Per-state compression identity overclaimed | Medium | Marked `NOT_VERIFIABLE_FROM_DEPOSIT` |
| Loss of machine-local raw archives | High for full SUMO rerun | Unchanged; external inventory from Step 00 |
| Accidental overwrite of historical deposits | High | Step 01 wrote only under `results/v2/` |
| Full pytest / reproduce / CI not re-run in Step 01 | Low–medium | Targeted tests pass; full gate deferred or optional |
| Unmatched A* cited as fair baseline | Medium | `BASELINE_HARNESS.md` + D04-1; ForwardModel only |
| Selective cache stale after unobserved OnlineGraph growth | Medium | Structure guard clears; callers must `observe_apply` |
| Coarse-time method silently treated as certified | High | D05-1; C1/C9 catalogue; STEP 06 must not implement unproved coarse cert |
| Frontier site omission → false unreachability | High | Minimal safe all-site `r` rule; merge-by-site; tests planned §7 |
| Resource cap misread as unreachable | High | A7 / C8; status vocabulary |
| Envelope used as witness / default without evidence | High | D07-1/D07-2; baseline default |
| Site-time filter omits reachable site | High | E2 + oracle tests; only layer-necessary condition |
| False accepted certificate | Critical | Mutation + adversarial suite; blocks performance claims if found |
| Checker cost dominates end-to-end | Medium | Measure `checker_ms` separately; no sublinear claim |
| Proceeding to Step 10/11 as speedup claim after G2 ITERATE | High | Step 10 narrowed to correctness; Step 11 must not claim speedups without redesign |
| Stale dynamic certificate accepted | Critical | Invalidate on nonempty dirty; checker rejects old digests |
| Missing Casablanca fine-grid pilot evidence | Medium | SKIPPED honestly; authorize later smoke with caps |
| Synthetic second network misread as city generalization | High | `SYNTHETIC_STRESS` label; narrowed geo claims in STATE/CLAIM/manifest |
| Unauthorized InTAS/MoST download | Medium | Manifest blocker `PENDING_USER_DOWNLOAD_AUTH` |
| Connectors counted as distinct sites | High | `SITE_IDENTITY.md` + grouping module + tests |
| Launching confirmatory without approval | High | `CAMPAIGN_APPROVAL.md` / `_v2.md`; refuse-gated runner; tests assert no rows |
| Treating ITERATE pilots as GO for speedup claims | High | Forbidden success conditions in campaign YAML |

## Overall STEP 01 acceptance

`PASS` — with explicit limitation that origin-scaling demand timings remain `REQUIRES_RERUN` and are not presented as corrected numbers.
