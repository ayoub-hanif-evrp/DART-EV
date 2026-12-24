# Scale v2 audit report

Date: 2026-12-24. Branch `research/dart-ev-flagship`. HEAD `996ed1d9c5260f0dfdb06d11bb45b73f21bea732`. The core DART-EV recurrence was not changed.

This study was opened because scale v1 left necessary gaps: the 25+ site local-high prefix changed no k=2 answers, cache target 0.25 achieved 0.15, cache capacity was not varied, memory was not split into index and cache terms, per-revision certificates were limited, and 15/30-minute horizon cells at the primary batch size were unscheduled.

Scale v1 files were left intact. Production run `run_scale_v2`: 237 scheduled jobs, 231 ok, 6 resource-limit, 0 mismatches.

The working tree remains uncommitted. A clean historical 432-job timing replication was not run in this pass.
