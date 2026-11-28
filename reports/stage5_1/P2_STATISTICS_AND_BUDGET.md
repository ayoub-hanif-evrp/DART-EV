# P2 statistical analysis and computational allocation

## Clocks, candidate choices and loss

At decision case (c=(d,o,t,e)), let (Y_p) be actual physical arrival minus actual insertion for route (p). Let (Z_p) be actual arrival minus the requested decision time. Use (Y_p) for travel-time prediction error and (Z_p) for decisions. Method (m) uses its departure snapshot duration as its decision score. This score excludes insertion delay. Where predicted deadline classifications are compared against actual request-time outcomes, label that comparison as a clock-mismatched proxy. Also report the comparable in-motion deadline classifications.

At SOC (s), form the frozen feasible set of route alternatives and all unordered choices of (k) distinct sites, with one feasible route per site. Select the choice minimizing the maximum predicted duration. Resolve ties by sorted site IDs and full path hashes. The experienced loss of the choice is the maximum of its route losses. For a completed physical trip, each loss is (min(Z_p,1800)) s. A trip observed as pending or still in motion at the decision-relative horizon with complete monitoring has restricted loss 1800 s. Classify such a trip as a deadline non-success even at the horizon. Preserve observed exact-at-deadline arrivals as successes. A teleport, removal, wrong physical route or missing telemetry yields unknown restricted loss in [0,1800] s unless a verified narrower bound is available.

The bounded oracle minimizes this same maximum experienced loss over all eligible choices in the frozen candidate menu. Primary regret is selected loss minus oracle loss, at (k=2), 30% SOC. Its units are seconds. Require nonnegative regret to numerical tolerance, and enumerate choices with a second implementation. The oracle uses the separately experienced route branches. The two routes are alternatives for pre-departure backup access. Their worst-case time is not a joint-trip time or an estimated outage probability.

When all needed route losses are observed or verified right-censored, report point regret and its oracle coverage. With unknown outcomes, use each choice's interval ([L^-_a,L^+_a]) from the maxima of the route-wise lower and upper bounds. Bound the oracle by ([min_a L^-_a,min_a L^+_a]). For the selected choice (b), bound regret by ([max(0,L^-_b-min_a L^+_a),max(0,L^+_b-min_a L^-_a)]). Propagate these bounds through averages and each signed term of the interaction using endpoint arithmetic. The bounds may be conservative because choices share routes. Keep all feasible planned cases in the bounds analysis. A case with fewer than (k) feasible sites has undefined regret and an explicit structural feasibility count.

## Single primary contrast

For primitive (j) in A and T, and environment (e) in R and U, define (V_{j,e,d}=M_{H,j,e,d}-M_{C,j,e,d}), where (M) is mean restricted regret for realization (d). The draw contrast is

```text
Delta[d] = ((V[A,U,d] - V[A,R,d]) + (V[T,U,d] - V[T,R,d])) / 2
Delta     = mean_d Delta[d]
```

Positive values mean more value from current information in U relative to R. The magnitude and both environment-specific contrasts matter for interpretation. No sign or significance criterion determines study validity.

For point estimates, construct the common origin-time panel within each draw where both environments have a complete eligible oracle set. First average over available fixed times for each origin, then equally over origins, then equally over draws. Report actual origin/time coverage and missing cells. Report the fully complete fixed-origin/time grid as a sensitivity. The all-feasible bounds use the fixed design weights across planned cases, including unknown cases. Pair R/U and all estimators before computing contrasts. For same-route MAE, first average over common verified routes within each origin-time cell, using the same nesting. Assign each physical route one observation per such cell, regardless of policy assignments. Report all exclusions and support for every denominator.

Require full execution/assignment accounting and at least 90% point-oracle coverage overall and in both environments. If the point threshold fails, report bounds and a limited-evidence decision. A missing independent draw triggers review and limited evidence for the planned point interval. Lower-SOC structural infeasibility is a reported estimand. It does not reduce any denominator silently.

Secondary outputs use the two primitive-specific freshness interactions, their difference, the same interaction for MAE, F0 and H-T comparisons, prediction/decision rank reversals, deadline curves at 5/10/15/20/30 min, tails, support, route overlap, uncapped complete-case regret and modeled feasibility. Report all four cells in both environments. Summarize outcome changes within exposed and comparison origins descriptively. Supply paired effects on all realized draws and leave-one-draw/origin-out summaries. Secondary contrasts are exploratory. Report median of the paired differences explicitly where used.

## Independent unit and precision plan

The independent unit is the synthetic demand and behavior seed pair. The inference is conditional on the fixed source archetype, geometry and cohort. Routes, origins, departure times, estimator cells and R/U within a draw are repeated or correlated observations. The primary interval is the two-sided 95% Student t interval over draw-level (Delta_d), with degrees of freedom (n-1) and the mean and each draw point shown. This requires approximate normality of the draw-level mean and independent draws under the generator. Report a paired draw bootstrap with multiplicity preserved as a sensitivity if all planned draws are available. Use 10,000 resamples with seed 524001.

The table reports route execution ceilings for two times and both environments. The last two columns give design quantities at an assumed **60 s draw SD**. They are not estimates from P1 or estimates of an effect.

| Allocation | Core executions at route cap | 95% half-width per 1 s draw SD | Half-width at 60 s SD |
|---|---:|---:|---:|
| 8 origins × 6 draws, 48 routes per draw origin menu | 1,152 | 1.050 | 63.0 s |
| 6 origins × 8 draws, 36 routes per menu | 1,152 | 0.836 | 50.2 s |
| 5 origins × 9 draws, 30 routes per menu | 1,080 | 0.769 | 46.1 s |
| **5 origins × 10 draws, 28 routes per menu** | **1,120** | **0.715** | **42.9 s** |
| 4 origins × 12 draws, 24 routes per menu | 1,152 | 0.635 | 38.1 s |

Recommend five origins and ten draws with the 28-route menu. At a common draw SD, this is about 32% narrower than the originally proposed allocation and leaves 32 route slots below the ceiling. It retains the two matched exposed/comparison pairs plus a fifth geographic origin, all three sites, and multiple alternatives to two or more sites per origin. Dropping to four origins sacrifices that fifth geographic control for roughly 4.8 s of design half-width at the illustrative SD. Alternative allocations are comparisons for the approval decision. They do not authorize generating a backup draw.

P3 should measure the three paired pilot draw contrasts on the entire proposed menu, show their variation and coverage, and compute a pilot SD without changing the primary contrast. Show expected half-width for each candidate allocation under that SD, one-sided 90% upper SD (ssqrt{(m-1)/chi^2_{0.10,m-1}}) for (m=3), and a design grid of 30, 60, 90 and 120 s. The upper bound assumes Gaussian draws and multiplies the observed pilot SD by 3.081. At ten evaluation draws, the resulting conservative half-width is about 2.20 times the pilot SD. Use 30 s and 60 s as interpretation anchors. They are material relative to the P1 access durations of roughly 128–295 s. A half-width larger than about 60 s warrants an explicit precision limitation and review before P4. A pilot SD of zero is insufficient evidence of precision. Compare planning factors and leave-one-origin results and state when minimal route-choice diversity makes the primary interaction poorly identified. One pre-test revision is available for feasibility, geometry or precision, with independent review and a new hash. There is no outcome-adaptive allocation after test exposure. A wide interval remains inconclusive.

## Runtime and storage

The P1 real core median was 55.8 s and 25.5 MB per process. P2 training processed four draws at two stopped information cutoffs. The later candidate-route runs can end at 3300 or 3900 s, compared with P1's 2700 s. Budget provisionally at 90 s and 40 MB per full route process, four workers and one SUMO thread each. The pilot must update both per-class runtime and actual storage, including at least median and p90. [P1 resource evidence](INTEGRATION_AUDIT.md)

| Work | Plan | Provisional envelope |
|---|---|---|
| P2 training and screen | Four recurring training draws × two stopped cutoffs, no probe | Eight observed processes, with raw checksums and wall times in the candidate artifact |
| P3 proposed pilot | 336 core routes, up to 12 stopped controls and 6 continuing controls, and up to 24 mechanism processes | Up to 378 processes before safe cache reuse, 2.4 h route-equivalent time and 15.2 GB at the planning rates. Hard stop at 3 h or 18 GB pending review. |
| P4 proposed core | 1,120 route executions, up to 40 stopped and 20 continuing matched controls | About 7 h and 44.8 GB for routes only at the planning rates. Provisional total stop at 8 h or 55 GB for the proposed scope, subject to pilot measurements. |
| Snap and alternative regime | Geometry-only Massira snap and no alternative-regime microscopic runs in this design | Zero additional route processes. Any future extension has its own authorization and budget. |

A hard budget stop retains per-execution manifests and returns complete/incomplete accounting for review. Resume only identical job keys under the approved protocol, with config, demand, network, event, profile, binary and route hashes verified. A forced retry creates a new attempt and preserves the first. Resource overruns and observed censoring are tracked by allocation and environment. Keep diagnostic samples small and publish compact summaries separately from checksum-indexed raw evidence.
