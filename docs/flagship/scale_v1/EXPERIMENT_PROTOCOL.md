# Scale v1 experimental protocol

Status: frozen before production timing. Study ID `flagship-scale-v1`. Run ID `run_scale_v1`.

The core DART-EV algorithm is unchanged. This study measures the sparse all-site comparator, larger inventories, ranks, horizons, origin batches, cache recurrence, and process memory.

## Frozen files

- `configs/flagship/scale_v1/protocol.json`
- `configs/flagship/scale_v1/traces.json`
- `configs/flagship/scale_v1/manifest.json`

Historical `validation_v2` and `final_audit` directories are not overwritten.

## Design

Matched scenarios, not a full Cartesian product.

| Panel | Factors | Methods | Repeats |
| --- | --- | --- | --- |
| Core inventory | sites 3, 10, 25, 50, 100; k=2; 300 s; 4 B00 origins; 20-revision prefix of frozen `val2-b00-local_high` | allsite-rebuild, allsite-repair, topk-rebuild, topk-repair | 3 |
| Rank | same inventories; k in {1,2,3,5,10} where k ≤ sites or k=10 ≤ sites; cold build | allsite-rebuild, topk-rebuild | 3 if sites ≤ 25, else 1 |
| Horizon | 300 and 600 s at sites 3 and 25 with 4 origins; 900 s at 1 origin and 3 sites; 1800 s attempted at 1 origin and 3 sites | allsite-rebuild, topk-rebuild | 3 |
| Origin batch | 1, 4, 16, 32 sampled origins; sites 3 and 25; 8 revisions | allsite-rebuild, topk-rebuild, topk-repair | 3 |
| Cache | target post-cold hit rates 0, 0.25, 0.50, 0.75, 1.00; 20 revisions; 3 sites | original six methods | 3 |
| Memory | sites 3, 25, 50, 100; isolated cold construction | graph-only, topk, allsite | 3 |
| Network correctness | sites 3 and 10; cold plus 5 revisions | incremental vs fresh graph, all-site ranks, forward certificate | 1 |

Sites above 3 are hypothetical placements from seed `2026120401`. They are not operational chargers.

## Caps and exclusions

Historical expansion caps are retained: 600000 states, 1500000 arcs. A feasibility pilot found that 900 s and 1800 s with four origins exceed those caps. Caps were not raised after that observation.

Timing clocks cover cold construction through answer materialization. The untimed all-site agreement check and certificate work are outside the clocks. Peak RSS from timing workers includes that extra check and is not the memory authority. Isolated memory jobs are the memory authority.

## Analysis

Each method median is taken over repeats inside a matched cell. Named ratios use those medians. Absolute times are reported with every ratio. Failed, timeout, and resource-limit jobs are retained.

Primary contrasts:

1. Compression: allsite-rebuild / topk-rebuild
2. Repair: topk-rebuild / topk-repair
3. Cache: cached-demand / cached-topk on identical traces
