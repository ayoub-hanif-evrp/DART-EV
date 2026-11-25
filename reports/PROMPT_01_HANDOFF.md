# PROMPT 01 HANDOFF — DART-EV Stage 1

**Verdict: REVISE**

G1–G3 pass (data, 4 mapped public sites, ≥60 ODs, energy validation, 97% replay OK). G5 passes (40/84 destinations with A2−A1 ≥ 0.25 kWh). G4 fails the **energy** dynamic criterion (between-regime median |ΔE| ≈ 0.014 kWh ≪ 0.2 kWh and ≪ probe MAE 0.13 kWh), though travel-time differences ≥10% appear for 66/84 ODs. G6 fails: **0/84** development ODs show ≥1 percentage-point required-SOC reduction for causal feasible selection (F) versus fastest (T) at k=2, b=5%, within +10% travel time. Spatial charging-resilience signal exists without actionable same-k routing headroom under the frozen nonnegative pilot → **REVISE** the Stage 2 question (accessibility / reserve geography), do not claim a mature dynamic energy-routing method yet. Not a full DTA equilibrium study.

---

## 1. Executed work (not plans)

| Work | Status | Evidence |
|------|--------|----------|
| Casablanca-SUMO v2.2 download + MD5 | DONE | `282af17dc67e33fbfd10e0f5dc893534`; net SHA-256 `819f3120…` |
| Traffic workbook Mendeley | DONE | SHA-256 `4778abff…`; 13 sheets audited |
| Charging inventory (curated + OSM) | DONE | 4 primary snapped sites inside network extent |
| Vehicle profiles | DONE | `datasets/vehicle_specs/` (representative; CCS caveats) |
| All 5 SUMO scenarios | DONE | `results/stage1/simulations/*/run_summary.json` |
| edgeData 60 s (dev archetypes) | DONE | sparse caches `edgedata_bins_60.sparse.pkl` |
| Energy probes (24) + validation | DONE | `results/stage1/energy/` |
| Pilot freeze / sample / run / replay | DONE | 100 ODs (84 dev / 16 holdout); 7560 outcome rows |
| Gates + opportunity audit | DONE | `reports/OPPORTUNITY_AUDIT.json` → **REVISE** |
| Unit tests | DONE | 23 passed (`pytest -m "not integration"`) |

**Licenses:** Casablanca-SUMO CC BY 4.0; Rouky & Bousouf workbook CC BY 4.0; OSM ODbL; curated directories attributed only (not redistributing restricted dumps). Raw archives retained locally under `datasets/**/raw` (gitignored); manifests in `datasets/manifests/`.

**Verified primary sites (snapped OK):** FastVolt Panoramique, Marina Shopping, Massira Corner (PlugShare), FastVolt Tafraouti. Western sites (Morocco Mall, Hay Hassani) **outside** SUMO extent → excluded from primary. OCM API key absent; Overpass + public directories used.

**Coverage:** 55/110 workbook points snap inside network; 100 OD pairs from Table 0 directed pairs (seed 20261125). Holdout scenarios `friday_prayer`, `ramadan_iftar` audited structurally only (no policy tuning).

**Protocol amendments (pre-outcome):** primary-profile-only Stage 1 gates; sparse edgeData; see `reports/PILOT_PROTOCOL.md`.

---

## 2. Simulation summary

| Scenario | Inserted | Arrived | Teleports | edgeData |
|----------|----------|---------|-----------|----------|
| normal | 3600 | 3175 | 3 | yes |
| rush_hour | 5997 | 5124 | 25 | yes |
| night | 900 | 794 | 6 | yes |
| friday_prayer | 1125 | 998 | 0 | no (holdout) |
| ramadan_iftar | 6542 | 5423 | 71 | no (holdout) |

SUMO **1.28.0** vs source netconvert **1.26.0**. Unfinished vehicles at t=3600 are not treated as completed energy journeys. Details: `reports/SUMO_REPRODUCTION.md`.

---

## 3. Numerical pilot findings

- **Sample:** 100 ODs selected; 84 development; primary profile only for gate rows.
- **Outcomes:** 7560 rows; 7346 `ok`; 214 `no_feasible_path`.
- **Energy validation:** α ≈ 0.117 kWh/km, P_aux = 0 (clipped; regen-dominated unconstrained fit); holdout MAE ≈ 0.130 kWh; ranking concordance high on holdout.
- **Required SOC (Qk):** median ≈ 8.6% of 26.8 kWh usable (includes b=5% + A_k); operational 15–80% band almost always admits journeys under this pilot model.
- **A1/A2:** G5 — 40/84 ODs with median A2−A1 ≥ 0.25 kWh.
- **Traffic:** G4 TT 66/84 ODs with ≥10% between-regime difference on matched S routes; energy Δ median 0.014 kWh (inconclusive vs MAE).
- **Same-k headroom (G6):** 0/84 ODs with F vs T SOC reduction ≥1 pp at k=2 within +10% time.
- **Causal vs H:** Hindsight pool exists; does not rescue G6 at the frozen 1 pp threshold.
- **Examples (traceable in `pilot_outcomes.csv`):** typical T/F Qk differences ≪ 1 pp; spatial A2−A1 spread visible across destinations near vs far from the 4-site set.

---

## 4. Gates G1–G6

| Gate | Outcome | Num/Den | Evidence |
|------|---------|---------|----------|
| G1 | PASS | 8/8 checks | `DATA_AUDIT.json`, five `run_summary.json` |
| G2 | PASS | 4≥3 sites; 84/84 continuation | `sites_primary_snapped.csv` |
| G3 | PASS | 100≥60 ODs; 7346/7560 replay; energy val OK | sample + `energy/validation.json` |
| G4 | FAIL | TT 66/84 OK; energy median Δ 0.014 kWh; MAE 0.130 | outcomes + validation |
| G5 | PASS | 40/84 | outcomes A2−A1 |
| G6 | FAIL | 0/84 | F vs T at k=2, b=5% |

**DTA short-paper fit:** Casablanca SUMO + reserve accessibility is publishable as a **data/opportunity** contribution; claiming a novel dynamic energy-feasible routing *method* is **not** supported by G6. Closest literature: Huber buffer, ATMOS robust paths, dynamic EV SP — distinction must not rest on k=2 alone. Scope remains single-vehicle simulation probes, not DUE/SO DTA.

---

## 5. Tests, reproducibility, inventory

```powershell
$env:SUMO_HOME = "C:\Program Files (x86)\SUMO"
$env:Path = "$env:SUMO_HOME\bin;$env:Path"
$env:PYTHONPATH = "$env:SUMO_HOME\tools"
.\.venv\Scripts\Activate.ps1
pip install -e .
python -m pytest -m "not integration"   # 23 passed
python -m dart_ev.cli data audit
python -m dart_ev.cli simulate --all
python -m dart_ev.cli energy probe
python -m dart_ev.cli energy validate
python -m dart_ev.cli pilot freeze
python -m dart_ev.cli pilot sample
python -m dart_ev.cli pilot run
python -m dart_ev.cli pilot replay
python -m dart_ev.cli report
```

**Hashes (content prefixes):** config `0079892017ce8e1b…`; net `819f3120d9f32eaa…`; OD sample `5680e3117fb9b859…`; outcomes `b6d5a0b39f5c2ccd…`; energy validation `e7ca427af4f255e4…`.

**Git exclusions:** raw ZIP/XLSX/net XML/SUMO run XML via `.gitignore`; local paths listed in `datasets/manifests/local_raw_manifest.json`.

**Priorities before Prompt 02:** (1) richer EV Energy model params so aux/traction separate from regen; (2) denser in-network public charger verification (OCM key); (3) decide REVISE paper angle (accessibility maps vs routing); (4) do not tune on holdout ODs/scenarios; (5) fix gate auto-verdict regression tests if needed.

**Known limitations:** edge-level costs (no turn delay); sparse imputed free-flow fallback; bounded candidate pool; nonnegative surrogate; snapshot non-FIFO; directory charger status not live.

---

## 6. Git

- **Branch:** `main`
- **Remote:** https://github.com/ayoub-hanif-evrp/DART-EV.git
- **Implementation freeze:** commit that lands package + Stage 1 results (recorded in push verification / researcher final note). Handoff itself is included in the evidence commit after freeze; avoid embedding the final self-hash here.

**Do not begin Stage 2** until the researcher reviews this REVISE verdict.
