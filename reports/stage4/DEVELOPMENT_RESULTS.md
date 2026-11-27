# Stage 4 Development Results

**Verdict: DESCRIPTIVE-ONLY** (V pass, P pass, C fail on pair coverage, M marginal/microscopic)

| Metric | Stage 03 (historical) | Stage 04 corrected |
|--------|----------------------|--------------------|
| Retrospective | frozen at departure | sequential entry-time + horizon censor |
| Primary metric | worst-loss (reselect) | **fixed-pair max** of two sites |
| Median B1−B3 | +78.1 s | **+75.5 s** (complete pairs only) |
| Mean B1−B3 | +459 s (rush mean −481) | +276 s |
| Wins/ties/losses | 302/9/94 | **237/10/67** |
| Pair coverage | (implicit all rows) | **314/405 = 77.5%** (<80% → C fail) |
| Energy binding | — | **0%** at SOC 30% |

### By regime (sequential fixed-pair)

| Regime | Median B1−B3 | Wins | Losses |
|--------|--------------|------|--------|
| normal | +110.6 s | 51 | 13 |
| rush_hour | +118.5 s | 102 | 28 |
| night | +31.7 s | 84 | 26 |

### Classification @15 min (selected-set sequential)

FP incidence B1→B3: −10.9 pp; FN increase 0; selected success +10.9 pp — but pair coverage below gate threshold.

### Frozen-departure comparison

Median B1−B3 on frozen primary times only ≈ **+3.2 s** (not the Stage3 78 s metric). Stage3 78 s used worst-single-site-loss under frozen field — not comparable 1:1 after estimator correction.

Artifacts: `results/stage4/development_cases.csv`, `development_paths.csv`, `DEVELOPMENT_RESULTS.json`.
