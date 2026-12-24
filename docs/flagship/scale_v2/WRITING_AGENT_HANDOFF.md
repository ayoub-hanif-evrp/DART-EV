# Writing-agent handoff for scale v2

This note is not manuscript prose. The core algorithm was left unchanged. Scale v1 remains the local-high inventory study. Scale v2 is the answer-changing, cache, memory and horizon follow-up.

Use `results/flagship/scale_v2/run_scale_v2/` and `docs/flagship/scale_v2/CLAIM_EVIDENCE_LEDGER.md`.

## Defensible findings

1. The frozen mixed prefix changes answers at large inventories: 10/20 revisions at 25, 50 and 100 sites. Certificates on every revision of that prefix found 0 mismatches across 336 origin-phases.
2. On that mixed prefix, compression becomes a rebuild-time effect only as the inventory grows: all-site rebuild / top-k rebuild is 0.977, 1.038, 1.140 and 1.454 at 3, 25, 50 and 100 sites.
3. Repair is near parity with rebuild on this mixed prefix, about 1.09× to 1.11×. The larger scale-v1 repair ratios belong to the local-high prefix and should not be quoted for mixed/broad revisions.
4. Cache hit-rate targets were achieved exactly. Cached demand / cached repair falls from 2.747 at hit rate 0 to 1.040 at hit rate 1. Cached repair remains slower than uncached repair on these 20-revision traces.
5. Cache capacity changes the comparison. On the mixed prefix, cached repair beats cached demand at 8 entries, loses slightly at 32 and 256, and wins at 128.
6. At 100 sites and 300 s, recursive index-row size is 36.2 MB for top-k and 90.1 MB for all-site. Current working set is 293.9 MiB versus 347.7 MiB. The compiled graph is the large term.
7. At 600 s and four origins, top-k rebuild is faster than all-site rebuild at 50 and 100 sites, ratios 2.075 and 2.662. Those jobs used about 2.4–4.7 GiB peak RSS.

## Limitations to keep visible

- Sites above 3 are hypothetical.
- Mixed-prefix repair advantage is small.
- 900 s and 1800 s cells hit the historical arc cap.
- 600 s jobs exceeded the historical 2400 MiB note.
- One machine, one road prefix, one placement seed.
- Certificates cover the frozen mixed prefix and five cache traces, not every historical revision.
- Scale-v2 code and results are uncommitted.

## Figures

- `results/flagship/scale_v2/run_scale_v2/figures/answer_churn_and_memory.png`
- `results/flagship/scale_v2/run_scale_v2/figures/cache_hit_achieved.png`

## Still outside this pass

- Clean-commit replication of the historical 432-job timing study.
- Raising expansion caps to force 900 s or 1800 s completion.
- Zhang et al. full text and the missing reviewed DOCX.
