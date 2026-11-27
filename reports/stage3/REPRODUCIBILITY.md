# Stage 3 Reproducibility

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools;$PWD\src;$env:PYTHONPATH"
.\.venv\Scripts\Activate.ps1
python -m pytest tests -q
python -m dart_ev.cli stage3 test-rcsp --n 100
python -m dart_ev.cli stage3 run --force
python -m dart_ev.cli stage3 workbook-tti --force
python -m dart_ev.cli stage3 paired-probes --force
python -m dart_ev.cli stage3 sensitivities --force --n-dest 10
python -m dart_ev.cli stage3 figures
```

Primary cohort wall time ≈ 218 s; sensitivities (10 dest) ≈ 616 s; paired probes ≈ 79 s. Starting commit `14be13d`. Large tidy TTI CSV is gitignored — regenerate with `workbook-tti`.
