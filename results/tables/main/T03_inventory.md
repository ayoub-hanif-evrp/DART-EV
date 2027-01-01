# T03 inventory

Inventory scaling, retained labels, reconstruction and repair performance.

| Sites | All-site labels | Top-k labels | Label reduction | Reconstruction speedup | Top-k repair lifecycle (s) |
| --- | --- | --- | --- | --- | --- |
| 3 | 16301 | 16301 | 0.00% | 1.055 | 3.479 |
| 10 | 57929 | 52315 | 9.69% | 1.027 | 9.020 |
| 25 | 130654 | 86704 | 33.64% | 0.994 | 13.844 |
| 50 | 280225 | 117299 | 58.14% | 1.125 | 18.105 |
| 100 | 555482 | 142308 | 74.38% | 1.337 | 21.262 |

*Values are medians across eight validation blocks at placement seed 2026120401. Reconstruction speedup is all-site rebuild cold time divided by top-k rebuild cold time. Inventories above three sites include hypothetical placements.*
