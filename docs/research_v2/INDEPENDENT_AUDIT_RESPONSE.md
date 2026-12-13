# Independent audit response — STEP 14R-A

**Trigger:** Independent review of checkpoint `b12b92c`  
**Decision:** Defer `confirmatory-v1` execution; preserve frozen protocol and all pilot deposits.  
**Substep:** 14R-A `PASS` (correctness + timing-contract repairs; no new large experiments)

## A1. Source-code concern adjudication

| # | Concern | Verdict | Evidence / fix |
|---|---|---|---|
| 1 | `model_digest` collision (counts-only) | **Confirmed** | Different arc samples shared digest pre-14R-A → `identity.py` topology schema v2 |
| 2 | `request_digest` incomplete / unchecked | **Confirmed** | Missing caps/units; checker did not verify → full binding + checker reject |
| 3 | Missing witnesses for finite uppers (EXACT/TOLERANCE) | **Confirmed** | Checker now requires witness threshold matching finite `U` on certified statuses |
| 4 | Duplicate / out-of-range rank indices | **Confirmed** | Rank index validation added |
| 5 | Known-charge `battery`/`j` vs request | **Confirmed** | Checker binds `claim.known_charge` to request block |
| 6 | Infinite/omitted lower with finite `R*` | **Confirmed** | Checker rejects `lo is None` when `R*` finite |
| 7 | Inconsistent tolerance / exact flags | **Partial** | `tolerance_met` with missing bounds rejected; nested L/U warnings retained |
| 8 | Stale certificates after graph edits | **Confirmed** (already) | Topology digest + revision checks; regression strengthened |
| 9 | Non-minimal upper witnesses | **Partial** | Minimality required on replay; `witness_kind` distinguishes exact vs feasible |
|10 | `full_direct` inside cert dynamic query timer | **Confirmed** | Moved to post-batch `oracle_validate_exact_thresholds` |
|11 | Dynamic pilot bypasses `apply_revision` | **Confirmed** | `DynamicCertifiedSession.on_graph_revision()` used after shared `graph.apply` |
|12 | `repeated_query_fraction` ineffective | **Partial** | Repeat segment counted; true multi-parameter diversity still limited at fixed `k=2` |
|13 | Unequal timing (oracle / checker / serialize) | **Partial** | Static cert splits solve/serialize/checker; oracle outside timers for all methods in panel |
|14 | Median uses upper-middle on even *n* | **Confirmed** | `conventional_median` (avg of two middles) |
|15 | Index/demand validity always `True` | **Confirmed** | Oracle validation added for exact synthetic rows |
|16 | `GraphReferenceModel` hidden full graph | **Rejected as 14R-A defect** | Documented limitation; **14R-B** addresses implicit fine grid |

## A2. Certificate soundness repairs

- **Identity schema v2** (`src/dart_ev/certified/identity.py`): topology-inclusive `model_digest`; canonical `request_digest`.
- **Format:** `dart-ev-cert-v1` retained with new field `identity_schema: 2` (migration note below).
- **Checker** (`certificate_checker.py`): request validation, digest binding, rank/witness/kc rules per A2 list.
- **Witness obligation:** `witness_kind` ∈ `{exact_minimal, feasible_upper}` in serialized certificates.

**Migration:** Certificates produced before 14R-A used weak digests; re-solve and re-check required. Format string unchanged; `identity_schema` marks binding generation.

## A3. Benchmark timing corrections

- **`timing_contract.py`:** conventional median + timing field vocabulary.
- **`static_pilot.py`:** equal-service fields (`cert_serialize_ms`, `total_service_ms`, `oracle_validation_ms`); oracle outside method timers; deposited G2 summaries **unchanged** but marked `REQUIRES_RERUN`.
- **`dynamic_pilot.py`:** `on_graph_revision`; oracle outside query timer; conventional median.

Historical files `results/v2/static_pilot/summary.json` and `results/v2/dynamic_pilot/summary.json` are **preserved** with claim-matrix status `REQUIRES_RERUN` for timing comparisons.

## A4. Verification

| Check | Result |
|---|---|
| `tests/test_audit_14ra.py` | PASS |
| Certificate / solver / dynamic suites | PASS |
| `verify_dart_ev_v1_archive.py` | PASS |
| `verify_v2_manifest.py` | PASS |
| New confirmatory / pilot reruns | **Not launched** |

Receipt: `results/v2/audit_14ra/receipt.json`

## Gate status after 14R-A

| Gate | Status |
|---|---|
| G2 / G3 / G4 (pilot evidence) | Still `ITERATE` on **historical** pilot rows; timing claims need rerun |
| 14R-A correctness audit | `PASS` |
| 14R-B | **Not authorized** |
| confirmatory-v1 | **Deferred / frozen / not executed** |

## Remaining limitations

- Pilot median tables not recomputed (by design this substep).
- Dynamic query diversity beyond repeat segment still narrow at fixed `k`.
- Checker evidence mode no longer requires unconditional `full_direct` (14R-D `PASS`); oracle mode retained for tractable sandwiches.
- Implicit fine-grid model implemented (14R-B `PASS`); complete exact may still expand full reachable component.