| ID | Kind | Placement | Caption | Source | Limits |
| --- | --- | --- | --- | --- | --- |
| F01 | Figure | Tiny DAG repair | Computed labels before and after one rewiring. Teal marks one currently feasible witness. Illustrative only. | fixture_repair_example | Not a Casablanca measurement. |
| F02 | Figure | Label compression | Placement-median label reduction at k=2 and 300 s. Zero at three curated sites. Inventories above three add hypothetical sites. | compression_300s.json | Summary-only; not a RAM claim. |
| F03 | Figure | Paired ratios | Left: validation_v1 fastest-competitor/index ratios. Right: validation_v2 matched blocks. Above 1 favors the denominator method named in the legend. Log scale with a 1× line. | run_validation_v1_fair and run_validation_v2 | v1 and v2 are separate studies. |
| F04 | Figure | Matched graph and answer changes | Low/high pairs within each origin-road block. Counts are revisions, not independent traffic draws. | run_validation_v2 | One block missed the high-change target and is retained. |
| F05 | Figure | Prefix ratios | Median method/uncached-topk ratio at measured prefixes. Bands are min–max across traces. No interpolated crossover. | run_validation_v2 prefixes | Spread is across controlled blocks. |
| F06 | Figure | Outage premiums | Finite k=1, f=1 premiums in Wh for eight origins. Status strip separates finite, insufficient, and infeasible cases. | application/rows.json | Rush median among four finite origins is 190.95 Wh. |
| T00 | Table | Asset index | Captions, sources, and limits. | this folder | Dash means unavailable. |
| T01 | Table | Design and coverage | v2 matched design; v1 shown separately. | frozen configs and rows | Probe counts are pre-timing. |
| T02 | Table | Lifecycle contrasts | Median over repeats, then paired ratios. | run_validation_v2 summary | Repeats are not independent units. |
| T03 | Table | Correctness | Derived from audit records, not file existence. | validation_v2 audits | Exhaustive city enumeration was not performed. |
| T04 | Table | Work and memory | Repeat-0 rows. RSS measured after the timed lifecycle. | run_validation_v2 rows | Components need not add as medians. |
| T05 | Table | Accessibility | Statuses reconcile to eight origins. Scale 10 ticks/Wh. | application/rows.json | Modeled deletions only. |
| T06 | Table | Matched blocks | One row per block plus leave-one-block sensitivity. | run_validation_v2 summary | Incomplete blocks would be marked. |
