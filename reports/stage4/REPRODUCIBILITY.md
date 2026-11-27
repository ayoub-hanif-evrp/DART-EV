# Stage 4 Reproducibility

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools;$PWD\src;$env:PYTHONPATH"
.\.venv\Scripts\Activate.ps1

python -m pytest tests -q
python -m dart_ev.cli stage4 freeze --force
python -m dart_ev.cli stage4 drainage --force
python -m dart_ev.cli stage4 run --force
python -m dart_ev.cli stage4 probes --force
python -m dart_ev.cli stage4 extreme-probes --force --n 6
python -m dart_ev.cli stage4 sensitivities --force --n-dest 12
python -m dart_ev.cli stage4 figures
python -m dart_ev.cli stage4 gates --force
python -m dart_ev.cli stage4 clean-check
```

Holdouts locked (`HOLDOUT_RESULTS.md`). Large `*_edgedata.xml` gitignored. Clean-check artifact: `results/stage4/clean_check.json`.
