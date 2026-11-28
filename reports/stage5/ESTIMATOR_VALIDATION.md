# Estimator validation (Stage 5)

Generated UTC: 2026-11-28T08:35:08.209023+00:00

Primary endpoint for estimator screens: **in-motion route duration** on matched unique executions.
Causal estimators F0/F1/F4/F5/F6 are reported separately from retrospective F2/F3.

## Phase: `calibration` (ok)

Calibration cohort only — not used for confirmatory measurement screens.

### Summary by estimator (common matched routes)

| estimator | n_routes | n_rows | mae_s | median_ae_s | rmse_s | median_bias_s | mean_bias_s | p90_ae_s | dest_balanced_mae_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F0 | 302 | 302 | 222.27 | 205.43 | 255.64 | -205.43 | -222.27 | 412.30 | 209.56 |
| F1 | 302 | 302 | 274.85 | 141.95 | 874.93 | -124.67 | -8.72 | 346.04 | 274.25 |
| F4 | 302 | 302 | 163.46 | 144.10 | 189.73 | -144.10 | -163.36 | 302.20 | 155.90 |
| F5 | 302 | 302 | 68.18 | 47.93 | 92.68 | -37.05 | -48.84 | 153.09 | 64.84 |
| F6 | 302 | 302 | 70.65 | 50.92 | 95.03 | -38.23 | -43.91 | 162.91 | 67.63 |
| F2 | 302 | 302 | 328.31 | 122.25 | 802.35 | -87.66 | 122.43 | 546.03 | 313.90 |
| F3 | 302 | 302 | 179.73 | 171.43 | 204.96 | -171.43 | -179.73 | 328.17 | 171.62 |


### Destination-cluster bootstrap (dest-balanced MAE, F1)

```json
{
  "point": 274.24695558198476,
  "p2_5": 207.28728961648244,
  "p97_5": 341.20662154748703,
  "n_destinations": 6,
  "n_resamples": 2000,
  "seed": 20261201
}
```

## Phase: `primary_test` (ok)

Frozen primary test outcomes.

### Summary by estimator (common matched routes)

| estimator | n_routes | n_rows | mae_s | median_ae_s | rmse_s | median_bias_s | mean_bias_s | p90_ae_s | dest_balanced_mae_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F0 | 1237 | 1237 | 210.40 | 192.49 | 243.86 | -192.49 | -210.40 | 352.06 | 199.95 |
| F1 | 1237 | 1237 | 386.08 | 133.72 | 1224.88 | -117.00 | 125.75 | 371.19 | 361.56 |
| F4 | 1237 | 1237 | 147.28 | 125.28 | 176.81 | -125.18 | -146.28 | 273.71 | 140.64 |
| F5 | 1237 | 1237 | 59.23 | 42.25 | 83.71 | -33.54 | -42.80 | 126.67 | 56.82 |
| F6 | 1237 | 1237 | 65.57 | 42.96 | 227.62 | -29.14 | -32.27 | 126.91 | 62.25 |
| F2 | 1237 | 1237 | 464.75 | 128.95 | 1146.51 | -94.11 | 252.98 | 1380.87 | 445.96 |
| F3 | 1237 | 1237 | 166.13 | 148.88 | 195.12 | -148.85 | -165.52 | 301.91 | 158.51 |


### Destination-cluster bootstrap (dest-balanced MAE, F1)

```json
{
  "point": 361.564330712677,
  "p2_5": 241.796862214616,
  "p97_5": 467.56235141955267,
  "n_destinations": 12,
  "n_resamples": 2000,
  "seed": 20261201
}
```
