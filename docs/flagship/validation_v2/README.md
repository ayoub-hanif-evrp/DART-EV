# validation_v2 technical notes

This study is separate from validation_v1. Do not pool timings.

## Commands

```text
python -m dart_ev.flagship.journal audit --offline --study validation_v2
python -m dart_ev.flagship.journal smoke --study validation_v2
python -m dart_ev.flagship.journal freeze --study validation_v2
python -m dart_ev.flagship.journal run --study validation_v2 --resume --run-id run_validation_v2
python -m dart_ev.flagship.journal audit-network
python -m dart_ev.flagship.journal cache
python -m dart_ev.flagship.journal render --offline --study validation_v2 --run-id run_validation_v2
python -m dart_ev.flagship.journal verify --offline --study validation_v2
```

Offline audit and verify do not need the Casablanca archive. Live network audit, smoke, freeze, run, and cache replay do. Set `DART_EV_ARCHIVES` when `LOCALAPPDATA` is unavailable.

Paper assets live only in `paper/flagship/journal_assets_v2/`.

`docs/flagship/validation_v1/EFFECTIVENESS.md` and `CLAIM_MAP.md` are superseded for the 51 and 9/16 effectiveness statements. The recomputed worker definition gives median 38.5 effective revisions and 8/16 traces at or above 50.
