# Reproduction notes for the existing evidence

These commands were re-executed on 2026-12-24 from the repository root with `PYTHONPATH=src` on Windows, Python 3.12.10. Offline verification does not need the private Casablanca archive.

```text
python -m dart_ev.flagship.journal verify --offline --study validation_v2 --run-id run_validation_v2
python -m dart_ev.flagship.journal verify --offline --study final_audit --run-id run_corrected_timing
python -m pytest tests/test_independent_oracle.py tests/test_exactness_adversarial.py tests/test_dynamic_repair.py tests/test_snapshot_cache.py tests/test_inverse_intern.py tests/test_final_audit.py tests/test_validation_v2.py -q
```

Live timing, certificates, and rank replay need the local archive. Set `DART_EV_ARCHIVES` when the Windows `LOCALAPPDATA` archive is unavailable. Do not freeze or overwrite `configs/flagship/validation_v2/` or `results/flagship/validation_v2/`.

The corrected timing command, if a later clean replication is authorized, is:

```text
python -m dart_ev.flagship.journal run --study final_audit --run-id <new-run-id>
```

That command was not re-run in this review. A new run must use a new run ID and must not overwrite `run_corrected_timing`.

Historical release checks `dart-ev reproduce` and `scripts/verify_final_release.py` still fail on manuscript and bibliography checksums. Those failures are documented in `docs/flagship/validation_v1/RELEASE_CHECKS.md` and were not repaired by rewriting seals.
