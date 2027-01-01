# T02 methods

Exact comparison methods, retained information, update behaviour and timing protocol.

| Method | Retained information | Update behaviour |
| --- | --- | --- |
| Top-k repair | At most two site labels per state | Repairs affected ancestors after each revision |
| Index rebuild | Complete index rebuilt after each revision | Recomputes labels from the revised graph |
| Maintained demand | Query-driven rows for materialised origins | Clears cached rows when the graph revision changes |
| Selective demand | Demand rows for the current query set | Recomputes the queried subgraph after revisions |

*The lifecycle clock includes graph construction, index or baseline initialisation, the initial query, 30 revisions and later queries. Ratios use the median within each block, then the median of the four block ratios.*
