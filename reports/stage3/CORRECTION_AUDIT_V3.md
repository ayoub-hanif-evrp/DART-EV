# Correction Audit V3

| Issue | Location | Fix | Test | Before → After |
|-------|----------|-----|------|----------------|
| Independent replay tautology / same-code | `pilot/independent_replay.py` | New `accessibility/verify.py` independent traversal; Stage3 verifies all B3 primary witnesses | 405/405 ok; corrupt-hash tests | 600/600 same-stack → independent checks |
| `private` as passenger | `network/graph.py` | `lane.allows("passenger")` only | graph rebuild 34841 edges | private proxy removed |
| Causal stale ages | `traffic/costs.py` `build_snapshot(max_age_s)` | Primary 300 s age cap | `test_causal_age_cap` | unbounded age → capped |
| Workbook TTI undercount | `traffic_workbook.py` / `data/workbook_tti.py` | Sheet-specific parser: travel-time cols 12–35 + published TTI cols 36–59 (no free-flow conversion) | `workbook_tti_audit.json` (74,081 cells; 7 invalid) | 3073 misread → ~73,920 published TTI reconstructed |
| Inventory completeness claim | charging docs | Labeled documented partial 3-site Type2 cohort | `DATA_AND_INVENTORY_V3.md` | “Casablanca stations” → partial |
| Exact accessibility solver | new `accessibility/rcsp.py` | Label-setting RCSP + enumeration reference | 50/50 random agree; adversarial energy test | heuristic paths → certified snapshot RCSP |

Stage 1/2 artifacts preserved. Old G4/G6 remain FAIL.
