# Campaign execution approval — `confirmatory-v1`

| Field | Value |
|---|---|
| Protocol | `docs/research_v2/CAMPAIGN_PROTOCOL_v1.md` |
| Config | `configs/confirmatory_campaign_v1.yaml` |
| Protocol status | `PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH` |
| Execution status | **DEFERRED** (independent review 2026-12-13; not authorized) |
| Estimated jobs | ~1695 synthetic-only (~1 h wall); +Casablanca if env (~4 h cap) |
| Downloads | None |
| G2 / G3–G4 | `ITERATE` / `ITERATE` — no mandatory certified speedup |

## What is frozen now (STEP 14A)

- Research questions RQ1–RQ5 (RQ6 → STEP 15)
- Seed blocks, panels A–F, metrics, failure treatment, output paths
- Explicit non-goals (10×, 60 min mandate, multi-city geo claims)

## What is **not** done

- No confirmatory runner launch
- No `rows.jsonl` / summary / figures for `confirmatory-v1`
- Gate G5 remains `NOT_STARTED`

## User approval options

Reply with one of:

1. **`Approve confirmatory-v1 execution`** — run panels A–E (and F if env set) under the frozen budget.  
2. **`Approve confirmatory-v1 with amendments: …`** — list changes; agent writes amendment file then runs.  
3. **`Defer confirmatory` / `narrow protocol: …`** — keep protocol frozen; no launch.  
4. **`Authorize InTAS/MoST download`** — separate from campaign launch; updates network panel before or instead of synthetic-only RQ5.

Until one of (1)–(2) (or an equally explicit launch phrase), agents must **not** execute the confirmatory campaign.
