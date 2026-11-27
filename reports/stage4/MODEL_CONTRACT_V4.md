# Model Contract V4

## Estimand

At continuation origin (destination edge) \(v\), decision time \(t\), budget \(B=\mathrm{Cap}(\mathrm{SOC}-b)\):

- \(L_s(v,t;B)\): exact snapshot RCSP min time to site \(s\) under causal completed intervals (age ≤ 300 s) with nonnegative energy surrogate \(\alpha=0.117249\) kWh/km, \(P_\mathrm{aux}=0\).
- \(T_k\): \(k\)th order statistic of \(\{L_s\}\); predicted coverage \(T_k\le D\).
- **Sequential retrospective** (Stage 4): for a fixed predicted path, advance clock per edge entry time; use containing edgeData interval; censor at drainage horizon; no post-horizon free-flow invention.
- **Fixed-pair worst loss**: \(\max(t_1,t_2)\) for the two selected sites (not consecutive visit).

## Not claimed

- Exact time-dependent shortest path; DUE/SO; observed EV demand; charger queues/availability; congestion-dependent energy routing (G4/G6 remain FAIL); DART superiority (Gate D FAIL).
- Stage 03 frozen-departure sums as journey ground truth.
