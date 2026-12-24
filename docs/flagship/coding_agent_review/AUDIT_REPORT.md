# Audit report

Date: 2026-12-24. Branch `research/dart-ev-flagship`. HEAD `996ed1d9c5260f0dfdb06d11bb45b73f21bea732`, matching `origin/research/dart-ev-flagship`. Working tree was clean except the untracked prompt `prompts/DART_EV_CODING_AGENT_PROMPT.md`. Checkout source: existing local repository.

The manuscript named in the prompt, `DART_EV_Manuscript_Revised(1).docx`, is not in this checkout. The repository draft `paper/flagship/MANUSCRIPT.tex` still reports the earlier Phase 2 confirmatory campaign. It is not the authority for the corrected validation_v2 ratios. This review does not edit either manuscript.

## What this pass did

The researcher instruction for this pass was to keep the algorithm, experiments, proofs, and verified numerical results unchanged, and to use existing evidence only. No new timing campaign, inventory campaign, or cache-capacity campaign was launched. Historical result files were not rewritten.

Commands executed:

```text
python -m dart_ev.flagship.journal verify --offline --study validation_v2 --run-id run_validation_v2
python -m dart_ev.flagship.journal verify --offline --study final_audit --run-id run_corrected_timing
python -m pytest tests/test_independent_oracle.py tests/test_exactness_adversarial.py tests/test_dynamic_repair.py tests/test_snapshot_cache.py tests/test_inverse_intern.py tests/test_final_audit.py tests/test_validation_v2.py -q
```

Both verify commands returned PASS. The selected test files reported 69 passed. The full pytest suite was not re-run in this pass. The previously recorded full-suite failure remains the historical lock test `test_release_active_lock_amendment_is_explicit_and_narrow`, caused by `src/dart_ev/incremental/energy.py` differing from the sealed amendment set. That failure is separate from the flagship numerical checks.

## Provenance

Corrected timing run `run_corrected_timing` records base commit `947af3811734c51cfcfc0e61d1a9e9d565cdd29e` and `dirty_tree: true`. The dirty-tree diff hash is stored in `results/flagship/final_audit/run_corrected_timing/provenance.json`. Commit `996ed1d` later deposited that code and those results. The timing rows themselves were produced before that clean deposit. A clean re-run of the 432 jobs was not performed in this pass, so the deposited ratios are internally verified from raw rows and are not claimed as a fresh clean-commit replication.

Network archive hash recorded by the corrected run: `6417c5d4adde97ddf069fab6d95fdcd22c59ec35c19f29ca13e7b24f01bf6763` for the local Casablanca `network.json`. Casablanca-SUMO v2.2 is cited as DOI `10.5281/zenodo.21794792`. Dataset correspondence and licensing notes remain in `docs/data_provenance.md`. SUMO traffic is simulated. The three charging locations are street-access proxies, not observed station operations.

## Module map

| Role | Path |
| --- | --- |
| Inverse compilation | `src/dart_ev/incremental/energy.py` |
| Top-k index and repair | `src/dart_ev/incremental/` |
| Online graph maintenance | `src/dart_ev/realism/online.py` |
| Source cache | `src/dart_ev/flagship/direct_cache.py` |
| Frozen v2 timing | `src/dart_ev/flagship/validation_v2.py` |
| Corrected clocks | `src/dart_ev/flagship/final_timing.py` |
| Service certificates | `src/dart_ev/flagship/final_service.py`, `independent_certificate.py`, `fresh_graph.py` |
| Fail-closed verification | `src/dart_ev/flagship/final_verify.py` |
| Figure collection | `paper/flagship/figure_collection/` |
| All-site retention flag | `OnlineIndex(..., all_sites=True)` and `Index(..., all_sites=True)` |

## Evidence used

- Original-timer v2 run: `results/flagship/validation_v2/run_validation_v2/`. Mixed median cached demand / cached repair = 2.4624. Kept separate.
- Corrected run: `results/flagship/final_audit/run_corrected_timing/`. Mixed median = 2.0363.
- Certificates and ten-site sensitivity: `results/flagship/final_audit/v2_service_audit.json`, `ten_site_sensitivity.json`.
- Historical label counts: `results/v2/baseline_corrected/compression_300s.json`.
- Application premiums: `paper/flagship/figure_collection/tables/T07_accessibility.md`.

## Blockers left open

- Reviewed DOCX manuscript was not available for claim-by-claim quotation.
- Zhang et al. ICDE 2026 full text was not retrieved. Comparison uses the abstract and bibliographic record only.
- Corrected timing provenance is a dirty-tree run on base `947af38`.
- No full per-site rebuild timing panel was added in this pass.
- Graph-discovery equivalence was not rechecked at every revision of every frozen trace in this pass. The deposited certificate set is 280 selected origin-phases.
- Scalability across horizons, ranks, and larger origin batches is not established by the current primary study.
