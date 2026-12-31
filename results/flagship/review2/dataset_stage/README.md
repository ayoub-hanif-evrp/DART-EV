# Review-2 staging note

The published archive `EV-Charging-Accessibility-Dataset/` was not modified. Its current `08_experimental_results/` folders are `confirmatory`, `evidence_closure`, `final_audit`, `final_eval`, `final_scientific_validation`, `reviewer_extension`, `scale_v1`, `scale_v2` and `validation_v2`. It does not contain `reviewer_followup` or `review2`.

Configurations under `06_experimental_configurations/` likewise omit the follow-up and review-2 protocols. Frozen reviewer-extension traces remain in the working tree under `configs/flagship/reviewer_extension/`.

If a later dataset update is requested, stage only the missing tables and analysis materials from:

- `results/flagship/reviewer_followup/`
- `results/flagship/review2/`
- `configs/flagship/reviewer_followup/`
- `configs/flagship/review2/`

Do not publish, do not change the DOI, and do not copy raw SUMO traces from `tmp/` unless a later archive decision asks for them.

Plotting routines for the manuscript were not re-run in this pass. The CSV files under `results/flagship/review2/figures/` are source data only. They are not a claim that the manuscript figures were reproduced.
