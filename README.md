# DART-EV

Dynamic Energy-Feasible Electric Vehicle Routing under Urban Congestion and Limited Charging Infrastructure: A Casablanca Case Study.

## Stage 8 final technical validation

The [Stage 8 evidence package](reports/stage8/RESULTS_INDEX.md) includes the locked fresh SUMO experiment, six figures, six generated numerical tables and independent reproduction records. The verdict was **SUPPORTED_SELECTIVE_POLICY** for the zero-margin entry-point fallback versus CT-distance at the registered 5-percentage-point safe-access tolerance. The calibrated margin variants failed the development gate. See the [scientific decision and scope](reports/stage8/FINAL_DECISION.md).

Stages 1–3 of 5 for a DTA 2027 short-paper opportunity assessment. Stage 1–2 found insufficient energy-routing headroom (REVISE). Stage 3 implements an **exact frozen-snapshot energy-constrained charging accessibility** engine and measures the value of dynamic traffic information (verdict **GO-ANALYSIS**). It does **not** implement a full dynamic traffic assignment solver.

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
python -m dart_ev.cli stage2 pilot
python -m dart_ev.cli stage3 test-rcsp --n 100
python -m dart_ev.cli stage3 run
```

Commands support resume: existing manifests and atomic result files are reused unless `--force` is passed. See `reports/PROMPT_03_HANDOFF.md` for Stage 3.

## Layout

See `prompts/PROMPT_01_DART_EV_DATA_AND_FEASIBILITY.md` for the Stage 1 specification. Reports live under `reports/`; compact machine-readable outcomes under `results/stage1/`. Large raw downloads and SUMO outputs are retained locally under `datasets/` and `results/stage1/` and are listed in manifests (not all committed to Git).

## License note

Code in this repository is a research prototype. Upstream datasets retain their own licenses (CC BY 4.0 for Casablanca-SUMO and the Rouky & Bousouf traffic workbook; ODbL for OSM; Open Charge Map terms for OCM records). See `reports/DATA_PROVENANCE.md`.
