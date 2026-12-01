# Corrected DART-EV results

**SUPPORTED_METHOD_AND_SIMULATION_APPLICATION**

The active physical surrogate is historical_motion. 144 of 144 prespecified independent fixed-route probes were evaluable across 12 paired demand draws.
Old and corrected arrival MedAE were 248.5 and 30 s. Corresponding reserve-margin MedAE were 815 and 51.6 Wh.
Joint feasibility yielded 80 true positives, 2 false positives, 62 true negatives and 0 false negatives. The table of gates includes failed thresholds and undefined results.

## Figures

### Figure 1

![Causal movement profiles feed the exact finite graph, whose site thresholds are repaired under a fixed deadline.](figures/F01_algorithm.png)

Causal movement profiles feed the exact finite graph, whose site thresholds are repaired under a fixed deadline.
The forecast layer can change without changing the threshold recurrence or its exactness conditions.

### Figure 2

![All legal passenger roads and internal connectors inside the geographic box are eligible. Triangles identify compatible street-access proxies.](figures/F02_network.png)

All legal passenger roads and internal connectors inside the geographic box are eligible. Triangles identify compatible street-access proxies.
The experiment retains 6,268 in-box passenger roads and 16,203 legal turns. The map shows the entire study footprint.

### Figure 3

![Waze OD estimates and simulated held-out cohorts appear on separate clocks. Only the simulated and forecast paths are directly matched.](figures/F03_traffic_calibration.png)

Waze OD estimates and simulated held-out cohorts appear on separate clocks. Only the simulated and forecast paths are directly matched.
The workbook and synthetic flow records measure different populations on incompatible clocks. The paired simulator plot directly measures forecast error.

### Figure 4

![Padding and threshold differences use matched paths with a continuous-clock forecast replay reference. Expansion caps are marked explicitly.](figures/F04_grid_sensitivity.png)

Padding and threshold differences use matched paths with a continuous-clock forecast replay reference. Expansion caps are marked explicitly.
Development p90 padding fell from 535 to 43.9 s when moving to 1 s. The 600 s request exceeded resource caps at 1 and 2 s.

### Figure 5

![Gross, recovered and net energy and minimum reserve margins use held-out simulator trips. VED supplies a separate measured vehicle cohort.](figures/F05_energy_validation.png)

Gross, recovered and net energy and minimum reserve margins use held-out simulator trips. VED supplies a separate measured vehicle cohort.
The signed motion model is compared with distance and the artificial-boundary-reset ablation. Measured and simulated vehicle populations are labeled separately.

### Figure 6

![The planned representative trip shows per-second motion, signed energy and battery. Forecast battery follows the ordered movement samples.](figures/F06_vehicle_trace.png)

The planned representative trip shows per-second motion, signed energy and battery. Forecast battery follows the ordered movement samples.
All evaluated EV traces contain 8,875 stopped ticks and 9,079 internal ticks. The displayed trip was chosen from the plan before outcome acquisition.

### Figure 7

![Physical failures remain in the counts. Selected-route coverage includes unavailable witnesses. Error rates show the exact numerator and denominator by synthetic condition.](figures/F07_feasibility.png)

Physical failures remain in the counts. Selected-route coverage includes unavailable witnesses. Error rates show the exact numerator and denominator by synthetic condition.
The corrected joint classification has 2/82 false feasible among predicted feasible and 0/62 false infeasible among predicted infeasible.

### Figure 8

![Same 300-second remaining deadline at both issue times. The absence of a finite modeled threshold is marked explicitly.](figures/F08_charging_access.png)

Same 300-second remaining deadline at both issue times. The absence of a finite modeled threshold is marked explicitly.
The planned restriction changed retained site order or membership in 5/64 matched queries.

### Figure 9

![Ratios above one favor repair. Workload clusters, rather than process repeats, define the uncertainty interval.](figures/F09_update_latency.png)

Ratios above one favor repair. Workload clusters, rather than process repeats, define the uncertainty interval.
Label-repair and full-pipeline ratios use the same forecast pair and patch. Broad edits are included with all slowdowns.

### Figure 10

![Build time, memory and break-even with an independent forward threshold query include measured setup costs and graph size.](figures/F10_scalability.png)

Build time, memory and break-even with an independent forward threshold query include measured setup costs and graph size.
Smaller label tables can reduce memory. The single-query comparator can avoid paying for a backward index when few queries arrive.

### Figure 11

![Forecast assembly is shared by repair and rebuild. Component boundaries separate diff, mutation, labels and query serialization.](figures/F11_pipeline_latency.png)

Forecast assembly is shared by repair and rebuild. Component boundaries separate diff, mutation, labels and query serialization.
Across the completed geographic rows, median updated-forecast preparation was 455 ms.

## Tables

- [T01 data and scenarios](tables/T01_data_and_scenarios.md)
- [T02 correctness](tables/T02_correctness.md)
- [T03 discretization](tables/T03_discretization.md)
- [T04 traffic forecast](tables/T04_traffic_forecast.md)
- [T05 energy forecast](tables/T05_energy_forecast.md)
- [T06 feasibility](tables/T06_feasibility.md)
- [T07 accessibility](tables/T07_accessibility.md)
- [T08 performance](tables/T08_performance.md)
- [T09 realistic pipeline](tables/T09_realistic_pipeline.md)
- [T10 comparison and gates](tables/T10_comparison_and_gates.md)

## Interpretation and limitations

The claims concern exact finite routing and independent comparisons with SUMO, with an explicit observed-data plausibility assessment. The georeferenced workbook lacks matched dates and link trajectories. Measured Leaf power is a separate cohort and vehicle. Absent forecast witnesses and resource limits remain visible. Distinct sites do not establish route disjointness or charging availability. The source includes labeled one-percent-grade wheel-work and 400 W auxiliary-load sensitivity calculations. Neither was assumed to be measured.
Joint classification percentile intervals are summarized per draw in the attached source.

[Per-case source](source/route_cases.csv) · [Numerical summaries](summary.json) · [Audit](independent_audit.json) · [Frozen protocol](../../docs/corrected_protocol.md)
