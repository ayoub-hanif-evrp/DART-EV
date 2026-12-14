# STEP 16D — Independent final audit (skeptical referee)

**Audit type:** Author-executed structured self-audit against deposited evidence.  
**Not** third-party independent replication. Disclose accordingly.

**Artifact branch:** `main`  
**Scope docs:** `PAPER_SCOPE_v2.md`, `G5_DECISION.md`, `CLAIM_EVIDENCE_MATRIX.md`

## Referee questions

| Question | Finding |
|---|---|
| Does the strongest claim hold vs closest prior work and strongest equal-service comparator? | Strongest **defensible** claim is finite-model certification + checked evidence + honest negative vs demand/index. It holds. A top-tier exact speedup claim would **fail** against demand/index (median service ratio ≈0.026). |
| Dependence on repetitive forecasts / unequal timing / weak baselines? | Confirmatory uses timing-v2-h1 equal-service accounting and matched methods. Historical unequal-service speedups remain `INVALIDATED`. |
| Hypothetical sites / single network? | Compression panels use hypothetical site inflation (disclosed). Confirmatory uses synthetics + tiny Casablanca neighborhoods + synthetic_external_v1. Not multi-city field generalization. |
| Bounds independently checked? | Evidence checker default; 0 validity failures on 1138 confirmatory rows. Tiny oracles for outage identity (19/19). |
| Resource failures visible? | 15 capped `RESOURCE_LIMIT` rows deposited; not dropped from denominators silently. |
| Manuscript matches artifact version? | `paper/MANUSCRIPT.tex` rewritten to v2 macros (`manuscript_values_v2.tex`); stale F01_method / GateResult macros removed. |

## Final claim / evidence snapshot

| Claim | Status | Locus |
|---|---|---|
| Exact/KC/tolerance certification with evidence check | `SUPPORTED` | confirmatory A–F; checker tests |
| Exact cert beats demand/index (equal service) | `REJECTED` | SCIENTIFIC_REPORT §6–8 |
| Dynamic cert beats static cert | `SUPPORTED` (narrow) | panel C medians 33.7 vs 38.1 ms |
| Dynamic cert beats demand/index | `REJECTED` | panel C |
| Outage identity $R_{(k+f)}$ | `SUPPORTED` | step_15a validation |
| City-scale Casablanca outage maps | `NOT_EVALUATED` | inventory note only |
| Physical safety / calibrated buffers (15B) | `BLOCKED` | step_15b STATUS |
| Ready for top-tier performance submission | `NO` | G5 COMPLETE_NO_GO_CLAIM |

## Unresolved issues

1. G2/G3/G4 remain `ITERATE` — no performance GO.
2. Casablanca confirmatory scope = neighborhoods (3–7 roads).
3. Bound compression disabled; no construction-avoidance claim.
4. STEP 15B blocked: no sealed independent calibration corpus.
5. Archive member hashes: **146/146 PASS** after CRLF repair. Live originals for evolved files (`.gitattributes`, `paper/MANUSCRIPT.tex`, `paper/references.bib`, master prompt) diverge from freeze snapshots — expected; verifier still reports FAIL on that live-compare clause.
6. Repository license / DOI unset (author decision).
7. TeX PDF rebuild: **not performed** (`pdflatex` not on PATH).
8. Self-audit ≠ external replication.

## Verdict

**Manuscript and replication package are aligned with evidence for a certification-service paper with honest negatives.**  
**Not** cleared for a performance-flagship journal claim. Submission readiness is **conditional** on author license/DOI choices and optional external review.
