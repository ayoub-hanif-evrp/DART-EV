# Final evaluation correctness report

The discrete contract is unchanged.

## Frozen timing-job agreement

Every successful method job compared its final threshold vector with a fresh all-site rebuild of the last requested field. `agree_with_allsite` was true on all successful method, rank, cache, and horizon jobs. The only non-ok frozen job is the quarantined accessibility job.

## Per-revision certificates

Run `run_final_eval` scheduled 24 correctness jobs. All 24 are `ok` with 0 mismatches. They checked 447 origin-phases.

Each phase compared:

- incremental reachable graph versus fresh expansion
- truncated ranks versus sparse all-site ranks
- forward certificates of returned ranks and retained site IDs

Coverage:

- each of the eight blocks at 3 and 25 sites: cold plus 5 mixed-prefix revisions, 4 origins, 24 origin-phases per job
- extra placement seeds 2026120402 and 2026120403 on B00 at 25 sites
- horizon cells at 900 s and 1800 s, cold only, with the predeclared origin batches

## Accessibility certificates

The corrected accessibility analysis checked 380 origin rows. Top-10 truncated ranks matched the all-site order, and the independent forward certificate found 0 errors.

## Limits

These checks are not exhaustive city-charge enumeration. Block certificates use 5-revision mixed prefixes at 3 and 25 sites, not every inventory and not the full 20-revision timing traces. Horizon certificates are cold. Cache certificates are the timing-job agreement with a fresh all-site rebuild, not a separate per-hit witness check.
