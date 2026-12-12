# Static certification method — proof draft (STEP 05 / Gate G1)

**Document id:** `dart-ev-cert-static-proof-v1`  
**Status:** coherent proof **draft** for implementation design (STEP 06). Not a machine-checked theorem.  
**Depends on:** `docs/research_v2/PROBLEM_CONTRACT.md` (`dart-ev-cert-problem-v1`), `docs/theory.md` (Prop. 1–2, Thm. 1), `docs/model_contract.md`  
**Design narrowing (normative for v1):** certify against the **fine** reference DAG `G*` by **lazy fine-grid materialization**. Do **not** treat arbitrary time-coarsened quotients as certified lower/upper envelopes until a separate coverage proof exists (see §5 counterexamples C1, C9).

---

## 0. Assumptions (trusted computing base)

| Id | Assumption |
|---|---|
| A1 | Fixed forecast revision `θ`, deadline `D`, capacity `C`, reserve `r`, integer energy ticks; `G*(θ,D)` is a finite DAG with strict time advance on every arc. |
| A2 | Arc requirement maps `F_a` are the exact reverse sample compositions of Prop. 1 in `docs/theory.md` (equivalently `Inverse.requirement` on the integer domain). Each `F_a` is monotone on `[r,C]∪{∞}` and preserves `∞`. |
| A3 | Terminal contribution `T_s(v)=r` iff `s` is eligible at `v`, else `∞`. Sites are physical destination IDs. |
| A4 | True per-site thresholds `R*_s(v)` satisfy the all-site recurrence of Prop. 2 / PROBLEM_CONTRACT §1.4 on fully materialized `G*`. |
| A5 | Query services A/B/C and status vocabulary are those of PROBLEM_CONTRACT §2–3. Tie policy: ranked **values** are obligations; retained **identities** may differ among valid alternatives. |
| A6 | An **upper witness** is a finite legal fine path (real arcs only) with independently evaluated minimum starting resource via forward sample replay (or an equivalent validated feasible upper bound with that distinction stated). |
| A7 | Resource caps / timeouts yield `RESOURCE_LIMIT` / `UNRESOLVED`, never `CERTIFIED_UNREACHABLE`. |
| A8 | Optional spatial layer bounds from `OnlineFootprint.grid_geometry(step)` are used for **site exclusion** only when proved admissible under the same fine clock and terminal rules as `G*` (see Prop. F2). |

**Explicit non-claims:** continuous-time optimality; stochastic top-k; multidimensional resource dominance; that this draft is verified software; novelty of profiles / DDD alone.

---

## 1. Two-sided bounds (05A)

### 1.1 Per-site envelopes

For each site `s` and request state `x`, maintain extended-order values

\[
L_s(x)\le R^*_s(x)\le U_s(x)\in[r,C]\cup\{\infty\}.
\]

**Soundness obligations.**

- **Lower:** every potentially feasible fine reference route to `s` from `x` is represented in the relaxation that produces `L_s` (no omitted legal alternative that could require less charge). Equivalently: `L_s(x)\le R^*_s(x)`.
- **Upper:** if `U_s(x)<∞`, there exists an A6 witness for `s` whose independently evaluated starting resource is `≤ U_s(x)`. Hence `R^*_s(x)≤ U_s(x)`.

### 1.2 Order statistics (no identity coupling)

Let `{L_s}` and `{U_s}` be families over the finite site universe `S`. Define order statistics by sorting **values** (with `∞` last):

\[
L_{(1)}\le L_{(2)}\le\cdots,\qquad
U_{(1)}\le U_{(2)}\le\cdots,\qquad
R^*_{(1)}\le R^*_{(2)}\le\cdots.
\]

**Proposition O1 (order-statistic sandwich).**  
If `L_s ≤ R^*_s ≤ U_s` for every `s`, then for every rank `j`,

\[
L_{(j)}\le R^*_{(j)}\le U_{(j)}.
\]

*Proof.* Among any `m=|S|` numbers, the `j`-th order statistic is monotone in each coordinate under the product order with `∞` last: increasing any coordinate cannot decrease the `j`-th smallest. Compare the vectors `(L_s)` and `(R^*_s)`: each coordinate of `L` is ≤ the corresponding coordinate of `R^*`, so `L_{(j)}≤ R^*_{(j)}`. Likewise `R^*_{(j)}≤ U_{(j)}`.  
**Note:** this does **not** identify which site realizes rank `j` on the lower side with which site realizes it on the upper side.

### 1.3 Service criteria

**Known-charge (Service C).** Fix `b∈[r,C]` and `j≥1`.

- If `b < L_{(j)}`, then `b < R^*_{(j)}`: certified **insufficient** for `j` distinct alternatives.
- If `b ≥ U_{(j)}` and `U_{(j)}<∞`, then `b ≥ R^*_{(j)}`: certified **feasible** (≥ `j` witnessed distinct sites under A6 for the upper envelope construction).
- Otherwise: `UNRESOLVED`. Invalid `b`: `INVALID_BATTERY`.

**Exact ranked vector (Service A).** Rank `j` is exact when `L_{(j)}=U_{(j)}∈[r,C]` or when `L_{(j)}=∞` (certified missing). Equality at rank `k` alone does **not** certify ranks `<k`.

**Tolerance (Service B).** Rank `j` is `ε`-certified when `U_{(j)}<∞` and `U_{(j)}−L_{(j)}≤ε` (ticks). Do not form `∞−∞` or `∞−L`. Finite `L` with `U=∞` under budget → `UNRESOLVED`.

**Site-set certificate.** For nonempty `K⊂S`, a **sufficient** strict separation condition is

\[
\max_{s\in K} U_s \;<\; \min_{s\notin K} L_s.
\]

Then every site in `K` has true threshold strictly below every site outside `K`, so the set of the `|K|` cheapest sites is exactly `K` when all compared values are finite as required. **Ties:** if equality of bounds would allow multiple valid sets, do not claim unique identities; report value certificates only, consistent with A5.

**Proposition O2 (exact top-k from rank-wise equality + witnessed uppers).**  
Suppose there are `k` distinct sites `s_1,…,s_k` with finite upper witnesses `U_{s_i}`, and for every rank `j≤k` one has `L_{(j)}=U_{(j)}=τ_j<∞`. Then:

1. `R^*_{(j)}=τ_j` for each `j≤k` (by O1).
2. Each retained witnessed site `s` returned with value `τ` satisfying `R^*_s=τ` must be argued **per site**: `R^*_s≤ U_s=τ` from the witness, and if `R^*_s<τ` then some other combination of `k` true thresholds would contradict the already-certified order statistics (same argument as Thm. 1’s per-site clause in `docs/theory.md`, applied to the true vector bounded by the certified rank values).  
3. If fewer than `k` sites are reachable (`R^*_{(k)}=∞`), exactness requires `L_{(k)}=∞` (not a resource cap).

**Approximate ranks do not imply per-site `ε`.** Expose per-site intervals `(L_s,U_s)` separately when needed.

---

## 2. Lazy frontier relaxation (05B)

### 2.1 Materialized subgraph

Let `H=(V_H,A_H)` be a materialized subgraph of `G*` with:

- **Expanded** states: every legal fine outgoing transition and every terminal eligibility flag present in `G*` is included in `H` (or every omission is explicitly charged to the frontier relaxation — sampling a subset of out-edges is **forbidden** as a lower-bound construction).
- **Frontier** states: reached by a real arc from an expanded/frontier predecessor but not yet expanded.
- **Unreached** states: ignored until discovered by expansion.

### 2.2 Upper-bound graph

Define `U`-computation using **only** real evaluated states, legal arcs in `A_H`, and valid terminals. No virtual frontier edge may appear in an A6 witness. A coarse-grid sketch may **seed** a candidate path only after successful fine-reference replay; failed replay contributes **no** upper bound.

### 2.3 Lower-bound frontier (minimal safe version)

For each unexplored frontier state `v`, attach **optimistic virtual terminal options**:

- **Minimal safe rule (v1 default):** for every site `s` that is eligible **anywhere** in `G*` before `D` (or, cheaper to implement and still safe: every site in the inventory), allow a virtual label of requirement `r` at `v`, merged by site.  
  Rationale: true continuation from `v` cannot require less than `r` at a terminal, and may require more; underestimating continuation only lowers (or preserves) pulled-back requirements through monotone `F_a` (Prop. F1).

- **Optional tightening (Prop. F2):** exclude site `s` from `v`’s optimistic set only if an admissible reverse travel-time / layer bound proves no fine path from `v` can reach any terminal of `s` by `D`. Existing `OnlineFootprint.grid_geometry(step)` reverse nonnegative layer distances are admissible for the **same** fine step used by `G*` when connector floors and rounding match the live online construction (`docs/theory.md`, archived request-specific expansion). Using a coarser step than `G*`’s clock for exclusion is **out of v1** unless separately proved.

**Identity merge.** Virtual labels are **not** new site IDs. Multiple virtual contributions for the same `s` merge by taking the min requirement before top-k. Bitsets / lazy site sets are allowed iff they over-approximate the optimistic site set (never omit a site that the minimal safe rule would include) and merge before ranking.

### 2.4 Exact inverses on evaluated movements

On every real arc in `A_H`, use exact `F_a` / `Inverse` (A2). Do not substitute net energy.

### 2.5 Coverage argument

**Proposition F1 (frontier lower / material upper).**  
Fix `θ` and a materialized `H` constructed as above with the minimal safe frontier rule.

1. **Lower soundness.** Consider any fine path `π` in `G*` from query `x` to a terminal of site `s`. Let `v` be the first state of `π` that lies outside the expanded set (or the terminal if `π` stays inside). The prefix of `π` up to `v` uses only real arcs. Replacing the true suffix from `v` by an optimistic requirement `≥ r` that still allows site `s` (minimal safe rule) cannot **increase** the pulled-back starting requirement along the exact prefix, because each `F_a` is monotone and the optimistic suffix requirement is `≤` the true suffix requirement. Taking mins over alternatives preserves `L_s(x)≤ R^*_s(x)`. Distinct-site ranks then follow by O1. Unreachable `s` may still have finite `L_s` until expansion proves otherwise — that only delays `CERTIFIED_UNREACHABLE`, never false unreachability from a finite lower alone without `L_s=∞`.

2. **Upper soundness.** Any real path retained in `H` is a legal fine path; independent replay yields a valid `U_s`. Restricting to a subset of paths cannot create a spuriously **low** upper bound below `R^*_s`; it can only leave `U_s=∞` or a weakly worse finite upper. Hence `R^*_s≤ U_s` whenever `U_s` is finite via A6.

3. **Ranks.** Apply O1 to the per-site envelopes produced by the above constructions.

---

## 3. Refinement and termination (05C)

### 3.1 Progress rule

While the requested certificate is incomplete and no resource cap is hit:

1. Prefer expanding a frontier state that appears on an optimistic lower witness involved in an unresolved rank / known-charge / tolerance gap (deterministic tie-break: smaller state id, then smaller layer).
2. If that heuristic selects nothing expandable, expand the globally earliest (layer, id) remaining frontier state reachable from the query under real arcs (**fallback**).
3. Never re-expand an immutable fine state already expanded under the same revision `θ`.
4. Preserve coverage for alternatives not currently winning: expansion adds **all** out-edges and terminals (§2.1), not only the current optimistic top-k.

Each successful step either expands a new state or resolves a pending omitted transition. The frontier set of unexpanded but reached states is finite.

### 3.2 Termination

**Proposition R1.** On fixed finite `G*`, unrestricted refinement (no cap) terminates with either a valid completed certificate or a fully expanded reachable subgraph from `x`, at which point `L_s=U_s=R^*_s` for every relevant `s` (exact DP on the reachable component). Worst case: full reachable expansion.

**Proposition R2 (nested envelopes under expansion).**  
Implement bound updates so that when `H` grows by expansion, new lowers are computed as max(previous sound `L`, fresh relaxation lower) or by full recompute from the nested relaxation; new uppers as min(previous sound `U`, fresh witness upper) when still valid. Then for fixed `θ`, each `L_s` is nondecreasing and each finite `U_s` is nonincreasing. If a generator is not nested, **discard** stale bounds and recompute; version all rows by revision/`H`-epoch (STEP 10 will extend this).

**Resource caps.** Stopping early → `UNRESOLVED` or `RESOURCE_LIMIT`. Never emit `CERTIFIED_UNREACHABLE` from a cap.

---

## 4. Generalized resource theorem (05D)

**Theorem T1 (exact distinct-terminal top-k truncation).**  
Let `G` be a finite causal DAG. Let each arc map `F_a:[r,C]∪{∞}→[r,C]∪{∞}` be monotone and satisfy `F_a(∞)=∞`. Let terminals assign per-site values in `{r,∞}`. Define per-site `R_s` by the standard min-terminal / min-arc recurrence. At any state, retain the `k` smallest distinct-site values (break ties by a deterministic local rule). Then:

1. The multiset of the `k` smallest threshold **values** equals that of the full all-site vector (or the full finite prefix if fewer than `k` sites).
2. Every retained site’s value equals its true `R_s` (per-site exactness), under the child-correctness induction of Thm. 1 in `docs/theory.md`.
3. After a common monotone prefix map `F` applied to all child labels, the `k` distinct competitors remain **no worse** in value: omitted child sites cannot improve the parent’s `k` value multiset (same counting argument as Thm. 1).
4. **Ties:** deterministic local tie-breaks may change **which** site IDs are retained when several sites share a value; ranked values remain exact. Unique identity across methods is not required (A5).

**Witness-realizability (separate assumption W1).** Retained finite labels must point to a child label or terminal that realizes the recurrence so that a finite arc sequence can be reconstructed and independently replayed. Truncation proofs for **values** do not automatically construct witnesses without W1.

**Non-claims.** No arbitrary multidimensional dominance; no stochastic scenario-wise exact top-k; not a new general DP paradigm beyond this monotone scalar setting.

---

## 5. Counterexample catalogue (05E)

Each example is minimal. Expected reference behavior is stated explicitly. These are **failures of naive designs**, not of the v1 fine-frontier method when its assumptions hold.

### C1 — Coarse time rounding vs fine forecast bins

**Setup.** Fine step 1 s. Arc energy depends on traffic bin `[0,10)` vs `[10,20)`. Coarse step 10 s merges the departure into one node.  
**Fine:** departing at t=9 uses bin A with samples `(5,)`; threshold to site `s` is `r+5`.  
**Coarse:** same geographic hop priced with bin B samples `(1,)` → apparent threshold `r+1`, **or** with a worse merged sample `(9,)` → `r+9`.  
**Expected:** coarse graph can be **better or worse** than fine; neither direction is a bound without a separate coverage proof.  
**v1 rule:** do not certify coarse quotients as envelopes of the fine model.

### C2 — Net energy hides reserve breach

**Setup.** `C=9`, `r=3`, samples `(7,-7)`. Net sum 0.  
**Expected:** `reverse_steps` / Prop. 1 → infeasible (`∞`) from any start in `[r,C]` because the first sample breaches reserve.  
**Naive net-energy lower bound** would treat the arc as free and under-certify.

### C3 — Battery saturation discards regeneration

**Setup.** `C=9`, `r=3`, samples `(-7,7)`.  
**Expected:** regeneration clips at `C`; later demand can still force a high start or `∞` (Prop. 1 example in `docs/theory.md`).  
**Naive unbounded regeneration** underestimates requirement.

### C4 — Frontier omits a site / double-counts a site

**Omit:** frontier virtual set drops site `s` that is still spatially reachable → `L_s=∞` while `R^*_s<∞` → false `CERTIFIED_UNREACHABLE` / false known-charge insufficient.  
**Double-count:** two virtual labels for the same `s` treated as two distinct sites → false feasibility for `j=2`.  
**Expected under v1:** merge by site; never omit sites except via Prop. F2.

### C5 — Equal k-th bounds, unresolved earlier rank

**Setup.** `L_{(2)}=U_{(2)}=10` but `L_{(1)}=5`, `U_{(1)}=9`.  
**Expected:** rank 2 equality does **not** certify rank 1. Service A must leave rank 1 unresolved or continue refinement.

### C6 — Invalid upper witness (imaginary optimistic edge)

**Setup.** Upper path uses a frontier virtual edge that does not exist in `G*`.  
**Expected:** reject; contribute no finite `U`. Only A6 real replay counts.

### C7 — Ties with different valid site IDs

**Setup.** Sites `A`,`B` both have `R^*=5` at `x`; `k=1`.  
**Expected:** returning either `{A:5}` or `{B:5}` is valid; value vectors agree. Cross-method identity mismatch is not a defect.

### C8 — Resource-limited run ≠ unreachable

**Setup.** Expansion hits state cap with `L_{(1)}=4`, `U_{(1)}=∞`.  
**Expected:** status `RESOURCE_LIMIT` or `UNRESOLVED`, **not** `CERTIFIED_UNREACHABLE`.

### C9 — Abstract temporal block creates a cycle

**Setup.** Merge layers `t` and `t+1` into one supernode; fine arcs `u_t→v_{t+1}` and `v_t→u_{t+1}` become a 2-cycle in the quotient.  
**Expected:** fine model remains a DAG; cyclic solvers on the quotient are outside v1 certification. Prefer fine DAG + frontier suffixes.

---

## 6. Unresolved questions (tracked, not blockers for G1 v1)

| Id | Question | Disposition |
|---|---|---|
| Q1 | Tightest admissible Prop. F2 exclusions under live SUMO binning | Defer measurement to STEP 07/09; v1 may use minimal safe rule only |
| Q2 | Checker complexity for frontier coverage on large graphs | STEP 08; may require structural certificates |
| Q3 | Nested envelope implementation vs full recompute cost | STEP 06 choose simple sound option; profile later |
| Q4 | ICDE 2026 full text vs novelty wording | Unrelated to soundness; keep hypothesis stance |

---

## 7. Proof → test traceability (oracle plan for STEP 06+)

| Proposition / rule | Oracle / test plan | Suggested locus |
|---|---|---|
| O1 order-statistic sandwich | Synthetic `L,R,U` vectors; assert rank inequalities | `tests/test_cert_bounds.py` (STEP 06) |
| O2 / Service A exact ranks | Tiny graphs: refine until `L=U`; compare to `full_direct` / `path_oracle` / `forward_oracle` | STEP 06 acceptance |
| Service B tolerance | Stop early with `U−L≤ε`; check true `R*` in interval | STEP 06/09 |
| Service C known-charge | Sweep `b`; compare certified decisions to forward reachability | STEP 06 |
| F1 lower/upper on partial `H` | Expand prefixes of demo/tiny graphs; assert `L≤R*≤U` at every intermediate `H` | STEP 06 gate |
| F2 exclusions | Only if enabled: compare excluded sites to exhaustive reachability | STEP 07+ |
| R1 termination | Uncapped refine equals full demand/Index on tiny DAG | STEP 06 |
| R2 nesting | Monotone `L`↑ / `U`↓ across expansion epochs | STEP 06 |
| T1 truncation | Existing Thm. 1 tests + Index vs `full_direct` | already in suite; retain |
| C1–C9 regression guards | Explicit fixtures that naive buggy modes fail and v1 rejects/handles | `tests/test_cert_counterexamples.py` (STEP 06) |
| A7 resource cap | Force tiny cap → `RESOURCE_LIMIT`, not unreachable | STEP 06 |

Independent oracles remain those of STEP 02; the certified solver must not be its sole reference.

---

## 8. Gate G1 self-review checklist

| Item | Result |
|---|---|
| Key assumptions listed (A1–A8, W1) | Yes (§0, §4) |
| Stated guarantees have no known counterexample **under those assumptions** | Yes; C1–C9 target forbidden designs |
| Status / tie / witness semantics explicit | Yes (§1.3, A5–A7) |
| Coverage (F1) and termination (R1) argued for fine lazy materialization | Yes |
| Coarse-graph certification | **Out of scope** for v1 (narrowed) |
| Concrete oracle test plan | Yes (§7) |
| Ready to implement STEP 06 minimal solver under this draft | Yes |

**G1 decision:** `PASS` (draft accepted as implementation contract for fine lazy certification). Coarse-time certified relaxation remains **blocked** until a separate proof.
