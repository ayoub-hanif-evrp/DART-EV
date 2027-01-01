# T04 query volume

Fixed-extent comparison on a constant 32-origin graph, including sparse-demand losses.

| Queries | Maintained / repair | Maintained range | Selective / repair | Repair faster vs maintained |
| --- | --- | --- | --- | --- |
| 1 | 0.815 | 0.799–0.965 | 0.824 | 0/4 |
| 2 | 0.895 | 0.829–1.019 | 0.920 | 1/4 |
| 4 | 1.035 | 0.945–1.235 | 1.079 | 2/4 |
| 8 | 1.298 | 1.146–1.372 | 1.275 | 4/4 |
| 16 | 1.487 | 1.416–1.788 | 1.432 | 4/4 |
| 32 | 2.059 | 1.892–2.112 | 1.783 | 4/4 |

*At one queried origin, maintained demand is faster than repair in every block. At two queried origins, repair is slower in median but wins one of four blocks against each demand baseline. The 2.059 median applies only to 32 queried origins.*
