# PROMPT 03 HANDOFF — Dynamic charging accessibility

**Verdict: GO-ANALYSIS**

Stage 01/02 unchanged: REVISE / REVISE-TIME-ACCESSIBILITY. Starting commit: `14be13d144d7988548b732e58010c95b754ea3b8`.

Exact snapshot RCSP accessibility engine with B1/B2/B3/DART/H on 45 destinations × 3 regimes × 3 departures (continuation SOC 30%, Type2 3-site partial inventory). Gates **A–C pass**; optional DART-vs-B3 **D fails**. Recommend an **information-value / resilience analysis** track, not algorithmic superiority of DART over B3. Old energy G4/G6 remain FAIL. **Do not begin Stage 04** without researcher review.

---

## 1. What ran

| Task | Result |
|------|--------|
| RCSP vs enumeration | 50/50 agree |
| Primary cohort | 45 dests, 5670 rows, ≈218 s |
| Independent verify (B3 paths) | 405/405 |
| Gate B (matched T2 variation) | 14/45 (≥20%), coverage 100% |
| Gate C (B3 vs B1 worst-loss) | median **+78 s**; 60% dests ≥60 s; FP −22 pp @15 min |
| Gate D (DART vs B3) | median 0 s — no method gain |
| Workbook TTI reconstruction | 74,081 numeric TTI cells (441 traj × 7 × 24; published target 73,920); 7 invalid; descriptive only |
| Paired cross-regime energy probes | 12 geometries × 3 regimes; median energy spread **0.056 kWh** (<0.2 kWh G4); travel-time spread median 29.5 s |
| Sensitivities (10 dest controlled) | SOC 15–80%: energy non-binding (0% near budget); age 60/300/600 s median B1−B3 = 56 / 138 / 198 s |
| Figures | `results/stage3/plots/` (T2, coverage, B3−B1, saturation, outage, inventory map, paired probes) |

## 2. Novelty / contribution

Supported: value of causal snapshot traffic info for energy-constrained k-site charging access vs static free-flow (B3 vs B1).  
Not supported: DART extension beats B3; congestion-dependent energy routing for gate G4/G6; complete Casablanca charger census.

## 3. Next step recommendation

Authorize Stage 04 only for **held-out validation of the analysis findings** (B3 information value), not for claiming a new algorithm from Gate D. Alternatively stop at a descriptive short paper after supervisor review.

## 4. Paths

- Config/protocol: `configs/stage3.yaml`, `reports/stage3/PROTOCOL_STAGE3.md`
- Results: `results/stage3/primary_cases.csv`, `sensitivity_*.csv/json`, `paired_probes/`, `workbook_tti_audit.json`
- Plots: `results/stage3/plots/`
- Decision: `reports/stage3/DECISION_GATES.json`
- Handoff: `reports/PROMPT_03_HANDOFF.md`
- Holdouts: locked

## 5. Reproduce remaining audits

```powershell
python -m dart_ev.cli stage3 workbook-tti --force
python -m dart_ev.cli stage3 paired-probes --force
python -m dart_ev.cli stage3 sensitivities --force --n-dest 10
python -m dart_ev.cli stage3 figures
```
