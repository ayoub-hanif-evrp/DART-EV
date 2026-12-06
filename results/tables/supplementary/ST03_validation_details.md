# Supplementary Table 3a. Additional error measures for the 56 simulated trips

| Cohort | Trips | 90th percentile arrival-time error (s) | Mean signed charge-margin error (Wh) | 90th percentile charge-margin error (Wh) | Median gross-energy error (Wh) | Median regeneration error (Wh) |
| --- | --- | --- | --- | --- | --- | --- |
| First alternative, charge near its threshold | 16 | 44.0 | 27.6 | 86.0 | 66.2 | 42.2 |
| Second alternative, same charge as first | 16 | 133.5 | 46.1 | 125.6 | 152.0 | 86.4 |
| First alternative, ordinary charge | 4 | 37.0 | 15.0 | 45.5 | 66.2 | 35.6 |
| Second alternative, ordinary charge | 4 | 63.4 | 101.6 | 129.1 | 182.0 | 81.4 |
| First alternative, near-reserve stress | 4 | 18.0 | 8.5 | 24.0 | 22.9 | 11.6 |
| Second alternative, near-reserve stress | 4 | 88.7 | 22.8 | 119.9 | 201.5 | 105.3 |
| First alternative, deadline stress | 8 | 45.3 | 43.4 | 110.7 | 115.3 | 58.5 |

Signed error is simulated minus predicted.

# Supplementary Table 3b. Earlier route panels

| Panel | Trips | Median arrival-time error (s) | Median charge-margin error (Wh) | Correctly feasible | Correctly infeasible | Incorrectly feasible | Incorrectly infeasible |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Earlier forecast, 144 matched routes | 144 | 248.5 | 815.0 | 40 | 64 | 0 | 40 |
| Corrected forecast, same 144 routes | 144 | 30.0 | 51.6 | 80 | 62 | 2 | 0 |
| Corrected forecast, later holdout | 16 | 26.0 | 51.0 | 8 | 8 | 0 | 0 |

The corrected forecast is the one used throughout. An earlier 36-trip panel recorded 4 incorrectly feasible second-alternative decisions (results/verification/step8_physical_receipt.json).
