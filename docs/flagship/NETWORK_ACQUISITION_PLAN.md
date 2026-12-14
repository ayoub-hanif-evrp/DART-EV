# Independent network acquisition plan (Phase 1.3) — **no download**

Casablanca remains the primary local network (`network.json` resolved under `%LOCALAPPDATA%/DART-EV-archives/...`).

## Preferred second network: InTAS (Ingolstadt)

| Item | Plan |
|---|---|
| Source | https://github.com/silaslobo/InTAS (also Zenodo historically) |
| License | GPL-3.0 — verify at fetch time |
| Charging inventory | Prefer Bundesnetzagentur public registry; group connectors → physical sites; document access/snap date |
| Transfer | Same signed-sample / legal-turn semantics; **do not** claim calibrated Casablanca traffic transfers |
| Blocker | **PENDING_USER_DOWNLOAD_AUTH** — this document is not permission to clone/fetch |
| Scope if authorized | Algorithmic generalization with transparent synthetic/forecast scenarios; not physical validation |

## Non-goals

- Monaco / MoST / additional cities in this plan
- Treating synthetic_external_v1 as geographic generalization
- New major traffic recalibration project

## Decision for Phase 2 proposal

Default Phase 2 fallback: **Casablanca-only** confirmatory lifecycle with explicit single-network limitation, unless author authorizes InTAS fetch before freeze.
