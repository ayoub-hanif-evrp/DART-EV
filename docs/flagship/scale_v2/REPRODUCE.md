# Reproduction notes for scale v2

Working directory: repository root. Python 3.12.10. Set `PYTHONPATH=src`. Live jobs need the local Casablanca archive or `DART_EV_ARCHIVES`.

Do not freeze over `configs/flagship/scale_v2/` after `run_scale_v2` exists. Do not overwrite `results/flagship/scale_v2/run_scale_v2/` or any scale-v1 or historical deposit. A repeat measurement needs a new run ID.

## Commands executed

```text
python -m pytest tests/test_scale_v2.py tests/test_scale_v1.py -q
python -m dart_ev.flagship.scale_v2 freeze
python -m dart_ev.flagship.scale_v2 smoke --run-id run_scale_v2
python -m dart_ev.flagship.scale_v2 run --run-id run_scale_v2 --resume
python -m dart_ev.flagship.scale_v2 render --run-id run_scale_v2
python -m pytest tests/test_raw_inverse_oracle.py tests/test_review_differential.py tests/test_scale_v1.py tests/test_scale_v2.py tests/test_independent_oracle.py tests/test_exactness_adversarial.py tests/test_snapshot_cache.py tests/test_final_audit.py -q
```

Smoke produced 10/10 ok jobs after the memory-worker import fix. Production produced 237 scheduled jobs, 231 ok, 6 resource-limit, 0 mismatches. Wall time about 2765 s.

Offline table regeneration:

```text
python -m dart_ev.flagship.scale_v2 analyze --run-id run_scale_v2
```

## Do not use as a reproduction command

`python -m pytest` without a file list. In this checkout that command can rewrite historical `results/v2` deposits.

## Host of the deposited run

Windows 11, Python 3.12.10, 24 logical processors, 16853458944 bytes RAM.
