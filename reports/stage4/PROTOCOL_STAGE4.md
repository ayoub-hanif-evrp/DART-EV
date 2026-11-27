# Stage 4 Protocol (frozen)

Frozen UTC (config): `2026-11-27T19:45:00Z`  
Freeze artifact UTC: `2026-11-27T19:49:52.239312+00:00`  
Starting/reviewed commit: `3f3853c378f417d14d135a6849eb92354d3a60df`  
Git HEAD at freeze: `3f3853c378f417d14d135a6849eb92354d3a60df`

## Cohort
- 45 Stage3 primary destinations; regimes normal/rush_hour/night; departures 900/1500/2100
- Continuation SOC 30%, margin 5%, Type2 3-site inventory, age 300 s, deadlines 5–30 min (primary 15)
- Corrected retrospective: **sequential entry-time** with horizon censoring (drainage horizon 7200 s)
- Stage3 frozen-departure field estimates preserved as comparison columns only
- Holdout scenarios friday_prayer / ramadan_iftar locked until development decision finalized
- Overlap: 11/45 dest edges shared with holdout ODs; unseen holdout dests=3 → **temporal_primary_spatial_limited**

## Gates
V / P / C / M / H as in `configs/stage4.yaml` (no post-outcome threshold changes).
