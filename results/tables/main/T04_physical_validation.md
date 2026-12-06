# Table 4. Simulated feasibility decisions and prediction error (56 SUMO trips)

| Cohort | Trips | Correctly feasible | Correctly infeasible | Incorrectly feasible | Incorrectly infeasible | Median arrival-time error (s) | Median charge-margin error (Wh) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| First alternative, charge near its threshold | 16 | 8 | 8 | 0 | 0 | 23.0 | 45.5 |
| Second alternative, same charge as first | 16 | 0 | 16 | 0 | 0 | 63.0 | 84.3 |
| First alternative, ordinary charge | 4 | 4 | 0 | 0 | 0 | 25.5 | 30.5 |
| Second alternative, ordinary charge | 4 | 4 | 0 | 0 | 0 | 49.0 | 100.6 |
| First alternative, near-reserve stress | 4 | 4 | 0 | 0 | 0 | 16.5 | 15.5 |
| Second alternative, near-reserve stress | 4 | 2 | 0 | 2 | 0 | 61.0 | 96.3 |
| First alternative, deadline stress | 8 | 0 | 4 | 0 | 4 | 35.5 | 56.7 |

A trip is feasible if it reaches the charging approach before its deadline with at least the 1.34 kWh reserve. All 16 second-alternative trips at the first alternative's charge were infeasible and predicted so; these all-negative cases do not show that positive second-site recommendations are reliable. Simulator results only.
