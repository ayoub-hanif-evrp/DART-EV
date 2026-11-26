# PROMPT 02 HANDOFF — DART-EV Stage 2

**Verdict: REVISE-TIME-ACCESSIBILITY**

Stage 01 verdict unchanged: **REVISE**. Starting commit: `329ee301c6b9652d4f7a95d28fee969c8fe08b67`.

Corrected causal traffic, F-at-each-SOC / matched G6 frontier, connector-filtered inventory (3 Type2 sites), and independent key-join replay confirm: **original energy-routing hypothesis does not clear G4-energy or G6**. Travel-time dynamics remain strong (G4-TT 73/84). Time-to-k-sites accessibility under fixed energy budget shows **45/45** destinations with ≥10% and ≥60 s regime variation in T₂ at 30% SOC → revise Stage 03 toward a narrowly scoped dynamic charging-accessibility question, **not** a claim that Stage 2 invented a mature online energy router. Do not begin Stage 03 without researcher review.

---

## 1. Executed corrections (not plans)

| Item | Status | Evidence |
|------|--------|----------|
| Causal `end ≤ as_of` + frozen snapshot | DONE | `src/dart_ev/traffic/costs.py`, `tests/test_traffic_costs_v2.py` |
| Mode-aware reserve; cache keys; no dest double-count | DONE | `routing/reserve.py` |
| Snap projection + connection filter | DONE | `network/graph.py` |
| Normalized `w_combo`; unique paths | DONE | `routing/paths.py` |
| F/H at each SOC; G6 frontier | DONE | `pilot/run_v2.py`, `g6_frontier.csv` |
| Gates v2 | DONE | `pilot/gates_v2.py`, `OPPORTUNITY_AUDIT_V2.json` |
| Site connector filter | DONE | `data/site_filter.py` (3 Dacia sites) |
| Workbook re-parse | DONE | `workbook_parse_v2.json` (3073 TTI cells; still incomplete vs 73920) |
| Energy confounder + aux sensitivity | DONE | `energy/validation_v2.json` (no gate-chasing) |
| Independent replay | DONE | 600/600 key-join match |
| Time-accessibility branch | DONE | `TIME_ACCESSIBILITY_DIAGNOSTIC.*` |
| Figures | DONE | `results/stage2/plots/*.png` |
| Stage 01 preserved | DONE | `stage1_evidence_manifest.json` |

Protocol freeze: `configs/stage2.yaml`, `reports/stage2/PROTOCOL_STAGE2.md` (2026-11-26T18:30:00Z).

---

## 2. Numerical outcomes (development only)

| Metric | Value |
|--------|-------|
| Pilot rows | 37800 (34452 ok); compact/gzip in `results/stage2/` |
| Elapsed | ≈ 9968 s |
| G6 max SOC reduction vs T within +10% time | ≈ **0.58 pp** (need ≥1 pp) |
| G6 ODs meeting criterion | **0/84** |
| G4 energy median between-regime Δ | **0.0 kWh** (P_aux=0); MAE 0.130 |
| G4 TT | 73/84 ODs ≥10% |
| G5 | 40/84 |
| T₂ regime variation (alt. hyp.) | **45/45** destinations |
| Median T₂ causal − freeflow | ≈ 155 s |

Holdouts not inspected for policy outcomes.

---

## 3. Gates and decision

| Gate | v2 |
|------|-----|
| G1–G3 | PASS |
| G4 | FAIL (TT pass, energy fail) |
| G5 | PASS |
| G6 | FAIL |

- **GO-ORIGINAL:** no  
- **Original energy-routing hypothesis:** failed after corrections  
- **Alternative time-accessibility:** credible descriptive signal → **REVISE-TIME-ACCESSIBILITY**  
- **Recommend Stage 03?** Only if researcher authorizes a scoped accessibility / reserve-geography modeling stage — **not** automatic algorithm GO.

---

## 4. Unresolved limitations

- Workbook TTI parse still far below published 73,920 cells; Stage 01 ODs remain synthetic Table-0 pairs.  
- Documented **partial** charger inventory; Nominatim uncertainty 40–200 m; no OCM key.  
- Primary energy surrogate congestion-independent (P_aux=0); Stage 01 probes lack paired cross-regime geometries.  
- Independent replay audited on 600-row sample (100% match), not all 37k rows (budget).  
- Time-accessibility uses shared free-flow continuation geometries re-scored by mode.  
- SUMO 1.28 vs source netconvert 1.26 (unchanged).

---

## 5. Git

- Branch: `main`  
- Remote: https://github.com/ayoub-hanif-evrp/DART-EV.git  
- Handoff path: `reports/PROMPT_02_HANDOFF.md`  
- Stage 01 artifacts untouched under `results/stage1/` and `reports/PROMPT_01_HANDOFF.md`

**Do not begin Stage 03** until this REVISE-TIME-ACCESSIBILITY verdict is reviewed.
