# Writing-agent handoff

This note is for manuscript revision. It is not a manuscript. Algorithm, proofs, experiments, and verified numbers were left unchanged.

The reviewed file `DART_EV_Manuscript_Revised(1).docx` was not in the checkout. Use the ledger values below rather than `paper/flagship/MANUSCRIPT.tex`, which still describes the earlier Phase 2 campaign.

## Defensible contribution

The mathematical object is exact distinct-site truncation of minimum starting-charge thresholds, together with incremental repair of those truncated rows after a complete graph revision. The inverse map for ordered signed samples, with reserve and clipping, is the algebra that makes a child threshold transferable to its parent.

Three mechanisms must stay separate.

1. Label compression. Retaining k distinct-site labels can reduce stored labels when more than k sites are reachable. On the primary three-site, k=2 study the historical placement-median reduction is 0. The corrected timing gains on that study are therefore not evidence of compression.
2. Incremental repair. Against uncached rebuild, uncached repair has median ratios 2.0118 on low local change and 6.2390 on high local change. The high/low log contrast is positive in all eight blocks. Absolute rebuild time rises with the heavier local schedule; the ratio change is not proof that repair work shrinks.
3. Caching. On the mixed schedule both cached methods see the same 74 hits and 26 misses. Cached demand / cached repair has median 2.0363 after the clock correction. On local schedules there are zero hits, and cached repair is slower than uncached repair.

A fourth comparison is equal-cache backend choice. It is meaningful on the mixed schedule because both methods receive the same repeated absolute fields. It is not a compression comparison and not a repair-versus-rebuild comparison.

## Interpretation that the numbers support

Use corrected clocks for end-to-end timing claims. The original-timer mixed median 2.4624 remains a diagnostic of the earlier clock.

Report absolute seconds with every ratio. Mixed lifecycle medians are 1.475 s for cached repair and 2.728 s for cached demand. Local uncached repair medians are 0.463 s and 0.427 s.

State the comparison direction in every table. A ratio above 1 favors the denominator only when that direction is declared. The deposited mixed ratio is cached demand time divided by cached repair time.

Do not pool the 432 jobs, 100 revisions, or three timing repeats into independent samples. The experimental units are eight matched blocks on four roads.

Show the losses. Cached repair loses to uncached repair on every local block. Mixed B04 is only 1.128. Omitting road 1499532894 reduces the mixed median to 1.7289 on four remaining blocks.

## Research-gap wording that stays inside the evidence

The supportable gap is contractual. Dynamic road-network top-k indexes, as described by the Zhang et al. abstract, maintain k nearest objects by network distance and update that index when objects or roads change. EV starting-charge and consumption-profile methods answer path feasibility and robustness. DART-EV maintains exact minimum starting-charge order statistics for distinct charging sites under signed samples, reserve, clipping, and a deadline.

Do not write that Zhang et al. cannot handle energy constraints. The full text was not read. Do not write that DART-EV is faster than those published systems. No such experiment exists.

## Limitations to state in the paper

- Three curated site proxies, k=2, 300 s horizon, 5 s step, eight blocks, four roads.
- Rank 2 is finite at 2/32 cold block-origin positions and at 600/9600 later origin-phases.
- High-change targets missed on B00, B04, and B05.
- Mixed recurrence is engineered: 74 hits in 100 post-cold revisions.
- Hypothetical sites are labeled hypothetical. Ten-site rank-2 availability is a sensitivity result, not the primary inventory.
- Energy costs and traffic are model outputs. Station availability, queues, and field safety are unobserved.
- Certificates cover 280 selected origin-phases, not exhaustive city enumeration.
- Corrected timing was measured on a dirty tree at base `947af38` and later deposited at `996ed1d`.
- Peak RSS is a full-process measurement on repeat 0 only. It is not a label-memory measurement.

## Figures and tables already deposited

Use `paper/flagship/figure_collection/tables/T00_gallery.md` and `T03_ratios_and_blocks.md`, `T04_independent_checks.md`, `T05_cache_and_work.md`, `T06_rank_coverage.md`, `T07_accessibility.md`, and `T08_robustness.md`. Timing figures in that collection use the corrected run. Historical compression remains F20 and is labeled historical.

## Researcher decisions still required

- Supply the reviewed DOCX if claim quotations must follow that text exactly.
- Decide whether a later clean-commit timing replication is required before submission.
- Decide whether a full per-site timing baseline and a larger inventory-by-rank panel are required. Those experiments were not run in this pass.
- Obtain Zhang et al. full text before any algorithm-level comparison beyond the abstract.
