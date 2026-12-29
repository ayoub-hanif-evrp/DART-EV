# Reviewer extension

New campaign, separate from confirmatory, validation_v2, scale_v1, scale_v2, final_audit and final_eval.

- Frozen design: `configs/flagship/reviewer_extension/`
- Smoke, not pooled: `run_smoke/`
- Production: `run_production/` (`rows.jsonl`, `revisions.jsonl`, `jobs/`, `correctness.json`, `summary.json`)
- Tables: `tables/`, including the secondary effective-revision and local-versus-broad summaries
- Figures: `figures/FigA_query_volume`, `FigB_mechanism`, `FigC_charge_accessibility` (PDF and 600 dpi PNG)
- Findings for the writing agent: `SCIENTIFIC_FINDINGS.md`
- Confirmatory revision-count correction: `CONFIRMATORY_REVISION_CORRECTION.md`

Reproduce the frozen run with:

```powershell
$env:PYTHONPATH = "src"
python -m dart_ev.flagship.reviewer_extension --run --run-id run_production
python -m dart_ev.flagship.reviewer_extension --verify --run-id run_production
python -m dart_ev.flagship.reviewer_extension_package
```

Do not refreeze. `freeze_study` refuses to overwrite the existing manifest.
