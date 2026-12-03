# Energy-unit correction (review step 2, R1)

## What was wrong

The geographic solver works on a tenfold fine energy grid (`energy_ticks_per_wh: 10` in `configs/corrected_protocol.yaml`): capacity is 268,000 internal units and the reserve is 13,400, i.e. 0.1 Wh ticks representing 26,800 Wh and 1,340 Wh. The decisive experiments (`decisive.py`, `decisive_extensions.py`) recorded tick values in fields named `*_wh`, and the publication layer summarized them as Wh. The reported menu headline — median 46 Wh, maximum 268 Wh — is therefore tenfold too large. Independently recomputed from the 21 comparable first-site cells (15 positive, 6 zero): the corrected gap is a **median of 4.6 Wh and a maximum of 26.8 Wh**; the second-site gap over 4 comparable cells is 45.6 Wh. The 5 missed misses are all in the single group `1499531393|restriction|static`, zero refreshed misses; 160 coverage cells. The SUMO diagnostic's exact-route threshold is 14,984 ticks = 1,498.4 Wh; its outcome energies were already SUMO physical Wh and its initial-SOC fraction (0.06, from 16,080 ticks of 268,000) was already correct.

## Correction of record

The original deposited artifacts are immutable and are preserved unchanged as tick-labeled history (row digests are opaque hashes and are untouched). Physical Wh exists only in corrected exports produced by `scripts/migrate_decisive_units.py` through the single boundary helper `src/dart_ev/incremental/energy.py`-adjacent module `dart_ev.incremental.units`:

- `results/source/decisive_rows_wh.json`, `decisive_summary_wh.json`, `decisive_extensions_wh.json`, `decisive_menu3_wh.json`, `menu_diagnostic_wh.json`, `decisive_fresh_wh.json`;
- each carries `{"schema": 1, "energy": "Wh", "solver_ticks_per_wh": 10, "capacity_wh": 26800, "reserve_wh": 1340}` metadata;
- the receipt `results/verification/unit_correction.json` records the conversion scale, per-file counts, before/after headline statistics, the explicit not-converted list (arrival/seconds/counts/checksums and everything already physical, e.g. SUMO outcomes and the prior `release_forecasts.json` cohort, which is deliberately **not** rescaled), and the raw checks that were unavailable locally (SUMO trace-energy magnitudes and a direct recomputation of base full-graph thresholds are deferred to step 3/8 evidence).

`python scripts/verify_unit_correction.py` audits the conversion for structural exactness (recursive field-by-field equality except declared energy fields, values exactly original/10) and independently recomputes every statistic in the summary payloads from the row payloads, including the 15/6 positive/zero split, all 5 misses and their group, and the diagnostic values. Publication outputs (`release_analysis`/`release_publication`) now read only the corrected Wh exports, validate the units schema on load (fail fast), and format 4.6/26.8 Wh at 0.1 Wh precision. Frozen protocol-locked modules keep their legacy unit-prefixed names as a documented integer-abstract API; new decision-boundary consumers in `forward_search.py` are already physical.

## Future-run discipline

`menu_diagnostic.py` now derives SOC from the real grid capacity and exports Wh with a units block; if it is ever rerun, rerun the migration and the audit before publication. Thresholds enter exports only through `dart_ev.incremental.units` (`ticks_to_wh`, `require_threshold_wh`, `require_energy_schema`); unrepresentable or unitless values raise instead of being silently relabeled.
