# Scale v2 correctness report

The discrete contract is unchanged.

## Per-revision network checks

On run `run_scale_v2`, each inventory 3, 25, 50 and 100 checked cold plus 20 mixed-prefix revisions, four origins per phase: 84 origin-phases per inventory, 336 origin-phases total.

Each phase compared:

- incremental reachable graph versus fresh expansion
- truncated ranks versus sparse all-site ranks
- forward certificates of returned ranks and retained site IDs

Mismatches: 0. Answer changes on this trace: 20/20 at 3 sites and 10/20 at 25, 50 and 100 sites.

## Cache-hit certificates

Five cached-topk traces, one for each target hit rate, each checked 84 origin-phases. Returned vectors, including cache hits, were certified on an independently expanded graph of the requested field. Site IDs and live witnesses are not part of the cache-hit contract; the check is threshold-only.

Achieved hit rates: 0.00, 0.25, 0.50, 0.75, 1.00. Mismatches: 0.

## Timing-job agreement

Every successful method job compared its final threshold vector with a fresh all-site rebuild of the last requested field. `agree_with_allsite` was true on all 231 successful method/horizon jobs that produced answers. Resource-limit jobs have no answers.

## Limits

These checks are not exhaustive city-charge enumeration. They cover the frozen mixed prefix and the five cache-hit traces, not every historical validation_v2 revision.
