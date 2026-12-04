# Prediction and feasibility

| Cohort | Valid / planned | Median arrival error (s) | Median margin error (Wh) | Joint counts | False feasible | False infeasible | Balanced accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Earlier forecast | 144/144 | 248.5 | 815.0 | 40 / 0 / 64 / 40 | 0/40 | 40/104 | 75.0% |
| Corrected forecast | 144/144 | 30.0 | 51.6 | 80 / 2 / 62 / 0 | 2/82 | 0/62 | 98.4% |
| New index witness | 16/16 | 26.0 | 51.0 | 8 / 0 / 8 / 0 | 0/8 | 0/8 | 100.0% |
| New fixed alternative | 16/16 | 44.5 | 80.1 | 6 / 0 / 8 / 2 | 0/6 | 2/10 | 87.5% |
| Step 8 rank 1 | 12/12 | 29.5 | 31.1 | 8 / 0 / 4 / 0 | 0/8 | 0/4 | 100.0% |
| Step 8 rank 2 | 12/12 | 63.0 | 53.4 | 4 / 4 / 4 / 0 | 4/8 | 0/4 | 75.0% |
| Step 8 deadline stress | 12/12 | 29.5 | 31.1 | 0 / 0 / 10 / 2 | NA | 2/12 | 50.0% |

Arrival time improved 87.9%, with a 95% draw-cluster interval of 85.3% to 94.3%. Reserve margin improved 93.7%, with a 95% draw-cluster interval of 89.7% to 96.2%. The error columns show median absolute errors. Counts are true feasible, false feasible, true infeasible, false infeasible. The conditional rates use predicted positives and negatives, respectively. The two earlier false-feasible outcomes came from a single paired draw. Step 8 sealed seeds 290001–290011: both ranks and near-deadline stress; rank-2 false feasible among predicted feasible is reported; late class under deadline stress only; reserve-buffer comparator deferred.
