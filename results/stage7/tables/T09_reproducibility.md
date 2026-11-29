# Evidence and reproducibility accounting

Compact scripts read stage-specific result files. Archive locations identify local evidence, not a public full archive. An absent audit remains unverified.

| Item | Status |
|---|---|
| Existing tests | {'deselected': 8, 'passed': 113, 'skipped': 1} |
| P5 digest | 0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2 45 verified release files |
| P6 regeneration | Three generated table files and 4 byte-identical figures verified for 0aa0318a6a6a6ff60c1215e92cbe015a8ef313946c6ced2b43bbde3f4278a9d2 |
| unit_suite.json | command = ['.venv/Scripts/python.exe', '-m', 'pytest', '-o', 'addopts=', '-q', '--basetemp', 'tmp/stage7-audit-final-tests/run'], exit_code = 0, failed = 0, passed = 124, skip_reason = Legacy long SUMO smoke test requires RUN_SUMO_SIM. Stage 7 real simulator runs are recorded separately., skipped = 1, stage7_tests = 11 |
| physical_audit.json | status = PASS |
| development_audit.json | all_stage7_seeds_checked = 88, development_rows = 640, primary_soc = [0.08, 0.1, 0.12], prior_p4_seeds_checked = 46, result = PASS, seed_split_disjoint = True, selected_baseline = CT-distance, training_draws = 12, validation_draws = 8, validation_policies = 15 |
| independent_audit.json | Not yet available |
| clean-engineering.json | checkout = C:\Users\AYOUB\OneDrive - EMSI\Bureau\PHD_WORK\DART-EV\tmp\stage7-clean-de5bae781e, commit = 73915ce4fcd1de674e03b6abe4632e75291fac7e, fresh_sumo_runs = 6, normalized_raw_states_compared = 6, status = PASS, toy_peak_wh = 141.64805099999998, toy_unsafe_crossing_s = 108.0, utc = 2026-11-29T19:33:58.261164+00:00 |
| raw_archive.json | Not yet available |
| clean-reproduction.json | Not yet available |
