# Final evaluation audit report

Date: 2026-12-25. Branch `research/dart-ev-flagship`. HEAD `a71a0031cafdc6cabaaf7d05ea4fd45dcb606d1c`. The core DART-EV recurrence was not changed.

This study was opened to finish the scientific evaluation after scale v1 and scale v2: multi-block generalizability, additional placement seeds, longer horizons, repeated multi-rank cells, cache-length sensitivity, accessibility, and certificates.

Scale v1 and scale v2 files were left intact. Production run `run_final_eval`: 1323 scheduled jobs, 1322 ok, 1 mismatch. The mismatch is the frozen accessibility job. Diagnosis showed that `Index.labels()` returned only k=2 ranks from the all-site index. Rank 1 and rank 2 agreed on all 276 mismatch records. The job is quarantined. The corrected accessibility analysis completed with 380 origin rows and 0 mismatches.

Correctness jobs: 24/24 ok, 447 origin-phases, 0 mismatches. Timing-job agreement with a fresh all-site rebuild held on every successful method job.

The working tree remains uncommitted. A clean historical 432-job timing replication was not run in this pass.

## Stopping condition

Scalability, multi-rank, caching, accessibility, and correctness now support a coherent contribution, with the remaining limitations documented in `CLAIM_EVIDENCE_LEDGER.md` and `WRITING_AGENT_HANDOFF.md`. The manuscript was not rewritten.
