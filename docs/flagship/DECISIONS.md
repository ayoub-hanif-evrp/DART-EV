# Flagship decisions

## F0-1 — Snapshot digest excludes revision counter

- **Decision:** Remove `graph.revision` from `semantic_graph_digest` so A→B→A content cycles can hit the bounded snapshot cache.
- **Rationale:** Revision is provenance, not semantics; including it structurally disadvantages the cache baseline.
- **Tests:** `test_aba_content_hits_across_revision_counter`.

## F0-2 — Outage too-few ranks = `not_computed`

- **Decision:** `premium_interval_from_rank_intervals` returns `not_computed` when fewer intervals are supplied than `k+f`, not `insufficient_sites`.
- **Rationale:** Missing inputs ≠ proved site-cardinality failure.

## F0-3 — Expose dirty set from OnlineGraphMaintainer

- **Decision:** Return sorted `dirty` state IDs from `OnlineGraphMaintainer.update` for selective-demand `observe_apply`.
- **Rationale:** Fair selective invalidation requires the actual dirty set.

## F0-4 — Archive integrity wrapper

- **Decision:** `scripts/verify_archive_integrity_v2.py` reports `ARCHIVE_INTEGRITY` and `LIVE_DIVERGENCE` separately.
- **Rationale:** Prompt requirement; sealed bytes vs intentional live evolution.
