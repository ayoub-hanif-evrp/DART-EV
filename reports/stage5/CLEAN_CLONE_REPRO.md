# Clean-clone reproducibility (Stage 05)

- Status: **pass**
- Source HEAD: `d95e6725eceee2fcf5ba402cc3a388676c15390d`
- Generated: 2026-11-28T10:54:25.239096+00:00
- Machine-readable: `reports/stage5/CLEAN_CLONE_REPRO.json`

## Steps

- `worktree_add`: exit 0 (0.52 s)
- `pytest_stage5`: exit 0 (1.14 s)
- `regenerate_figures`: exit 0 (5.59 s)
- `recompute_gates`: exit 0 (13.69 s)
- `smoke_precheck`: exit 0 (0.62 s)

## Notes

- Worktree uses committed files only (no local `probes_isolated` trees).
- Figures and gates regenerated from compact committed CSVs.
- Full multi-hour SUMO campaign replay is documented in `REPRODUCIBILITY.md`, not re-executed here.
