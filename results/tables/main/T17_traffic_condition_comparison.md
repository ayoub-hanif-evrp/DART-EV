# T17 traffic condition comparison

Direct common-charge joint success at Q2 + 50 Wh by traffic condition.

| Analysis | Normal (%) | Rush hour (%) | Difference (pp) | 95% interval (pp) | Unit |
| --- | --- | --- | --- | --- | --- |
| Original held-out draw | 100.00 | 47.62 | -52.38 | — | complete pairs |
| Ten additional realizations | 52.73 | 64.76 | 12.03 | -14.55 to 37.01 | traffic realization |
| Matched 21 origins | 50.48 | 64.76 | 14.29 | -12.86 to 39.52 | traffic realization |

*The original held-out draw is kept separate. Realization-level differences use an independent two-sample percentile bootstrap with 100000 resamples and seed 20270102. The 430 pair-realizations are not treated as independent experiments. Both bootstrap intervals include zero.*
