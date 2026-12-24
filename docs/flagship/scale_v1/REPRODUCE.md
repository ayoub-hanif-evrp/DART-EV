# Reproduction notes for scale v1

Working directory: repository root. Python 3.12.10. Set `PYTHONPATH=src`. Live jobs need the local Casablanca archive or `DART_EV_ARCHIVES`.

Do not freeze over `configs/flagship/scale_v1/` after `run_scale_v1` exists. Do not overwrite `results/flagship/scale_v1/run_scale_v1/`. A repeat measurement needs a new run ID.

## Commands executed

```text
python -m pytest tests/test_raw_inverse_oracle.py tests/test_review_differential.py tests/test_scale_v1.py tests/test_independent_oracle.py tests/test_exactness_adversarial.py tests/test_snapshot_cache.py tests/test_final_audit.py -q
python -m dart_ev.flagship.scale_v1 freeze
python -m dart_ev.flagship.scale_v1 smoke --run-id run_scale_v1
python -m dart_ev.flagship.scale_v1 run --run-id run_scale_v1 --resume
python -m dart_ev.flagship.scale_v1 render --run-id run_scale_v1
```

Smoke produced 8/8 ok jobs. Production produced 394 scheduled jobs, 388 ok, 6 resource-limit, 0 mismatches.

Offline table regeneration from the deposited jobs:

```text
python scripts/analyze_scale_v1.py
```

That helper was used after the run. The deposited CSV files are in `results/flagship/scale_v1/run_scale_v1/tables/`.

## Do not use as a reproduction command

`python -m pytest` without a file list. In this checkout that command rewrote historical `results/v2` deposits. Those files were restored after the audit run.

## Host of the deposited run

Windows 11, Python 3.12.10, Intel Core i7-13700, 24 logical processors, 16853458944 bytes RAM. Network hash `6417c5d4adde97ddf069fab6d95fdcd22c59ec35c19f29ca13e7b24f01bf6763`.
