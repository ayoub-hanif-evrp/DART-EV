# T04 timing three sites

Matched lifecycle ratios on the three-site inventory.

| Step | Queries | Comparator | Median ratio | Range | Repair faster |
| --- | --- | --- | --- | --- | --- |
| 1 s | 4 | Index rebuild | 1.277 | 1.191–1.377 | 4/4 |
| 1 s | 4 | Maintained demand | 1.467 | 1.123–1.546 | 4/4 |
| 1 s | 4 | Selective demand | 1.539 | 1.167–1.640 | 4/4 |
| 1 s | 8 | Index rebuild | 1.309 | 1.176–1.351 | 4/4 |
| 1 s | 8 | Maintained demand | 1.985 | 1.531–1.994 | 4/4 |
| 1 s | 8 | Selective demand | 1.967 | 1.483–2.028 | 4/4 |
| 2 s | 4 | Index rebuild | 1.280 | 1.042–1.333 | 4/4 |
| 2 s | 4 | Maintained demand | 1.451 | 1.150–1.476 | 4/4 |
| 2 s | 4 | Selective demand | 1.483 | 1.110–1.634 | 4/4 |
| 2 s | 8 | Index rebuild | 1.284 | 1.120–1.450 | 4/4 |
| 2 s | 8 | Maintained demand | 1.940 | 1.428–2.168 | 4/4 |
| 2 s | 8 | Selective demand | 1.889 | 1.608–2.058 | 4/4 |
| 5 s | 4 | Index rebuild | 1.206 | 1.106–1.222 | 4/4 |
| 5 s | 4 | Maintained demand | 1.289 | 1.153–1.496 | 4/4 |
| 5 s | 4 | Selective demand | 1.415 | 1.238–1.530 | 4/4 |
| 5 s | 8 | Index rebuild | 1.220 | 0.960–1.525 | 3/4 |
| 5 s | 8 | Maintained demand | 1.585 | 1.406–1.919 | 4/4 |
| 5 s | 8 | Selective demand | 1.640 | 1.342–1.791 | 4/4 |

*Each ratio is comparator time divided by top-k repair time. A ratio above 1 means repair is faster. One 5 s, eight-query rebuild block is below 1.*
