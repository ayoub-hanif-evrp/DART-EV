# Claim-evidence matrix

## Correction release

| Claim | Evidence | Boundary |
|---|---|---|
| Sparse expansion preserves all deadline-usable modeled routes from the selected starts | [Proof](theory.md), independent enumeration and [correctness table](../results/corrected/tables/T02_correctness.md) | Fixed query universe, conservative geometric pruning and strictly positive modeled times. |
| Time and reserve forecast errors are independently measured on fixed routes | [Case source](../results/corrected/source/route_cases.csv), [timing table](../results/corrected/tables/T04_traffic_forecast.md), [battery table](../results/corrected/tables/T05_energy_forecast.md) | Simulation-trained forecasts checked against fresh SUMO scenarios. |
| Modeled site access is compared at equal remaining time | [Access table](../results/corrected/tables/T07_accessibility.md) and [matching physical menu checks](../results/corrected/source/access_menu.csv) | Forecast exactness and menu-based existence checks. No all-path physical infeasibility inference. |
| Localized label repair and whole-pipeline timing can differ | [Paired ratios](../results/corrected/tables/T08_performance.md) and [component costs](../results/corrected/tables/T09_realistic_pipeline.md) | Each scenario uses the same predetermined matched forecast and patch per method. |
| Observed sources provide separate plausibility checks | [Data provenance](data_provenance.md), [Waze source](../results/corrected/observed_traffic.json), [VED receipt](../results/corrected/external_energy.json) | No matched field trip or independent on-road classification for the Casablanca representative vehicle. |
| Laboratory targets can fail despite lower errors | [Practical gates](../results/corrected/tables/T10_comparison_and_gates.md) | A percentage target is an internal study rule. |

## Baseline release

| Claim | Evidence | Boundary |
|---|---|---|
| Exact signed battery transition inverse | [Proof](theory.md) and [95,200 inverse checks](../results/final/verification/model_exactness.json) | Fixed reserve and capacity. Energy increments are SOC-independent. |
| Exact top-k thresholds and correct retained site witnesses | [Compression theorem](theory.md), [exhaustive and random checks](../results/final/tables/T01_exactness.md) | Non-strict ties can retain different identities across algorithms. No arbitrary site, fastest-route or path-disjoint claim. |
| Exact incremental repair and stable witnesses | [Repair theorem](theory.md), 2,200 random batches and 594 matched patch-level benchmark checks | Fixed state set and deadline. Mixed atomic input batches. |
| Localized repair improves end-to-end latency | [Sealed protocol](protocol.md), [raw timings](../results/final/benchmark_timings.json), [primary table](../results/final/tables/T02_latency.md), [independent audit](../results/final/verification/compact_audit.json) | Seven independent seed clusters, 22 paired repetitions. No claim for arbitrary workloads or hardware. |
| Widespread edits can favor full rebuild | [Affected-state table](../results/final/tables/T04_affected_states.md) and global comparison in [latency table](../results/final/tables/T02_latency.md) | Global rebuild wins 20 of 22 matched pairs. |
| Truncation reduces working set at high site cardinality | [Build and memory evidence](../results/final/tables/T03_scalability.md) | Peak includes the interpreter, graph and work buffers. Full models retain additional site outputs. |
| Distinguishable engineering contribution | [Primary-source comparison](literature_and_novelty.md) and factorial evaluation | Core profile, accessibility, top-k pruning and incremental propagation principles are established. Full text was unavailable for two papers. No first-ever claim. |
| Legal geometry, causality and matched physical traces | [Application plan](../results/final/application_plan.json), [raw audit](../results/final/verification/application_raw_audit.json), [signed source traces](../results/final/verification/application_trace_samples.json.gz) | Three compatible street-access proxies, four synthetic draws and possible post-insertion traffic divergence. |
| Forecast validity is limited | [SUMO outcomes](../results/final/tables/T05_sumo_validation.md) and [per-case source](../results/final/source/application_cases.csv) | 18 observed experiences, 14 no-route slots, eight false infeasible and zero observed false feasible. All experienced samples are feasible; safety and performance near the realized reserve boundary remain unverified. |
| Reproduce the compact evidence without running SUMO | [Reproduction instructions](reproducibility.md) and [release index](../results/final/output_manifest.json) | Actual experiments require the pinned source data and simulator. |
