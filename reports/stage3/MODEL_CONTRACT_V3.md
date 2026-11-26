# Model Contract V3 — Dynamic charging accessibility

## Estimand (frozen snapshot)

For destination edge \(v\), decision time \(t\), information \(I_t\) (completed intervals with end ≤ t and age ≤ 300 s):

\[
L_s(v,t;B)=\min_{P:v\to s,\, \sum e_e\le B}\sum \tau_e(t;I_t)
\]

\[
T_k=\text{kth order statistic of }L_s,\quad
N(v,t;B,D)=|\{s:L_s\le D\}|
\]

\(T_2\) is the time allowance to retain two alternatives, not the time to visit both. Identity verified: \(T_2=\max_j\min_{s\neq j}L_s\).

## Exactness claim

Production solver is **exact for the frozen nonnegative snapshot** (label-setting RCSP). It is **not** exact dynamic TDSP with evolving costs. Shortcuts: unconstrained time path certifies optimality if energy-feasible; energy-shortest exceeding \(B\) certifies infeasibility.

## Energy

Primary: \(e=\alpha\cdot\mathrm{km}\) with \(\alpha=0.117249\), \(P_\mathrm{aux}=0\) (conditional Stage 2 surrogate). Continuation budget \(B=\mathrm{Cap}(\mathrm{SOC}-b)\) at destination. No dynamic energy-saving claim.

## Policies

B1 free-flow exact; B2 causal times on B1 paths; B3 causal exact RCSP; DART upper-quartile of ≤3 completed snapshots on B3 candidates; H bounded hindsight over union.
