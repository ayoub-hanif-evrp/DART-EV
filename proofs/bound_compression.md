# Bound compression obligations — STEP 14R-C2

## Theorem reminder (T1)

Exact distinct-terminal top-k truncation preserves **ranked thresholds** when
applied to a complete per-site map of exact requirements. It does **not**
automatically preserve:

- which site realizes a tied rank,
- per-site certificates for non-retained sites,
- frontier dependency sets needed for refinement.

## Independent L vs U truncation

Let `L_s`, `U_s` be per-site bounds. Truncating each map to its own top-k sites
can yield:

- ranked `L_{(j)}`, `U_{(j)}` that still sandwich `R^*_{(j)}` under O1 **if**
  each truncated map still over-approximates the sites needed for the j-th order
  statistic — which fails in general when L and U retain different site sets.

**Obligation.** Before enabling compression by default, prove or empirically
refute on adversarial ties that independent truncation preserves ranked
sandwiches. Until then: **all-site rows are the correctness reference**;
compression remains opt-in and disabled in `refine`.

## Explicit non-claims

| Object | Under independent top-k truncation |
|---|---|
| Ranked thresholds | Conditional — needs proof / tests |
| Site identities | Not preserved |
| Feasible witnesses | Must retain upper labels for claimed sites |
| Per-site bounds | Lost for dropped sites |
| Unreachability | Missing site ≠ ∞ |
