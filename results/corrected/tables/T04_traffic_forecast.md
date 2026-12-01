# Timing error against matched SUMO routes

| Model | Stratum | N | MAE (s) | MedAE (s) | Bias (s) | RMSE (s) | p90 AE (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| free_distance | 1200 | 48 | 78.9 | 71 | -78 | 107 | 180 |
| free_distance | 1800 | 48 | 88.5 | 72 | -87.9 | 124 | 181 |
| free_distance | 600 | 48 | 63.7 | 56.5 | -63.7 | 83.2 | 136 |
| free_distance | normal | 72 | 81 | 65 | -80.4 | 109 | 180 |
| free_distance | rush_hour | 72 | 73.1 | 61 | -72.6 | 103 | 156 |
| free_distance | 1500 | 72 | 88.3 | 89 | -87.4 | 113 | 180 |
| free_distance | 900 | 72 | 65.8 | 53 | -65.7 | 98.4 | 140 |
| free_distance | all | 144 | 77 | 64 | -76.5 | 106 | 178 |
| historical_distance | 1200 | 48 | 37.9 | 32.5 | 12.5 | 52.9 | 90 |
| historical_distance | 1800 | 48 | 27.4 | 18 | 4.98 | 38 | 78 |
| historical_distance | 600 | 48 | 42.5 | 37 | 23.1 | 55.1 | 103 |
| historical_distance | normal | 72 | 40.4 | 35.5 | 15.9 | 52.7 | 82 |
| historical_distance | rush_hour | 72 | 31.5 | 19 | 11.1 | 45.5 | 100 |
| historical_distance | 1500 | 72 | 33.7 | 30 | 10.5 | 45.6 | 80.9 |
| historical_distance | 900 | 72 | 38.2 | 29 | 16.5 | 52.6 | 92.8 |
| historical_distance | all | 144 | 35.9 | 30 | 13.5 | 49.2 | 84.1 |
| historical_motion | 1200 | 48 | 37.9 | 32.5 | 12.5 | 52.9 | 90 |
| historical_motion | 1800 | 48 | 27.4 | 18 | 4.98 | 38 | 78 |
| historical_motion | 600 | 48 | 42.5 | 37 | 23.1 | 55.1 | 103 |
| historical_motion | normal | 72 | 40.4 | 35.5 | 15.9 | 52.7 | 82 |
| historical_motion | rush_hour | 72 | 31.5 | 19 | 11.1 | 45.5 | 100 |
| historical_motion | 1500 | 72 | 33.7 | 30 | 10.5 | 45.6 | 80.9 |
| historical_motion | 900 | 72 | 38.2 | 29 | 16.5 | 52.6 | 92.8 |
| historical_motion | all | 144 | 35.9 | 30 | 13.5 | 49.2 | 84.1 |
| old | 1200 | 48 | 265 | 230 | 265 | 327 | 487 |
| old | 1800 | 48 | 298 | 274 | 298 | 344 | 515 |
| old | 600 | 48 | 290 | 273 | 287 | 335 | 551 |
| old | normal | 72 | 293 | 271 | 293 | 345 | 502 |
| old | rush_hour | 72 | 275 | 240 | 273 | 325 | 496 |
| old | 1500 | 72 | 281 | 245 | 279 | 325 | 492 |
| old | 900 | 72 | 288 | 254 | 288 | 345 | 516 |
| old | all | 144 | 284 | 248 | 283 | 335 | 501 |
| recent_motion | 1200 | 48 | 39 | 33 | 14.1 | 54 | 91 |
| recent_motion | 1800 | 48 | 27.5 | 19 | 6.38 | 37.6 | 66.3 |
| recent_motion | 600 | 48 | 43.6 | 39 | 24 | 55.3 | 104 |
| recent_motion | normal | 72 | 40.5 | 36 | 17.1 | 52.4 | 84 |
| recent_motion | rush_hour | 72 | 32.8 | 19.5 | 12.5 | 46.8 | 99.8 |
| recent_motion | 1500 | 72 | 34.9 | 32 | 12.8 | 46.7 | 86.5 |
| recent_motion | 900 | 72 | 38.5 | 26 | 16.8 | 52.4 | 88.5 |
| recent_motion | all | 144 | 36.7 | 29 | 14.8 | 49.6 | 88.4 |
| recent_reset | 1200 | 48 | 39 | 33 | 14.1 | 54 | 91 |
| recent_reset | 1800 | 48 | 27.5 | 19 | 6.38 | 37.6 | 66.3 |
| recent_reset | 600 | 48 | 43.6 | 39 | 24 | 55.3 | 104 |
| recent_reset | normal | 72 | 40.5 | 36 | 17.1 | 52.4 | 84 |
| recent_reset | rush_hour | 72 | 32.8 | 19.5 | 12.5 | 46.8 | 99.8 |
| recent_reset | 1500 | 72 | 34.9 | 32 | 12.8 | 46.7 | 86.5 |
| recent_reset | 900 | 72 | 38.5 | 26 | 16.8 | 52.4 | 88.5 |
| recent_reset | all | 144 | 36.7 | 29 | 14.8 | 49.6 | 88.4 |

Errors are forecast minus request-to-arrival. Waze aggregates appear on their own clock in F03. Missing, conflicted or unlabeled workbook cells are excluded before calculating the measured OD aggregates.
