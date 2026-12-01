# Case flow and feasibility

| Scope / estimator / endpoint | Planned / valid | No witness | Invalid / censored / other unknown | TP / FP / TN / FN | Sensitivity (%) | Specificity (%) | Balanced accuracy (%) | FP / predicted feasible | FN / predicted infeasible | All-slot error bounds (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fixed / free_distance / time | 144 / 144 | 0 | 0 / 0 / 0 | 140 / 4 / 0 / 0 | 100 | 0 | 50 | 4 / 144 | 0 / 0 | 2.78–2.78 |
| fixed / free_distance / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 82 / 10 / 52 / 0 | 100 | 83.9 | 91.9 | 10 / 92 | 0 / 52 | 6.94–6.94 |
| fixed / free_distance / joint | 144 / 144 | 0 | 0 / 0 / 0 | 80 / 12 / 52 / 0 | 100 | 81.2 | 90.6 | 12 / 92 | 0 / 52 | 8.33–8.33 |
| fixed / historical_distance / time | 144 / 144 | 0 | 0 / 0 / 0 | 138 / 0 / 4 / 2 | 98.6 | 100 | 99.3 | 0 / 138 | 2 / 6 | 1.39–1.39 |
| fixed / historical_distance / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 82 / 10 / 52 / 0 | 100 | 83.9 | 91.9 | 10 / 92 | 0 / 52 | 6.94–6.94 |
| fixed / historical_distance / joint | 144 / 144 | 0 | 0 / 0 / 0 | 80 / 10 / 54 / 0 | 100 | 84.4 | 92.2 | 10 / 90 | 0 / 54 | 6.94–6.94 |
| fixed / historical_motion / time | 144 / 144 | 0 | 0 / 0 / 0 | 138 / 0 / 4 / 2 | 98.6 | 100 | 99.3 | 0 / 138 | 2 / 6 | 1.39–1.39 |
| fixed / historical_motion / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 82 / 2 / 60 / 0 | 100 | 96.8 | 98.4 | 2 / 84 | 0 / 60 | 1.39–1.39 |
| fixed / historical_motion / joint | 144 / 144 | 0 | 0 / 0 / 0 | 80 / 2 / 62 / 0 | 100 | 96.9 | 98.4 | 2 / 82 | 0 / 62 | 1.39–1.39 |
| fixed / old / time | 144 / 144 | 0 | 0 / 0 / 0 | 116 / 0 / 4 / 24 | 82.9 | 100 | 91.4 | 0 / 116 | 24 / 28 | 16.7–16.7 |
| fixed / old / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 42 / 0 / 62 / 40 | 51.2 | 100 | 75.6 | 0 / 42 | 40 / 102 | 27.8–27.8 |
| fixed / old / joint | 144 / 144 | 0 | 0 / 0 / 0 | 40 / 0 / 64 / 40 | 50 | 100 | 75 | 0 / 40 | 40 / 104 | 27.8–27.8 |
| fixed / recent_motion / time | 144 / 144 | 0 | 0 / 0 / 0 | 138 / 0 / 4 / 2 | 98.6 | 100 | 99.3 | 0 / 138 | 2 / 6 | 1.39–1.39 |
| fixed / recent_motion / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 82 / 2 / 60 / 0 | 100 | 96.8 | 98.4 | 2 / 84 | 0 / 60 | 1.39–1.39 |
| fixed / recent_motion / joint | 144 / 144 | 0 | 0 / 0 / 0 | 80 / 2 / 62 / 0 | 100 | 96.9 | 98.4 | 2 / 82 | 0 / 62 | 1.39–1.39 |
| fixed / recent_reset / time | 144 / 144 | 0 | 0 / 0 / 0 | 138 / 0 / 4 / 2 | 98.6 | 100 | 99.3 | 0 / 138 | 2 / 6 | 1.39–1.39 |
| fixed / recent_reset / reserve | 144 / 144 | 0 | 0 / 0 / 0 | 50 / 0 / 62 / 32 | 61 | 100 | 80.5 | 0 / 50 | 32 / 94 | 22.2–22.2 |
| fixed / recent_reset / joint | 144 / 144 | 0 | 0 / 0 / 0 | 50 / 0 / 64 / 30 | 62.5 | 100 | 81.2 | 0 / 50 | 30 / 94 | 20.8–20.8 |
| selected_index / historical_motion / time | 8 / 8 | 0 | 0 / 0 / 0 | 8 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 8 | 0 / 0 | 0–0 |
| selected_index / historical_motion / reserve | 8 / 8 | 0 | 0 / 0 / 0 | 8 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 8 | 0 / 0 | 0–0 |
| selected_index / historical_motion / joint | 8 / 8 | 0 | 0 / 0 / 0 | 8 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 8 | 0 / 0 | 0–0 |
| selected_menu / free_distance / time | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / free_distance / reserve | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / free_distance / joint | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / historical_motion / time | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / historical_motion / reserve | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / historical_motion / joint | 8 / 6 | 2 | 0 / 0 / 0 | 6 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 6 | 0 / 0 | 0–25 |
| selected_menu / old / time | 8 / 4 | 4 | 0 / 0 / 0 | 4 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 4 | 0 / 0 | 0–50 |
| selected_menu / old / reserve | 8 / 4 | 4 | 0 / 0 / 0 | 4 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 4 | 0 / 0 | 0–50 |
| selected_menu / old / joint | 8 / 4 | 4 | 0 / 0 / 0 | 4 / 0 / 0 / 0 | 100 | Undefined | Undefined | 0 / 4 | 0 / 0 | 0–50 |

Late arrival and reserve violation are valid physical outcomes. Unknowns are assigned success vs failure for the bounds.

# Independent-draw bootstrap intervals on joint decisions

| Model | Rate | Draws | 2.5th (%) | 97.5th (%) | Defined bootstrap samples |
| --- | --- | --- | --- | --- | --- |
| old | false_feasible | 12 | 0 | 0 | 4000 |
| old | false_infeasible | 12 | 30.2 | 47.1 | 4000 |
| free_distance | false_feasible | 12 | 6.38 | 20 | 4000 |
| free_distance | false_infeasible | 12 | 0 | 0 | 4000 |
| historical_distance | false_feasible | 12 | 4.44 | 17.8 | 4000 |
| historical_distance | false_infeasible | 12 | 0 | 0 | 4000 |
| historical_motion | false_feasible | 12 | 0 | 7.5 | 4000 |
| historical_motion | false_infeasible | 12 | 0 | 0 | 4000 |
| recent_motion | false_feasible | 12 | 0 | 7.5 | 4000 |
| recent_motion | false_infeasible | 12 | 0 | 0 | 4000 |
| recent_reset | false_feasible | 12 | 0 | 0 | 4000 |
| recent_reset | false_infeasible | 12 | 25.5 | 39.5 | 4000 |
