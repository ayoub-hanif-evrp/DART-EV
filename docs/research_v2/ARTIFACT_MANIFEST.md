# Artifact manifest and archive policy (research v2)

## Authority

| Layer | Role | Location |
|---|---|---|
| Historical sealed freeze | Byte-verified snapshot of scientific trees at STEP 00 | `archive/dart-ev-v1/8ab156a/` |
| Live compact release | Still the active reproduction layout | `results/`, `configs/`, `docs/`, `paper/` |
| Future corrected / new campaigns | Must not overwrite historical paths | `results/v2/` |
| Machine-local raw SUMO / scratch ZIPs | External; not in git | `%LOCALAPPDATA%/DART-EV-archives` (override: `DART_EV_ARCHIVES`) |

## STEP 00 freeze — `archive/dart-ev-v1/8ab156a`

| Item | Value |
|---|---|
| Git commit | `8ab156a180bcd98397c2d96d2edf62d9b972ae92` |
| Sealed UTC | `2026-12-12T23:03:44Z` |
| `manifest.json` SHA-256 | `f19127d8dd57d58264efd8a7d2bf5604deeb88fce25816532df986a3a0000164` |
| Members | 146 |
| Copied+verified vs live originals | 142 |
| Generated archive metadata | 4 (`ARCHIVE_README.md` counted in manifest; plus reproduction helpers) |
| Dirty untracked snapshotted | `prompts/DART_EV_Cursor_Master_Implementation_Prompt.md` → `dirty_untracked/prompts/` |
| Operator receipt (not in manifest) | `reproduction/freeze_receipt.json` SHA-256 `b6f9ac4c5cdebfb7dea6e28d4597e62ba20bb5fee49ea589b7fe9c2548d3b8d5` |

### Contained trees (original relative paths)

- `results/` — figures F01–F05, tables T01–T04 + ST01–ST03, compact source JSON/CSV/gz, verification receipts (including invalidated timing amendments and negative short-panel evidence)
- `configs/` — protocols, locks, amendments
- `docs/` — model/provenance/claims/archives docs as of freeze (**does not** include later `docs/research_v2/` edits after seal)
- `paper/` — `MANUSCRIPT.tex`, `MANUSCRIPT.pdf`, `references.bib`
- Root: `README.md`, `FINAL_REPORT.md`, `CITATION.cff`, `pyproject.toml`, `requirements.lock.txt`, `.gitattributes`
- `reproduction/` — `provenance.json`, `ENTRYPOINTS.md`, `local_archives_inventory.json`, `freeze_receipt.json`

### Verify

```sh
python scripts/verify_dart_ev_v1_archive.py
python scripts/verify_dart_ev_v1_archive.py --archive archive/dart-ev-v1/8ab156a
```

### Rebuild freeze (forbidden without new ID)

`scripts/freeze_dart_ev_v1_archive.py` refuses to overwrite an existing `archive/dart-ev-v1/<short>/`.

## Machine-local archives (external)

Inventoried at freeze into `archive/dart-ev-v1/8ab156a/reproduction/local_archives_inventory.json`.

| Folder | Approx. bytes | Copied into repo archive? | Notes |
|---|---|---|---|
| `final-consolidation-package3` | ~32 KiB | No | Obsolete active-tree ZIP |
| `final-simplification` | ~2.2 MiB | No | Obsolete presentation/simplification ZIP |
| `incremental-evidence-7a18489a5cf3` | ~124 MiB | No | Historical raw JSON/ZIP |
| `pre-final-release-bd3f78e` | ~222 MiB | No | baseline-tree + raw ZIPs |
| `pre-incremental-25cd85d` | ~18.3 GiB | No | Stage ZIPs hashed; `workspace-residue/**` hash skipped |
| `presentation-final-cleanup` | ~6 KiB | No | Obsolete ZIP |
| `realism-correction-31218479fe16` | ~1.5 GiB | No | Fit/runtime archive |
| `review-revision-step9` | ~98 MiB | No | Diagnostic/physical/campaign scratch ZIPs |
| `review-revision-step10` | ~2.2 MiB | No | Review artifacts |

**Public availability:** local-only; no Zenodo/DOI claimed. Retrieval: set `DART_EV_ARCHIVES` or use default LocalAppData path; see live `docs/archives.md` and `scripts/restore_local_archives.py`.

## Git / LFS / redistribution

| Topic | Observation |
|---|---|
| Git LFS | Client present; **no** files listed by `git lfs ls-files` at Step 00 |
| Submodules | None |
| Symlinks as sole archive | Not used for evidence copies |
| Secrets | Excluded from freeze (`.env*`, keys, credentials patterns) |
| Adding large files to git | **Not** done automatically; commit of `archive/` requires explicit user authorization |
| Redistribution | Casablanca-SUMO / OSM / local GPS restrictions per `docs/data_provenance.md`; raw personal trajectories kept out of publication deposit historically |

## Live reproduction entrypoints (unchanged)

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication,data]"
python -m pytest
dart-ev demo
dart-ev reproduce
python scripts/verify_final_release.py
python scripts/restore_local_archives.py verify
```

## `results/v2/` policy

- Placeholders from Step 00: `baseline_corrected/`, `pilot/`, `confirmatory/`, `verification/`, `tables/`, `figures/`
- No v2 runner may overwrite `results/source/**` historical deposits or sealed archive members
- Corrected summaries/tables from Step 01 land under `results/v2/baseline_corrected/`

### STEP 01 corrected outputs

| Path | Role |
|---|---|
| `results/v2/baseline_corrected/summary.json` | Full Step 01 payload |
| `results/v2/baseline_corrected/compression_300s.json` | Principal compression panel |
| `results/v2/baseline_corrected/compression_600s.json` | Sensitivity panel |
| `results/v2/baseline_corrected/multi_k_analysis.json` | Multi-k extraction |
| `results/v2/baseline_corrected/origin_scaling_audit.json` | Timing audit + REQUIRES_RERUN |
| `results/v2/baseline_corrected/old_versus_corrected.json` | Sealed vs corrected comparison |
| `results/v2/baseline_corrected/manuscript_correction_register.json` | Quarantine register |
| `results/v2/baseline_corrected/T01_compression_300s.md` | Corrected table |
| `results/v2/baseline_corrected/REPORT.md` | Human-readable report |
| `results/v2/verification/v2_manifest.json` | Separate v2 checksum manifest |
| `results/v2/verification/v2_manifest.sha256` | Manifest digest |

Verify:

```sh
python scripts/verify_v2_manifest.py
python scripts/verify_dart_ev_v1_archive.py
```

Historical sealed deposits (`results/source/package2_campaign/{rows,summary}.json`) and archive members were **not** modified in Step 01.

### STEP 02 baseline oracle

| Path | Role |
|---|---|
| `docs/research_v2/SERVICE_CONTRACT.md` | Versioned reference service contract |
| `src/dart_ev/incremental/path_oracle.py` | Path-enumeration independent oracle |
| `tests/test_independent_oracle.py` | Triple-oracle + corpus seed tests |
| `results/v2/baseline_oracle/corpus.json` | Frozen seeds, exhaustive counts, demo thresholds |
| `results/v2/baseline_oracle/corpus.sha256` | Corpus digest |
| `results/v2/baseline_oracle/environment.json` | Python/platform/package pins at freeze |
| `scripts/freeze_baseline_oracle_corpus.py` | Corpus builder |

Locked historical `forward_oracle.py` was **not** modified (release lock preserved).

### STEP 03 problem / literature

| Path | Role |
|---|---|
| `docs/research_v2/PROBLEM_CONTRACT.md` | `dart-ev-cert-problem-v1` formal model + Services A/B/C |
| `docs/research_v2/LITERATURE_MATRIX.md` | Verified sources, access tags, gap hypothesis |

No sealed `results/source/**` or archive members modified.

### STEP 04 baselines / harness

| Path | Role |
|---|---|
| `docs/research_v2/BASELINE_HARNESS.md` | `dart-ev-baseline-harness-v1` method + cost contract |
| `src/dart_ev/comparators/selective_demand.py` | Selectively invalidated demand cache |
| `src/dart_ev/comparators/snapshot_cache.py` | Bounded semantic snapshot cache |
| `src/dart_ev/comparators/harness.py` | Matched-service smoke lifecycle |
| `tests/test_selective_demand.py` | 04A adversarial / mixed-edit tests |
| `tests/test_snapshot_cache.py` | 04B digest / LRU / no-prefill tests |
| `tests/test_baseline_harness.py` | 04C smoke + accounting tests |

No sealed `results/source/**` or archive members modified; no large campaign.

### STEP 05 static certification proofs

| Path | Role |
|---|---|
| `proofs/certification_static.md` | `dart-ev-cert-static-proof-v1` Gate G1 draft (bounds, frontier, refinement, T1, C1–C9, test plan) |

No solver implementation in Step 05; no sealed deposits modified.

### STEP 06 certified solver

| Path | Role |
|---|---|
| `src/dart_ev/certified/contracts.py` | Request / result / status types |
| `src/dart_ev/certified/reference_model.py` | Lazy successor/terminal interface |
| `src/dart_ev/certified/lazy_expansion.py` | Materialized `H` bookkeeping |
| `src/dart_ev/certified/frontier_bounds.py` | Optimistic lower bounds |
| `src/dart_ev/certified/witness_bounds.py` | Real upper bounds + replay |
| `src/dart_ev/certified/rank_certificates.py` | Exact / tolerance / known-charge |
| `src/dart_ev/certified/refinement.py` | Deterministic refinement loop |
| `src/dart_ev/certified/solver.py` | Public `solve` |
| `tests/test_certified_solver.py` | Oracle + sandwich + budget tests |
| `tests/test_cert_counterexamples.py` | C2 / C8 guards |

No sealed `results/source/**` or archive members modified; no large campaign.

### STEP 07 envelopes

| Path | Role |
|---|---|
| `src/dart_ev/certified/resource_envelopes.py` | Inverse envelope + site_time filter |
| `proofs/resource_envelopes.md` | Prop. E1–E2 + comparison protocol |
| `tests/test_resource_envelopes.py` | Property tests + paired ablation smoke |

Default `bound_policy` remains `baseline`. No sealed deposits modified.

### STEP 08 certificate checker

| Path | Role |
|---|---|
| `src/dart_ev/certified/certificate_format.py` | `dart-ev-cert-v1` serialize/mutate |
| `src/dart_ev/certified/certificate_checker.py` | Independent accept/reject |
| `proofs/certificate_checker.md` | TCB + limitations |
| `tests/test_certificate_checker.py` | Honest / mutation / adversarial |
| `results/v2/checker_smoke/summary.json` | Overhead + seed record |

No sealed `results/source/**` or archive members modified.

### STEP 09 static pilot / G2

| Path | Role |
|---|---|
| `configs/cert_static_pilot_v1.yaml` | Predeclared pilot manifest |
| `src/dart_ev/certified/static_pilot.py` | Pilot runner + summary/G2 logic |
| `scripts/run_cert_static_pilot.py` | CLI entry |
| `results/v2/static_pilot/rows.json` | All instance rows (528) |
| `results/v2/static_pilot/summary.json` | Aggregates + decision |
| `results/v2/static_pilot/REPORT.md` | Human report |
| `docs/research_v2/G2_DECISION.md` | Gate G2 ledger decision |
| `tests/test_static_pilot.py` | Config/artifact smoke |

No sealed `results/source/**` or archive members modified; no Casablanca download.

### STEP 10 dynamic maintenance

| Path | Role |
|---|---|
| `src/dart_ev/certified/dynamic_repair.py` | `DynamicCertifiedSession` + envelope membership |
| `proofs/dynamic_repair.md` | Invalidation obligations / 10C notes |
| `tests/test_dynamic_repair.py` | G3a adversarial suite |

No sealed deposits modified; no speedup campaign.

### STEP 11 dynamic pilot / G3–G4

| Path | Role |
|---|---|
| `configs/cert_dynamic_pilot_v1.yaml` | Predeclared dynamic pilot |
| `src/dart_ev/certified/dynamic_pilot.py` | Lifecycle runner + G3/G4 summary |
| `scripts/run_cert_dynamic_pilot.py` | CLI |
| `results/v2/dynamic_pilot/` | rows/summary/REPORT |
| `docs/research_v2/G3G4_DECISION.md` | Gate decision |
| `tests/test_dynamic_pilot.py` | Config/artifact smoke |

### STEP 12 memory / representation

| Path | Role |
|---|---|
| `src/dart_ev/incremental/energy.py` | `Inverse.compile` LRU interning |
| `src/dart_ev/incremental/memory_eval.py` | Isolated process memory eval |
| `scripts/run_isolated_memory_eval.py` | CLI |
| `results/v2/memory_eval/` | rows/summary/REPORT |
| `tests/test_inverse_intern.py` | Semantics + identity sharing |
| `tests/test_memory_eval.py` | Smoke |

### STEP 13 networks / site inventories

| Path | Role |
|---|---|
| `docs/research_v2/NETWORK_DATASET_MANIFEST.md` | Sources, licenses, blockers |
| `docs/research_v2/SITE_IDENTITY.md` | Connector→site grouping contract |
| `src/dart_ev/networks/` | site_identity, synthetic_external, validate |
| `datasets/synthetic_external_v1/` | Author-owned second network |
| `scripts/run_network_integration_smoke.py` | CLI smoke writer |
| `results/v2/network_integration/` | summary + REPORT |
| `tests/test_site_identity.py` | Grouping regression |
| `tests/test_network_integration.py` | Second-network oracle smoke |

No InTAS/MoST/BNetzA download; sealed `results/source/**` and `archive/` untouched.

### STEP 14A confirmatory protocol

| Path | Role |
|---|---|
| `configs/confirmatory_campaign_v1.yaml` | Frozen pre-registered design + budget |
| `docs/research_v2/CAMPAIGN_PROTOCOL_v1.md` | Human protocol |
| `docs/research_v2/CAMPAIGN_APPROVAL.md` | Launch gate / approval phrases |
| `results/v2/confirmatory/confirmatory-v1/STATUS.md` | Execution `NOT_AUTHORIZED` |
| `tests/test_confirmatory_protocol.py` | Config + no premature rows |

No confirmatory rows/summary yet; G5 not started.

### STEP 14R-A audit

| Path | Role |
|---|---|
| `src/dart_ev/certified/identity.py` | Topology + request digests (schema v2) |
| `src/dart_ev/certified/timing_contract.py` | Equal-service timing + median |
| `docs/research_v2/INDEPENDENT_AUDIT_RESPONSE.md` | Adjudication table |
| `docs/research_v2/STEP_14R_PLAN.md` | 14R-B–H roadmap |
| `tests/test_audit_14ra.py` | Adversarial regressions |
| `results/v2/audit_14ra/receipt.json` | Verification receipt |

Pilot summary JSON files preserved; timing claims `REQUIRES_RERUN`.

### STEP 14R-B implicit fine grid

| Path | Role |
|---|---|
| `src/dart_ev/certified/implicit_model.py` | `ImplicitFineGridModel` + equivalence helper |
| `src/dart_ev/certified/solver.py` | `solve_model` |
| `tests/test_implicit_model.py` | Equivalence + avoidance + rank match |
| `results/v2/implicit_model/` | smoke.json + REPORT |

### STEP 14R-C

| Path | Role |
|---|---|
| `src/dart_ev/certified/incremental_bounds.py` | Incremental L/U engine |
| `src/dart_ev/certified/frontier_policy.py` | Chronological / certificate-directed |
| `src/dart_ev/certified/bound_compression.py` | Opt-in compression (disabled) |
| `proofs/incremental_bounds.md` | Prop. I1 |
| `proofs/bound_compression.md` | C2 obligations |
| `proofs/frontier_policy.md` | Prop. P1 |
| `tests/test_14rc.py` | C0–C5 regressions |
| `results/v2/step_14rc/` | Limited evaluation deposit |

### STEP 14R-D

| Path | Role |
|---|---|
| `src/dart_ev/certified/certificate_checker.py` | Evidence + oracle verification modes |
| `proofs/certificate_checker.md` | Updated TCB + modes |
| `proofs/scalable_verification.md` | Prop. V1–V2 |
| `tests/test_14rd.py` | Evidence/oracle separation regressions |
| `results/v2/step_14rd/` | Limited cost-separation smoke |

### STEP 14R-D1

| Path | Role |
|---|---|
| `src/dart_ev/certified/status_table.py` | Status-by-mode truth table |
| `src/dart_ev/certified/certificate_checker.py` | D1 soundness repairs + `check_certificate_model` |
| `tests/test_14rd1.py` | Adversarial D1.1–D1.8 tests |
| `results/v2/step_14rd1/` | New evidence (14R-D receipts unchanged) |

### STEP 14R-E

| Path | Role |
|---|---|
| `src/dart_ev/certified/dynamic_repair.py` | Classification + seeded refine |
| `src/dart_ev/certified/resource_envelopes.py` | `inverse_requirement_le` |
| `proofs/dynamic_reuse.md` | R1–R3 |
| `tests/test_14re.py` | Adversarial reuse tests |
| `results/v2/step_14re/` | Limited lifecycle smoke |

### STEP 14R-F

| Path | Role |
|---|---|
| `src/dart_ev/networks/casablanca_local.py` | Local archive resolve + neighborhood smoke |
| `tests/test_14rf.py` | No-download / neighborhood regressions |
| `results/v2/step_14rf/` | Limited deposit |
| `docs/research_v2/NETWORK_DATASET_MANIFEST.md` | §6 acquisition plan |

### STEP 14R-G

| Path | Role |
|---|---|
| `docs/research_v2/PILOT_PROTOCOL_v2.md` | Frozen revised pilot protocol |
| `configs/cert_revised_pilot_v2.yaml` | Predeclared campaign config |
| `src/dart_ev/certified/revised_pilot.py` | Equal-service revised harness |
| `tests/test_14rg.py` | Protocol + deposit smoke |
| `results/v2/revised_pilot/` | Rows / summary / REPORT |
| `docs/research_v2/G2_DECISION_v2.md` | Revised Gate G2 |
| `docs/research_v2/G3G4_DECISION_v2.md` | Revised Gates G3/G4 |

### STEP 14R-H

| Path | Role |
|---|---|
| `docs/research_v2/CAMPAIGN_PROTOCOL_v2.md` | Frozen confirmatory-v2 protocol |
| `docs/research_v2/CAMPAIGN_APPROVAL_v2.md` | Execution approval gate |
| `docs/research_v2/CONFIRMATORY_V2_RUNNER.md` | Runner design |
| `configs/confirmatory_campaign_v2.yaml` | Predeclared campaign config |
| `src/dart_ev/certified/confirmatory_v2.py` | Checksum + refuse-gated entrypoint |
| `tests/test_14rh.py` | Freeze / refuse / v1-untouched tests |
| `results/v2/confirmatory/confirmatory-v2/` | STATUS + protocol.sha256 (no rows) |

### STEP 14R-H1

| Path | Role |
|---|---|
| `docs/research_v2/H1_AUDIT_FINDINGS.md` | Confirmed/rejected accounting findings |
| `docs/research_v2/CAMPAIGN_PROTOCOL_v2_amendment_01.md` | Amended protocol |
| `configs/confirmatory_campaign_v2_amendment_01.yaml` | Amendment config |
| `src/dart_ev/certified/confirmatory_runner.py` | Executable runner infrastructure |
| `src/dart_ev/certified/scalability_graphs.py` | Progressive DAG bands |
| `src/dart_ev/networks/casablanca_panel_prep.py` | Neighborhood proposals |
| `tests/test_14rh1.py` | H1 regressions |
| `results/v2/step_14rh1/` | REPORT, smoke, Casablanca prep |
| `results/v2/confirmatory/confirmatory-v2-amendment-01/` | Dry-run + protocol checksum |

### STEP 14R-H2

| Path | Role |
|---|---|
| `configs/confirmatory_campaign_v2_amendment_02.yaml` | Execution protocol |
| `src/dart_ev/certified/confirmatory_execute.py` | Campaign executor |
| `src/dart_ev/certified/worker_limits.py` | Hard worker timeouts |
| `results/v2/step_14rh2/preflight/` | Phase-1 preflight PASS |
| `results/v2/confirmatory/confirmatory-v2-amendment-02/campaign/` | rows/summary/report/analysis/figures |
| `docs/research_v2/G5_DECISION.md` | G5 COMPLETE_NO_GO_CLAIM |

### STEP 15A

| Path | Role |
|---|---|
| `src/dart_ev/certified/outage_resilience.py` | `R_outage` / `ΔR` / premium intervals / enumeration |
| `src/dart_ev/certified/outage_study.py` | Application study runner |
| `tests/test_15a_outage.py` | Identity + deposit tests |
| `results/v2/step_15a_outage/` | STATUS, REPORT, rows, validation, figures |

### STEP 15B / 16

| Path | Role |
|---|---|
| `results/v2/step_15b_physical_reliability/STATUS.md` | 15B BLOCKED deposit |
| `docs/research_v2/PAPER_SCOPE_v2.md` | 16A scope lock |
| `paper/MANUSCRIPT.tex` | Rewritten certification-service draft |
| `results/source/manuscript_values_v2.tex` | Frozen v2 macros |
| `docs/research_v2/REPLICATION_v2.md` | 16C replication paths |
| `docs/research_v2/FINAL_AUDIT.md` | 16D skeptical self-audit |

## `tmp/` scratch (gitignored)

Local directories observed: `decisive_fresh`, `fair_campaign`, `final-release`, `menu-diagnostic`, `package2_campaign`, `package3-physical`, `step8-physical`. **Not** copied into `archive/`. Compact deposits and external ZIPs are the durable evidence; treat `tmp/` as disposable unless the researcher confirms a sole raw copy.
