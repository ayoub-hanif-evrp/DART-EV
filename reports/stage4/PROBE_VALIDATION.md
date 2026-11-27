# Probe Validation (matched B1/B3)

Frozen panel: 12 geographically hash-spread development destinations × 3 regimes × departure 1500 s; B1/B3 primary+secondary paths; low-penetration chunks of 8.

| Metric | Value |
|--------|-------|
| Planned trips | 132 |
| Completed | 132 (100%) |
| Contrasts (dest×regime) | 36 |
| Median B1−B3 worst fixed-pair | **+1.0 s** |
| Mean | +22.3 s |
| Wins/ties/losses | 18/0/18 |
| 15-min success pp (B3−B1) | +5.56 pp |
| Sign agreement vs sequential model | **61%** |

## Extreme diagnostic panel (separate)

6 Stage3 extreme destinations; 24/24 completed. Median Stage3 worst ~7003 s vs SUMO ~285 s vs sequential ~798 s — confirms Stage3 multi-hour extremes are not matched-path physical times.

## Interpretation

Microscopic SUMO trips do **not** corroborate a ~75 s modeled median benefit. Gate M formal rule (positive median) is met at +1 s, but the magnitude disagreement with the edgeData sequential model is material. Operational journey savings are **unsupported**; treat development C effects as model-only / descriptive traffic-information accessibility variation under edgeData estimates.
