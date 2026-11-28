# Stage 05 reproducibility

## Environment

- Python 3.12; SUMO 1.28.0
- `SUMO_HOME` (example): `C:\Program Files (x86)\SUMO`
- `PYTHONPATH=src;%SUMO_HOME%\tools`

## End-to-end (compact)

```powershell
$env:SUMO_HOME="C:\Program Files (x86)\SUMO"
$env:PYTHONPATH="src;$env:SUMO_HOME\tools"
cd <repo>

python -m dart_ev.cli stage5 freeze
python -m dart_ev.cli stage5 historical-audit
python -m dart_ev.stage5.backgrounds --phase training --seeds 20261211 20261212
python -m dart_ev.stage5.f5_train
python -m dart_ev.stage5.backgrounds --phase calibration --seeds 20261213
python -m dart_ev.cli stage5 plan-routes --phase calibration
python -m dart_ev.stage5.parallel_probes --phase calibration --workers 6 --force
# rebuild calibration_labels.csv from role_outcomes, then:
python -m dart_ev.stage5.f6_calibrate
python -m dart_ev.stage5.backgrounds --phase primary_test --seeds 20261201 20261202
python -m dart_ev.cli stage5 plan-routes --phase primary_test --br
python -m dart_ev.stage5.parallel_probes --phase primary_test --workers 6 --force
python -m dart_ev.stage5.backgrounds --phase spatial_test --seeds 20261201 20261202
python -m dart_ev.cli stage5 plan-routes --phase spatial_test
python -m dart_ev.stage5.parallel_probes --phase spatial_test --workers 6 --force
python -m dart_ev.cli stage5 analyze --force
python -m dart_ev.cli stage5 gates --force
python scripts/stage5_make_figures.py --force
python -m pytest tests/test_stage5_corrections.py tests/test_stage5_estimators.py -q
```

## Notes

- Prefer regenerating figures/tables from committed CSVs under `results/stage5/analysis/` when raw SUMO XML is local-only.
- Full `f5_field.json` and edgedata/vehroute XML are large; provenance hashes are committed.
- Isolated probes are mandatory after interference check; always join tripinfo by `probe_id`.
- Expected primary wall-clock ~2 h with 6 SUMO workers on this hardware; calibration ~30–40 min.

## Smoke (does not overwrite primary)

```powershell
python -m dart_ev.cli stage5 plan-routes --phase calibration --smoke 3
```

## Clean-clone check

```powershell
$env:SUMO_HOME="C:\Program Files (x86)\SUMO"
$env:PYTHONPATH="src;$env:SUMO_HOME\tools"
python scripts/stage5_clean_clone_repro.py
```

Writes `reports/stage5/CLEAN_CLONE_REPRO.json` and `.md`. Uses a detached git worktree at `HEAD`, reruns Stage 5 unit tests, regenerates figures, and recomputes gates from committed compact CSVs. Full multi-hour SUMO regeneration remains the end-to-end sequence above.

## Microscopic snap subset

```powershell
python -m dart_ev.stage5.snap_microscopic --workers 6
```
