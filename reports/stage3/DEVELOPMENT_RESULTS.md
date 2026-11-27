# Stage 3 Development Results

**Verdict: GO-ANALYSIS** (A–C pass; D fail). Old G4/G6 remain FAIL.

| Metric | Value |
|--------|-------|
| Destinations | 45 |
| Case rows | 5670 |
| Runtime | ≈ 218 s |
| Independent verify | 405/405 |
| RCSP vs enum (n=50) | 50/50 |
| Gate B | 14/45 dests (≥20%) with ≥60s & ≥10% matched T2; coverage 100% |
| Gate C median B1−B3 worst-loss | **78.1 s** |
| Destinations with ≥60 s gain | **60%** |
| FP rate B1→B3 @15 min | 33.1% → 11.1% (−22 pp) |
| Gate D DART vs B3 | median 0 s (no gain) |

## Supporting audits (post-primary)

| Audit | Result |
|-------|--------|
| Workbook TTI | 74,081 cells reconstructed; descriptive only |
| Paired energy probes | 12×3; median ΔE **0.056 kWh** (fails G4 0.2 kWh bar) |
| SOC sensitivity (10 dest) | T2 finite at all SOC 15–80%; **0% energy-binding** |
| Age sensitivity | median B1−B3 worst-loss: 56 s (60 s age) / 138 s (300) / 198 s (600) |

Artifacts: `results/stage3/primary_cases.csv`, `site_frontiers.csv`, `sensitivity_*.csv/json`, `paired_probes/`, `plots/*.png`, `DEVELOPMENT_RESULTS.json`.
