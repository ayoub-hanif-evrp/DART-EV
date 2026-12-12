# Reference service contract (STEP 02)

**Version:** `dart-ev-reference-service-v1`  
**Scope:** finite time-expanded DAG model of original DART-EV  
**Status:** baseline for DART-EV-Cert; does not claim continuous-time or on-road safety

## Units and domain

- Resource domain: integers in `[reserve, capacity]` plus mathematical infinity (sentinel `None` / omitted site).
- Application Casablanca ticks: 0.1 Wh (10 ticks/Wh). Schema v1 CLI may use opaque integer grids; never silently reinterpret `_wh` field names.
- Time: fixed absolute issue/deadline grid; every arc strictly advances the layer.
- Ordered signed energy samples; after each sample `b ← min(C, b − d)` and require `b ≥ r`.

## Tie and identity policy

- Ranked **values** must agree exactly across exact methods.
- At equal thresholds, retained **site IDs** may differ among valid alternatives.
- A retained site’s reported threshold must equal that site’s true per-site requirement on the reference model.
- Distinct sites are physical destination IDs, not connector counts or terminal-state IDs.

## Services

| Service | Exact methods that provide it | Output |
|---|---|---|
| `rank_thresholds` | index-topk, index-rebuild, index-allsite (truncated to k), demand-driven, forward | Ordered list of up to k `{site, threshold}`; status `ok` or `insufficient_sites` |
| `thresholds_witnesses` | same | As above plus replayable witness arc IDs per retained site |
| `known_battery` | forward (and adapters exposing it); others via thresholds | At battery `b`: whether ≥ j distinct sites are feasible; optional witnesses |
| `battery_sweep` | forward / adapters | Status per prescribed battery level |

Approximate `menu-physical` returns the same shapes with `exact=False` and may overestimate thresholds.

## Empty / unreachable / resource limits

- Fewer than k reachable sites → `insufficient_sites` (finite returned ranks still exact).
- Unreachable site → omitted (mathematical +∞), not a fabricated finite threshold.
- `ResourceLimit` / `IndexLimit` are **exceptions**, distinct from the `unreachable` / insufficient query statuses.
- Caps never prove mathematical unreachability.

## Witness obligations

A witness at reported threshold `τ` for site `s` must:

1. follow legal outgoing arcs from the query source;
2. arrive at a state where `s` is terminal-eligible;
3. keep charge in `[r, C]` after every sample when started at `τ`;
4. fail the site (when `τ > r`) at starting charge `τ − 1` under the independent forward reachability check.

## Comparator roles (baseline)

| Comparator | Role | Independence note |
|---|---|---|
| `forward_oracle.forward_thresholds` | Exhaustive SOC × forward reach | No Inverse / Index (release-locked module unchanged) |
| `path_oracle.path_enumeration_thresholds` | Enumerate DAG paths + price | No Inverse / Index (STEP 02 addition) |
| `reference.full_direct` | Direct reverse DP per site | Uses `reverse_steps`, not compiled Inverse / Index |
| `Index` (topk / all-site) | Optimized exact engine under test | Not an oracle for itself |
| `DemandDrivenBackward` / `ForwardModel` | Exact service comparators | May share energy algebra; checked against oracles |
| `SelectiveDemandCache` / `BoundedSnapshotCache` | Fair baselines (STEP 04) | Must match reference values; no Index-row reuse; see `BASELINE_HARNESS.md` |

## Environment pins (observed at STEP 02)

Documented in `results/v2/baseline_oracle/environment.json` at freeze time (Python, package version, platform). Reproduction commands remain those in `docs/reproducibility.md`.
