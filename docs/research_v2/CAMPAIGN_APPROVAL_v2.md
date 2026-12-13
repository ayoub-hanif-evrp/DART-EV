# Campaign execution approval — `confirmatory-v2`

| Field | Value |
|---|---|
| Protocol | `docs/research_v2/CAMPAIGN_PROTOCOL_v2.md` |
| Config | `configs/confirmatory_campaign_v2.yaml` |
| Runner design | `docs/research_v2/CONFIRMATORY_V2_RUNNER.md` |
| Protocol status | `PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH` |
| Execution status | **NOT_AUTHORIZED** |
| Gate G2 / G3–G4 | `ITERATE` / `ITERATE` (v2) — characterization/correctness campaign |
| Parent confirmatory-v1 | **DEFERRED / unchanged** |
| Estimated jobs | ≤ ~1891 synthetic (~2 h); +neighborhood if local (~3 h cap) |
| Downloads | None |

## What STEP 14R-H freezes

- Research questions RQ1–RQ5 aligned with 14R-A–G methodology
- Disjoint 15xxx seed blocks and holdouts
- Equal-service timing contract `dart-ev-timing-v2`
- Resource budget, failure treatment, output paths
- Runner module that refuses unauthorized launch
- Protocol SHA-256 checksum deposit

## What is **not** done

- No confirmatory-v2 runner launch
- No `rows.jsonl` / summary / figures for `confirmatory-v2`
- No confirmatory-v1 execution
- Gate G5 remains `NOT_STARTED`

## User approval options

Reply with one of:

1. **`Approve confirmatory-v2 execution`** — run panels A–D (and E if local Casablanca archive resolves) under the frozen budget.  
2. **`Approve confirmatory-v2 with amendments: …`** — list changes; agent writes amendment file then runs.  
3. **`Defer confirmatory-v2` / `narrow protocol: …`** — keep protocol frozen; no launch.  
4. **`Authorize InTAS/MoST download`** — separate from campaign launch.  
5. **`Approve confirmatory-v1 execution`** — still deferred separately; does not launch v2.

Until one of (1)–(2) (or an equally explicit launch phrase for **v2**), agents must **not** execute confirmatory-v2.
