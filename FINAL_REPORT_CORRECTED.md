# DART-EV final correction report

**Scientific verdict: `SUPPORTED_METHOD_AND_SIMULATION_APPLICATION`.** DART-EV retains exact battery thresholds and route witnesses for the declared finite graph. On a fresh Casablanca SUMO panel, the corrected traffic and energy inputs substantially reduced both primary errors. The real-topology localized update benchmark passed its after-forecast target and **missed the 1.5× end-to-end target**. The observed-data evidence supports aggregate plausibility checks. It establishes neither calibration of Casablanca link traffic nor field validation of the EV forecasts.

[Generated results, figures and tables](results/corrected/RESULTS.md) · [DTA manuscript PDF](paper/CORRECTED_MANUSCRIPT.pdf) · [Editable LaTeX](paper/CORRECTED_MANUSCRIPT.tex) · [Reproduction](docs/corrected_reproducibility.md) · [Claim-to-evidence matrix](docs/claim_evidence_matrix.md)

## Completed gates

| Gate | Status | Actual evidence |
| --- | --- | --- |
| C0 Preservation | Verified | Original Git release, paper and data are recoverable. The prior compact release verified 40 artifacts and reproduced 14 numerical files and 12 figure files from a fresh clone. New raw evidence and measured source inputs were moved out of the active workspace after per-file verification. |
| C1 Realism audit | Verified within observed-data coverage | The workbooks and external EV data were read and checked. The study uses 6,268 passenger roads, 16,203 legal turns, eight origins and three compatible street-access proxies in the geographic footprint. Measured data did not identify an observed, dated link-level calibration target. |
| C2 Discretization | Verified within measured resource caps | Matched 10/5/2/1 s and continuous-clock fixed-path replays. The 1 s replay met the development padding rule. Shared 2 s graph construction fit the 300 s query horizon. Larger fine-grid requests hit the explicit state limit. |
| C3 Physical model | Verified against independent simulator runs | Complete external and junction movements feed a causal, signed wheel-work model with continuous boundary speeds. The signed-motion and clock ablations use matched routes. External measured Leaf trips provide a separate plausibility comparison. |
| C4 Exactness | Verified | 17 automated tests, 95,200 inverse comparisons, 13,824 exhaustive graph instances, 1,100 random instances, 2,200 mixed batches and 66 independent expansion checks. No unexplained discrepancy. |
| C5 Frozen validation | Verified | All 144 fixed routes evaluable on 12 independent paired demand draws. Both experienced classes were present, and all eight frozen physical criteria passed. Two false-feasible decisions remain. All 176 slots and eight no-witness cases are accounted for. |
| C6 Computational | Executed and verified, with a failed endpoint | All 220 benchmark processes completed. Every matched correctness comparison agreed. Geographic localized repair was 1.76× after forecast generation and 1.13× end to end. Broad edits favored rebuild. |
| C7 Publication | Verified | 11 visually reviewed 300 dpi PNGs with vector versions, 10 generated Markdown tables, 15 tidy CSVs, figure metadata, a five-page manuscript and a reproducible numeric input file. |
| C8 Reproduction | Verified | An independent raw parser checked all 168 completed confirmatory probes. Fresh Windows checkout verified 68 package checksums, 30 byte-identical numerical or text outputs, 22 regenerated figures, 25 independently reconciled manuscript values and a clean five-page compilation. |
| C9 Final decision | Complete | The scientific verdict includes the supported methodological claim, two physical misclassifications, limits of the observed evidence and the failed full-pipeline performance target. |

## Baseline and corrections

The baseline was checkpointed at `4f7779b3505c8fd471e4f6d546d878de08b48e40` under `archive/pre-realism-correction`. Its 88 benchmark jobs, 594 matched comparisons and localized ratio of 3.59× [2.40, 4.81] were recalculated. The largest synthetic initial working set was 809.1 MiB for FULL-S and 217.4 MiB for DART-EV. On the older physical cohort, 18 of 32 planned slots were valid, 14 had no route and eight valid routes were false infeasible. The historical median absolute arrival and margin errors were 488 s and 1,594.55 Wh, with 556.2 s median grid padding. In the named diagnostic, 274.64 s modeled motion plus 485.36 s padding produced a 760 s discrete forecast for a 295 s trip. These historical cohort quantities have a different denominator from the matched results below. [Recomputed baseline](results/corrected/baseline_receipt.json)

The new construction uses a station-bounding rectangle with a 600 m buffer and a full-network SUMO background. At the study boundary, the audit counted 249 excluded outgoing and 251 inbound movements, plus one connector that leaves the box. Completed-vehicle traversal records separate the external road from its internal SUMO connector, and the arrival clock accounts for that connector once. The motion model estimates shared boundary speeds, allocates dwell and auxiliaries to physical time and retains ordered positive and negative battery samples. Virtual grid padding adds no idle energy. The original 3 m/s reset remains a documented comparator. Search shares an exact query-reachable time-state universe across each repair pair, with conservative reverse free-flow pruning and legal turn preservation. A new query deadline needs its own state construction.

The fixed 12-route development panel gave 534.6 s p90 accumulated padding at 10 s, 218.0 s at 5 s, 83.3 s at 2 s and 43.9 s at 1 s. The 1 s result passed the 65 s tuning rule and closely matched the continuous-clock arrival error of 23.5 s on that panel. One-origin 600 s experiments at 1 and 2 s exceeded 400,000 states. With eight origins and 300 s remaining, the 2 s preflight used 347,678–348,590 states and 822,845–826,078 arcs, with about 986 MiB cumulative process peak. On the same 600 s development query, the 10 s index yielded one site and the 5 s index yielded two. A continuous-clock fixed-route replay measures discretization effects on that route. It supplies no continuous-time optimum. The median and maximum fixed-path energy quantization bounds were 6.25 and 20 Wh. [Grid sensitivity](results/corrected/tables/T03_discretization.md) · [Expansion preflight](results/corrected/access_preflight.json) · [Proof and scope](docs/theory.md)

## Confirmatory findings

Eight fitting draws supplied 309,972 completed passenger movements and 16 EV replays. Four separate tuning draws supplied 12 EV replays and selected historical traffic plus continuous-boundary motion with a fixed 1 s route forecast grid. The six normal and six rush validation draws each had recurring and scheduled-restriction arms and six fixed-route replays per arm. Forecasts and witnesses were sealed before the corresponding held-out EV results were opened. The 26.8 kWh example used a 5% reserve, six starting SOC values from 6% to 16%, deadlines of 600, 1,200 or 1,800 s, and issue times of 900 and 1,500 s. A separate 300 s remaining budget was held constant across accessibility comparisons. The 24 control arms matched the pre-decision background states of their probes. Traffic can evolve differently after injection.

| Primary endpoint | Old predictor, matched routes | Corrected predictor | Paired relative reduction, 95% draw-cluster interval |
| --- | --- | --- | --- |
| Request-to-arrival median absolute error | 248.5 s | 30.0 s | 87.9%, 85.3–94.3% |
| Minimum reserve-margin median absolute error | 815.0 Wh | 51.6 Wh | 93.7%, 89.7–96.2% |

Across the 144 fixed routes, corrected joint feasibility gave 80 true positives, 2 false positives, 62 true negatives and 0 false negatives. Balanced accuracy was 98.4%, versus 75.0% for the old predictor. False feasibility was 2/82 among predicted feasible, with a 0–7.5% draw-bootstrap interval. False infeasibility was 0/62 among predicted infeasible. A zero observed count provides limited information about rare errors. The two false-feasible rows were the recurring and restriction versions of the same route in one normal draw at 8.5% SOC. Both arrived before the deadline. The 89.3 Wh forecast margin missed experienced margins of −132.47 and −133.30 Wh. Gross consumption was underestimated by at least 373 Wh and regeneration was also underestimated. The two signed-component errors partly canceled in the net energy. Four fixed-route trips exceeded their own deadline.

Historical traffic reduced arrival median error from 64 s under free flow to 30 s. Recent traffic reached 29 s on the holdout. The historical-motion model remained active as frozen. Its reserve-margin median error was 51.6 Wh versus 98.2 Wh for historical distance and 582 Wh for the recent 3 m/s reset ablation. The historical-distance margin RMSE was lower than historical motion's, 150 versus 157 Wh, so the motion gain was strongest for typical errors. The recent-motion alternative gave 54.6 Wh median reserve error and the same joint classification counts. These comparisons quantify the contribution and the residual sensitivity to model choice. [Traffic comparisons](results/corrected/tables/T04_traffic_forecast.md) · [Energy comparisons](results/corrected/tables/T05_energy_forecast.md) · [Feasibility and uncertainty](results/corrected/tables/T06_feasibility.md)

The 168 completed runs comprised 144 fixed tests, eight 2 s index witnesses and 16 selected menu witnesses. Eight menu slots yielded no forecast witness and stayed in the denominator. The raw parser independently checked prefix matching, route and endpoint, physical clocks, no probe teleports, signed energy ticks and the tripinfo terminal record. There was zero insertion delay or depletion on the valid probes and no sampled battery clipping. Experienced stopped time ranged from 1 to 262 seconds, with a 47 s median, and median internal-connector time was 48 seconds. Background teleports occurred in the controls and are reported separately. The trace-conditioned reserve threshold agreed with direct physical classification on all 144 fixed trips, with 82 above reserve and 62 below. This is an accounting check conditional on the experienced trajectory.

Nine fixed restriction probes traversed a restricted lane during its active window. Their paired duration changes ranged from +21 to +91 s, with a +30 s median. The other 63 pairs ranged from −90 to +90 s, with a zero median. The exposure comparison is descriptive, because active-lane exposure is determined from the realized trajectory and can co-vary with network interactions. Both incidents were public, scheduled lane-speed changes. Results do not identify effects of unannounced incidents. Equal-horizon forecasts had a finite first site for all 128 origin–draw–issue entries, and a finite second site for 31. Selected order or membership changed in 5/64 recurring–restriction pairs. The fixed physical menu supplied 48 matched one-site checks with zero contradictions of modeled absence. Finite-sample menu checks and eight feasible selected index replays do not establish an on-road or network-wide physical optimum. [Accessibility table](results/corrected/tables/T07_accessibility.md) · [Trace and control sources](results/corrected/source/) · [Independent audit](results/corrected/independent_audit.json)

## Observed-data and computational limits

The Casablanca workbook supplied 110 georeferenced endpoints, 417 screened directed OD pairs and 30,001 hourly estimates retained after units and plausibility screening. Both endpoints were in the footprint for 12 eligible pairs. The workbook lacked dated path traces and matching traffic counts, so its measured OD summaries cannot calibrate individual links or clock-match the synthetic demand. Public VED data supplied 59 held-out complete trips from two 2013 Nissan Leafs. Integrating synchronized battery current and voltage gave median 208 net Wh/km, compared with 169 net Wh/km on the 144 SUMO fixed probes. The comparison uses different vehicles and environments. It checks scale and sign. Local grade, weather, accessory variation and service availability were unobserved. DEVRT's paper landing page returned no downloadable data and the author site requires contact. VED provides the external measurement check without assuming DEVRT access. [Source coverage and licenses](docs/data_provenance.md)

| Benchmark endpoint | FULL-K / DART-EV, paired median [95% cluster interval] | Finding |
| --- | --- | --- |
| Synthetic localized update | 4.06× [2.41, 6.29] | 25 paired timings, four seed clusters. |
| Geographic localized update after forecast | 1.76× [1.47, 1.89] | Includes diff, mutation and solver. All 15 pairs favored repair. |
| Geographic localized full pipeline | 1.13× [1.12, 1.16] | Includes updated forecast, query and serialization. Missed the frozen 1.5× target. |
| Geographic broad full pipeline | 0.941× [0.931, 0.943] | Rebuild was faster in 14 of 15 pairs. |

The machine ran Windows 11, Python 3.12.10 and the pinned SUMO 1.28.0 binary. Five new processes per method and workload used common inputs, validated graph patches and matching query boundaries. All 765 inter-solver phase threshold comparisons, 30 realistic compressed witness signatures and six independent realistic on-demand threshold comparisons agreed. The geographic intervals cover only three workload clusters. End-to-end performance is an empirical result for those workloads and this machine. The formal guarantee applies to the fixed deadline and finite graph. Charging-service data, continuous-time optimality and physical route disjointness are outside the validated claim. [Benchmark evidence](results/corrected/tables/T08_performance.md) · [Geographic pipeline](results/corrected/tables/T09_realistic_pipeline.md)

## Reproduction and release history

The clean checkout used the following commands with the dependency environment freshly prepared for this correction. Actual simulator commands, events, demand seeds and runtime input hashes are retained in the local raw archive. The independent simulator audit ran against the original raw files before relocation. The clean checkout repeated the compact audit and paper build without invoking SUMO again. [Execution receipt](docs/corrected_clean_checkout_receipt.json)

```sh
python -m pip install --no-index --no-build-isolation --constraint requirements.lock.txt -e ".[dev,publication,data]"
python -m pip check
python -m pytest -p no:cacheprovider
python -m dart_ev.realism_cli reproduce
python scripts/verify_correction.py
dart-ev demo
dart-ev reproduce
cd paper
tectonic --only-cached --keep-logs CORRECTED_MANUSCRIPT.tex
```

The raw simulator and benchmark archive contains 2,857 files and 626,445,021 bytes. The observed-source archive contains 16 files and 973,474,684 bytes. Both reside under `%LOCALAPPDATA%/DART-EV-archives/realism-correction-31218479fe16/` on the study machine. All 2,873 files were rehashed against their manifests after relocation. The prior raw archive and original report remain separately recoverable. Git contains the compact, redistributable result package. [Archive paths and digests](results/corrected/raw_archive_receipt.json) · [Release manifest](results/corrected/manifest.json)

| Checkpoint | Git revision |
| --- | --- |
| Original release and archival tag | `4f7779b3505c8fd471e4f6d546d878de08b48e40` |
| Model corrections, deterministic case construction and pre-outcome lock | `952f2d98bdf5e55690026bfcd9d7c7f5f0704254` |
| Matched evidence and conference assets | `f9f6200f64784883527c8fce3b912278c162060e` |
| Final sealed scientific evidence and independently reproduced manuscript | `52b704a45daa37ec7f37af2d97ad6169cc4c663e` |

The five-page manuscript is ready for research review under provisional formatting. As of 2 December 2026, the official DTA pages list 31 January 2027 for short papers and have yet to publish the required length, template or submission portal. Author identities and affiliation information require researcher input. [DTA submission instructions](https://dta2027.org/submissions/) · [DTA key dates](https://dta2027.org/key-dates/)
