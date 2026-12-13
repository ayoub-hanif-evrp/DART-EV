# Network / dataset manifest (STEP 13)

**Policy:** no large download or third-party scenario integration without explicit user authorization. This manifest records sources, licenses, local presence, and blockers. Checksums for undownloaded remotes are intentionally absent.

**Date (UTC inventory):** 2026-12-13

## Integration status summary

| Network | Class | Status | Permission / license | Role in v2 |
|---|---|---|---|---|
| Casablanca-SUMO v2.2 | City SUMO | **Integrated** (historical + local geometry) | CC BY 4.0 (dataset); see `datasets/casablanca_sumo/PROVENANCE.md` | Primary geographic panel |
| `synthetic_external_v1` | `SYNTHETIC_STRESS` | **Integrated** (author-owned) | Author-created; repo tree | Second network for semantic/oracle smoke |
| InTAS Ingolstadt | City SUMO | **Blocked** — `PENDING_USER_DOWNLOAD_AUTH` | GPL-3.0 (GitHub `silaslobo/InTAS`); Zenodo `5176025` cited historically | Preferred next real external network |
| MoST Monaco | City SUMO | **Selected third** — `PENDING_USER_DOWNLOAD_AUTH` | Verify at https://github.com/lcodeca/MoSTScenario before download | Third network candidate (grade caveat) |
| LuST / TAPASCologne / DIMACS / VED | Various | Catalogued only | See rows below | Not integrated this step |
| German BNetzA charger registry | Charger POI | Catalogued only | Check snapshot date + license before use | Not downloaded |

**Geographic claim scope:** Casablanca is the only integrated city network. Do **not** claim multi-city geographic generalization. Simulation/synthetic panels are not physical field validation.

---

## 1. Casablanca-SUMO (integrated)

| Field | Value |
|---|---|
| Source | Casablanca-SUMO v2.2 — Zenodo DOI [10.5281/zenodo.21794792](https://doi.org/10.5281/zenodo.21794792) |
| Local paths | `datasets/casablanca_sumo/{PROVENANCE.md,geometry.json}`; runtime fetch via `scripts/fetch_casablanca.py` |
| License | CC BY 4.0 (dataset) |
| Redistribution | Do not republish source ZIP; geometry derivative hashed; attribution required |
| Charging inventory | `datasets/charging_stations/processed/sites_primary_snapped.csv` (4 curated street-access proxies) |
| OCM manifest | `datasets/manifests/charging_inventory.json` — status `empty` (no API key / Overpass) |
| Known limitations | No local field calibration; directory listings ≠ live operation; Type 2 compatibility subset; Casablanca fine-grid pilots still SKIPPED without env |
| Citation | Attioui et al. Casablanca-SUMO; see PROVENANCE |

### Site inventory counts (primary CSV)

| Metric | Count |
|---|---|
| Rows (already physical sites) | 4 |
| Unique `canonical_id` | 4 |
| `inclusion_primary=True` | 4 |
| Connector types | Multi-valued per row (`\|`-separated); **not** separate sites |

Grouping rule applied by `dart_ev.networks.site_identity` collapses exploded EVSE rows back to these canonical IDs.

---

## 2. synthetic_external_v1 (integrated second network)

| Field | Value |
|---|---|
| Path | `datasets/synthetic_external_v1/` |
| Class | `SYNTHETIC_STRESS` |
| Permission | Author-created for STEP 13; no external download |
| Semantics | `dart-ev-reference-service-v1` finite DAG |
| Physical sites | 3 (`101`, `202`, `303`) |
| Verification | `results/v2/network_integration/` + `tests/test_network_integration.py` |
| Limitations | No SUMO geometry, traffic, or charger registry; **not** geographic evidence |

---

## 3. InTAS Ingolstadt (preferred external — not downloaded)

| Field | Value |
|---|---|
| URLs | https://github.com/silaslobo/InTAS ; https://zenodo.org/records/5176025 |
| License (rechecked 2026-12-13) | **GPL-3.0** (GitHub license metadata + README) |
| Intended use | External city traffic/network scenario |
| Local presence | **None** (by policy; no unauthorized clone/download this step) |
| File sizes / checksums | **N/A** until authorized fetch |
| SUMO caveat | Scenario historically tested on SUMO 1.7–1.10; conversion/validation required |
| Blocker | User download authorization required (master prompt standing rule) |
| Preprocessing (planned, not run) | Clone → pin commit/tag → SHA-256 net/route files → SUMO version note → legal-turn / terminal validation → oracle smoke |

---

## 4. MoST Monaco (selected third — not downloaded)

| Field | Value |
|---|---|
| URL | https://github.com/lcodeca/MoSTScenario |
| Intended use | Different topology; possible elevation study |
| Status | Selected as third-network **candidate** after suitability check of docs only |
| Blocker | `PENDING_USER_DOWNLOAD_AUTH` |
| Suitability caveat | Do **not** claim existing energy model handles grade until separately versioned |
| License / size / checksum | Recheck at authorized download time |

---

## 5. Other candidates (catalogued, not integrated)

| Source | URL / caveat | Status |
|---|---|---|
| LuST Luxembourg | https://vehicularlab.uni.lu/software/lust/ — SUMO upgrades may invalidate original validation | Not selected |
| TAPASCologne | https://sumo.dlr.de/docs/Data/Scenarios/TAPASCologne.html — redistribution limitations | Not selected |
| DIMACS road graphs | https://diag.uniroma1.it/~challenge9/download.shtml — no native EV energy/charger data | Inspiration only; `synthetic_external_v1` covers stress role without download |
| VED / extended VED | https://github.com/gsoh/VED — verify EV subset/units/region | Supporting plausibility only; not a network |
| BNetzA Ladesäulenkarte | bundesnetzagentur.de EV map — snapshot date + license | Not downloaded; registry ≠ live operation |

---

## Historical note

Sealed `docs/benchmark_contract.md` recorded **Second network: Blocked** for the v1 campaign. That historical statement remains true for sealed deposits. Research v2 STEP 13 supersedes the *research-path* blocker via `synthetic_external_v1` while keeping real city externals behind download auth.

## 6. STEP 14R-F — local resolution and external acquisition (not downloaded)

### Local Casablanca blocker

Historical pilots skip when `DART_EV_TEST_NETWORK_JSON` is unset. That gate is **left in place** so a present archive does not launch the old campaign.

Non-destructive resolution for 14R-F only: `resolve_casablanca_network_json()` uses the env path if set, otherwise `LOCALAPPDATA` + `configs/release.yaml` `archive` / `network.json`. No copy, no fetch, no rewrite of the archive.

Bounded smoke (`results/v2/step_14rf/`): one charging-edge neighborhood (3 roads of 6,268), implicit fine grid, `max_expansions=6`. This is **not** a city-scale reduction and **not** the 0.1 Wh production contract.

Physical sites vs connectors: primary CSV regroups to **4** canonical sites; connector members are strictly more. Directory status is not live availability. Hypothetical `synthetic_external_v1` terminals remain `SYNTHETIC_STRESS`.

### External acquisition plan (do not download until authorized)

| Dataset | License (as recorded) | Pin | Expected storage | Compatibility | Preprocessing (not run) |
|---|---|---|---|---|---|
| InTAS Ingolstadt | GPL-3.0 (GitHub `silaslobo/InTAS`; Zenodo record `5176025`) | Commit/tag + SHA-256 of net/routes **after** authorized fetch. Not pinned yet. | Not measured. Do not guess. | Historically SUMO 1.7–1.10; recheck before use | Clone → pin → hash → version note → turn/terminal validation → tiny oracle smoke |
| MoST Monaco | Recheck https://github.com/lcodeca/MoSTScenario at fetch time | Same | Not measured | SUMO scenario; elevation **not** in the current energy model | Same as InTAS; do not claim grade |
| BNetzA Ladesäulenkarte | Recheck snapshot date and license on the registry page before any download | Snapshot date required | Not measured | Registry rows are connectors/EVSE, not automatic distinct sites | Group with `site_identity`; directory ≠ live operation |

**Authorization still required** before any of those downloads or before a city-scale simulation.

## Authorization ask (for a later step)

To replace the synthetic second network with a real city panel, authorize **one** of:

1. **InTAS** clone/fetch (preferred), or  
2. **MoST** clone/fetch (third / elevation),  

with explicit permission to pull the remote and pin hashes into this manifest.
