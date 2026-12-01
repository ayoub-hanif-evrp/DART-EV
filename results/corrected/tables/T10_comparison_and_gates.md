# Frozen practical study gates

| Endpoint | Criterion | Observed | Decision |
| --- | --- | --- | --- |
| Arrival MedAE (s) | 60 | 30 | PASS |
| Reserve margin MedAE (Wh) | 268 | 51.6 | PASS |
| Paired error reduction arrival_s | 0.5 | 0.879 | PASS |
| Paired error reduction margin_wh | 0.5 | 0.937 | PASS |
| Fixed-route coverage | 0.9 | 1 | PASS |
| Observed positives and negatives, minimum | 1 | 64 | PASS |
| False feasible rate increase | 0.05 | 0.0244 | PASS |
| Balanced accuracy gain | 0 | 0.234 | PASS |
| realistic localized pipeline ratio | ≥1.5 and lower interval >1 | 1.13 | FAIL |
| realistic localized update ratio | ≥1.5 and lower interval >1 | 1.76 | PASS |
| synthetic localized update ratio | ≥1.5 and lower interval >1 | 4.06 | PASS |

The gate direction is lower for errors and false-feasible rate increase. Gain, coverage and class support have lower-bound targets.

# Matched old and corrected predictors

| Endpoint | Paired cases | Draws | Old MedAE | Corrected MedAE | Reduction (%) | 95% draw-cluster interval (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Arrival (s) | 144 | 12 | 248.5 | 30 | 87.9 | 85.3 to 94.3 |
| Reserve margin (Wh) | 144 | 12 | 815 | 51.6 | 93.7 | 89.7 to 96.2 |
