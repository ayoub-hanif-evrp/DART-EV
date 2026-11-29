# Stage 7 physical energy validation

The baseline P5 manifest verified all 45 files. The prior paired draw data independently gave +11.15 s with a 95% t interval rounding to [7.75, 14.55] s. The matched simulator is SUMO 1.28.0 with TraCI protocol 22. Both prior full archive digests and the 43 prior frozen file hashes matched. The existing suite had 113 passes and the opt-in long SUMO smoke test skipped. Eight new focused checks passed. [Preflight](../../results/stage7/preflight.json)

## Units and final clock

The declared Energy/unknown vType is reported by this SUMO build as Energy/default. The effective mass was 1,015 kg, the battery held 16,080 Wh on 60% reference departure, and capacity was 26,800 Wh. No stationfinder or charging was active. Fixture acceleration, braking, a junction and a deliberate stop tested the model. The stopped draw was 0.222222 Wh per second, matching 800 W. Steady 16.275 m/s draw was 1.244022 Wh per second. The reference used 183.118397 gross Wh, regenerated 41.470346 Wh and reached a peak net requirement of 141.648051 Wh.

The battery time series can end one step before tripinfo's physical arrival. The final 3.680106 Wh of a 7 m fixture trip occurs only in the nested tripinfo battery. The checker reconciles the actual capacity at the last exported tick with the gross and regenerated terminal increments and independently checks the final capacity. It then includes the terminal net quantity in the prefix maximum. The initial timestamp and configured departure capacity anchor accounting. Malformed or missing evidence remains unknown. [Toy results](../../results/stage7/toy_physics.json)

The safe toy remained above the reserve. The unsafe toy crossed it at 108 s of simulation time and still reached the endpoint. This is a known unsafe result under the registered loss. The end-of-horizon toy was independently censored using the unfinished tripinfo record, occupancy and the absence of arrival. The legacy tripinfo, vehroute and battery outputs are preserved for each attempt.

## Physical witnesses on Casablanca

| Arm | Peak energy of witness route (Wh) | Unsafe departure SOC | Actual first reserve crossing (simulation s) | Arrival (simulation s) |
|---|---:|---:|---:|---:|
| R | 1545.30 | 10.7101% | 2015 | 2017 |
| U1 | 1286.01 | 9.7426% | 2159 | 2180 |
| U2 | 1395.10 | 10.1496% | 2052 | 2082 |

For each route a direct run 15 Wh above the reference-derived threshold stayed safe. A direct run 15 Wh below it matched the predicted first crossing exactly. The independent reader reproduced all six comparisons. Position, speed and cumulative net energy differences between reference and paired low-SOC witnesses were zero at recorded precision. The witnesses use different paths across arms and establish the fixture's physical validity. They do not establish a disruption energy contrast. The separately retained engineering U2 labels are excluded from model fitting and selection. [Witness records](../../results/stage7/engineering.json) · [Independent reconstruction and trace source](../../results/stage7/physical_audit.json)

## Preserved unsuccessful attempts

The first toy attempts identified the engine's canonical emission-class name. The subsequent short case demonstrated why a round-off check against the last exported tick is insufficient. Both corrections were made before continuing to development. The initial large-network state comparison differed even though ordered event fingerprints agreed. Comparing the actual state XML showed equal attributes and different output-only tripinfo and vehroute child devices. A second implementation also exposed XML layout whitespace differences. A structural canonicalizer now drops those two report-only devices and XML whitespace. It retains all physical identity, occupancy, route and light state. The requalified engineering controls and probes matched. All earlier raw attempts remain available under results/stage7/raw.
