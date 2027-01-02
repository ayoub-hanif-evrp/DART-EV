# Superseded query-only timing

These files are the first timing jobs for the query-volume comparison.

In that campaign the cold clock started after graph and index construction, so `cold_ms` measured only the initial query. Those lifecycle totals excluded initialization and are not used for the corrected comparison.

The corrected measurements include graph construction, index or baseline initialization, the initial query, revisions and later queries. They are stored in `../demand/` and `../forward/`.
