# Claim and evidence

| Claim | Evidence | Scope |
| --- | --- | --- |
| Signed inverses, distinct-site thresholds and incremental witnesses are exact | [Proof](theory.md) and [reference counts](../results/tables/main/T01_study_and_exactness.md) | Strictly advancing time, integer samples, deterministic finite graph and fixed deadline. Equal thresholds can give different valid station choices. |
| Causal discovery preserves the current reachable graph through restrictions and reopenings | [Protocol](release_protocol.md), online migration tests and full-graph benchmark checks | Existing IDs remain stable. New states are discovered from the current forecast. Accumulated state size is capped. |
| Corrected forecasts reduce matched physical errors | [Fixed-route records](../results/source/prior/route_cases.csv) and [prediction table](../results/tables/main/T02_prediction_and_feasibility.md) | The original 144 isolated probes concern simulation. Both false-feasible rows come from one paired draw. |
| Fresh indexed witnesses have measured errors at their actual grid | [Outcome source](../results/source/physical_cases.csv), [independent readback](../results/verification/physical_readback.json) | Eight draws and preassigned battery stress values. Alternative-route and menu coverage have their own denominators. |
| Faster matched cold construction, but a missed pooled online speed goal | [Performance](../results/tables/main/T03_computational_performance.md) and [component timings](../results/tables/supplementary/ST03_benchmark_details.md) | One matched construction request and five online workload clusters. Many local revisions are empty or differ in scope. |
| A bounded ten-minute index is feasible at a 5 s grid | [Scalability and access](../results/tables/main/T04_scalability_and_access.md) | Resource limits at longer horizons are distinct from modeled inaccessible sites. Conditional path replay quantifies discretization and physical error. |
| Observed data establish plausibility at aggregate scale | [Provenance](data_provenance.md) | Waze lacks dated trajectories matched to local link traffic. The VED trips use a distinct vehicle and region. |
