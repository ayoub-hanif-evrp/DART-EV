# STEP 13 network integration smoke

**Status:** `PASS`

## Networks checked

| Network | Role | Result |
|---|---|---|
| demo_fixture | Regression | see summary.json |
| `synthetic_external_v1` | Second network (`SYNTHETIC_STRESS`) | integrated + oracle smoke |
| Casablanca | City (inventory grouping only here) | 4 physical sites from 9 connector members |
| InTAS | Preferred real external | PENDING_USER_DOWNLOAD_AUTH (GPL-3.0) |
| MoST | Selected third | PENDING_USER_DOWNLOAD_AUTH |

## Geographic claims

No multi-city geographic generalization. Casablanca remains the only licensed city-network panel; synthetic_external_v1 is SYNTHETIC_STRESS only.

## Site identity

Connector explosion of the Casablanca primary CSV regroups to the same physical
`canonical_id` set. Registry location does not establish live operation.

See `docs/research_v2/NETWORK_DATASET_MANIFEST.md` and `SITE_IDENTITY.md`.
