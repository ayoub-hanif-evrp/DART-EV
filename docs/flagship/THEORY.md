# Flagship theory note — exact incremental top-k accessibility

**Status:** paper-ready proof sketch aligned to `src/dart_ev/incremental/`  
**Units:** integer battery ticks as in the active model (historical Casablanca releases commonly use 10 ticks/Wh); `_wh` field names are tick quantities unless a conversion is stated.  
**Scope:** finite time-increasing DAG. No charging actions, queues, fleet EVRP, continuous-time exactness, or live station operation.

## 1. Model

- **State** `x=(v,t)` with discrete times up to absolute deadline `D`.
- **Arcs** advance time strictly; each carries an ordered signed integer sample tuple.
- **Battery update** for demand `d`: `b' = min(C, b-d)` iff `b-d ≥ r`; else infeasible.
- **Physical site ID** `s` (not a connector count). Terminal eligibility marks states where `s` may be accepted.
- **Allowed initial energy** domain `[r,C]`. Infinity (`INF`/`None`) denotes impossibility.
- **Rank** `R_{(j)}(x)` = `j`-th smallest finite distinct-site threshold at `x`, else `INF`.

## 2. One-sample inverse and compact composition

For finite `q ∈ [r,C]`, `min(C,b-d) ≥ q` iff `b ≥ max(r, q+d)` and that value `≤ C`; else `INF`.

**Compact form** (`Inverse`): parameters `(shift, floor, cutoff)` such that
`requirement(q) = max(floor, q+shift)` if `q ≤ cutoff`, else `INF`.
Composition prepends samples in reverse order exactly as `_compile_inverse` in `energy.py`. Empty domain is represented by `cutoff < reserve`.

## 3. Backward recurrence and distinct-terminal top-k

Per-site recurrence (decreasing time): terminal value `r` if eligible else `INF`; otherwise min over outgoing transforms of child labels. Exact by induction (Prop. 2 / docs/theory.md).

**Top-k truncation** (Theorem 1): retaining the `k` smallest distinct-site labels at each state preserves the `k` order statistics and exact values for retained sites. Omitted finite candidates cannot improve the `k` thresholds. Equal-threshold ties broken by site ID among current candidates; omitted site IDs are **not** certified unreachable beyond the retained set. Numerical ranks are not an identity-set uniqueness certificate.

## 4. Exact incremental repair

Validate batch; mutate arcs/terminals; mark dirty sources and changed terminals; process in decreasing time with signature stopping (`Index.apply`). Newly reachable states require registration before repair (online maintainer). No-op batches leave labels unchanged. Removals and rewiring covered by dirty propagation. **No** claim that a traffic slowdown is monotone worsening of all thresholds (samples/paths may change non-monotonically under saturation).

Witnesses reconstruct against **current** child labels by site.

## 5. Complexity (actual implementation)

| Component | Cost sketch |
|---|---|
| Graph generation | Field/template expansion; not part of pure Index math |
| Index rebuild | `O(Σ_x B_x log(1+k))` with `B_x ≤ k·d_x + t_x` |
| Repair | Work on recomputed rows `R`; outgoing movement work `A_R`; queue/`O(|R| log|R|)` |
| Query | `O(k)` label read; witness walks path length |
| Update discovery | May scan affected causal region / full reconcile on broad change — **not** claimed sublinear end-to-end |
| Label storage | `O(Nk)` retained labels; excludes graph metadata |

Worst case repair equals rebuild. No output-sensitive end-to-end guarantee when discovery scans the model.

## 6. Label-count identity

When every state stores exactly its finite distinct-site thresholds (all-site mode) truncated display uses `L_k = Σ_x min(k, S_x)` with `S_x` = finite sites at `x`. Historical compact aggregates may lack per-state `S_x`; identity verified on small fixtures / new cases, not every historical row. Label counts ≠ RSS.

## 7. Outage reduction

Under known deletion of ≤ `f` distinct sites with unchanged roads/costs:
`R_outage(k,f)=R_{(k+f)}`, `ΔR=R_{(k+f)}-R_{(k)}` when both finite.
Statuses: finite premium `ok`; missing baseline → undefined / infinite baseline; missing outage rank → insufficient sites; too few **supplied intervals** → `not_computed` (not site insufficiency). `f=0` recovers ordinary ranks (`ΔR=0` when exact).

## 8. Non-claims

Continuous-time exactness; live charger availability; route-disjointness; correlated outages; operational safety; universal speedup; certified solver as flagship without separate evidence.
