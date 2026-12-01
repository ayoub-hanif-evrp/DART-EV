# Energy and reserve-margin error

| Model | N | Margin MAE (Wh) | Margin MedAE (Wh) | Margin bias (Wh) | RMSE (Wh) | p90 AE (Wh) | MedAE (SOC pp) | Gross / regen / net / peak / terminal MedAE (Wh) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| free_distance | 144 | 118 | 98.2 | 107 | 150 | 240 | 0.366 | 425 / 374 / 98.9 / 98.2 / 98.9 |
| historical_distance | 144 | 118 | 98.2 | 107 | 150 | 240 | 0.366 | 425 / 374 / 98.9 / 98.2 / 98.9 |
| historical_motion | 144 | 92.7 | 51.6 | -41.1 | 157 | 197 | 0.192 | 116 / 68.8 / 51.8 / 51.6 / 51.8 |
| old | 144 | 967 | 815 | -967 | 1.2e+03 | 1.83e+03 | 3.04 | 2.06e+03 / 1.25e+03 / 793 / 815 / 793 |
| recent_motion | 144 | 93.6 | 54.6 | -44.1 | 158 | 187 | 0.204 | 117 / 69.1 / 53.3 / 54.6 / 53.3 |
| recent_reset | 144 | 699 | 582 | -699 | 883 | 1.34e+03 | 2.17 | 1.47e+03 / 922 / 557 / 582 / 557 |

The 59 held-out VED trips from 2 Leafs had median 208 net Wh/km. Trips share vehicles. Back-propagating experienced signed samples agrees with directly measured reserve classification on 144/144 evaluable fixed routes. That diagnostic holds the experienced trajectory fixed.
