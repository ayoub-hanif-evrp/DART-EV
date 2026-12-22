| ID | Kind | Placement | Caption | Source | Limits |
| --- | --- | --- | --- | --- | --- |
| F01 | Figure | Worked tiny-DAG repair | Illustrative labels before and after one rewiring; computed from the fixture index. | fixture_repair_example | Not a Casablanca measurement. |
| F02 | Figure | Label compression vs inventory | Placement-median label reduction at k=2, 300 s. Zero at three sites. Hypothetical additions disclosed in source JSON. | results/v2/baseline_corrected/compression_300s.json | Summary-only; not RAM savings. |
| F03 | Figure | Paired fastest-competitor ratios | Left: historical Phase 2 traces on a log ratio scale. Right: prospective validation_v1. Each point is one trace. Diamonds are medians. Values above 1 favor the index. Cyclic local is the historical nonrepeating_local ID. | confirmatory rows.jsonl and run_validation_v1_fair | Historical n=6 IDs per stratum are not six independent traffic draws. Prospective primary n=16. |
| F04 | Figure | Effective arc/terminal edits | Percentage of nominal revisions that changed arcs or terminals. Zero-change traces retained. | evidence_closure characterization | Edits are not answer changes. |
| F05 | Figure | Prefix amortization | Fastest competitor recomputed at each prefix. Band is min–max across traces. No fitted curves. | confirmatory prefixes | Historical prefixes. |
| F06 | Figure | Outage premiums by origin | Finite k=1,f=1 premiums in Wh. Insufficient-site origins marked off-axis. Inventory: 3 curated + 1 hypothetical site. | application/rows.json | Modeled deletions only. |
| T01 | Table | Design and coverage | Historical, prospective, supplementary separation. | audit + validation | — |
| T02 | Table | Lifecycle ratios | Per-trace medians over timing repeats. | confirmatory rows | Repeats are not independent units. |
| T03 | Table | Correctness coverage | Endpoints, digests, independent checks. | audit + tests | Digests do not recover numeric ranks. |
| T04 | Table | Work and memory | Individual RSS rows; components not interchangeable. | memory_panel.json | Small n. |
| T05 | Table | Accessibility summaries | Status counts reconcile to 8 origins. Median uses statistics.median. | application/rows.json | Archived summary used upper-middle 1985 ticks. |
