# Writing-agent handoff for scale v1

This note is not manuscript prose. The core algorithm was left unchanged.

## What was added

A matched full per-site baseline, larger hypothetical inventories, rank/horizon/origin/cache panels, isolated peak-RSS measurements, new differential tests, and a frozen 394-job run.

Use `results/flagship/scale_v1/run_scale_v1/` and `docs/flagship/scale_v1/CLAIM_EVIDENCE_LEDGER.md`. Keep historical three-site timing claims tied to `run_corrected_timing`.

## Defensible findings

1. Compression is real as a label-count effect and becomes a rebuild-time effect only after the inventory grows. At 3 sites the all-site and top-k rebuild medians are 0.926 s and 0.936 s. At 100 sites they are 15.605 s and 7.189 s.
2. Repair is the larger lifecycle effect on the 20-revision local-high prefix. Top-k repair stays between 0.369 s and 1.669 s while top-k rebuild rises from 0.936 s to 7.189 s.
3. Memory does not follow label reduction. At 100 sites the isolated all-site index peaks 41.7 MiB above top-k, while labels fall from 623434 to 154317. The compiled graph is about 303 MiB by itself.
4. On the B00 origins, rank 2 is absent at three sites and present at 4/4 origins once 25 hypothetical-inclusive sites are used.
5. The new cache panel does not reproduce a cached-repair win over uncached repair. On these 20-revision three-site traces, cached repair stays near 0.67 s because cold identity work dominates. Hits do reduce per-request latency.

## Limitations to keep visible

- Sites above 3 are hypothetical.
- At 25, 50 and 100 sites the frozen 20-revision prefix changed arcs on every revision and changed the k=2 answer vector on 0 of 20 revisions. The larger-inventory timings measure maintenance under graph edits, not answer churn.
- Rank cells with 50 or 100 sites have one repeat.
- 1800 s jobs hit the historical expansion cap.
- Target cache hit rate 0.25 achieved 0.15.
- Timing-worker RSS includes an untimed all-site agreement rebuild. Use the isolated memory panel for RAM claims.
- One machine, one road prefix, one placement seed.
- Certificates cover selected origin-phases, not every city state.

## Figures

- `results/flagship/scale_v1/run_scale_v1/figures/core_inventory.png`
- `results/flagship/scale_v1/run_scale_v1/figures/cache_sensitivity.png`

The cache figure axis is the target hit rate. The 0.25 target achieved 0.15.

## Follow-up

The answer-changing mixed prefix, achieved cache-hit rates, cache capacity, split memory and additional horizon cells are in `docs/flagship/scale_v2/WRITING_AGENT_HANDOFF.md`. Do not pool those timings with this run.
