# Claim-to-source map (validation_v1)

| Headline | Source | Computation | Asset | Defensible wording |
|---|---|---|---|---|
| Historical cyclic-local fastest/index median 1.595, wins 5/6 | `results/flagship/confirmatory/rows.jsonl` | median over two repeats, then fastest competitor / index, then median of six traces | F03, T02 | On the archived cyclic-local stratum the index is faster than the fastest competitor on 5 of 6 traces; median ratio 1.595. The historical ID is `nonrepeating_local`, but each trace has 40 scenario keys. |
| Historical mixed median 0.768, wins 0/6 | same | same | F03, T02 | On mixed local/broad traces the fastest competitor is faster; median ratio 0.768, so index time is about 1.30 times that competitor. |
| Repeating local median 0.998, wins 3/6 | same | same | F03 | Repeated inputs are near parity with the fastest competitor. |
| Cyclic-local change counts 44, 0, 0, 33, 0, 33 | characterization JSON | arc or terminal edits, not answer changes | F04 | Three of six cyclic-local traces have zero arc/terminal edits. |
| Compression 0.00 / 14.76 / 37.97 / 63.56 / 78.76% | `compression_300s.json` | placement-median reduction at k=2, 300 s | F02 | Summary-only deposit; zero reduction at three sites; hypothetical additions disclosed. |
| Rush k=1,f=1 median premium 1909.5 ticks = 190.95 Wh | `application/rows.json` | `statistics.median` of 634, 1834, 1985, 2484; divide by 10 once | F06, T05 | Four finite origins; four others have insufficient sites. Archived summary used upper-middle 1985. |
| Outage worst case equals rank k+f | proof notes + enumeration test | deletion subsets | T03 | Holds when costs stay fixed and the deletion set is known before route choice. |
| Prospective primary estimate | `results/flagship/validation_v1/run_validation_v1_fair/summary.json` | same paired ratio on 16 unique-local traces, median of 3 repeats | F03, T02 | Median fastest-competitor/index ratio 1.779; index wins 15/16; range 0.972 to 6.670. One loss is val1-primary-13. This is a new study, not the Phase 2 holdout. |
| Prospective mixed controls | same | four matched mixed traces | F03, T02 | Snapshot is the fastest competitor on all four; median ratio 0.893; index wins 0/4. |
| Prospective repeated-input controls | same | four matched alternating traces | F03, T02 | Median ratio 1.086; wins 3/4. Near parity. |
| Prospective effectiveness | pretiming probe plus timed work counters | unique keys versus arc edits versus answer changes | T01, EFFECTIVENESS.md | All 16 primary traces have 100 unique keys. Arc/terminal changes total 760/1600. The ≥50 target holds on 9/16 traces. |

Manuscript macros still cite the archived upper-middle application median and the historical stratum IDs. Authors should replace those passages; this phase does not rewrite the manuscript.

Obsolete or unsafe: `fig_compression_placeholder`; archived application median 1985 as a median; calling `nonrepeating_local` nonrepeating.
