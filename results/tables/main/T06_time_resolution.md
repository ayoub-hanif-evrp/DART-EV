# T06 time resolution

Three-site time-resolution comparison with absolute lifecycle times, paired ratios and block wins.

| Step | Queries | Comparator | Repair (s) | Comparator (s) | Median ratio | Repair faster |
| --- | --- | --- | --- | --- | --- | --- |
| 1 s | 4 | Index rebuild | 73.771 | 94.474 | 1.277 | 4/4 |
| 1 s | 4 | Maintained demand | 73.771 | 97.928 | 1.467 | 4/4 |
| 1 s | 4 | Selective demand | 73.771 | 102.945 | 1.539 | 4/4 |
| 1 s | 8 | Index rebuild | 74.280 | 97.151 | 1.309 | 4/4 |
| 1 s | 8 | Maintained demand | 74.280 | 136.311 | 1.985 | 4/4 |
| 1 s | 8 | Selective demand | 74.280 | 134.424 | 1.967 | 4/4 |
| 2 s | 4 | Index rebuild | 29.241 | 34.585 | 1.280 | 4/4 |
| 2 s | 4 | Maintained demand | 29.241 | 38.726 | 1.451 | 4/4 |
| 2 s | 4 | Selective demand | 29.241 | 38.539 | 1.483 | 4/4 |
| 2 s | 8 | Index rebuild | 27.231 | 36.880 | 1.284 | 4/4 |
| 2 s | 8 | Maintained demand | 27.231 | 50.468 | 1.940 | 4/4 |
| 2 s | 8 | Selective demand | 27.231 | 52.512 | 1.889 | 4/4 |
| 5 s | 4 | Index rebuild | 5.059 | 5.836 | 1.206 | 4/4 |
| 5 s | 4 | Maintained demand | 5.059 | 6.450 | 1.289 | 4/4 |
| 5 s | 4 | Selective demand | 5.059 | 7.249 | 1.415 | 4/4 |
| 5 s | 8 | Index rebuild | 5.217 | 5.713 | 1.220 | 3/4 |
| 5 s | 8 | Maintained demand | 5.217 | 7.978 | 1.585 | 4/4 |
| 5 s | 8 | Selective demand | 5.217 | 8.297 | 1.640 | 4/4 |

*Each ratio is comparator time divided by top-k repair time. A ratio above 1 means repair is faster. The 25-site companion is Table ST04. One 5 s, eight-query rebuild block on the three-site panel is below 1.*
