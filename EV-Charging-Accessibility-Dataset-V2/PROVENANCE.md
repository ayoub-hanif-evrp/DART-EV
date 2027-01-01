# Provenance

Scientific measurements were copied from the deposited experimental records. They were not recomputed.

| Component | Origin |
| --- | --- |
| Casablanca network and demand | Casablanca-SUMO v2.2, https://doi.org/10.5281/zenodo.21794792 |
| Experimental footprint | Derived from that SUMO network |
| Charging sites | Public directory listings retrieved 2026-11-25, snapped to SUMO edges |
| Forecasts | Fitted from simulated draws with seeds 691001, 691003, 691005, and 691007 |
| Recent observations | Simulated controls `tune-01-R` to `tune-04-R` |
| Vehicle parameters | Frozen values in `04_vehicle_energy_models/experiment.yaml` |
| Dynamic scenarios | Frozen traces, origins, placement seeds, and disruption sequences |
| Accessibility results | Corrected complete-site analyses in `08_experimental_results/` |
| SUMO boundary validation | Seeds 691101 and 691105; 32 simulated trips |
| Extended validation panel | Additional frozen origins, 1/2/5 s grids, query-volume comparisons, revision workloads, and prescribed-route checks in `08_experimental_results/extended_validation/` |
| Matched timing panels | Three-site and 25-site lifecycle timings, common-charge pair checks, forecast-bin audits, and rank-loss records in `08_experimental_results/matched_timing/` |
| Ingolstadt benchmark | InTAS, https://github.com/silaslobo/InTAS, commit `0f7951ba01dda8483f0a852f2c3e4ff0d8a1c0ee` |

Road geometry comes from OpenStreetMap: https://www.openstreetmap.org/copyright

Simulated demand, forecasts, and battery trajectories are model outputs. Charging listings are directory records. Ingolstadt charging sites are synthetic placements. Sites beyond the three curated Casablanca access proxies are hypothetical.

Superseded accessibility deposits are stored only in `09_historical_evidence/`. Earlier query-only timing jobs, whose clocks excluded initialization, are stored only in `08_experimental_results/extended_validation/superseded_query_only_timing/`.
