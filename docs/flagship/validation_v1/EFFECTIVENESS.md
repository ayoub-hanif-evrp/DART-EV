# Prospective effectiveness, recorded before production timing

The first freeze produced 100 unique scenario keys on each primary trace and 0 effective edits, because restriction windows missed reachable occupancy. Traces were regenerated before any production timing.

After the occupancy-aware redesign, every primary trace still has 100 unique keys. Realized arc-change counts from an untimed maintainer probe:

| Trace | Unique keys | Effective edits / 100 |
|---|---:|---:|
| val1-primary-00 | 100 | 1 |
| val1-primary-01 | 100 | 1 |
| val1-primary-02 | 100 | 100 |
| val1-primary-03 | 100 | 51 |
| val1-primary-04 | 100 | 26 |
| val1-primary-05 | 100 | 1 |
| val1-primary-06 | 100 | 100 |
| val1-primary-07 | 100 | 100 |
| val1-primary-08 | 100 | 1 |
| val1-primary-09 | 100 | 1 |
| val1-primary-10 | 100 | 100 |
| val1-primary-11 | 100 | 51 |
| val1-primary-12 | 100 | 26 |
| val1-primary-13 | 100 | 1 |
| val1-primary-14 | 100 | 100 |
| val1-primary-15 | 100 | 100 |

The predeclared target was at least 50 effective transitions per 100 revisions. Nine of 16 primary traces meet it. The minimum is 1 and the median is 51. Every scheduled trace is kept. No trace was replaced after timing.

Unique inputs are therefore not the same as graph edits or answer changes. Several primary schedules change the reachable graph only once even though every submitted forecast is distinct.
