# Critical SOC and partial inventory (Stage 5)

Generated: 2026-11-27T23:40:26.599493+00:00

## Parameters
- Reserve fraction **b** = continuation SOC + safety margin = **0.350**
- Usable capacity **C** = 26.8 kWh (Dacia representative)
- α = 0.117249 kWh/km; P_aux = 0.0 kW (default)
- Primary Type2 sites: curated/fastvolt_afriquia_panoramique, curated/fastvolt_marina_shopping, curated/plugshare_massira_corner

## Definition (Prompt 05 §4.4)
- `SOC_fast = b + E_fast/C` on unconstrained fastest path (time-optimal, min-energy tie-break).
- `SOC_min = b + E_min/C` on unconstrained minimum-energy path.
- Case aggregates report k-th smallest site thresholds and T1/T2 travel-time order statistics.

## Distribution highlights
- Site-level SOC_min percentiles: `{"p5": 0.3568334292186567, "p10": 0.36042374234738805, "p25": 0.3630453621754664, "p50": 0.37124394381343284, "p75": 0.37658583887817165, "p90": 0.382502079044403, "p95": 0.3850046014507462, "n": 972, "mean": 0.37091934588743786}`
- Case k=1 SOC_min percentiles: `{"p5": 0.3533936585559701, "p10": 0.3568334292186567, "p25": 0.3599484354637127, "p50": 0.36459336616026117, "p75": 0.3687742883142724, "p90": 0.3738151531339552, "p95": 0.3801620427522388, "n": 324, "mean": 0.36506386058498136}`
- Fraction of site SOC_min below 15%/20%/30%: {'0.15': 0.0, '0.20': 0.0, '0.30': 0.0}

## Energy binding
All site-level SOC_min values exceed continuation SOC **30%** (none below 0.30); **p50 ≈ 0.371**, **max ≈ 0.386**, with **b = 0.35**. Required departure SOC for modeled access is therefore above 30% on every finite site path, yet prior RCSP at **B = 6.7 kWh** (SOC 30% with 5% margin) remained time-feasible without energy-saturated reranking — consistent with Stage 3–4 energy-gate null results under this surrogate.

## P_aux engineering sensitivity
Tested P_aux ∈ [0.3, 0.8, 1.5] on a frozen subset (two destinations per regime at first departure). Rows tagged `__p_aux_sensitivity__` in `results/stage5/critical_soc.csv`. This adjusts the routing surrogate only; not validated against battery traces.

## Inventory uncertainty
Three documented Type2-compatible sites with directory-listed coordinates and snap uncertainty (see `snap_sensitivity.py` / `site_snap_candidates.csv`). No claim of live charger availability.

### Alternative-snap sensitivity
- Modeled one-site-at-a-time panel: `snap_sensitivity_cases.csv` / `snap_sensitivity_summary.json` (max |ΔT2| ≈ 107 s).
- Microscopic paired replay (P2): 6 cases (2 destinations × 3 regimes, seed 20261201, t=1500) — B3-primary baseline vs first alternative snap edge for the selected site. **6/6 completed**; median Δ duration **−22 s**; max |Δ| **31 s** (`results/stage5/diagnostic/snap_microscopic/`).

## Files
- `results/stage5/critical_soc.csv`
- `results/stage5/critical_soc_summary.json`
- `results/stage5/snap_sensitivity_summary.json`
- `results/stage5/diagnostic/snap_microscopic/snap_microscopic_summary.json`
