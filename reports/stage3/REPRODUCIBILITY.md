# Stage 3 Reproducibility

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools;$PWD\src;$env:PYTHONPATH"
.\.venv\Scripts\Activate.ps1
python -m pytest tests -q
python -m dart_ev.cli stage3 test-rcsp --n 100
python -m dart_ev.cli stage3 run --force
```

Primary cohort wall time ≈ 218 s on this machine (45 dest × 3 regimes × 3 departures). Starting commit `14be13d`.
