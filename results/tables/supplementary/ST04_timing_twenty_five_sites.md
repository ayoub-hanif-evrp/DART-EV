# ST04 timing twenty five sites

Matched lifecycle ratios on the 25-site inventory.

| Step | Queries | Comparator | Repair (s) | Comparator (s) | Median ratio | Repair faster |
| --- | --- | --- | --- | --- | --- | --- |
| 1 s | 4 | Index rebuild | 114.388 | 167.405 | 1.513 | 4/4 |
| 1 s | 4 | Maintained demand | 114.388 | 188.572 | 1.727 | 4/4 |
| 1 s | 4 | Selective demand | 114.388 | 160.340 | 1.468 | 4/4 |
| 1 s | 8 | Index rebuild | 114.056 | 167.492 | 1.502 | 4/4 |
| 1 s | 8 | Maintained demand | 114.056 | 243.249 | 2.156 | 4/4 |
| 1 s | 8 | Selective demand | 114.056 | 206.870 | 1.938 | 4/4 |
| 2 s | 4 | Index rebuild | 49.044 | 70.011 | 1.501 | 4/4 |
| 2 s | 4 | Maintained demand | 49.044 | 72.779 | 1.644 | 4/4 |
| 2 s | 4 | Selective demand | 49.044 | 63.687 | 1.422 | 4/4 |
| 2 s | 8 | Index rebuild | 49.336 | 71.537 | 1.527 | 4/4 |
| 2 s | 8 | Maintained demand | 49.336 | 99.796 | 2.106 | 4/4 |
| 2 s | 8 | Selective demand | 49.336 | 83.166 | 1.724 | 4/4 |
| 5 s | 4 | Index rebuild | 13.398 | 17.358 | 1.332 | 4/4 |
| 5 s | 4 | Maintained demand | 13.398 | 16.999 | 1.355 | 4/4 |
| 5 s | 4 | Selective demand | 13.398 | 15.356 | 1.227 | 4/4 |
| 5 s | 8 | Index rebuild | 13.332 | 17.339 | 1.349 | 4/4 |
| 5 s | 8 | Maintained demand | 13.332 | 23.650 | 1.916 | 4/4 |
| 5 s | 8 | Selective demand | 13.332 | 19.601 | 1.508 | 4/4 |

*The 22 added sites are hypothetical. This panel is a scale check. At 1 s and four queries, rebuild / repair is 1.513 and maintained demand / repair is 1.727. At 1 s and eight queries, maintained demand / repair is 2.156.*
