# Correctness incident — mixed_local_broad index-topk revision desync

## Observation

During Phase 2 confirmatory execution, job
`flagship-h2-mixed_local_broad-00__index-topk__r0` failed closed with:

```
ValueError: index does not match the current graph revision
```

at `OnlineIndex.update` → `Index.apply` after `OnlineGraph.append_isolates`.

Campaign stopped at 123/300 successful method rows (FAIL_CLOSED). Cross-checks
on completed repeating_local and nonrepeating_local (trace,rep) groups: all ok.

## Cause

Preflight memoization required `append_isolates` to bump `graph.revision` so
semantic digests cannot reuse a stale graph identity. `OnlineIndex._append`
extended `index.rows` for new states but did not sync `Index._revision` before
the subsequent batch `apply`, so the revision guard fired whenever a revision
expanded the reachable state set (first hit: mixed local/broad).

## Repair

`OnlineIndex._append` now sets `self.index._revision = graph.revision` after
isolate registration. Retained as a bounded correctness repair authorized under
Phase 2 preflight/measurement repairs.

## Disposition

Failed row retained in this incident note; campaign resumed with `--resume`
after the repair. Scientific criteria unchanged.
