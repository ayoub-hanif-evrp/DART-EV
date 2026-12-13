# Elementary outage identity (STEP 15A)

## Model

- Up to `f` distinct physical charging sites may be disabled.
- Outages are known before route selection.
- Road transitions, travel times, and energy costs are unaffected.

## Identity

\[
R_{\mathrm{outage}}(k,f,x,D)=R_{(k+f)}(x,D),\qquad
\Delta R(k,f,x,D)=R_{(k+f)}(x,D)-R_{(k)}(x,D)
\]

when both ranks are finite. If `R_{(k)}` is infinite, the premium is undefined
(do not subtract infinities). If `R_{(k)}` is finite but `R_{(k+f)}` is not,
the outage requirement is infinite.

## Proof sketch

Order finite site thresholds `R_(1) ≤ … ≤ R_(S)`. The adversary that removes
the `f` easiest sites leaves the original `(k+f)`-th threshold as the new
`k`-th. Any other outage of size `≤ f` can only make the remaining `k`-th
threshold smaller or equal. Missing ranks (`S < k+f`) yield `+∞` on both sides.

## Certified premiums

With intervals `L_j ≤ R_(j) ≤ U_j`, a safe premium interval is

\[
\bigl[\max(0, L_{(k+f)}-U_{(k)}),\; U_{(k+f)}-L_{(k)}\bigr]
\]

when all four bounds are finite. Distinguish interval estimates from exact
premiums (`L=U`).

## Non-claims

No route-disjointness, independent power supplies, correlated road/charger
failures, en-route discovery, queues, capacity, multi-stop charging, or
adaptive policies.
