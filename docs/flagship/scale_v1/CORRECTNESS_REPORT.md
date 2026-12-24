# Scale v1 correctness report

The discrete contract is unchanged: ordered signed samples, reserve rejection, capacity clipping, distinct physical sites, and infinity for missing ranks.

## Independent inverse checks

`tests/test_raw_inverse_oracle.py` enumerates start charges with forward sample application and does not import `Index`. The manuscript order example with `C=10`, `r=2` gives threshold 7 for `(5, -5)` and threshold 2 for `(-5, 5)`. Compiled inverses agreed with raw enumeration on the listed fixtures and on 80 seeded random sequences.

## Differential graph checks

`tests/test_review_differential.py` compares truncated DART-EV ranks with the sparse all-site index, `full_direct`, path enumeration on small capacities, and forward certificates. Covered cases include recuperation and clipping, equal thresholds, two connectors of one site, unreachable sites, terminals with outgoing arcs, insertion/deletion, repair versus rebuild, and a cache eviction sequence.

Randomized mutation seed: `20261225`, 24 edits.

## Real-network checks

On run `run_scale_v1`, jobs `network_correctness` for 3 curated sites and 10 sites, including 7 hypothetical additions, each checked 24 origin-phases: cold plus five revisions of the frozen B00 local-high prefix. Each check compared incremental reachable graphs with fresh expansion, truncated ranks with all-site ranks, and forward certificates. Mismatches: 0.

Every successful timing job also compared its final threshold vector with a fresh all-site rebuild of the last requested field. `agree_with_allsite` was true on all 388 successful method jobs.

## Limits

These checks are not exhaustive city-charge enumeration. Cache-hit answers in the historical certificate study remain threshold-only. The scale-v1 cache panel checks final-field agreement after the timed lifecycle; it does not replay a witness on a hit.
