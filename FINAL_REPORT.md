# DART-EV completion report

**Verdict: SUPPORTED_METHOD for the deterministic discretized routing model.** The exact index and its repair agree with independent references and improve localized-update latency on the frozen panel. The Casablanca forecast field substantially overestimated traveled time and minimum required starting energy on the evaluated routes. The engineering contribution is the tested integration of signed, capacity-limited thresholds, distinct-site witnesses and batch repair.

## Delivered and verified

The local branch is **dart-ev-incremental-routing**. The release carrying the immutable evidence and manuscript is **1d8f52c8cb04c734339a69e40b67d2e1e4bb60b4**, tree **ad6a4d2b48930ea59bb97336f3a31ce2afe805ff**. The 40-entry evidence checksum manifest binds input protocol, artifacts and manuscript. The [clean-checkout receipt](docs/clean_checkout_receipt.json) records the independently installed and verified revision.

| Milestone | Revision |
|---|---|
| Stage 8 pre-change archival commit | 25cd85d73e8f843fd2887e3c2bb9d5188ce9ca04 |
| Exact core, experiment protocol seal and replay engine | 14272ea |
| Cross-platform input protection and retained replay tests | 1b04020 |
| Verified archival retirement and data provenance | 4e0e41b |
| Audited numerical evidence, plots, and paper | 1d8f52c8cb04c734339a69e40b67d2e1e4bb60b4 |

The active implementation is in src/dart_ev/incremental. It includes sparse full and top-k label models, transactional mixed graph edits, reverse-time repair, lazy witnesses, a versioned CLI and serializable index. The model, inverse, compression and repair proofs are in [theory.md](docs/theory.md). The independent forward oracle imports no battery inverse. A separate direct-inverse all-site reference evaluates the same formal problem. The test campaign verified 95,200 inverse comparisons, 13,824 exhaustive graphs, 1,100 random seeded graphs, 2,200 random update batches and 112,735 retained witnesses, with zero unexplained mismatches. All 12 retained tests passed in a fresh pinned environment.

The implemented changes include compiled inverse maps with an explicit cutoff, exact distinct-site deduplication before pruning, deterministic arc/site ties, repair that propagates site changes at equal thresholds, and validated graph serialization. The simulator migration preserves state/prefix binding and final-trip battery reconciliation. A cached-only manuscript build encountered missing fonts, and the first bibliography build exposed a LaTeX escaping error. The corrected manuscript compiled successfully with Tectonic 0.16.9 to five pages.

## Computational evidence

All 88 planned processes completed the nine-phase benchmark, producing 792 timed method/patch records. Across methods, 594 matched phase checks agreed on thresholds. Compressed rebuild and repair also agreed on retained site and witness signatures. The process peak methodology includes graph storage, labels, candidate work, patching and runtime overhead.

| Endpoint | Result |
|---|---|
| Localized end-to-end ratio, FULL-K / DART-EV | 3.59×, seven seed clusters, 95% cluster percentile interval 2.40–4.81× |
| Localized latency medians | 12.24 ms DART-EV and 49.94 ms FULL-K across 22 paired jobs |
| 100% arc perturbation comparison | Ratio 0.96×. FULL-K faster in 20 of 22 pairs |
| Random 5% perturbation comparison | Ratio 1.05×. Interval 0.96–1.64×, with eight slower repair pairs |
| Largest synthetic configuration by arc count | 58,644 states, 256,256 arcs, 100 sites |
| Largest initial working set, median of two fresh processes | 217.4 MiB DART-EV and 809.1 MiB FULL-S |

The cluster interval measures variation across seven instances and sequences, with related grid variants collapsed by seed. Timings describe the particular Python implementation, platform and workload. Full-site models provide more outputs than the compressed model. The primary FULL-K comparison matches the common output and includes patch construction and graph mutation. The release supports a localized advantage and documents the crossover. [Raw timings](results/final/benchmark_timings.json) · [Latency table](results/final/tables/T02_latency.md) · [Scaling table](results/final/tables/T03_scalability.md)

## Casablanca evidence

Four fitting controls and eight matched no-probe validation controls established causally available cost fields under normal and rush archetypes. The application used 1,296 audited passenger roads, 1,397 legal turns and three compatible street-access proxies. Six origins and two issues were evaluated under recurring and restriction/recovery arms with one absolute deadline. The forecasts and witness selections were sealed before probe execution. Both forecast-eligible and forecast-ineligible target SOCs were simulated directly when a witness existed.

Real SUMO 1.28.0 produced 18 valid probes from 32 prespecified slots. Fourteen lacked the requested forecast witness and have unknown counterfactual outcomes. The 18 runs independently matched the no-probe prefix snapshots and events, had exact route and endpoint identity, and reconciled signed battery and tripinfo records. All 18 arrived by the deadline above reserve. Of ten classified feasible, zero failed experienced feasibility. All eight classified infeasible were experienced feasible. The routed-subset error is 8/18, with two errors in each of the four independent draws and a draw-level error rate of 33% to 50%. Every observed experience was feasible, which limits verification on the physical feasibility boundary.

The median absolute arrival error was 488 s and the median absolute reserve-margin error was 1,595 Wh. Median grid padding was 556 s on the modeled paths. Rounding is a substantial clock component. Its downstream effect cannot be isolated by subtraction alone because it changes subsequent time-bin choices. The level-road, prescribed-speed energy model cannot resolve within-link dynamics or grade. At 1,500 s all 48 origin-draw-arm queries had two forecast sites. At 2,340 s only 24 of 48 had even one site and none had two, under a shorter remaining horizon. That difference cannot isolate the disruption effect. Probe insertion may change post-decision traffic evolution. [Physical table](results/final/tables/T05_sumo_validation.md) · [Access table](results/final/tables/T06_access.md) · [Raw audit](results/final/verification/application_raw_audit.json)

## Protection, cleanup and evidence

The pre-change tag **archive/pre-incremental-routing** resolves to the original Stage 8 commit and tree. Twelve lossless legacy ZIPs total 19,192,494,048 bytes. They were independently reopened and their extracted streams matched against original source SHA-256 and byte counts. The cleanup retired 1,014 tracked paths and 38,467 legacy local paths containing 43,660,057,451 bytes. Archive-excluded nested checkouts and caches were later moved locally and remain recoverable. The model's necessary original ZIP, network, two demand files, car specification, charging inventory and attribution remain available. The original manuscript and historical evidence remain in the archive.

The serialized retirement ledger contains every archived path and preserved counterpart. The new raw simulator and benchmark records are in a separate verified local archive of 513 files, 129,623,558 compressed bytes. The new raw archive digest is 5a3cf57117a65368fc841cf98b7a1dca437c0f5c229fe15eb314a020d73438ae. Its execution evidence includes commands, matched event prefixes, signed traces and hashes. [Recovery guide](docs/legacy_archive.md) · [Path ledger](docs/legacy_manifest.json.gz) · [Raw archive receipt](results/final/verification/raw_archive_receipt.json)

## Reproduction and claim boundaries

The clean Windows checkout passed offline editable installation, pip check, code tests, no-network demo and serialized build/update/query commands. It verified 40 evidence files, regenerated 14 byte-identical numerical outputs and rendered all six figures in PNG and PDF. It also extracted and hash-verified the runtime data from the original ZIP. The physical raw archive was audited separately from the compact reproduction. Linux and Windows CI jobs are defined. The local evidence here comes from the Windows execution.

```sh
python -m pip install -c requirements.lock.txt -e ".[dev,publication]"
python -m pytest
dart-ev demo
dart-ev reproduce
python scripts/audit_results.py
```

The verified [paper PDF](paper/MANUSCRIPT.pdf) and [editable LaTeX source](paper/MANUSCRIPT.tex) use a provisional layout. The official short-paper deadline is 31 January 2027 and a template was unavailable at the check. The source review identifies antecedents for the component ideas and precisely limits the contribution. The full article methods for two comparison sources were unavailable, so priority beyond the qualified engineering claim remains unresolved. Operational safety, general dynamic traffic equilibrium, and continuous-time exactness are outside the evidence. No remote push or conference submission was made. [Claim matrix](docs/claim_evidence_matrix.md) · [DTA 2027 submissions](https://dta2027.org/submissions/)
