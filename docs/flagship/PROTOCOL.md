# Proposed Phase 2 confirmatory protocol (NOT FROZEN — awaiting auth)

## Scientific decision from Phase 1

**`GO_TO_CONFIRMATORY`** — with workload-scoped claims (not universal speedup).

Rationale: repeating localized U2 retains a large, threshold-exact advantage over maintained demand **and** selective demand. Mixed/broad and non-repeating regimes show rebuild/selective closing or reversing the gap — exactly the characterization a journal paper needs. Snapshot cache is not a competitive primary baseline until digest cost is controlled (memoization added; not re-piloted).

## Proposed compact design (adjust before holdout access)

| Item | Proposal |
|---|---|
| Networks | Casablanca only unless InTAS download authorized |
| Strata | (1) repeating local U2-like; (2) non-repeating local; (3) mixed local/broad; (4) short/reopen-noop contrast |
| Traces | 6 independent holdout traces/stratum (seed namespace `flagship-h2-*`) |
| Revisions | 100 for long strata; prefix curves 1/5/10/25/50/100 |
| Methods | index-topk, index-rebuild, demand-maintained, selective-demand, snapshot-cache (budget 8; revision-memoized digest) |
| k / horizon / grid | 2 / 300 s / 5 s |
| Origins | 4 primary; sensitivity 1 and 8 on subset |
| Timing repeats | 2 fresh-process (acknowledge limit) |
| Est. jobs | 1 net × 3 long strata × 6 traces × 5 methods × 2 reps ≈ 180 long + short contrast ≈ **≤220** lifecycle executions |
| Est. wall | ~3–5 h on this machine (Phase 1 U2 ~1.2 min/rep with 5 methods); refine after auth |
| Caps | 2 GiB soft RSS target; 180 s city lifecycle timeout; fail closed on threshold mismatch |

Exact freeze checksums, manifests and seeds produced only after author authorization — not at launch.
