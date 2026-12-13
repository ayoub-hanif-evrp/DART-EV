# STEP 14R-H1 — Confirmatory-v2 amendments and execution readiness

**Status:** `PASS` (amendment + runner readiness; confirmatory **not** executed)  
**Parent freezes preserved:** confirmatory-v1 (deferred), confirmatory-v2 (`protocol.sha256` unchanged)

## 1. Audit findings (H1.3)

| # | Verdict |
|---|---|
| 1 Oracle re-invokes measured method | **CONFIRMED** → repaired |
| 2 Cache warming via oracle re-entry | **CONFIRMED** → repaired |
| 3 Dynamic omits cert serialize/checker | **CONFIRMED** → repaired (split buckets) |
| 4 Seed reuse rebuilds bound tables | **CONFIRMED** → disclosed (`bound_tables_retained=false`) |
| 5 Early-decision counters ≠ early termination | **CONFIRMED** → split vs matched exact expansion |

See `docs/research_v2/H1_AUDIT_FINDINGS.md`.

## 2. Runner implementation

`src/dart_ev/certified/confirmatory_runner.py`: dry-run manifest, auth (negation-rejecting), holdout bans, checkpoints, atomic JSONL, environment receipt, smoke entry. Full confirmatory launch remains gated (`execution_enabled: false`).

## 3. Exact job counts (amendment-01 dry-run)

| Quantity | Count |
|---|---|
| Method invocations | **4334** |
| Independent scenarios | 577 |
| Timing-repeat slots | 883 |
| Design cells | 577 |
| Expected deposited rows if all complete | 4334 |

By panel: A=2000, B=2160, C=108, D=6, E=12, F=48.

Original frozen estimate (~1891) understated the Cartesian product; amendment enumerates exactly and does not silently drop cells.

## 4. Graph-scale distribution (design targets)

Bands `S100`–`S100k` in `scalability_graphs.py` / panel F. Completions not promised; caps recorded per band.

## 5. Casablanca panel proposals

Local archive prepared 12 progressive neighborhood proposals (depth 1–3; up to 39 roads). Depth-1 remains tiny (~3 roads). City-scale **not** launched. Deposit: `results/v2/step_14rh1/casablanca_panel_prep.json`.

## 6. Timing contract

`dart-ev-timing-v2-h1`: recorded-output oracle; separate solver / serialize / checker / certified-service lifecycle totals.

## 7. Development-seed smoke

See `results/v2/step_14rh1/smoke/`. Holdouts not executed. Confirmatory not launched.

## 8. Amended resource budget

≤3 h synthetic / ≤4 h with local Casablanca; 60 s/job; 400 MB disk; no downloads.

## 9. Remaining limitations

- G2/G3/G4 remain ITERATE (no forced GO).
- Bound tables still not persistent across revisions.
- Compression disabled.
- Casablanca proposals ≠ urban-scale evidence.
- Scalability bands are design targets under caps.

## 10. Gates

G2 / G3–G4: **ITERATE** (unchanged). G5: **NOT_STARTED**.

## 11. Checksums

- Original confirmatory-v2: `4e0589ae67eb12b1f4be9e4c08900ea63c56a073d011b4abd2285f4eea3609e7` (preserved)
- Amendment-01: `d84d07268b341b970b6584991df06695d2e63c232322578cffa4f806ac8997de`
