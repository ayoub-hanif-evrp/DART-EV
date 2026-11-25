# DART-EV

Dynamic Energy-Feasible Electric Vehicle Routing under Urban Congestion and Limited Charging Infrastructure: A Casablanca Case Study.

Stage 1 of 5 for a DTA 2027 short-paper opportunity assessment. This repository implements independent data acquisition, SUMO reproduction, an energy surrogate with independent probe validation, and a frozen numerical routing/energy feasibility pilot. It does **not** implement a full dynamic traffic assignment solver or the Stage 2+ DART-EV routing method.

## Requirements

- Python 3.11 or 3.12
- Eclipse SUMO with `sumo` on `PATH` (Stage 1 used **1.28.0**; source network converted with 1.26.0 — differences are documented in `reports/SUMO_REPRODUCTION.md`)
- Environment variable `SUMO_HOME` pointing at the SUMO install root
- Optional: `OCM_API_KEY` for Open Charge Map API access

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"   # adjust if needed
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
pip install -e .
```

## CLI

```powershell
python -m dart_ev.cli data fetch
python -m dart_ev.cli data audit
python -m dart_ev.cli simulate --all
python -m dart_ev.cli energy probe
python -m dart_ev.cli pilot freeze
python -m dart_ev.cli pilot run
python -m dart_ev.cli pilot replay
python -m dart_ev.cli report
```

Commands support resume: existing manifests and atomic result files are reused unless `--force` is passed.

## Layout

See `prompts/PROMPT_01_DART_EV_DATA_AND_FEASIBILITY.md` for the Stage 1 specification. Reports live under `reports/`; compact machine-readable outcomes under `results/stage1/`. Large raw downloads and SUMO outputs are retained locally under `datasets/` and `results/stage1/` and are listed in manifests (not all committed to Git).

## License note

Code in this repository is a research prototype. Upstream datasets retain their own licenses (CC BY 4.0 for Casablanca-SUMO and the Rouky & Bousouf traffic workbook; ODbL for OSM; Open Charge Map terms for OCM records). See `reports/DATA_PROVENANCE.md`.
