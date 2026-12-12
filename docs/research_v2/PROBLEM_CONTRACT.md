# Problem contract — DART-EV-Cert reference model (STEP 03)

**Version:** `dart-ev-cert-problem-v1`  
**Depends on:** `SERVICE_CONTRACT.md` (`dart-ev-reference-service-v1`), live `docs/model_contract.md`  
**Status:** formal scope for Steps 04–11; **not** a claim that certified lazy refinement is already implemented

---

## 1. Finite reference model

### 1.1 Objects

Fix deterministic forecast revision identity `θ`, absolute issue/departure anchoring the grid, deadline `D`, capacity `C`, reserve `r`, and energy quantization. The **fine reference graph** is a finite causal DAG

\[
G^*(\theta,D)=(V,A),\qquad
\]

with states `v ∈ V` carrying every component needed for future transitions and resource costs (location, time layer, and any forecast-context required by the original DART-EV expansion). Do **not** merge states with incompatible velocity/location/forecast context.

- Time advances **strictly** along every arc (layer increases).
- No en-route waiting or charging unless separately modeled and proved (out of initial scope).
- Legal transitions and terminal eligibility match original DART-EV (`docs/model_contract.md`).
- **Initial research target** for the fine clock: **1 s** steps with **0.1 Wh** integer ticks (10 ticks/Wh) as in the Casablanca application contract. Coarser grids define **different** reference models when used as “exact”; they are not automatic bounds on the 1 s model.

### 1.2 Sites and terminals

- Site IDs are distinct **physical destinations**, not connector counts or terminal-state IDs.
- A site may appear at multiple states.
- At a valid eligible terminal for site `s`, the local threshold contribution is `T_s(v)=r`; otherwise `T_s(v)=+∞` (sentinel: omit / `None` as in existing code).
- Unavailable / disabled sites are ineligible.

### 1.3 Signed energy and inverse maps

Each arc carries an ordered tuple of signed integer samples. For a single sample `d` and downstream requirement `q ∈ [r,C] ∪ {∞}`:

\[
F_d(q)=\begin{cases}
\max(r,\,q+d) & \text{if }q\neq\infty\text{ and }q+d\le C,\\
\infty & \text{otherwise,}
\end{cases}
\qquad F_d(\infty)=\infty.
\]

Compose sample maps in **reverse** traversal order. Intermediate reserve and capacity saturation are mandatory. The compiled `(shift, floor, cutoff)` form (`Inverse`) may be used when proved equivalent to this composition on the integer domain.

### 1.4 Per-site recurrence and ranking

For each site `s`,

\[
R_s(v)=\min\Bigl(T_s(v),\;\min_{(v,w)\in A} F_{(v,w)}\bigl(R_s(w)\bigr)\Bigr)
\]

on `G*`. Rank **distinct-site** thresholds at a query state `x`:

\[
R_{(1)}(x)\le R_{(2)}(x)\le\cdots
\]

with missing ranks `+∞`. Ties: ranked **values** are unique obligations; retained **identities** may differ among valid alternatives (see service contract).

**Top-k truncation assumptions (not automatic novelty):** finite DAG; totally ordered scalar domain with infinity; monotone arc requirement maps preserving infinity; witness-realizability for retained finite labels. No automatic extension to vector resources or scenario-wise stochastic truncation.

### 1.5 Forecast revisions

A revision changes `θ` (arc samples, durations/rewires, terminal eligibility) while keeping `D`, `C`, `r`, and the absolute grid semantics fixed unless an explicit unsupported-change reset is declared. Unsupported changes to grid/deadline/capacity/origin semantics require rebuild or `UNSUPPORTED` status (Step 10).

---

## 2. Query services (certified interface)

All guarantees are **relative to `G*(θ,D)`**. They do **not** imply continuous-time optimality, forecast calibration, live charger availability, or on-road safety.

### Service A — Exact top-k thresholds (+ witnesses)

**Request:** state `x`, integer `k≥1`, optional witness flag.

**Exact answer** when, for every requested finite rank `j≤k`:

1. lower and upper certificates on rank `j` coincide at a finite value `τ_j`, **or** rank `j` is proved `+∞`;
2. each returned finite site `s_j` satisfies `R_{s_j}(x)=τ_j` (exact **retained-site** value, not merely a feasible witness cost of some other site);
3. if witnesses requested: each finite rank has a legal arc sequence independently replayable at `τ_j` ending at an eligible terminal for `s_j`, and failing at `τ_j−1` when `τ_j>r`.

Status: `EXACT` | `INSUFFICIENT_SITES` (fewer than `k` finite ranks, returned prefix still exact) | `RESOURCE_LIMIT` | `UNRESOLVED` (incomplete refinement).

### Service B — Certified approximate rank thresholds

**Request:** `x`, `k`, tolerance `ε≥0` in **ticks**.

For each required finite rank `j`, maintain `L_{(j)} ≤ R_{(j)} ≤ U_{(j)}` with:

- `L` sound for every potentially feasible fine reference route;
- finite `U` witnessed by a legal fine path with independently evaluated starting resource (or a validated feasible upper bound with that distinction stated);
- if `U_{(j)}−L_{(j)} ≤ ε` and `U_{(j)}<∞`, rank `j` is **ε-certified**.

**Do not** claim unique site identities or per-site `ε` guarantees from rank intervals alone. Site-set certificates use the separation condition in `proofs/certification_static.md` §1.3.

Status: `TOLERANCE_MET` | `UNRESOLVED` | `RESOURCE_LIMIT` | `CERTIFIED_UNREACHABLE` (when `L_{(j)}=∞`).

### Service C — Known-charge decision

**Request:** `x`, battery `b∈[r,C]`, integer `j≥1`.

- If `b < L_{(j)}`: **certified insufficient** modeled charge for `j` distinct alternatives.
- If `b ≥ U_{(j)}` and `U_{(j)}<∞`: **certified feasible** (≥ `j` witnessed distinct sites).
- Otherwise: `UNRESOLVED`.
- Invalid `b`: `INVALID_BATTERY`.

---

## 3. Status vocabulary (normative)

| Status | Meaning |
|---|---|
| `EXACT` / `TOLERANCE_MET` / certified feasible| Completes the requested service on `G*` |
| `INSUFFICIENT_SITES` | Fewer than `k`/`j` reachable sites; not a resource failure |
| `CERTIFIED_UNREACHABLE` | Proved `R=∞` (or rank `∞`) under the reference model |
| `UNRESOLVED` | Refinement stopped without settling the claim |
| `RESOURCE_LIMIT` | Cap/timeout; **never** interpret as unreachability |
| `UNSUPPORTED` | Revision/request outside the proved dynamic fragment |
| `INVALID_*` | Ill-formed input |

---

## 4. Relationship to original DART-EV

| Artifact | Role |
|---|---|
| Original Index on fully built `G*` | Exact Service A baseline when the fine graph is materialized |
| `path_oracle` / `forward_oracle` / `full_direct` | Independent checkers (Step 02) |
| Proposed certified lazy refinement | **Research target** (Steps 05–11); must match Services A–C on `G*` |

---

## 5. Explicit non-goals (this contract version)

- Continuous-time certificates  
- Stochastic / robust scenario vectors as exact top-k  
- Rolling horizon with moving vehicle  
- Operational charger queues / live availability  
- Claiming novelty of profiles, DDD, or distance kNN alone  

---

## 6. Versioning

Changes to units, tie policy, terminal semantics, or service meanings require a new contract id (`dart-ev-cert-problem-v2`, …) and ledger entry in `DECISIONS.md`.
