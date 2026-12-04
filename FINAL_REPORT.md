# DART-EV final report

This file is the concise release pointer. The authoritative scientific package is:

- `results/RESULTS.md`
- `results/source/validated_claims.json`
- `results/verification/release_manifest.json`
- `scripts/verify_final_release.py` output

## Verdict and scope

- **Primary verdict:** `EXACT_METHOD_NO_CLEAR_PERFORMANCE_ADVANTAGE`
- **Primary comparator:** demand-driven search on a **maintained** graph (`demand-maintained`)
- **Physical-model status:** validation completed on simulator panels; **not** an on-road safety claim
- **Method status:** unchanged finite exact method (deterministic signed-energy model + exact top-k distinct-site index + causal incremental maintenance)
- **Manuscript:** researcher-owned, intentionally untouched

## Key active evidence

- Package 2 corrected equal-service campaign: 114/114 jobs ok, 0 threshold mismatches
- Lifecycle vs maintained demand (baseline / DART-EV):
  - run-level median **0.978** (23 wins / 25 losses, n=48)
  - design-level median **0.955** (6/16 designs, n=16)
- Fresh-graph demand remains slower (run median **1.672**, secondary comparator only)
- Compression at nominal S=100, k=2: label reduction **0.788** with median effective reachable S_x=6 (S=3 real approaches: 0)
- Long sparse local update-only rebuild/repair median **5.06×**
- Package 3 fresh same-SOC panel: 56/56 valid; rank-2 same-SOC MedAE 63.0 s; reserve FP=0 in same-SOC rank-2 cohort; near-reserve stress still shows rank-2 FP (2/4)

## Historical and limitations

- Historical Step 7 equal-service ratios 1.239x / 2.119x are preserved but marked **INVALID_AS_EQUAL_SERVICE_EVIDENCE**
- Historical 1.5x local end-to-end target remains missed (1.02 [0.85, 94.80])
- Results are scenario-panel based on one Casablanca network with simulated demand/battery trajectories and three street-approach proxies
- Resource-cap failures at longer horizons remain explicit failures to complete, not accessibility evidence

## Reproducibility

- Compact reproduction/verification commands: see `docs/reproducibility.md`
- Local archives and restoration index: see `docs/archives.md` and `results/verification/archives.json`
- Local Python 3.11 and 3.12 compact reproduce both pass after float-sum stabilization of `setup_ms`
- Public CI status depends on authorized push of the current SHA
