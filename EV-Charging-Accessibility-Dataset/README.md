# Dynamic Energy-Feasible Electric Vehicle Charging Accessibility: Road Networks, Traffic Scenarios, and Benchmark Data

This dataset contains the road networks, traffic scenarios, vehicle-energy parameters, charging-accessibility scenarios, and deposited measurements used to evaluate energy-feasible charging accessibility on time-dependent road networks. The primary setting is Casablanca, Morocco. An external benchmark uses a bounded extract of the Ingolstadt road network. Simulated traffic, forecast travel times, and battery trajectories are model outputs.

The deposited measurements include matched timing panels, an extended origin panel, time-resolution grids, query-volume comparisons, and prescribed-route simulation checks.

## Folders

| Folder | Contents |
| --- | --- |
| `01_road_networks/` | Casablanca-SUMO network, derived experimental footprint, and Ingolstadt network |
| `02_charging_sites/` | Curated charging-site listings and access proxies |
| `03_traffic_simulation/` | Normal and rush-hour demand, fitted forecasts, observations, and simulator validation outputs |
| `04_vehicle_energy_models/` | Vehicle, reserve, and energy-discretization parameters |
| `05_dynamic_network_scenarios/` | Frozen traces, origins, disruption sequences, and placement seeds |
| `06_experimental_configurations/` | Protocols, locks, frozen validation origins, and the extended-panel and matched-timing protocols |
| `07_external_benchmarks/` | External-network provenance and the synthetic external topology |
| `08_experimental_results/` | Latest corrected results, including the extended validation panel and the matched timing panels |
| `09_historical_evidence/` | Earlier panels and superseded accessibility deposits |

`PROVENANCE.md` records the origin of each component. `MANIFEST.csv` lists file sizes and SHA-256 checksums.

## Coverage

Casablanca-SUMO v2.2 covers about 10.6 km by 9.9 km. The experiments use a derived passenger footprint of 6,268 roads and 16,203 turns, with coordinates in UTM zone 29N, metres, WGS84. The Ingolstadt benchmark uses InTAS. Charging sites on that network are synthetic placements.

The primary charging inventory uses three curated access proxies. Larger inventories add hypothetical geometry-only placements. The matched timing panels use three sites and 25 sites. Time-resolution grids use steps of 1, 2 and 5 s.

## Sources and licenses

- Casablanca-SUMO v2.2: Attioui (2026), DOI 10.5281/zenodo.21794792, CC BY 4.0. The road network is derived from OpenStreetMap, © OpenStreetMap contributors, ODbL.
- InTAS: https://github.com/silaslobo/InTAS, GPL-3.0.
- Charging-site listings: public directory sources. Redistribution terms were not independently verified. Source URLs are in `02_charging_sites/sites_primary_snapped.csv`.
