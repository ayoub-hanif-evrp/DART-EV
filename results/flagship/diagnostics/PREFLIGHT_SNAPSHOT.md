# Phase 2 preflight — snapshot baseline

## Fixes

1. Memoization check moved **before** payload/hash work.
2. Binary graph digest retained as fallback; lifecycle uses **scenario/field content digest** (deterministic graph generator inputs).
3. `OnlineGraph.append_isolates` bumps `revision` and clears digest memo.
4. `query_batch` shares one demand backend across multi-origin misses; entry budget 32.
5. Isolated-process confirmatory runner prepared (`flagship.confirmatory`).

## U2 development retest (100 rev, 2 reps, not holdout)

| Method | Rep0 life ms | Rep1 life ms |
|---|---:|---:|
| index-topk | 1252 | 1492 |
| index-rebuild | 4900 | 5408 |
| demand-maintained | 13003 | 14830 |
| selective-demand | 3761 | 4206 |
| **snapshot-cache** | **656** | **643** |

Snapshot: 396 hits / 8 misses; digest_ms ≈ 0.07–0.09 ms.

**Finding retained:** corrected snapshot-cache is **faster** than DART-EV index-topk on this repeating U2 development case. Phase 2 must keep snapshot as a first-class comparator and report this regime honestly.
