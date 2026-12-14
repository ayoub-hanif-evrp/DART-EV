# Phase 0–1 acceptance report (STOP gate)

**Branch:** `research/dart-ev-flagship`  
**Base:** `6371292` on `main`  
**Pilot wall time:** 842.5 s (~14.0 min) within authorized 2 h  
**Certified diagnostic:** **skipped** — existing confirmatory already shows no equal-service GO; no new cert architecture

---

## Phase 0 — correctness gate: **PASS**

| Item | Result |
|---|---|
| Theory note | `docs/flagship/THEORY.md` |
| Snapshot A→B→A digest defect | **Confirmed and fixed** (revision excluded); tests green |
| Selective dirty exposure | `OnlineGraphMaintainer.update` returns `dirty` |
| Outage `not_computed` | Fixed + tested (`f=0` premium 0) |
| Archive wrapper | `ARCHIVE_INTEGRITY=PASS` (146/146); `LIVE_DIVERGENCE=PRESENT` (expected) |
| Targeted tests | `test_snapshot_cache`, `test_15a_outage`, `test_selective_demand` PASS |

---

## Phase 1 pilot — development only (not holdouts)

Methods (matched thresholds): index-topk, index-rebuild, demand-maintained, selective-demand, snapshot-cache(8).  
Casablanca local archives used. **0 threshold mismatches** on all 8 rows.

| Workload | idx (ms) | rebuild/idx | demand/idx | selective/idx | snapshot/idx |
|---|---:|---:|---:|---:|---:|
| larger_exposed_U2 (100 rev) | 1200 | **4.38×** | **13.43×** | **3.46×** | 42.4× |
| mixed_local_broad | 26665 | 1.04× | 1.47× | 1.28× | 4.69× |
| nonrepeating_local_U1 | 715 | **0.77×** (rebuild faster) | 13.86× | **1.00×** | 78.9× |
| reopen_and_noop_short (20) | 1024 | 1.26× | 2.93× | 1.24× | 13.2× |

Raw: `results/flagship/pilot/`.

### Answers to Phase 1.5 questions

1. **Non-repeating vs strong caches?** On progressive non-repeating local edits, index does **not** beat rebuild; selective ≈ index. On **repeating** U2, index beats selective (~3.5×) and demand (~13×). Advantage is **regime-dependent**, larger than 2-repeat timing noise on U2.
2. **Distinguishable from prior work?** Yes as exact signed-sample distinct-site threshold maintenance (lit brief; ICDE 2026 full text not retrieved).
3. **Workload sensitivity?** Broad/mixed shrinks margins; non-repeating favors rebuild; repeating local favors index amortization of queries after cheap repair.
4. **Second network?** Acquisition plan only (`NETWORK_ACQUISITION_PLAN.md`); no download.
5. **Certified diagnostic?** Not worth further optimization in this plan — keep secondary/future.

---

## Decision

### **`GO_TO_CONFIRMATORY`**

Proceed to a **small stratified holdout** after explicit author authorization. Claim shape: *workload-dependent exact incremental indexing advantage under repeating localized revisions against strong exact baselines*, with honest negatives for broad/non-repeating regimes.

**Not** `NO_GO_PERFORMANCE` — U2 vs selective remains material.  
**Not** automatic cert flagship.

### Blockers / limits

- Snapshot cache still digest-heavy (revision memo added post-pilot; not re-timed).
- 2 timing repeats only; development seeds.
- Single network unless InTAS authorized.
- No Phase 2 execution in this stop.

### Ask

Authorize Phase 2 freeze (and optional InTAS download) or request `ITERATE_SMALL_FIX` (e.g. snapshot digest profiling re-pilot).
