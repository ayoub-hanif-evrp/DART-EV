# Scientific report — confirmatory-v2-amendment-02

**Campaign status:** `COMPLETE` (wall-clock budget not exhausted)  
**Implementation commit:** `5128fe1a65994d1946081799119ffed0735c3f12`  
**Protocol SHA-256:** `535377aeb553b939830464216b99c9cf6fe62260d2d7e09363e7c7191e1dee4c`  
**Parent freezes preserved:** confirmatory-v1, confirmatory-v2, amendment-01  
**Timing contract:** `dart-ev-timing-v2-h1`

This report does **not** declare the method competitive or top-tier.

---

## 1. Executed job counts by panel

| Panel | Attempted | Completed (success flag) | RESOURCE_LIMIT status | Failed |
|---|---:|---:|---:|---:|
| A correctness | 160 | 160 | 0 | 0 |
| B static | 864 | 849 + 15 capped RL | 15 | 0 |
| C dynamic lifecycle | 72 | 72 | 0 | 0 |
| D external synthetic | 6 | 6 | 0 | 0 |
| E Casablanca neighborhood | 8 | 8 | 0 | 0 |
| F scalability | 28 | 28 | 0 | 0 |
| **Total** | **1138** | **1138** | **15** | **0** |

Note: the 15 `RESOURCE_LIMIT` rows are **capped-expansion probes** with accepted evidence checkers — not worker timeouts and not mathematical infeasibility. They remain deposited.

## 2. Independent graph / revision scenario counts

| Quantity | Count |
|---|---:|
| Independent graph seeds | 28 |
| Independent revision sequences | 6 |
| Query/design combinations | 162 |
| Timing-repeat slots | 366 |
| Method invocations executed | 1138 |

Do **not** treat 162 design IDs as 162 independent graph realizations.

## 3. Certificate validity and oracle agreement

- Validity failures (`validity_ok=false`): **0**
- Evidence-checker rejects: **0**
- Exact-oracle mismatches on claimed exact answers: **0**
- Panel A (correctness) completed without false certificates → performance panels proceeded

## 4. Exact / known-charge / tolerance completion

| Service | Outcome |
|---|---|
| Exact (A/B/D/F as applicable) | Completed; EXACT / ok / INSUFFICIENT_SITES as appropriate |
| Known-charge | 240 `CERTIFIED_FEASIBLE` rows (matched vs `forward-known-charge` on tractable cells) |
| Tolerance | 192 rows; 186 `TOLERANCE_MET` |

## 5. Complete-query state and movement generation

- Tiny/medium B graphs: median expanded states cert-chrono-incr ≈ demand ≈ **3** (no materialization win).
- Scalability panel F (preconstructed graphs): cert often expands **fewer** states than demand (e.g. S50k: cert 1–5 vs demand 6977 registered-reachable work), but this is refinement over an **already built** graph — not avoidance of full graph construction.
- Casablanca implicit neighborhoods: discovered/expanded states recorded per row; depth-1 = 3 roads, depth-2 = 7 roads.

## 6. Solver-only vs full certified-service performance

| Metric (B exact uncapped, paired) | Value |
|---|---|
| Median demand/cert **service** ratio | ≈ 0.026 (cert ~38× slower) |
| Median demand/cert **solver** ratio | ≈ 0.043 |
| Cert faster than demand on service | **0 / 16** paired cells |
| Median cert total_service_ms (exact) | ≈ 4.15 ms |
| Median cert total_solver_ms (exact) | ≈ 2.30 ms |

Checker + serialize dominate the equal-service gap on these sizes.

## 7. Dynamic seeded-reuse vs static and exact baselines

Median certified-service lifecycle `T` (panel C):

| Method | Median T_certified_service_ms |
|---|---:|
| index-topk | 0.23 |
| demand-driven | 0.53 |
| cert-dynamic | 33.70 |
| cert-static | 38.15 |

- Seeded dynamic **beats** cold static cert (~1.13× on median).
- Dynamic **loses** to demand/index by large factors.
- Bound tables are **not** retained across revisions (`seed_expanded_fresh_bounds`).

## 8. Paired speedups and timing variability

- Exact-service paired ratios favor demand (see §6).
- B cert-chrono-incr exact uncapped timing repeats: n=48, median≈4.35 ms, range≈2.27–9.92 ms.
- No favorable exact-mode speedup distribution suitable for a top-tier performance claim.

## 9. Scalability and resource-limit results

- Class: `certified_refinement_over_preconstructed_reference_graph`.
- Bands S100–S50k executed under caps; all F rows completed within 60 s worker limit.
- State expansion can be sparse for cert on large registered graphs; **service time still trails demand**.
- 15 capped `RESOURCE_LIMIT` statuses on B probes — characterization, not infeasibility.

## 10. Casablanca results (geographic scope)

| Scope | Roads | Stations | Result |
|---|---:|---:|---|
| depth=1 neighborhood | 3 | 1 | EXACT (8 method rows across methods/caps) |
| depth=2 neighborhood | 7 | 1 | EXACT |
| City-scale (6268 roads) | — | — | **Not executed** |

Not geographic generalization.

## 11. Memory measurements and limitations

- Peak tracemalloc recorded per worker row (n=1138).
- Median peak ≈ 40 KiB; max ≈ 101 MB (large F bands).
- Isolated RSS not separately instrumented beyond worker process + tracemalloc soft cap (2 GiB). Hard RSS kill depends on platform; wall-clock kill is hard.

## 12. Negative findings / unsuccessful experiments

1. Exact certified equal-service performance does **not** beat demand-driven / index on confirmatory holdouts.
2. Dynamic certification does **not** beat selective-class exact baselines (demand/index).
3. No fully persistent dynamic certificates (bound tables rebuilt).
4. Compression remains disabled.
5. Casablanca evidence remains tiny neighborhoods.
6. Large-graph “state sparsity” must not be marketed as full construction avoidance.

## 13. Gate decisions

| Gate | Decision | Evidence |
|---|---|---|
| **G2** | `ITERATE` | Exact service slower than demand; KC/tol/capped still useful; validity PASS |
| **G3/G4** | `ITERATE` | Dynamic > static cert only; loses to demand/index |
| **G5** | `COMPLETE_NO_GO_CLAIM` | Campaign completed under protocol; **no performance GO** |

## 14. Paper contribution recommendation

Scientifically defensible contribution centers on:

1. **Exact finite-model certification services** (exact / known-charge / tolerance) with independent evidence verification.
2. **Equal-service accounting** and honest negative exact-speedup evidence.
3. **Seeded dynamic maintenance** as a correctness/reuse mechanism (not a lifecycle performance win vs demand).
4. Optional characterization of expansion sparsity on large **preconstructed** graphs — carefully scoped.

**Not defensible:** top-tier performance paper claiming exact-mode speedups over strong demand/index baselines on this evidence.
