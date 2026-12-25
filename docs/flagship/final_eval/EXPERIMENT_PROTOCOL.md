# Final evaluation experimental protocol

Status: frozen before production timing. Study ID `flagship-final-eval`. Run ID `run_final_eval`.

The core DART-EV algorithm is unchanged. Scale v1 and scale v2 remain frozen and are not overwritten. This study adds multi-block and multi-seed generalizability, longer horizons under predeclared expansion budgets, repeated multi-rank cells, cache-length sensitivity, accessibility analysis, and independent certificates.

## Frozen files

- `configs/flagship/final_eval/protocol.json`
- `configs/flagship/final_eval/traces.json`
- `configs/flagship/final_eval/manifest.json`

Protocol SHA-256: `d44db09e21b561fcdc5f0415517003e87965cda89108b057a23a3a3a385dcae5`  
Traces SHA-256: `cd0cd3c0c3a13b8e7d8effda43405966c634e66a9ef26d8fd33900aa51159278`  
`final_eval.py` SHA-256: `15d88fb70c936734acae76243b4e3f86ea90e5344b9bc880800d1b868d36e13b`

## Design

Matched rather than Cartesian.

| Panel | Factors | Methods | Repeats |
| --- | --- | --- | --- |
| Blocks | 8 validation_v2 blocks; inventories 3/10/25/50/100; seed 2026120401; 20-revision mixed prefix; k=2; 300 s; 4 origins | allsite-rebuild, allsite-repair, topk-rebuild, topk-repair | 3 |
| Placements | extra seeds 2026120402 and 2026120403 on B00 for all inventories, and on B04 for 25 and 100 sites | same four methods | 3 |
| Memory | B00 × 5 inventories × 3 seeds × graph-only/topk/allsite; other blocks at 25 sites, seed 1 | memory modes | 3 on B00, 1 elsewhere |
| Rank | 3 seeds × sites 25/50/100 × k 1/2/3/5/10 | allsite-rebuild, topk-rebuild | 3, cold |
| Cache controlled | lengths 20/50/100/200; hit rates 0/0.50/1.00, plus 0.25 and 0.75 at length 100; 3 sites; 32 source entries | index-topk, cached-topk, cached-demand | 3 |
| Cache natural | local-high and mixed B00 prefixes at lengths 20/50/100/200 | same three methods | 3 |
| Horizon | 900 s: 4 origins at 3 and 25 sites; 1 origin at 50 and 100 sites. 1800 s: 4 origins at 3 sites; 1 origin at 25 sites | allsite-rebuild, topk-rebuild | 3, 1, or 2 as frozen |
| Correctness | each block at 3 and 25 sites, 5 mixed revisions; extra seeds on B00 site 25; horizon cells at cold | incremental vs fresh graph, all-site ranks, forward certificate | 1 |
| Accessibility | 8 blocks × 5 inventories × normal/rush at 300 s; B00 seeds at 3/25/100 and 300/600 s | untimed ranks and outage premiums | 1 |

Sites above 3 are hypothetical placements.

## Caps

300 s and 600 s keep historical caps: 600000 states, 1500000 arcs. A timing-blind expansion pilot found that 900 s and 1800 s exceed those caps. Caps were raised before production timing to 1200000 states / 4000000 arcs at 900 s and 2500000 states / 8000000 arcs at 1800 s. The mathematical query is unchanged.

## Trace-length note

The frozen validation_v2 B00 local-high and mixed traces contain 100 revisions. Natural cache cells scheduled at length 200 therefore executed 100 revisions. Controlled cache traces of length 200 were generated at the requested length and are independent 200-revision workloads.

## Smoke incident

The first smoke failed because Windows rejected job filenames containing `:`. No production jobs had been written. Job IDs were rewritten with hyphens and the study was re-frozen before production. The successful smoke is `run_final_eval_smoke`: 11/11 ok, 0 mismatches.

## Accessibility protocol error

The frozen accessibility job queried `Index.labels()` on an all-site index built with `k=2`. That truncated every origin to at most two sites. The frozen runner was left unchanged. A post-freeze correction, `final_eval_accessibility.py`, recomputed the same configurations from full all-site rows. The deposited job is quarantined.
