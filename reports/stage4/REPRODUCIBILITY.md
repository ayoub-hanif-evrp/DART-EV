# Stage 4 Reproducibility

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools;$PWD\src;$env:PYTHONPATH"
.\.venv\Scripts\Activate.ps1

python -m pytest tests/test_stage4_corrections.py -q
python -m dart_ev.cli stage4 freeze --force
python -m dart_ev.cli stage4 drainage --force   # ~1–2 min/scenario; large edgeData local-only
python -m dart_ev.cli stage4 run --force        # ~6–7 min development
python -m dart_ev.cli stage4 probes --force
python -m dart_ev.cli stage4 gates --force
python -m dart_ev.cli stage4 figures
```

Holdouts locked (see `HOLDOUT_RESULTS.md`). Raw `*_edgedata.xml` gitignored (~0.5–1 GB each).
