# Stage 2 Reproducibility

## Environment

- OS: Windows 10/11
- Python: 3.12 (project `.venv`)
- SUMO: 1.28.0 (`SUMO_HOME`)
- Starting commit: `329ee301c6b9652d4f7a95d28fee969c8fe08b67`

## Commands

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools;$PWD\src;$env:PYTHONPATH"
.\.venv\Scripts\Activate.ps1
python -m pytest tests -q
python -m dart_ev.cli stage2 pilot --force
python -m dart_ev.cli stage2 replay --force   # or bounded max_rows in API
python -m dart_ev.cli stage2 gates --force
python -c "from dart_ev.pilot.time_accessibility import run_time_accessibility; run_time_accessibility(force=True)"
python scripts/stage2_make_figures.py
```

## Runtimes (this machine)

| Task | Wall time |
|------|-----------|
| Full Stage 2 pilot (84 ODs × 3 scenarios) | ≈ 9968 s (~2.8 h) |
| Independent replay (600 rows) | ≈ 311 s |
| Time-accessibility diagnostic | ≈ 9 s (optimized) |
| Unit tests | ≈ 10 s |

## Artifacts

- Outcomes: `results/stage2/pilot_outcomes.csv` (37800 rows)
- Frontier: `results/stage2/g6_frontier.csv`
- Gates: `reports/stage2/OPPORTUNITY_AUDIT_V2.json`
- Plots: `results/stage2/plots/*.png`
- Stage 01 evidence preserved; manifest `results/stage2/stage1_evidence_manifest.json`
