# Resource and temporal envelopes — STEP 07

**Document id:** `dart-ev-cert-envelopes-v1`  
**Depends on:** `proofs/certification_static.md`, `src/dart_ev/certified/resource_envelopes.py`  
**Default solver policy:** still `baseline` (Step 06 ablation). `site_time` is an opt-in candidate.

---

## 1. Compact optimistic Inverse envelope (07A)

### Construction

For a finite family of Inverse maps
`F_a(q)=max(f_a, q+h_a)` if `q≤c_a`, else `∞` (empty-domain variants excluded):

\[
f_\downarrow=\min_a f_a,\quad
h_\downarrow=\min_a h_a,\quad
c_\uparrow=\max_a c_a,
\qquad
F_\downarrow(q)=\begin{cases}
\max(f_\downarrow,\,q+h_\downarrow) & q\le c_\uparrow,\\
\infty & \text{otherwise.}
\end{cases}
\]

If every variant is infeasible, `F_↓≡∞` (empty domain).

### Proposition E1

For every represented feasible variant `a` and every `q∈[r,C]∪{∞}`,
`F_↓(q) ≤ F_a(q)` in the extended order.

*Proof.* `F_↓(∞)=∞`. If `F_a(q)=∞`, the claim holds. If `F_a(q)` is finite, then `q≤c_a≤c_↑`, so `F_↓` is finite or larger; and
`max(f_↓,q+h_↓)≤max(f_a,q+h_a)` because `f_↓≤f_a` and `h_↓≤h_a`. ∎

Finite outputs use the same integer Inverse representation; empty domain uses `cutoff < reserve` as in `Inverse.compile`.

### Non-claims

- Parameters may never coexist on one concrete arc — **lower bound only**.
- Not a witness transform; not a novelty claim; pointwise min of maps is tighter but `O(|variants|)` per evaluation.

### Coverage for use in certification

Using `F_↓` in place of each `F_a` when pulling optimistic child labels yields a **weaker or equal** lower bound (more optimistic). Soundness follows from E1 and monotonicity of mins. It does **not** replace exact Inverse on fully evaluated real arcs used for upper witnesses.

---

## 2. Site-time frontier filter (07B, simplest safe improvement)

### Construction

At unexpanded frontier state `v` with fine layer `ℓ(v)`:

\[
S(v)=T(v)\;\cup\;\{\,s\mid \exists\,w:\; s\in T(w)\land \ell(w)>\ell(v)\,\}
\]

where `T(·)` are fine-reference terminals. Optimistic labels remain requirement `r` for each `s∈S(v)`.

### Proposition E2

Every fine path from `v` to a terminal of site `s` ends at some `w` with `ℓ(w)≥ℓ(v)`. Because every arc strictly increases layer, if the path has positive length then `ℓ(w)>ℓ(v)`. If the path is empty, `s∈T(v)`. Hence any reachable `s` lies in `S(v)`. Omitting sites outside `S(v)` cannot exclude a truly reachable site → lower soundness preserved (Prop. F1 with a smaller optimistic set).

### Explicitly out of scope here

- Coarse time quotients / cyclic blocks (C1, C9).
- Net-energy or unsigned shortest-energy heuristics (C2).
- `grid_geometry` spatial exclusions unless the fine clock matches (optional later; not default).

---

## 3. Candidate comparison protocol (07C)

| Candidate | Role |
|---|---|
| `baseline` | Step 06 minimal-safe all-inventory frontier |
| `site_time` | E2 filter |
| envelope library | Property-tested; available for abstract variant families / STEP 10 |

Paired smoke metrics: expansions, movements, iterations, wall time, rank-1 `U−L` gap on partial budgets, final exact agreement with `full_direct`.

**Promotion rule:** do not change the default away from `baseline` unless smoke shows clear expansion/gap wins **and** oracle sandwiches remain green. Negative or mixed findings are retained in the ledger.
