# confirmatory-v2-amendment-01 (STEP 14R-H1)

**Status:** `PROTOCOL_FROZEN_AWAITING_EXECUTION_AUTH`  
**Execution in H1:** dry-run + development-seed smoke only  
**Parent freeze:** `configs/confirmatory_campaign_v2.yaml` (checksum preserved)

## Why amend

Independent audit of `9864604` / `fd0a75d`: substantial 14R progress, but the frozen confirmatory campaign was insufficient for the original scalability hypothesis (tiny graphs; freeze helper ≠ executable runner; accounting defects).

## Preserved

- confirmatory-v1 (deferred)
- Original confirmatory-v2 config + `protocol.sha256`
- Historical pilots, negative findings, archive manifests

## H1 deliverables

1. Executable runner infrastructure (`confirmatory_runner.py`) with checksum/auth/dry-run/checkpoint/atomic deposit.
2. Exact job enumeration + machine-readable dry-run manifest.
3. Accounting repairs (`dart-ev-timing-v2-h1`).
4. Scalability panel design (bands S100–S100k; design targets).
5. Matched KC baseline `forward-known-charge`.
6. Casablanca progressive neighborhood **proposals** (not city launch).
7. Explicit disclosures: compression disabled; bound tables not retained across revisions.

## Timing / validation contract (v2-h1)

| Bucket | Inside method timer? |
|---|---|
| Graph build / movement generation prep | No |
| Solver query / refine | Yes (`query_ms` / lifecycle solver-only) |
| Certificate construction | Yes, separate (`cert_serialize_ms`) |
| Evidence verification | Yes, separate (`checker_ms`) |
| Total certified-service | solver + serialize + checker |
| Oracle validation | No; validates **recorded** outputs only |

## Authorization

Phrase: `Approve confirmatory-v2-amendment-01 execution`  
Negated embeddings are rejected. H1 does **not** launch the campaign.

## Result directory

`results/v2/confirmatory/confirmatory-v2-amendment-01/`  
Smoke: `results/v2/step_14rh1/smoke/`
