# P2 training evidence and frozen design

## Decision record

The researcher accepted the independent review of `dc9715d` and authorized P2. From-zero replay remains the execution architecture. P1's intervention confirmed speed-limit manipulation and execution integrity. Its route-duration comparisons were 273 to 271 s and 129 to 128 s in draw 1, and 295 to 290 s and 128 to 129 s in draw 2 for Marina and Massira respectively. That range motivated a new training-only screen. [P1 audit](INTEGRATION_AUDIT.md)

The eight P2 processes were recurring, no-probe training runs. Four independent synthetic draws were each stopped at 1440 and 2040 s to preserve the information cutoffs. They retained 6,000 source OD routes per draw. The generator changed 5,909, 5,920, 5,935 and 5,932 requested departures respectively. The qualified SUMO 1.28.0 binary reported the planned behavioral seeds for all runs. The processes took 97 s elapsed with up to four workers and produced about 445 MB of local raw training evidence. All routes, sampled speed, queue proxies and geometry used to select the new event came from the source network and these recurring training runs. Training demand and result hashes are in the candidate artifact.

The initial geometry/support screen proposed 777 m of slowed links. Its corridor-weighted training speed of 4.30–9.05 m/s sat below the planned 9.723 m/s cap in every window. It also chose comparison origins closer to the nearest charging sites than the exposed origins. Before any disrupted run or probe, the amended screen required that the cap have room to affect observed link speeds in both windows. It also required exposure on a top-two base site, a same-site bypass and two distance-matched comparison origins. The first screen is retained under `results/stage5_1/raw/p2-design-v1/initial_geometry_screen/`. The amendment retains the same demand inputs and training windows.

## Proposed disruption

The frozen candidate is a **781.27 m, nine-edge, 27-lane directed corridor**. The plan lowers permitted passenger-lane speeds from **27.78 to 9.723 m/s** between 1020 and 3900 s. It keeps route permissions. The machine artifact carries the exact ordered edges and each lane, with a disjoint 780.45 m reference corridor.

| Training diagnostic | Observed or calculated result |
|---|---|
| Geometry screen | 150 origins, 140 eligible, ten excluded for network distance |
| Traffic-candidate screen | 3,158 geometric segments with recurring link support, 2,677 passing the source-use and cap headroom checks, 1,958 also admitting the exposure and spatial panel |
| Source route usage | 186 of the 6,000 pinned source routes contain the corridor contiguously |
| Training link entries | Minimum 23 entering vehicles on any corridor link in any of the eight 300 s draw-windows |
| Corridor training support | Approximately 2,853–4,785 sampled vehicle-seconds per draw-window |
| Recurring speed and stopped time | Observed corridor-weighted speeds ranged 4.36–9.05 m/s. Halted vehicle-seconds represented 35.9%–58.3% of sampled time. |
| Posted-cap headroom | 25.2–27.0 s in all eight windows, using per-link recurring speeds |
| Nominal free-flow increment | 52.2 s from the posted speeds and geometry |

The headroom diagnostic sums the positive per-link difference between time at the proposed cap and time at the observed mean speed, with the declared speed floor. Several moving links contribute despite slow corridor-wide averages. It is an arithmetic screen for plausible exposure. The continuing queue, route-time penalty and reference-corridor changes under the intervention will require the authorized P3 manipulation check. [Frozen candidate and training sources](../../results/stage5_1/p2/candidate_design.json) · [Eight training windows](../../results/stage5_1/p2/training_corridor_support.csv)

## Origins and EV feasibility

| Origin edge | Exposure stratum | Nearest compatible site by modeled network distance | Retained candidates |
|---|---|---:|---:|
| `1499543106` | Exposed | 7.278 km | 6 |
| `730160329` | Exposed | 6.285 km | 6 |
| `-588459076` | Comparison | 7.463 km | 6 |
| `1499539057` | Comparison | 6.429 km | 5 |
| `1499521291` | Additional comparison | 2.618 km | 5 |

The two main exposed/comparison pairs differ by 185 m and 144 m on nearest-site distance. The retained menu has all three compatible site proxies per origin and 13 alternatives beyond the 15 shortest paths. Both exposed origins have a bypass to an exposed top-two free-flow site and at least two distinct sites with a bypass. Static checks verify route hashes, source and site endpoints, passenger connections, looplessness, alternative limits and the common internal junction allowances. P3 must still verify microscopic traversability.

The P1 geometry check showed a material gap between the external-edge distance and the recorded SUMO distance. P2 budgets the static internal connector distances in the primary energy surrogate, matching the planned time geometry. The 1,458 verified connection witnesses yield a common free-flow connector allowance of 36.0–187.8 s across the candidates. The external-only sensitivity shows how much low-charge access depends on the geometry convention.

| Departure SOC | Full planned geometry, feasible routes / origins with two sites | External-only geometry, feasible routes / origins with two sites |
|---|---:|---:|
| 30% | 28/28 · 5/5 | 28/28 · 5/5 |
| 15% | 28/28 · 5/5 | 28/28 · 5/5 |
| 10% | 24/28 · 4/5 | 28/28 · 5/5 |
| 8% | 3/28 · 1/5 | 11/28 · 3/5 |

The geometry inputs and SOC levels were fixed before the pilot. The sensitivity indicates modeled feasible-set variation and dependence on connector geometry. The site endpoints represent access to a road edge, and battery costs are an engineering surrogate. [Pinned geometry and feasibility](../../results/stage5_1/p2/execution_geometry.json)
