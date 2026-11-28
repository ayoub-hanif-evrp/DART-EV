# Baseline and review response

The reviewed object `34c67b9` resolves to commit `34c67b97f97da358e3647eb1d1b785a2c9a837a7`. The starting branch was `main`, aligned with the local tracking ref `origin/main`. There were no tracked edits. The supplied Prompt 05.1, historical Stage 2 and Stage 5 generated files, and two temporary scripts were untracked. Switch to `stage5-1-integrity-final` before implementation.

Git tree IDs preserve the tracked historical evidence at that commit. The results tree is `6520b3885a9f69b2306095eea842a4da80250657`, reports `5a1fe416e87fa18c6d27180ca3b23049ff0b75c8`, paper `74254f74768005b94ed935f13ce8d12760edef8b`, configs `0c52f35558ad0d6114b9cbbc50fb637d420a8e3e`, and datasets `2487625cb1d34e476990ee32c0e1d427430b417c`. Raw input SHA-256 and executable provenance are recorded separately.

The workstation reported Windows 11 build 26200, Python 3.12.10, 24 logical CPUs and 111.5 GiB free. The installed Windows AMD64 Eclipse SUMO and netconvert are from the 1.28.0 distribution. TraCI is bundled with SUMO and advertises protocol 22. The input network was built with SUMO 1.26.0. Source simulations describe synthetic demand on the Casablanca OSM network. The Casablanca-SUMO v2.2 archive and traffic workbook use CC BY 4.0 per the pinned records. OSM attribution and ODbL apply to underlying map data. The directory-curated inventory has source attribution and uncertain coordinates. Stage 4 holdout policy outcomes remain locked.

| Review finding | Reviewed source | Planned independent evidence |
|---|---|---|
| Probe seed labels did not control SUMO | `stage5/parallel_probes.py:41`, `energy/probes.py:169` | Explicit seed and execution manifest. Validate cross-seed historical join and stochastic SUMO replay. |
| Isolated interference comparator read first XML row | `stage5/interference.py:103–105` | Reparse all 12 files by exact probe ID. Preserve old values. |
| Unknown teleport evidence passed | `stage5/parallel_probes.py:76–81` | Inspect compact historical flags. Use full TraCI events, including negative controls. |
| Background traversal support could include invalid passages | `stage5/vehroute_parse.py` | Require full physical records and cutoff evidence. Instrument junctions on a small network. |
| Critical SOC added current SOC to reserve | `stage5/critical_soc.py:170` | Recompute legacy arithmetic and analyze prospectively using full physical endpoints. |
| Resampled destination IDs collapsed repeated draws | `stage5/analyze.py:46–75` | Prescribed A,A,C draw and legacy diagnostic comparison. |
| Historical gate joins and loss constraints were incomplete | `stage5/gates_v5.py:109–337` | Preserve original decisions. Scope any recalculation to a labeled historical audit with valid inputs and correct coverage denominator. |

## P0 response

| Review finding | Independent reproduction | Correction and regression evidence | Status |
|---|---|---|---|
| Seed metadata | Primary 486/486 cross-label matches equal in duration, departure, arrival, delay and energy. Spatial 216/216. | Require a seed on all callers of the shared probe command. The new runner requires separate explicit demand and behavioral seeds and verifies the latter via TraCI. Test explicit argv, mismatched manifest and output tampering. | Code and historical audit verified. P1 stochastic check pending. |
| Interference identity | All nine published isolated rows identify an earlier background vehicle. Exact-ID deltas reproduce night 0/2/0 s, normal 1/35/120 s, rush 11/5/1 s. | Exact ID required, duplicates or missing records rejected. Retain isolated branches. Validate route, type, endpoint geometry and both clocks in the new execution path. | Historical audit verified. P1 raw route and endpoint check pending. |
| Teleports | 1,237 primary, 302 calibration and 525 spatial completions had blank status. | Shared legacy classifiers fail on unknown evidence. New runner captures exact vehicle-level starts and ends at each step. Background traversal requires a verified event stream and excludes partial outer edges. Regression rejects truncated frames, NaN, malformed clocks and teleported paths. | Historical audit and regressions verified. P1 actual event fixtures pending. |
| SOC | 972 usable legacy site rows had a uniform 30-percentage-point reserve error. | Use 5% reserve and full origin geometry. Validate unreachable, infeasible, binding and equality cases. Regenerate threshold arithmetic from archived energies plus pinned origin lengths. The old Stage 5 replay command writes corrected derivatives under Stage 5.1. | Arithmetic and fixture verified. P1 independent geometry check pending. |
| Uncertainty and gates | Preserved the old F1 interval and independently counted 36/36 BR planned cases. | Give each bootstrap draw a distinct cluster label. The deterministic A,A,C draw yields 106.6667. Do not recompute a legacy outcome verdict using invalid or provisional physical labels. | Historical diagnostic and unit regression verified. |

## P1 verification of the implemented corrections

| Control | Raw evidence | Result |
|---|---|---|
| Seed, identity and clocks | All 43 process manifests and tripinfo headers, two same-demand fixture seeds, 12 real route witnesses | PASS_INTEGRITY. Raw checker reproduced all 24 role joins. |
| Validity and support | Positive teleport fixture, right-censored fixture, full-link timestamps and cutoff XML | PASS_INTEGRITY. Archived Stage 5 vehroute parsing also rejects unknown teleport evidence and unsupported outer edges by default. |
| Geometry and SOC | Independent network-lane lengths and candidate energy arithmetic, actual endpoints from TraCI and tripinfo | PASS_INTEGRITY for the modeled geometry and clock convention. |
| State and interference | No-probe restore controls, three repeated real branches and paired post-injection background diagnostics | Restore failed. From-zero replay matched decision-time observables. Background effects after injection remain material in some cases. |

See `INTEGRATION_AUDIT.md` for counts, exceptions, measured resource use and limitations. The independent raw checker is a different code path from the main outcome aggregator.
