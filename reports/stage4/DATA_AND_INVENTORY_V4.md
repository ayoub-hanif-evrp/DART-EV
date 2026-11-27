# Data and Inventory V4

## Inventory

Unchanged Stage 3 partial Type2 cohort (3 sites). Uncertainties 40–150 m shown as circles on `results/stage4/plots/inventory_map.png`. OCM unavailable. CCS-expanded / Megane profile run only as labeled sensitivity (`sensitivity_cases.csv` axis=`ccs_inventory`). No invented chargers; primary cohort not swapped for a win. Snap uncertainty retained as disclosure; alternate legal snaps not used to retune primary outcomes.

## Workbook

Published 440 trajectories vs reconstructed **441** rows/day (74,081 TTI cells). Row audit (`workbook_row_audit.json`): no forced drop; sparse leading cells are continuation OD rows (commune filled once). Travel-time units labeled minutes — unverified; not used to calibrate SUMO.

## Network / edgeData

Casablanca-SUMO v2.2. Stage 4 drainage sims end=7200 s; first-hour edge traveltime sample identical to Stage 1 (max |Δ|=0) for development scenarios.
