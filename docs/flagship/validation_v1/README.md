# Journal validation_v1

Offline audit, independent correctness checks, prospective comparison, and paper assets.

## Commands

```text
python -m dart_ev.flagship.journal audit --offline
python -m dart_ev.flagship.journal smoke
python -m dart_ev.flagship.journal freeze --study validation_v1
python -m dart_ev.flagship.journal run --study validation_v1 --resume --run-id run_validation_v1_fair
python -m dart_ev.flagship.journal audit-network
python -m dart_ev.flagship.journal cache
python -m dart_ev.flagship.journal render --offline --run-id run_validation_v1_fair
python -m dart_ev.flagship.journal verify --offline
```

The production run ID is `run_validation_v1_fair`. An earlier partial run is quarantined under `results/flagship/validation_v1/incident_aborted_unfair_snapshot/` and must not be analyzed.


Set `DART_EV_ARCHIVES` to the directory containing `network.json` when `LOCALAPPDATA` is unavailable.

Paper deliverables live only in `paper/flagship/journal_assets/` (PNG + Markdown tables).
The retired `fig_compression_placeholder` must not be used; its old bars were invented.

Historical Phase 2 rows remain the archived study. validation_v1 is a new prospective experiment.
