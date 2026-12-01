# Repair propagation

| Patch | Median arc edits | Median states recomputed | Median signatures changed | Median predecessor touches | Max queue |
| --- | --- | --- | --- | --- | --- |
| noop | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| localized | 21.0 | 54.0 | 25.0 | 54.0 | 197 |
| corridor_closure | 180.0 | 613.0 | 391.0 | 1026.0 | 777 |
| reopening | 180.0 | 613.0 | 391.0 | 1157.0 | 777 |
| random_1pct | 201.0 | 2159.0 | 893.0 | 2513.0 | 2652 |
| random_5pct | 991.0 | 4829.0 | 3335.0 | 8791.0 | 11737 |
| random_20pct | 3764.0 | 5598.0 | 5026.0 | 16153.0 | 34806 |
| global | 15064.0 | 5874.0 | 5628.0 | 18176.0 | 58494 |
| reverse_global | 20020.0 | 5880.0 | 5666.0 | 18582.0 | 77377 |

The precedence queue recomputes a marked state even if its retained signature stays unchanged.
