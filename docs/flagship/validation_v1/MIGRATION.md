# Migration notes

- `paper/flagship/figures/F02_compression.png` and `src/dart_ev/flagship/figures_pub.py::fig_compression_placeholder` used invented bar heights. Do not reuse them. Journal figures are regenerated under `paper/flagship/journal_assets/`.
- Archived `results/flagship/application/summary.json` reports median 1985 ticks because it used the upper-middle of four values. The corrected median of 634, 1834, 1985, 2484 is 1909.5 ticks = 190.95 Wh at 10 ticks/Wh. Rows themselves were not rewritten.
- Historical timing caveats: non-index cold clocks omitted solver/cache construction; index queries used an inner timer.
- Phase 2 implementation stamp `f8e0fd9` does not uniquely identify the repaired execution tree.
