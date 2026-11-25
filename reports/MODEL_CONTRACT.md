# MODEL_CONTRACT

- Causal costs use only bins with `begin <= depart_time` (see `traffic/costs.py`).
- Hindsight/retrospective costs used only for policy H evaluation.
- Energy surrogate: `E = alpha*km + P_aux*hours` (nonnegative pilot).
- FIFO: not guaranteed for edge-bin travel times; sequential replay documents limitation.
- A_k: k-th smallest continuation energy over distinct snapped sites.