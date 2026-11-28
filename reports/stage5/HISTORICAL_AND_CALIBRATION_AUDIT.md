# Historical and calibration audit

Generated UTC: 2026-11-28T08:35:08.212610+00:00

Retrospective Stage 4 microscopic audit is **separate** from the frozen Stage 5 test campaign.

## Stage 4 historical microscopic audit (reproduced)

Source: `results/stage5/historical_audit/historical_audit_summary.json`

- Corrected 36-case duration delta median: **-1.0 s** (wins/ties/losses [16, 2, 18]).
- Corrected request-to-arrival delta median: **-6.5 s**.
- Legacy Gate C pair coverage: **0.7753086419753087** (unchanged FAIL).

## F6 calibration (pre-test freeze)

- Locked parameters: `results/stage5/calibration/f6_locked.json`

- Status: **ok**, calibrated=True, λ=200.0, θ=60.0 s, complete fraction=1.0.
- Lowest grid MAE (top 3):
  - λ=200.0, θ=60.0: dest-balanced MAE **64.62 s** (n=302)
  - λ=100.0, θ=60.0: dest-balanced MAE **65.04 s** (n=302)
  - λ=200.0, θ=180.0: dest-balanced MAE **65.09 s** (n=302)

## Calibration probe censoring

- Role completion fraction: **1.0** (432/432).
- k=2 finite paired duration groups: **216** / 216.

## Calibration policy contrasts (descriptive)

| baseline | comparator | metric | n | median_delta_s | mean_delta_s | wins_ties_losses | positive_fraction |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B3 | B1 | T2_request_arrival_s | 54 | 0.00 | 18.24 | [26, 6, 22] | 0.48 |
| B3 | B2 | T2_request_arrival_s | 54 | 0.00 | 14.70 | [26, 7, 21] | 0.48 |
| B3 | BH | T2_request_arrival_s | 54 | -0.50 | -12.31 | [25, 2, 27] | 0.46 |

