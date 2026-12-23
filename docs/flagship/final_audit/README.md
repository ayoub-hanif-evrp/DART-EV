# Final audit

This phase keeps validation_v1 and validation_v2 unchanged. Corrected timings use the frozen v2 traces and write a new run.

## Commands

```text
python -m dart_ev.flagship.journal verify --offline --study validation_v2 --run-id run_validation_v2
python -m dart_ev.flagship.journal smoke --study final_audit
python -m dart_ev.flagship.journal freeze-cases
python -m dart_ev.flagship.journal certificates
python -m dart_ev.flagship.journal run --study final_audit --run-id run_corrected_timing
python -m dart_ev.flagship.journal run --study final_audit --resume --run-id run_corrected_timing
python -m dart_ev.flagship.journal rank-coverage
python -m dart_ev.flagship.journal render --offline --study final_audit --run-id run_corrected_timing
python -m dart_ev.flagship.journal verify --offline --study final_audit --run-id run_corrected_timing
```

Offline verification and rendering do not need the private Casablanca archive. Live smoke, certificates, rank replay, and corrected timing do. Set `DART_EV_ARCHIVES` when the Windows `LOCALAPPDATA` archive is unavailable.

Do not freeze or overwrite `configs/flagship/validation_v2/` or `results/flagship/validation_v2/`.
