# Reproduction notes for the final evaluation

Working directory: repository root. Python 3.12.10. Set `PYTHONPATH=src`. Live jobs need the local Casablanca archive or `DART_EV_ARCHIVES`.

Do not freeze over `configs/flagship/final_eval/` after `run_final_eval` exists. Do not overwrite `results/flagship/final_eval/run_final_eval/` or any scale-v1, scale-v2, or historical deposit. A repeat measurement needs a new run ID. Do not edit `src/dart_ev/flagship/final_eval.py` if the deposited run is to be resumed; the runner checks the frozen source hash.

## Commands executed

```text
python -m pytest tests/test_final_eval.py -q
python -m dart_ev.flagship.final_eval freeze
python -m dart_ev.flagship.final_eval smoke --run-id run_final_eval
python -m dart_ev.flagship.final_eval run --run-id run_final_eval --resume
python -m dart_ev.flagship.final_eval_accessibility
python -m dart_ev.flagship.final_eval analyze --run-id run_final_eval
python -m dart_ev.flagship.final_eval render --run-id run_final_eval
python -m dart_ev.flagship.final_eval_package
python -m pytest tests/test_final_eval.py tests/test_independent_oracle.py tests/test_raw_inverse_oracle.py -q
```

The first freeze was repeated after the Windows job-id fix and before production. Smoke produced 11/11 ok jobs. Production produced 1323 scheduled jobs, 1322 ok, 1 quarantined accessibility mismatch, 0 timing or certificate mismatches. Wall time 19200.515 s.

The accessibility correction is untimed and writes `accessibility_corrected.json`. It does not alter the frozen runner.

Offline table regeneration:

```text
python -m dart_ev.flagship.final_eval analyze --run-id run_final_eval
python -m dart_ev.flagship.final_eval_package
```

`analyze` rewrites `tables/accessibility.csv` from the quarantined job. Ignore that file.

## Do not use as a reproduction command

`python -m pytest` without a file list. In this checkout that command can rewrite historical `results/v2` deposits.

## Host of the deposited run

Windows 11, Python 3.12.10, 24 logical processors, 16853458944 bytes RAM.

## Hashes

- protocol `d44db09e21b561fcdc5f0415517003e87965cda89108b057a23a3a3a385dcae5`
- traces `cd0cd3c0c3a13b8e7d8effda43405966c634e66a9ef26d8fd33900aa51159278`
- manifest `e7096bdeea749284111d9f1fa91707e5d7242cfc0a5a44436131cecbfdda21ba`
- `final_eval.py` `15d88fb70c936734acae76243b4e3f86ea90e5344b9bc880800d1b868d36e13b`
- `final_eval_accessibility.py` `575efa016e9ca9f13fd966878f0f2ce0811d328cf7cce4e1a3b401706a38a8da`
- `final_eval_package.py` `8e91a966b5e1e4c8bc21e0099a55869e42f61b10dfa49b2d58776b55b6dc99d1`
- `accessibility_corrected.json` `f9b915e012da6ed62fcc8ef5900617bb4ccdad6c0f336590e23721b3a15c0cd8`
