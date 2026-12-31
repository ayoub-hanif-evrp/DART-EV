# Superseded query-only timing

These files are the first 252 follow-up timing jobs from commit `69353ae5`.

In that campaign, `run_timing_job` constructed the graph and index or baseline before starting the reported cold clock. The deposited `cold_ms` therefore measured only the initial query. Lifecycle totals excluded initialization and are not used for the corrected comparison.

The corrected rerun includes graph construction, index or baseline initialization, the initial query, revisions and subsequent queries. Corrected measurements are in `../demand/` and `../forward/`.
