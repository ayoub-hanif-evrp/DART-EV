# Confirmatory-v2 runner design

**Freeze helper:** `src/dart_ev/certified/confirmatory_v2.py`  
**Executable runner (14R-H1):** `src/dart_ev/certified/confirmatory_runner.py`  
**Entrypoints:** `write_dry_run_manifest`, `run_smoke_dev`, `run_if_authorized`  
**Status at 14R-H1:** dry-run + development-seed smoke implemented; full campaign launch still gated (`execution_enabled: false`).

## Responsibilities

1. Load and validate `configs/confirmatory_campaign_v2.yaml`.
2. Verify protocol SHA-256 matches `results/v2/confirmatory/confirmatory-v2/protocol.sha256`.
3. Verify `status == PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH` unless an approved amendment flips execution status.
4. Refuse launch unless `approval_phrase` matches the frozen approval phrases in `CAMPAIGN_APPROVAL_v2.md`.
5. On authorized launch (future step): stage panels A→E using helpers from `revised_pilot.py`, write only under `results/v2/confirmatory/confirmatory-v2/`, emit environment receipt + SHA-256 manifest.

## Equal-service contract (mandatory)

Reuse `dart_ev.certified.timing_contract`:

- Graph build outside method timers
- Evidence checker inside cert `total_service_ms`
- Oracle / `full_direct` outside timers
- Conventional medians; paired `baseline/method` ratios
- Origin diversification implemented for panel C

## Fail-closed rules

- Validity FAIL on panel A → stop further performance characterization panels (still deposit A rows).
- Missing Casablanca local archive → skip E with `SKIPPED` meta (not a fabricated city result).
- Never download InTAS/MoST/BNetzA.
- Never write into `confirmatory-v1/` or rewrite revised-pilot deposits.

## Non-goals of the runner at 14R-H

- Does not execute panels.
- Does not flip G5.
- Does not treat ITERATE as GO.
