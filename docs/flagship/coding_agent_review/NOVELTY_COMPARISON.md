# Technical comparison with adjacent methods

Novelty is a literature question. Benchmarks do not establish priority. Full text of Zhang et al., ICDE 2026, was not retrieved. Statements about that paper are limited to the published abstract and bibliographic record.

| Work | Problem stated by the source | Relation to the implemented DART-EV query |
| --- | --- | --- |
| Zhang, Song, Li, Qin, ICDE 2026, DOI `10.1109/ICDE65706.2026.00146` | Dynamic road-network top-k nearest neighbors by network distance. Abstract: a lightweight index storing the k nearest neighbors of each vertex, dynamic-programming construction, and incremental maintenance when objects or roads change. | Same broad pattern of a per-vertex top-k index with incremental maintenance. The abstract objective is nearest objects under road-network distance. It does not state minimum starting charge, ordered signed energy samples, reserve, capacity clipping, or distinct charging-site thresholds. No claim is made that the full algorithm cannot be adapted. Full text unread. |
| Baum, Sauer, Wagner, Zündorf, SEA 2017, DOI `10.4230/LIPIcs.SEA.2017.19` | Consumption profiles for EV route planning, including charging stops. | Supplies the signed-consumption ancestry. The implemented query asks for k distinct site thresholds before a deadline, not an energy-optimal path with charging stops. |
| Rajan et al., ATMOS 2021, DOI `10.4230/OASIcs.ATMOS.2021.11` | Starting Charge Maps and Buffer Maps: shortest feasible paths for any initial state of charge, and robustness tradeoffs. | Closest EV accessibility ancestry for starting-charge reasoning. The abstract concerns feasible paths and robustness maps, not an incremental distinct-site top-k threshold index under forecast revisions. |
| Ramalingam and Reps, 1996 | Incremental maintenance of generalized shortest-path solutions. | Structural ancestor of dirty-region repair. The DART-EV repair acts on truncated multi-label rows whose order can change under non-strict monotone inverse maps. |

## Conditions the implementation actually has to handle

These are properties of the implemented contract, demonstrated by the existing fixtures and certificates. They are not claims that every cited paper lacks the corresponding feature.

- Distinct physical site identity: several connectors or paths to one site count once.
- Ordered signed samples: `+5` then `-5` is not interchangeable with `-5` then `+5` once reserve and clipping apply.
- Non-strict monotone inverse maps: clipping creates plateaus, so equal thresholds for different sites are possible.
- Missing ranks: fewer than `k` reachable sites yields infinity for the missing ranks.
- Tied site IDs: retained numerical ranks can stay exact when the omitted identity set changes. The implementation does not certify a globally unique tied ID set.
- Dynamic revisions: a cache key must identify the absolute requested field. A hit returns the stored vector for that field and leaves the materialized graph at the previous field.

## Research gap that the evidence can support

Existing dynamic top-k road indexes, as described by the Zhang abstract, maintain k nearest objects by network distance. Existing EV starting-charge and consumption-profile methods answer path feasibility or energy tradeoffs. The implemented DART-EV query is the exact order statistics of distinct-site minimum starting charge on a finite energy DAG, maintained under complete graph revisions.

That gap is a problem-contract distinction. It is not a measured superiority claim over those published algorithms. No matched runtime comparison with Zhang et al., Baum et al., or Rajan et al. exists in this repository.
