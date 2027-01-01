# T01 study design

Study design and measurement contracts.

| Item | Value |
| --- | --- |
| Case study | Central Casablanca road network |
| Analysed roads | 6,268 |
| Primary charging sites | 3 curated access proxies |
| Optional inventories | 10, 25, 50 and 100 sites; extras hypothetical |
| Vehicle capacity / reserve | 26,800 Wh / 1,340 Wh |
| Energy discretisation | 10 ticks per Wh |
| Matched timing deadline | 300 s; issue time 900 s |
| Common-energy deadline | 600 s |
| Lifecycle clock | cold + update + query; cold includes initialisation |
| Timing aggregation | median within block, then median of four block ratios |

*The primary inventory uses three curated street-access proxies. Inventories above three sites add hypothetical geometry-only placements. Demand, traffic and battery outcomes are simulated.*
