# Scale v1 audit report

Date: 2026-12-24. Branch `research/dart-ev-flagship`. HEAD `996ed1d9c5260f0dfdb06d11bb45b73f21bea732`. The core DART-EV recurrence in `src/dart_ev/incremental/index.py` was not changed.

## Checkout

The local repository was already on the requested branch. At the start of this pass the working tree contained the untracked coding-agent prompt and a previous evidence-only review under `docs/flagship/coding_agent_review/`. Those files were left intact.

A full `pytest` run at the beginning of this pass reported one failure: `tests/test_timing_contract.py::test_release_active_lock_amendment_is_explicit_and_narrow`. The same full run also rewrote historical deposits under `results/v2/` and two decision notes. Those historical files were restored from git before the scale study was frozen. Later reproduction should not run the full suite if the goal is to leave historical deposits untouched.

## What already existed

The sparse all-site index (`Index(..., all_sites=True)`) was already implemented and used as a correctness oracle and in historical compression jobs. It was not a matched lifecycle baseline in the corrected six-method timing study. Historical label-reduction numbers remain in `results/v2/baseline_corrected/`. Those label counts are not memory measurements.

## Archive

Local `network.json` SHA-256: `6417c5d4adde97ddf069fab6d95fdcd22c59ec35c19f29ca13e7b24f01bf6763`. See `DATASET_MANIFEST.json`.

## Resource pilot used only for feasibility

Under the historical caps of 600000 states and 1500000 arcs:

- 300 s and 600 s with four B00 origins were feasible for the scheduled inventories.
- 900 s with four origins exceeded the arc cap.
- 900 s with one origin and three sites was feasible.
- 1800 s exceeded the state cap even with one origin.

Caps were not raised after those observations.

## Production run

`results/flagship/scale_v1/run_scale_v1/`: 394 scheduled jobs, 388 ok, 6 resource-limit, 0 mismatches. Wall time about 1425 s on this host.
