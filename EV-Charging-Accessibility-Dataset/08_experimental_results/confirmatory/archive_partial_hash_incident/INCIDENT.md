# Seed instability incident (PYTHONHASHSEED)

## Problem
`build_holdout_traces` used builtin `hash((stratum_id, i))`, which is
randomized per Python process. `freeze_protocol` on `--resume` regenerated
different seeds and job orders, contaminating mixed_* rows (two seeds for
`mixed_local_broad-00`).

## Disposition
- Partial original 123 ok rows archived under `archive_partial_hash_incident/`.
- Contaminated resume rows archived, not used for scientific conclusions.
- Seeds replaced with SHA-256 stable derivation; full clean confirmatory restart.
- Protocol scientific criteria unchanged; restart is a measurement integrity repair.
