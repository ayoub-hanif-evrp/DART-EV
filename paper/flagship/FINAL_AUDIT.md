# Final referee-style audit — flagship manuscript

## Checklist

| Question | Assessment |
|---|---|
| Is the research problem important and precisely defined? | **Yes** — exact distinct-site charge thresholds under finite time-expanded revisions. |
| Is the mathematical contribution differentiated? | **Partially strong** — integrated inverse algebra + top-k truncation + incremental repair is coherent; not claimed as first-ever vs Baum/Rajan ancestry. |
| Are correctness claims supported? | **Yes** — Phase 2 cross-checks + evidence-closure per-revision digests 30/30 + oracle subset 4/4. |
| Are strongest baselines fair? | **Yes with disclosures** — equal-service thresholds; fair snapshot digests retained even when snapshot wins; timeout floor disclosed. |
| Does strongest-baseline advantage survive independent traces? | **Scoped yes** — non-repeating local: 5/6 vs fastest baseline, 6/6 vs selective; not universal. |
| Are negative results visible? | **Yes** — mixed snapshot win; repeating/short rebuild parity; Cert NO_GO retained; diversity duplicates reported. |
| Statistical units correct? | **Yes** — traces as units; reps not independent; no manufactured significance; ~20× demand not universalized. |
| Reproducibility? | **Mostly** — frozen protocol, raw rows, scripts, provenance hash; PDF build may be blocked without TeX; DOI/license not minted. |
| Transportation interpretation justified? | **Scoped** — ranks/premiums with disclosed hypotheticals; non-claims explicit. |

## Decision

**`SUBMISSION_CANDIDATE_WITH_LIMITATIONS`**

Rationale: evidence supports a workload-scoped exact-index contribution suitable for serious IJOC/EJOR consideration after polishing, with clear limits on universality, sample size, scenario-digest assumptions, InTAS scale, and PDF tooling.

Not `SUBMISSION_CANDIDATE` (unqualified) because of small n, parameter-key duplicates within strata, campaign-restricted digest validity, and environment-dependent PDF compilation.

Not blocked by correctness or reproducibility of core numeric claims.

## Residual risks for revision

1. Strengthen related-work full-text coverage (Zhang ICDE) before camera-ready.
2. Optionally enlarge non-repeating holdouts with guaranteed distinct parameter keys.
3. Compile PDF on a TeX-equipped machine and fix layout warnings.
4. Author license/DOI decisions remain open.
