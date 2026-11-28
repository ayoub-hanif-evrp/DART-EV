# Stage 5.1 P1 integration audit

## Scope and execution

The authorized panel tests the measurement and execution system. It spans the pinned Casablanca-SUMO v2.2 Normal and Rush Hour archetypes, two seed pairs, and a paired Rush Hour lane-speed restriction. The two directed paths go from edge `38785076` to the Marina Shopping and Massira Corner site-edge proxies. Planning used only passenger-allowed connections and free-flow costs. The same route can serve multiple planned roles while retaining a single physical execution identity.

Every probe started in a separate SUMO process and was added through TraCI after the decision-time state was captured. The continuing no-probe branch and the process stopped at the information cutoff provide controls. The latter supplies completed traversal times with the two outer background edges excluded. The estimated in-motion clock uses physical exit timestamps. The operational clock starts at the requested decision time and includes any insertion delay.

## Instrumented SUMO fixture

| Check | Actual observation |
|---|---|
| Behavioral seed and same-seed replay | With identical demand bytes, SUMO echoed seed 5101301 and returned 62 s on both repeating trips. Seed 5101302 yielded a different pre-decision vehicle trajectory and a 61 s trip. |
| Junction, queue and endpoint geometry | The route used `in :tls_0 middle :b_0 out`, departing at 7 m and arriving at 31 m. Exit clocks were 79, 79, 100, 100 and 102 s. The five legs from departure at 40 s sum to 62 s. The probe stopped on the approach for 22 one-second samples. |
| Aggregate versus physical traversal | At the decision cutoff, the middle link had 24.113 sampled vehicle-seconds and a 10.120 s speed-derived estimate. The eligible completed passage, `bg00`, entered at 28 s and left at 39 s, giving 11 s. Later intervals were present in the extended control and excluded from the cutoff estimate. |
| Known teleport | SUMO logged a blocked probe teleport at its 17 s step. The TraCI event recorded both start and end for the exact probe ID. Physical traversal status was invalid. |
| Censoring | The short-horizon run reached 41 s with no arrival event and a tracked probe. The raw tripinfo marked `vaporized="end"` and used an arrival sentinel of −1. Its status was censored. |
| Saved-state control | The 140 post-restore event frames and dense sampled vehicle frames agreed. Aggregate edge metrics differed, so this fixture did not clear the restore equivalence check. |

The first real attempt used an invalid TraCI arrival token. The simulator rejected it even though the process could exit with code 0. The manifest recorded the application error and blocked every affected outcome. The corrected attempt maps the physical endpoint convention to TraCI's `max` token. It retained the same endpoint checks and all frozen tolerances. Raw logs for both attempts are retained locally.

## Casablanca evidence

| Integrity check | Actual result |
|---|---|
| Execution and role accounting | 43 SUMO processes in the accepted attempt, comprising 8 fixture and 35 Casablanca processes. Twelve distinct core probes completed physically, covering 24 exact role assignments. |
| Demand realization | Exactly 3,600 vehicles per Normal draw and 6,000 per Rush Hour draw. Jitter changed 3,442 and 3,420 Normal departure times and 5,727 and 5,709 Rush Hour departure times. Independent parsing reproduced every vehicle ID, route and jittered departure. |
| Common pre-decision evidence | Every candidate matched its own no-probe cutoff and continuing control exactly in vehicle and signal state, tracked events and causal aggregate records through 900 s. Three same-seed repeated routes reproduced both probe outcomes and background event timelines. |
| Causal physical traversal | The stopped-at-cutoff controls independently reproduced 15,147 to 25,172 eligible full-edge traversal records per case over the 300 s information window. These are network-level support counts. |
| Intervention | With matched Rush Hour demand and behavioral seeds, both lanes of `-1368227328` dropped from 27.78 to 13.89 m/s at 540 s and recovered at 1,800 s. On that edge, the two weighted mean speeds changed from 22.41 to 12.86 m/s and from 21.95 to 12.63 m/s. The corresponding recurring samples contained only 19.01 and 17.06 vehicle-seconds. |
| Independent raw check | 43/43 process records matched, including effective seeds, raw hashes and file identities. Probe endpoints, clocks and realized routes matched. Twelve core probes were verified as valid, with zero raw discrepancies. |

For one manual check, the first Normal draw departed at 900 s from lane `38785076_0` at 0 m, with zero insertion delay. Its 39 external edges ended on lane `422535963_0` at 784.24 m. Tripinfo and the final route exit both recorded arrival at 1,167 s, yielding 267 s on both clocks. The modeled external-edge path distances are 3.520 km for Marina Shopping and 1.044 km for Massira Corner. At the 5% terminal reserve, their modeled candidate thresholds are 6.540% and 5.457%. These figures use the planned external geometry and exclude separate internal junction distance contributions.

The diagnostic scope includes two site-edge proxies and two synthetic draws. In the first integration analysis, a prefix join grouped two restricted runs with each recurring Rush Hour case. Both the main pipeline and the raw checker rejected the resulting mismatched states. The corrected analysis used exact planned case IDs and revalidated the unchanged SUMO data and manifests. The original failed report is preserved under `raw/p1-02/first_postprocessing/`.

## Restore decision

| No-probe comparison | Post-decision steps | Different event steps | Aggregate edge records equal | Candidate from-zero / restored duration |
|---|---:|---:|---|---|
| Toy fixture | 140 | 0 | No | — |
| Normal, short control | 300 | 0 | No | 267 / 267 s |
| Rush Hour, short control | 300 | 249 | No | 273 / 269 s |
| Restricted Rush Hour, short control | 300 | 245 | No | 271 / 270 s |
| Normal, full 7,200 s horizon | 6,300 | 0 | No | — |

The snapshots contained RNG state at the decision time and used nine-digit state serialization. All restored decision-time snapshots met the observable state tolerance. The Rush Hour event streams first diverged at step 912 and later exceeded the position tolerance by orders of magnitude. Saved-state branching failed the frozen equivalence check. **From-zero replay with injection at the decision time cleared the P1 checks.** The evidence establishes matching observables in this panel. SUMO's latent state is outside the recorded fingerprint.

## Background effects and remaining limitations

Background completions after the decision changed by −125 to +163 out of 1,776 to 2,928 control arrivals across the 12 matched branches. Independent exact-ID accounting for the −125 case found 145 control-only and 20 probe-branch-only arrivals, of which 164 had source routes sharing no external edge with the probe. The +163 case had seven control-only and 170 probe-branch-only arrivals, of which 175 shared no external edge with the probe. The first observed background event differences across branches occurred 17–31 s after injection. These traces establish post-insertion divergence beyond the driven route. They leave open the contributions of traffic interactions and coupling of SUMO's random-number consumption.

Across the six no-probe controls, 6–60 background vehicles teleported by the analysis horizon, representing 0.13%–1.33% of departed vehicles. In the +163 arrival case, the branch had 17 background vehicles with teleport events against 60 in the control. The −125 case had 47 against 18. Physical traversal extraction excluded affected observations, and paired background duration diagnostics excluded vehicles with recorded teleportation. Aggregate edge outputs can still reflect these traffic and vehicle-handling processes. High variation across exact-state counterfactual branches and sparse samples on the slowed edge limit what this panel can establish about the later experimental design. The site endpoints represent road access. Battery thresholds describe a geometry-based surrogate.

## Resource use and checkpoint

The accepted simulation panel ran from first SUMO start to last exit in 426 s with four concurrent single-threaded workers. It retained about 644 MB in local raw evidence. The median core process took 55.8 s and used 25.5 MB of raw storage. Mechanical extrapolation to the prompt's ceiling of 1,152 core branches is approximately 4.5 hours and 29 GB under the same conditions, with training, controls, analysis and audit time additional. Runtime and storage for a later design depend on its horizon, demand, origins and instrumentation.

The configured test suite passed 93 tests and skipped the opt-in Stage 1 long run. Scoped Ruff checks for syntax, undefined names and unused imports passed. MyPy passed on the evidence, measurement and outcome modules. The broader Ruff run flagged style and broad exception handling used to preserve failure manifests. Full-package type checking was outside this checkpoint.

| Checkpoint | Decision | Evidence |
|---|---|---|
| P1 simulation and independent raw audit | PASS_INTEGRITY | `results/stage5_1/integration_p1-02/status.json`, `integration_audit.json`, `independent_raw_audit.json` |
| P2 onward | NOT_RUN | Independent scientific review and research authorization required |
