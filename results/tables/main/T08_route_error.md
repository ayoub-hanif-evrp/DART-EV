# T08 route error

Route error by traffic condition and rank, with reserve failures at the model threshold plus 50 Wh.

| Condition | Rank | Routes | Mean error (Wh) | Median error (Wh) | MAE (Wh) |
| --- | --- | --- | --- | --- | --- |
| Normal | 1 | 24 | -26.51 | -23.33 | 28.91 |
| Rush hour | 1 | 24 | 30.23 | 21.45 | 45.54 |
| Normal | 2 | 22 | -60.87 | -63.40 | 67.03 |
| Rush hour | 2 | 21 | 22.34 | 33.86 | 54.16 |
| All sealed | — | 91 | -8.58 | -14.50 | 48.34 |

*Signed error is simulator requirement minus model threshold. At +50 Wh, 14 of 91 sealed routes miss the 1,340 Wh reserve: 0 of 46 normal routes and 14 of 45 rush-hour routes. Five cases had no witness and are outside the 91-route denominator.*
