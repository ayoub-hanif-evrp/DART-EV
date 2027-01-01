# Dataset used for the later measurements

This folder is the dataset used for the later manuscript results. It keeps the published Version 1 inputs and earlier results, and adds the later frozen protocols and measurements.

The published archive remains in `EV-Charging-Accessibility-Dataset-V1/`. This folder is a local working dataset. It is not a new Zenodo deposit and does not change the published DOI.

## What was added after Version 1

| Path | Contents |
| --- | --- |
| `06_experimental_configurations/reviewer_followup/` | Frozen follow-up protocol, origins, and sealed simulation cases |
| `06_experimental_configurations/review2/` | Frozen review-2 protocol |
| `08_experimental_results/reviewer_followup/` | Later grid, query-volume, simulation, and revision measurements |
| `08_experimental_results/review2/` | Later timing panels, common-charge checks, forecast audits, and rank-loss records |

The Version 1 folders `01`–`05`, `07`, `09`, and the earlier `08_experimental_results/` deposits are unchanged copies of the published archive.

## Folders

| Folder | Contents |
| --- | --- |
| `01_road_networks/` | Casablanca-SUMO network, derived experimental footprint, and Ingolstadt network |
| `02_charging_sites/` | Curated charging-site listings and access proxies |
| `03_traffic_simulation/` | Normal and rush-hour demand, fitted forecasts, observations, and simulator validation outputs |
| `04_vehicle_energy_models/` | Vehicle, reserve, and energy-discretization parameters |
| `05_dynamic_network_scenarios/` | Frozen traces, origins, disruption sequences, and placement seeds |
| `06_experimental_configurations/` | Version 1 protocols plus the later follow-up and review-2 protocols |
| `07_external_benchmarks/` | External-network provenance and the synthetic external topology |
| `08_experimental_results/` | Version 1 results plus the later follow-up and review-2 measurements |
| `09_historical_evidence/` | Earlier panels and superseded accessibility deposits |

`PROVENANCE.md` records the origin of the Version 1 components. `MANIFEST.csv` lists file sizes and SHA-256 checksums for this folder.

Simulated traffic, forecast travel times, and battery trajectories are model outputs. Sites beyond the three curated Casablanca access proxies are hypothetical.
