# Baseline harness contract (STEP 04)

**Version:** `dart-ev-baseline-harness-v1`  
**Code:** `src/dart_ev/comparators/`  
**Service surface:** `rank_thresholds` under `dart-ev-reference-service-v1`

## Methods under equivalent service

| Method ID | Implementation | Notes |
|---|---|---|
| `index-topk` | Uniform-grid `Index` repair after shared `graph.apply` | Original incremental DART-EV |
| `index-rebuild` | Full `Index` rebuild on each revision | Compressed rebuild baseline |
| `index-allsite` | Sparse all-site `Index` repair, truncated to k | |
| `demand-driven` | `DemandDrivenBackward` | Revision-wide memo clear |
| `forward` | `ForwardModel` | Exact query-oriented label-setting / battery dominance |
| `selective-demand` | `SelectiveDemandCache` | STEP 04A; no Index rows |
| `snapshot-cache` | `BoundedSnapshotCache` | STEP 04B; digest-keyed LRU |

## A* / label-setting scope

A classic single-destination A* (or energy-constrained shortest path to one charger) does **not** match the multi-site ranked threshold service (`rank_thresholds` / witnesses / known-charge). Matching that service requires either:

- per-site exact reverse pricing over the DAG (`full_direct`), or
- monotone forward label-setting with battery dominance (`ForwardModel`).

STEP 04 therefore treats **`ForwardModel` as the strong exact query-oriented label-setting comparator**. No separate A* module is claimed; performance claims must not cite an unmatched A* baseline.

## Cost accounting

Core buckets: `realism.benchmark_boundaries.COMPONENTS` + harness extras:

- `dependency_invalidation_ms` — selective observe/dirty work
- `digest_generation_ms` / `cache_lookup_ms` — snapshot cache
- `certificate_validation_ms` — reserved; validation runs **outside** timed regions in smoke

Boundaries: `shared_preconstructed_graph` (smoke) and `end_to_end_lifecycle` (later campaigns).  
Ratio: `baseline_elapsed / dart_ev_elapsed`.

## Fairness rules

- Same legal graph, origins, k, threshold tolerance, and witness obligation when the service requests witnesses.
- Do not compare threshold-only timings to witness-reconstruction timings in one panel.
- No future-revision precomputation in the snapshot cache.
- Selective cache must not read DART-EV Index rows.
- Shared `graph.apply` once per revision; Index repair is synchronized without a second mutation.
- Method order randomized by seed; smoke uses tiny fixtures only (no large campaign).

## Smoke entrypoint

```python
from dart_ev.comparators import smoke_lifecycle
from dart_ev.incremental.fixtures import demo_graph
from dart_ev.incremental import Batch

result = smoke_lifecycle(demo_graph(), [Batch()], k=2, seed=42)
assert result.ok
```
