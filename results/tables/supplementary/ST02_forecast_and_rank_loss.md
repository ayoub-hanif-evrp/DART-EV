# ST02 forecast and rank loss

Forecast-bin counts and 1 s to 5 s rank loss.

| Quantity | Value |
| --- | --- |
| Multi-bin routes at 300 s | 0/53 |
| Multi-bin routes at 600 s | 63/91 |
| Cost-changing switches among those 63 | 36 |
| Lost first ranks, 1 s to 5 s | 15/63 |
| Lost second ranks, 1 s to 5 s | 16/21 |

*A 300 s route stays inside one bin. At 600 s, 63 of 91 routes use more than one bin, including two routes whose final lookup starts in the next bin. Sixteen of 21 finite 1 s second ranks are lost at 5 s.*
