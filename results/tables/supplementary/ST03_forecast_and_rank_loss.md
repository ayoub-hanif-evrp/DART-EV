# ST03 forecast and rank loss

Forecast-bin counts and ranks lost between the 1 s and 5 s grids.

| Quantity | Value |
| --- | --- |
| Multi-bin routes at 300 s | 0/53 |
| Multi-bin routes at 600 s | 63/91 |
| Final lookup starts in the next bin | 2 |
| Cost-changing switches among those 63 | 36 |
| Lost first ranks, 1 s to 5 s | 15/63 |
| Lost second ranks, 1 s to 5 s | 16/21 |
| Lost ranks in the padding sample | 31 |

*At 300 s, 0 of 53 audited routes use more than one bin. At 600 s, 63 of 91 routes do, including two final lookups that start in the next bin. Of those 63, 36 change a movement cost. Sixteen of 21 finite 1 s second ranks are lost at 5 s. The lost-rank sample contains only ranks that disappear.*
