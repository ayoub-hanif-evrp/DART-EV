# Scale v2 experimental protocol

Status: frozen before production timing. Study ID `flagship-scale-v2`. Run ID `run_scale_v2`.

The core DART-EV algorithm is unchanged. Scale v1 remains frozen and is not overwritten. This study closes the remaining necessary evidence gaps: answer-changing large inventories, per-revision certificates, achieved cache-hit rates, cache capacity, split memory, and horizon cells under the historical expansion caps.

## Frozen files

- `configs/flagship/scale_v2/protocol.json`
- `configs/flagship/scale_v2/traces.json`
- `configs/flagship/scale_v2/manifest.json`

Protocol SHA-256: `1d420e829b3e2f85657dbd41bfa9fdd8ab33b765cc4268c55107a1404c2b7583`  
Traces SHA-256: `92a0b0cbd57633e0c4a5d28b8ee50ed2a23ef47c3f0b884df46113b7ccea5310`  
`scale_v2.py` SHA-256: `f36597e61a79a1f779cfa710428cb8f439169e2a47c17aee8b88a8013462869b`

## Trace selection

A timing-blind pilot, using answer changes and graph size only, recorded:

| Trace | Sites 25/50/100 k=2 answer changes |
| --- | --- |
| scale-v1 local-high prefix, 20 revisions | 0/20 |
| frozen validation_v2 B00 mixed prefix, 20 revisions | 10/20 |
| rush/normal toggle, 20 revisions | 20/20 |

The mixed prefix was frozen because it changes answers and is not a pure broad toggle. It was not resampled.

## Design

| Panel | Factors | Methods | Repeats |
| --- | --- | --- | --- |
| Answer churn | sites 3, 25, 50, 100; k=2; 300 s; 4 B00 origins; 20-revision mixed prefix | allsite-rebuild, allsite-repair, topk-rebuild, topk-repair | 3 |
| Network correctness | same inventories; cold plus 20 revisions | incremental vs fresh graph, all-site ranks, forward certificate | 1 |
| Cache hit | target rates 0, 0.25, 0.50, 0.75, 1.00; 20 revisions; 3 sites; 32 source entries | original six methods | 3 |
| Cache certificate | same hit-rate traces | cached-topk, threshold-only certificate on the requested field | 1 |
| Cache capacity | 8, 32, 128, 256 source entries; mixed prefix | cached-demand, cached-topk | 3 |
| Memory | sites 3, 25, 50, 100 | graph-only, topk, allsite, cache-filled | 3 |
| Horizon | 600 s at sites 50 and 100 with 4 origins; attempted 900 s and 1800 s cells | allsite-rebuild, topk-rebuild | 3 for 600 s, 1 for attempted cells |

Sites above 3 are hypothetical placements from seed `2026120401`.

## Caps

Historical expansion caps are retained: 600000 states, 1500000 arcs. Caps were not raised. The recorded `max_peak_mib` of 2400 is a historical budget note. Horizon jobs record peak RSS even when it exceeds that note.

## Smoke incident

The first smoke run failed four memory jobs because `_current_ws` used `ctypes` without importing it. No production jobs had been written. The source was fixed and the study was re-frozen before production. The failed smoke is retained under `results/flagship/scale_v2/run_scale_v2_smoke/` only as the later successful smoke after the fix; the first failed smoke jobs were overwritten by the successful smoke rerun.
